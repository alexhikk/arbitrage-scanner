import time
import requests
from core.exchange import Exchange
from rate_limiter import RateLimiter


class CoinEx(Exchange):
    name = "CoinEx"
    BASE = "https://api.coinex.com"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._spot_raw_map: dict[str, str] = {}
        self._futures_raw_map: dict[str, str] = {}
        self._instrument_cache: dict[str, dict[str, str]] = {}
        self._headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }

    def _fetch(self, path: str, params: dict | None = None):
        url = f"{self.BASE}/{path}"
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                resp = requests.get(url, params=params, headers=self._headers, timeout=10)
                resp.raise_for_status()
                payload = resp.json()
                if payload.get("code") == 0:
                    return payload.get("data", {})
            except Exception:
                if attempt < 2:
                    time.sleep(1)
        return {}

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache
        merged = {}
        # Загружаем тикеры CoinEx v1 (все 900+ пар за 1 вызов)
        data = self._fetch("v1/market/ticker/all")
        tickers = data.get("ticker", {}) if isinstance(data, dict) else {}
        
        for raw_symbol in tickers.keys():
            if raw_symbol.endswith("USDT"):
                clean = raw_symbol.upper()
                self._spot_raw_map[clean] = raw_symbol
                self._futures_raw_map[clean] = raw_symbol
                merged[clean] = {"symbol": clean, "raw_symbol": raw_symbol, "type": "both"}
                
        self._instrument_cache = merged
        return merged

    def _get_books(self):
        self.get_instruments()
        books = {}
        data = self._fetch("v1/market/ticker/all")
        tickers = data.get("ticker", {}) if isinstance(data, dict) else {}
        
        for raw_symbol, item in tickers.items():
            if raw_symbol.endswith("USDT") and isinstance(item, dict):
                clean = raw_symbol.upper()
                buy = item.get("buy")
                sell = item.get("sell")
                if buy and sell:
                    try:
                        b, s = float(buy), float(sell)
                        if b > 0 and s > 0:
                            books[clean] = {
                                "bid": b,
                                "ask": s,
                                "bid_size": float(item.get("buy_amount", 1.0) or 1.0),
                                "ask_size": float(item.get("sell_amount", 1.0) or 1.0),
                            }
                    except (TypeError, ValueError):
                        pass
        return books

    def get_orderbooks(self):
        return self._get_books()

    def get_spot_orderbooks(self):
        return self._get_books()

    @staticmethod
    def _base(symbol: str) -> str:
        return symbol[:-4].lower() if symbol.endswith("USDT") else symbol.lower()

    def spot_link(self, symbol: str) -> str:
        return f"https://www.coinex.com/en/exchange/{self._base(symbol)}-usdt"

    def futures_link(self, symbol: str) -> str:
        return f"https://www.coinex.com/en/futures/{self._base(symbol)}-usdt"

    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        return f"COINEX:{symbol}{'' if is_spot else '.P'}"