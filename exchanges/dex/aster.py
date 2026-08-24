import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


class Aster(Exchange):
    name = "Aster"
    FUTURES_URL = "https://fapi.astherus.com/fapi/v1/ticker/bookTicker"
    SPOT_URL = "https://api.astherus.com/api/v3/ticker/bookTicker"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache = {}
        self._futures_raw_map = {}
        self._spot_raw_map = {}
        self._headers = {"User-Agent": "Mozilla/5.0"}

    def _fetch(self, url):
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(url, headers=self._headers, timeout=10)
                response.raise_for_status()
                data = response.json()
                return data if isinstance(data, list) else []
            except Exception:
                if attempt < 2:
                    time.sleep(1)
        return []

    @staticmethod
    def _normalize(symbol):
        if not isinstance(symbol, str):
            return None
        symbol = symbol.upper().replace("/", "").replace("-", "")
        if symbol.endswith("USDC"):
            return f"{symbol[:-4]}_USDC"
        if symbol.endswith("USDT"):
            return f"{symbol[:-4]}_USDT"
        return None

    @staticmethod
    def _book(item):
        try:
            bid = float(item.get("bidPrice", 0))
            ask = float(item.get("askPrice", 0))
            bid_size = float(item.get("bidQty", 1.0) or 1.0)
            ask_size = float(item.get("askQty", 1.0) or 1.0)
            if bid <= 0 or ask <= 0 or bid >= ask:
                return None
            return {"bid": bid, "ask": ask, "bid_size": bid_size, "ask_size": ask_size}
        except (TypeError, ValueError, OverflowError):
            return None

    def _get_books(self, market_type):
        url = self.FUTURES_URL if market_type == "futures" else self.SPOT_URL
        raw_map = self._futures_raw_map if market_type == "futures" else self._spot_raw_map
        books = {}
        for item in self._fetch(url):
            raw = item.get("symbol")
            symbol = self._normalize(raw)
            if symbol is None:
                continue
            book = self._book(item)
            if book is not None:
                raw_map[symbol] = raw
                books[symbol] = book
        return books

    def get_orderbooks(self):
        return self._get_books("futures")

    def get_spot_orderbooks(self):
        return self._get_books("spot")

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache
        futures = self.get_orderbooks()
        spots = self.get_spot_orderbooks()
        instruments = {}
        for symbol in set(futures) | set(spots):
            instruments[symbol] = {
                "base": symbol.rsplit("_", 1)[0],
                "quote": symbol.rsplit("_", 1)[1],
                "raw_futures_symbol": self._futures_raw_map.get(symbol, ""),
                "raw_spot_symbol": self._spot_raw_map.get(symbol, ""),
            }
        self._instrument_cache = instruments
        return instruments

    def futures_link(self, symbol):
        return f"https://app.astherus.com/trade/{symbol.replace('_', '')}"

    def spot_link(self, symbol):
        return f"https://app.astherus.com/trade/spot/{symbol.replace('_', '')}"

    def tradingview_symbol(self, symbol, is_spot=False):
        return f"ASTER:{symbol}{'' if is_spot else '.P'}"
