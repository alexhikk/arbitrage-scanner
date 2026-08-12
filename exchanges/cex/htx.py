import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


def normalize_symbol(raw_symbol: str, is_futures: bool = False) -> str:
    """Normalize HTX symbols to the shared uppercase, delimiter-free format."""
    return raw_symbol.upper().replace("-", "").replace("_", "")


class HTX(Exchange):
    name = "HTX"

    SPOT_BASE = "https://api.huobi.pro"
    FUTURES_BASE = "https://api.hbdm.com"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache: dict[str, dict[str, str]] = {}
        self._spot_instruments: dict[str, dict[str, str]] = {}
        self._futures_instruments: dict[str, dict[str, str]] = {}

    def _get(self, base: str, path: str):
        url = f"{base}/{path}"
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                payload = response.json()
                if payload.get("status") != "ok":
                    raise ValueError(
                        f"HTX API error status={payload.get('status')} "
                        f"err_code={payload.get('err_code')}"
                    )
                return payload.get("data", [])
            except Exception as exc:
                print(
                    f"HTX.{path.rsplit('/', 1)[-1]}: WARNING "
                    f"attempt {attempt + 1}/3 failed: {exc}"
                )
                if attempt < 2:
                    time.sleep(2)
        return []

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache

        merged = {}
        spot_data = self._get(self.SPOT_BASE, "v1/common/symbols")
        for item in spot_data if isinstance(spot_data, list) else []:
            raw_symbol = item.get("symbol", "")
            if (
                not raw_symbol
                or str(item.get("quote-currency", "")).lower() != "usdt"
                or str(item.get("state", "")).lower() != "online"
                or self._is_leveraged(raw_symbol)
            ):
                continue
            symbol = normalize_symbol(raw_symbol)
            record = {
                "symbol": symbol,
                "raw_symbol": raw_symbol,
                "base": item.get("base-currency", ""),
                "quote": item.get("quote-currency", "USDT"),
                "type": "spot",
            }
            self._spot_instruments[symbol] = record
            merged[symbol] = dict(record)

        futures_data = self._get(
            self.FUTURES_BASE,
            "linear-swap-api/v1/swap_contract_info",
        )
        for item in futures_data if isinstance(futures_data, list) else []:
            raw_code = item.get("contract_code", "")
            if (
                not raw_code
                or item.get("contract_type") != "swap"
                or str(item.get("quote_currency", "")).upper() != "USDT"
                or item.get("contract_status") != 1
            ):
                continue
            symbol = normalize_symbol(raw_code, is_futures=True)
            record = {
                "symbol": symbol,
                "raw_symbol": raw_code,
                "base": item.get("symbol", "") or item.get("base_currency", ""),
                "quote": item.get("quote_currency", "USDT"),
                "type": "futures",
            }
            self._futures_instruments[symbol] = record
            if symbol in merged:
                merged[symbol]["type"] = "both"
            else:
                merged[symbol] = dict(record)

        self._instrument_cache = merged
        return self._instrument_cache

    @staticmethod
    def _is_leveraged(symbol: str) -> bool:
        normalized = normalize_symbol(symbol)
        for suffix in ("3L", "3S", "4L", "4S"):
            if normalized.endswith(suffix + "USDT"):
                return True
        return False

    @staticmethod
    def _first(value):
        if isinstance(value, (list, tuple)):
            return value[0] if value else None
        return value

    @classmethod
    def _book(cls, bid, ask, bid_size=0, ask_size=0):
        if isinstance(bid, (list, tuple)) and not bid_size and len(bid) > 1:
            bid_size = bid[1]
        if isinstance(ask, (list, tuple)) and not ask_size and len(ask) > 1:
            ask_size = ask[1]
        bid = cls._first(bid)
        ask = cls._first(ask)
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
                "bid_size": float(cls._first(bid_size) or 0),
                "ask_size": float(cls._first(ask_size) or 0),
            }
        except (TypeError, ValueError, OverflowError):
            return None

    def get_orderbooks(self):
        self.get_instruments()
        data = self._get(
            self.FUTURES_BASE,
            "linear-swap-ex/market/detail/batch_merged",
        )
        books = {}
        for item in data if isinstance(data, list) else []:
            raw_code = item.get("contract_code", "")
            symbol = normalize_symbol(raw_code, is_futures=True)
            if symbol not in self._futures_instruments:
                continue
            book = self._book(
                item.get("bid"),
                item.get("ask"),
                item.get("bid_size"),
                item.get("ask_size"),
            )
            if book is not None:
                books[symbol] = book
        return books

    def get_spot_orderbooks(self):
        self.get_instruments()
        data = self._get(self.SPOT_BASE, "market/tickers")
        tickers = data if isinstance(data, list) else []
        books = {}
        for item in tickers:
            raw_symbol = item.get("symbol", "")
            symbol = normalize_symbol(raw_symbol)
            if symbol not in self._spot_instruments:
                continue
            book = self._book(
                item.get("bid"),
                item.get("ask"),
                item.get("bid-size", item.get("bid_size", 0)),
                item.get("ask-size", item.get("ask_size", 0)),
            )
            if book is not None:
                books[symbol] = book
        return books

    def spot_link(self, symbol):
        record = self._spot_instruments.get(symbol) or self.get_instruments().get(symbol)
        if record and record.get("type") in {"spot", "both"}:
            base = str(record.get("base", "")).lower()
            quote = str(record.get("quote", "usdt")).lower()
            if base and quote:
                return f"https://www.htx.com/trade/{base}_{quote}"
        normalized = normalize_symbol(symbol)
        return f"https://www.htx.com/trade/{normalized[:-4].lower()}_usdt"

    def futures_link(self, symbol):
        record = self._futures_instruments.get(symbol) or self.get_instruments().get(symbol)
        raw_code = record.get("raw_symbol") if record else None
        if not raw_code:
            raw_code = f"{normalize_symbol(symbol)[:-4]}-USDT"
        return (
            "https://www.htx.com/futures/linear_swap/exchange"
            f"#contract_code={raw_code}"
        )

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"HTX:{symbol}{suffix}"
