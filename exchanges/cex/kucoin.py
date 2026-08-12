import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


def normalize_symbol(raw_symbol: str, is_futures: bool = False) -> str:
    """Normalize KuCoin symbols to the shared BTCUSDT-style convention."""
    symbol = raw_symbol.upper().replace("-", "")
    if is_futures:
        if symbol.startswith("XBT"):
            symbol = "BTC" + symbol[3:]
        if symbol.endswith("USDTM"):
            symbol = symbol[:-1]
    return symbol


class KuCoin(Exchange):
    name = "KuCoin"

    SPOT_BASE = "https://api.kucoin.com"
    FUTURES_BASE = "https://api-futures.kucoin.com"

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
                if payload.get("code") not in {"200000", "200"}:
                    raise ValueError(
                        f"KuCoin API error code={payload.get('code')} "
                        f"msg={payload.get('msg')}"
                    )
                return payload.get("data", {})
            except Exception as exc:
                print(
                    f"KuCoin.{path.rsplit('/', 1)[-1]}: WARNING "
                    f"attempt {attempt + 1}/3 failed: {exc}"
                )
                if attempt < 2:
                    time.sleep(2)
        return {}

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache

        merged = {}
        spot_data = self._get(self.SPOT_BASE, "api/v1/symbols")
        for item in spot_data if isinstance(spot_data, list) else []:
            symbol = item.get("symbol", "")
            if (
                not symbol
                or item.get("quoteCurrency") != "USDT"
                or item.get("enableTrading") is not True
                or self._is_leveraged(symbol)
            ):
                continue
            normalized = normalize_symbol(symbol)
            record = {
                "symbol": normalized,
                "raw_symbol": symbol,
                "base": item.get("baseCurrency", ""),
                "quote": item.get("quoteCurrency", "USDT"),
                "type": "spot",
            }
            self._spot_instruments[normalized] = record
            merged[normalized] = dict(record)

        futures_data = self._get(self.FUTURES_BASE, "api/v1/contracts/active")
        for item in futures_data if isinstance(futures_data, list) else []:
            raw_symbol = item.get("symbol", "")
            quote = item.get("quoteCurrency") or item.get("settleCurrency")
            is_perpetual = item.get("type") == "FFWCSX" or item.get("isPerpetual") is True
            if (
                not raw_symbol
                or not is_perpetual
                or quote != "USDT"
                or item.get("status") != "Open"
                or not raw_symbol.upper().endswith("USDTM")
            ):
                continue
            normalized = normalize_symbol(raw_symbol, is_futures=True)
            record = {
                "symbol": normalized,
                "raw_symbol": raw_symbol,
                "base": item.get("baseCurrency", "") or item.get("baseCoin", ""),
                "quote": quote,
                "type": "futures",
            }
            self._futures_instruments[normalized] = record
            if normalized in merged:
                merged[normalized]["type"] = "both"
            else:
                merged[normalized] = dict(record)

        self._instrument_cache = merged
        return self._instrument_cache

    @staticmethod
    def _is_leveraged(symbol: str) -> bool:
        base = symbol.upper().replace("-", "").removesuffix("USDT")
        return base.endswith("3L") or base.endswith("3S")

    @staticmethod
    def _book(bid, ask, bid_size=0, ask_size=0):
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
                "bid_size": float(bid_size or 0),
                "ask_size": float(ask_size or 0),
            }
        except (TypeError, ValueError, OverflowError):
            return None

    def get_orderbooks(self):
        self.get_instruments()
        data = self._get(self.FUTURES_BASE, "api/v1/contracts/active")
        books = {}
        for item in data if isinstance(data, list) else []:
            raw_symbol = item.get("symbol", "")
            normalized = normalize_symbol(raw_symbol, is_futures=True)
            if normalized not in self._futures_instruments:
                continue
            book = self._book(
                item.get("bestBidPrice"),
                item.get("bestAskPrice"),
                item.get("bestBidSize"),
                item.get("bestAskSize"),
            )
            if book is not None:
                books[normalized] = book
        return books

    def get_spot_orderbooks(self):
        self.get_instruments()
        data = self._get(self.SPOT_BASE, "api/v1/market/allTickers")
        tickers = data.get("ticker", []) if isinstance(data, dict) else []
        books = {}
        for item in tickers:
            raw_symbol = item.get("symbol", "")
            normalized = normalize_symbol(raw_symbol)
            if normalized not in self._spot_instruments:
                continue
            book = self._book(
                item.get("buy"),
                item.get("sell"),
                item.get("buySize"),
                item.get("sellSize"),
            )
            if book is not None:
                books[normalized] = book
        return books

    def spot_link(self, symbol):
        record = self._spot_instruments.get(symbol) or self.get_instruments().get(symbol)
        if record and record.get("type") in {"spot", "both"}:
            raw = record.get("raw_symbol", "")
            if raw:
                return f"https://www.kucoin.com/trade/{raw}"
        return f"https://www.kucoin.com/trade/{self._hyphenate(symbol)}"

    def futures_link(self, symbol):
        record = self._futures_instruments.get(symbol) or self.get_instruments().get(symbol)
        if record and record.get("type") in {"futures", "both"}:
            raw = record.get("raw_symbol", "")
            if raw:
                return f"https://www.kucoin.com/futures/trade/{raw}"
        return f"https://www.kucoin.com/futures/trade/{symbol}"

    @staticmethod
    def _hyphenate(symbol):
        if symbol.endswith("USDT"):
            return f"{symbol[:-4]}-USDT"
        return symbol

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"KUCOIN:{symbol}{suffix}"
