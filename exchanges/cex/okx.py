import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


def _normalize(inst_id: str) -> str:
    """Convert OKX BTC-USDT[-SWAP] ids to the shared BTCUSDT format."""
    return inst_id.replace("-SWAP", "").replace("-", "")


class OKX(Exchange):
    name = "OKX"
    BASE = "https://www.okx.com"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache: dict[str, dict[str, str]] = {}
        self._instrument_by_id: dict[str, dict[str, str]] = {}
        self._spot_by_symbol: dict[str, dict[str, str]] = {}
        self._futures_by_symbol: dict[str, dict[str, str]] = {}

    @staticmethod
    def _normalize(inst_id: str) -> str:
        return _normalize(inst_id)

    def _get(self, path: str, **params):
        url = f"{self.BASE}/{path}"
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(url, params=params, timeout=10)
                response.raise_for_status()
                payload = response.json()
                if payload.get("code") != "0":
                    raise ValueError(
                        f"OKX API error code={payload.get('code')} "
                        f"msg={payload.get('msg')}"
                    )
                return payload["data"]
            except Exception as exc:
                print(
                    f"OKX.{path.rsplit('/', 1)[-1]}: WARNING "
                    f"attempt {attempt + 1}/3 failed: {exc}"
                )
                if attempt < 2:
                    time.sleep(2)
        return []

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache

        merged = {}
        by_id = {}

        for inst_type in ("SPOT", "SWAP"):
            for item in self._get("api/v5/public/instruments", instType=inst_type):
                inst_id = item.get("instId")
                if not inst_id or item.get("state") != "live":
                    continue

                if inst_type == "SPOT":
                    if item.get("quoteCcy") != "USDT":
                        continue
                elif not (
                    item.get("ctType") == "linear"
                    and item.get("settleCcy") == "USDT"
                ):
                    continue

                record = {
                    "symbol": _normalize(inst_id),
                    "instId": inst_id,
                    "base": item.get("baseCcy", ""),
                    "quote": item.get("quoteCcy") or item.get("settleCcy", ""),
                    "type": "spot" if inst_type == "SPOT" else "futures",
                }
                by_id[inst_id] = record

                symbol = record["symbol"]
                if inst_type == "SPOT":
                    self._spot_by_symbol[symbol] = record
                else:
                    self._futures_by_symbol[symbol] = record
                if symbol in merged:
                    merged[symbol]["type"] = "both"
                else:
                    merged[symbol] = dict(record)

        self._instrument_by_id = by_id
        self._instrument_cache = merged
        return self._instrument_cache

    @staticmethod
    def _book(item):
        bid = item.get("bidPx")
        ask = item.get("askPx")
        if not bid or not ask:
            return None
        try:
            bid_float = float(bid)
            ask_float = float(ask)
            if bid_float <= 0 or ask_float <= 0:
                return None
            return {
                "bid": bid_float,
                "ask": ask_float,
                "bid_size": float(item.get("bidSz", 0) or 0),
                "ask_size": float(item.get("askSz", 0) or 0),
            }
        except (TypeError, ValueError, OverflowError):
            return None

    def _get_orderbooks(self, inst_type):
        self.get_instruments()
        books = {}
        for item in self._get("api/v5/market/tickers", instType=inst_type):
            inst_id = item.get("instId")
            if inst_id not in self._instrument_by_id:
                continue
            book = self._book(item)
            if book is not None:
                books[_normalize(inst_id)] = book
        return books

    def get_orderbooks(self):
        """Return USDT-margined linear perpetual swap top-of-book data."""
        return self._get_orderbooks("SWAP")

    def get_spot_orderbooks(self):
        """Return USDT-quoted spot top-of-book data."""
        return self._get_orderbooks("SPOT")

    def _link_record(self, symbol, market):
        instruments = self.get_instruments()
        if market == "spot":
            return self._spot_by_symbol.get(symbol) or instruments.get(symbol)
        return self._futures_by_symbol.get(symbol) or instruments.get(symbol)

    def spot_link(self, symbol):
        record = self._link_record(symbol, "spot")
        if record:
            base = record.get("base", "").lower()
            quote = record.get("quote", "").lower()
            return f"{self.BASE}/trade-spot/{base}-{quote}"
        print(f"Warning: Symbol {symbol} not in instrument cache for OKX spot link")
        return f"{self.BASE}/trade-spot/{symbol.lower()}"

    def futures_link(self, symbol):
        record = self._link_record(symbol, "futures")
        if record:
            base = record.get("base", "").lower()
            settle = record.get("quote", "").lower()
            return f"{self.BASE}/trade-swap/{base}-{settle}-swap"
        print(f"Warning: Symbol {symbol} not in instrument cache for OKX futures link")
        return f"{self.BASE}/trade-swap/{symbol.lower()}-swap"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"OKX:{symbol}{suffix}"
