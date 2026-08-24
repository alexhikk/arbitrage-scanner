import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


class ApeX(Exchange):
    name = "ApeX"
    URLS = (
        "https://pro.apex.exchange/api/v1/ticker",
        "https://omni.apex.exchange/api/v1/ticker",
    )

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache = {}
        self._raw_symbols = {}
        self._headers = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

    def _fetch(self):
        for url in self.URLS:
            for attempt in range(3):
                try:
                    self._rate_limiter.wait()
                    response = requests.get(url, headers=self._headers, timeout=10)
                    response.raise_for_status()
                    payload = response.json()
                    if payload.get("retCode") != 0:
                        raise ValueError(f"ApeX API error: {payload.get('retCode')}")
                    result = payload.get("result", [])
                    if isinstance(result, dict):
                        result = result.get("list", [])
                    return result if isinstance(result, list) else []
                except Exception:
                    if attempt < 2:
                        time.sleep(1)
        return []

    @staticmethod
    def _normalize(raw):
        if not isinstance(raw, str) or not raw:
            return None
        symbol = raw.upper().replace("-", "").replace("_", "")
        if symbol.endswith("USDC"):
            return f"{symbol[:-4]}_USDC"
        if symbol.endswith("USDT"):
            return f"{symbol[:-4]}_USDT"
        return None

    @staticmethod
    def _book(item):
        try:
            bid = float(item.get("bidPrice") or item.get("bid1Price"))
            ask = float(item.get("askPrice") or item.get("ask1Price"))
            if bid <= 0 or ask <= 0 or bid >= ask:
                return None
            return {"bid": bid, "ask": ask, "bid_size": 1.0, "ask_size": 1.0}
        except (TypeError, ValueError, OverflowError):
            return None

    def get_orderbooks(self):
        books = {}
        for item in self._fetch():
            if not isinstance(item, dict):
                continue
            raw = item.get("symbol")
            symbol = self._normalize(raw)
            book = self._book(item) if symbol else None
            if book is not None:
                self._raw_symbols[symbol] = raw
                books[symbol] = book
        return books

    def get_spot_orderbooks(self):
        return {}

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache
        instruments = {}
        for item in self._fetch():
            if not isinstance(item, dict):
                continue
            raw = item.get("symbol")
            symbol = self._normalize(raw)
            if not symbol or self._book(item) is None:
                continue
            self._raw_symbols[symbol] = raw
            instruments[symbol] = {
                "base": symbol.rsplit("_", 1)[0],
                "quote": symbol.rsplit("_", 1)[1],
                "raw_futures_symbol": raw,
                "raw_spot_symbol": "",
            }
        self._instrument_cache = instruments
        return instruments

    def futures_link(self, symbol):
        return f"https://pro.apex.exchange/trade/{symbol.replace('_', '')}"

    def spot_link(self, symbol):
        return ""

    def tradingview_symbol(self, symbol, is_spot=False):
        return f"APEX:{symbol.replace('_', '')}.P"
