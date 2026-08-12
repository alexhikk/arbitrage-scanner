import time

import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter


def normalize_symbol(raw_symbol: str):
    """Map Bitfinex symbols to the shared (symbol, market) representation."""
    if not isinstance(raw_symbol, str) or not raw_symbol.startswith("t"):
        return None

    symbol = raw_symbol[1:]
    if "F0" in symbol:
        base = symbol.split("F0", 1)[0].replace(":", "").replace("TEST", "")
        return (f"{base}USDT", "futures") if base else None

    if "UST" in symbol:
        base = symbol.split("UST", 1)[0].replace(":", "").replace("TEST", "")
        return (f"{base}USDT", "spot") if base else None

    return None


class Bitfinex(Exchange):
    name = "Bitfinex"
    BASE = "https://api-pub.bitfinex.com/v2"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._spot_raw_map: dict[str, str] = {}
        self._futures_raw_map: dict[str, str] = {}
        self._instrument_cache: dict[str, dict[str, str]] = {}
        self._headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }

    def _fetch(self, url: str, params=None):
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(
                    url,
                    params=params,
                    headers=self._headers,
                    timeout=10,
                )
                response.raise_for_status()
                data = response.json()
                if isinstance(data, list):
                    return data
                raise ValueError("Bitfinex API response is not a list")
            except Exception as exc:
                print(
                    f"Bitfinex._fetch: WARNING attempt {attempt + 1}/3 failed: {exc}"
                )
                if attempt < 2:
                    time.sleep(2)
        return []

    def _futures_symbols(self):
        data = self._fetch(f"{self.BASE}/conf/pub:list:pair:futures")
        names = []
        for item in data:
            if isinstance(item, str):
                names.append(item)
            elif isinstance(item, (list, tuple)):
                names.extend(value for value in item if isinstance(value, str))
        return [
            f"t{name}"
            for name in names
            if ("UST" in name or "F0" in name) and not name.startswith("t")
        ]

    def _ticker_data(self, market_type):
        if market_type == "spot":
            return self._fetch(
                f"{self.BASE}/tickers",
                params={"symbols": "ALL"},
            )

        symbols = self._futures_symbols()
        if not symbols:
            return []
        return self._fetch(
            f"{self.BASE}/tickers",
            params={"symbols": ",".join(symbols)},
        )

    @staticmethod
    def _book(item):
        if not isinstance(item, (list, tuple)) or len(item) < 5:
            return None
        bid, bid_size, ask, ask_size = item[1:5]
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

    def _parse(self, market_type):
        books = {}
        for item in self._ticker_data(market_type):
            if not item or not isinstance(item[0], str):
                continue
            parsed = normalize_symbol(item[0])
            if not parsed or parsed[1] != market_type:
                continue
            symbol, _ = parsed
            book = self._book(item)
            if book is None:
                continue
            if market_type == "spot":
                self._spot_raw_map.setdefault(symbol, item[0])
            else:
                self._futures_raw_map.setdefault(symbol, item[0])
            books.setdefault(symbol, book)
        return books

    def get_orderbooks(self):
        return self._parse("futures")

    def get_spot_orderbooks(self):
        return self._parse("spot")

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache

        for market_type in ("spot", "futures"):
            for item in self._ticker_data(market_type):
                if not item or not isinstance(item[0], str):
                    continue
                parsed = normalize_symbol(item[0])
                if not parsed or parsed[1] != market_type:
                    continue
                symbol, _ = parsed
                raw = item[0]
                target = (
                    self._spot_raw_map if market_type == "spot" else self._futures_raw_map
                )
                target.setdefault(symbol, raw)
                if symbol in self._instrument_cache:
                    self._instrument_cache[symbol]["type"] = "both"
                else:
                    self._instrument_cache[symbol] = {
                        "symbol": symbol,
                        "raw_symbol": raw,
                        "type": market_type,
                    }
        return self._instrument_cache

    def spot_link(self, symbol):
        raw = self._spot_raw_map.get(symbol)
        if not raw:
            raw = f"t{symbol[:-4]}UST" if symbol.endswith("USDT") else f"t{symbol}"
        return f"https://trading.bitfinex.com/t/{raw[1:] if raw.startswith('t') else raw}"

    def futures_link(self, symbol):
        raw = self._futures_raw_map.get(symbol)
        if not raw:
            raw = f"t{symbol[:-4]}F0:UST0" if symbol.endswith("USDT") else f"t{symbol}F0:UST0"
        return f"https://trading.bitfinex.com/t/{raw[1:] if raw.startswith('t') else raw}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"BITFINEX:{symbol}{suffix}"
