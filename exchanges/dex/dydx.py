import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


class dYdX(Exchange):
    name = "dYdX"
    BASE = "https://indexer.dydx.trade/v4/perpetualMarkets"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache: dict[str, dict[str, str]] = {}
        self._raw_symbols: dict[str, str] = {}
        self._headers = {"User-Agent": "Mozilla/5.0"}

    def _fetch_markets(self):
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(self.BASE, headers=self._headers, timeout=10)
                response.raise_for_status()
                payload = response.json()
                markets = payload.get("markets", {})
                return markets if isinstance(markets, dict) else {}
            except Exception:
                if attempt < 2:
                    time.sleep(1)
        return {}

    @staticmethod
    def _parse_market(ticker, info):
        if not isinstance(ticker, str) or not ticker.endswith("-USD"):
            return None
        if not isinstance(info, dict) or info.get("status") != "ACTIVE":
            return None
        try:
            price = float(info.get("oraclePrice"))
            if price <= 0:
                return None
        except (TypeError, ValueError, OverflowError):
            return None
        base = ticker[:-4]
        return f"{base.upper()}_USDC", price

    def get_orderbooks(self):
        books = {}
        for ticker, info in self._fetch_markets().items():
            parsed = self._parse_market(ticker, info)
            if parsed is None:
                continue
            symbol, price = parsed
            self._raw_symbols[symbol] = ticker
            books[symbol] = {
                "bid": price,
                "ask": price,
                "bid_size": 1.0,
                "ask_size": 1.0,
            }
        return books

    def get_spot_orderbooks(self):
        return {}

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache
        instruments = {}
        for ticker, info in self._fetch_markets().items():
            parsed = self._parse_market(ticker, info)
            if parsed is None:
                continue
            symbol, _ = parsed
            base = symbol.rsplit("_", 1)[0]
            self._raw_symbols[symbol] = ticker
            instruments[symbol] = {
                "base": base,
                "quote": "USDC",
                "raw_futures_symbol": ticker,
                "raw_spot_symbol": "",
            }
        self._instrument_cache = instruments
        return instruments

    @staticmethod
    def _base(symbol):
        if "_" in symbol:
            return symbol.rsplit("_", 1)[0]
        return symbol[:-4] if symbol.endswith(("USDT", "USDC")) else symbol

    def futures_link(self, symbol):
        return f"https://dydx.trade/trade/{self._base(symbol)}-USD"

    def spot_link(self, symbol):
        return ""

    def tradingview_symbol(self, symbol, is_spot=False):
        return f"DYDX:{self._base(symbol)}USD.P"
