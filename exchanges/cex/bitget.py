import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


class Bitget(Exchange):
    name = "Bitget"
    BASE = "https://api.bitget.com"
    PRODUCT_TYPE = "USDT-FUTURES"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache: dict[str, dict[str, str]] = {}
        self._instrument_by_symbol: dict[str, dict[str, str]] = {}
        self._spot_by_symbol: dict[str, dict[str, str]] = {}
        self._futures_by_symbol: dict[str, dict[str, str]] = {}

    def _get(self, path: str, **params):
        url = f"{self.BASE}/{path}"
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(url, params=params, timeout=10)
                response.raise_for_status()
                payload = response.json()
                if payload.get("code") != "00000":
                    raise ValueError(
                        f"Bitget API error code={payload.get('code')} "
                        f"msg={payload.get('msg')}"
                    )
                return payload["data"]
            except Exception as exc:
                print(
                    f"Bitget.{path.rsplit('/', 1)[-1]}: WARNING "
                    f"attempt {attempt + 1}/3 failed: {exc}"
                )
                if attempt < 2:
                    time.sleep(2)
        return []

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache

        merged = {}
        by_symbol = {}

        for item in self._get("api/v2/spot/public/symbols"):
            symbol = item.get("symbol")
            if (
                not symbol
                or item.get("quoteCoin") != "USDT"
                or item.get("status") != "online"
            ):
                continue
            record = {
                "symbol": symbol,
                "base": item.get("baseCoin", ""),
                "quote": item.get("quoteCoin", ""),
                "type": "spot",
            }
            self._spot_by_symbol[symbol] = record
            by_symbol[symbol] = record
            merged[symbol] = dict(record)

        for item in self._get(
            "api/v2/mix/market/contracts",
            productType=self.PRODUCT_TYPE,
        ):
            symbol = item.get("symbol")
            if (
                not symbol
                or item.get("symbolType") != "perpetual"
                or item.get("symbolStatus") != "normal"
            ):
                continue
            record = {
                "symbol": symbol,
                "base": item.get("baseCoin", ""),
                "quote": item.get("quoteCoin", "USDT"),
                "type": "futures",
            }
            self._futures_by_symbol[symbol] = record
            by_symbol[symbol] = record
            if symbol in merged:
                merged[symbol]["type"] = "both"
            else:
                merged[symbol] = dict(record)

        self._instrument_by_symbol = by_symbol
        self._instrument_cache = merged
        return self._instrument_cache

    @staticmethod
    def _book(item):
        bid = item.get("bidPr")
        ask = item.get("askPr")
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

    def _get_orderbooks(self, market):
        self.get_instruments()
        if market == "spot":
            tickers = self._get("api/v2/spot/market/tickers")
            allowed = self._spot_by_symbol
        else:
            tickers = self._get(
                "api/v2/mix/market/tickers",
                productType=self.PRODUCT_TYPE,
            )
            allowed = self._futures_by_symbol

        books = {}
        for item in tickers:
            symbol = item.get("symbol")
            if symbol not in allowed:
                continue
            book = self._book(item)
            if book is not None:
                books[symbol] = book
        return books

    def get_orderbooks(self):
        """Return USDT-M perpetual futures top-of-book data."""
        return self._get_orderbooks("futures")

    def get_spot_orderbooks(self):
        """Return USDT-quoted spot top-of-book data."""
        return self._get_orderbooks("spot")

    def spot_link(self, symbol):
        return f"https://www.bitget.com/spot/{symbol}"

    def futures_link(self, symbol):
        return f"https://www.bitget.com/futures/usdt/{symbol}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"BITGET:{symbol}{suffix}"
