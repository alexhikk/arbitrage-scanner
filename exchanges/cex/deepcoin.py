import time
import requests
from core.exchange import Exchange
from rate_limiter import RateLimiter


class Deepcoin(Exchange):
    name = "Deepcoin"
    BASE = "https://api.deepcoin.com"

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
                if str(payload.get("code")) in ["0", "00000"]:
                    return payload.get("data", [])
            except Exception:
                if attempt < 2:
                    time.sleep(1)
        return []

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache
        merged = {}
        
        # Инструменты Спота
        spot_tickers = self._fetch("deepcoin/market/tickers", params={"instType": "SPOT"})
        if isinstance(spot_tickers, list):
            for item in spot_tickers:
                raw = item.get("instId", "")
                if raw and "USDT" in raw:
                    clean = raw.replace("-", "").upper()
                    self._spot_raw_map[clean] = raw
                    merged[clean] = {"symbol": clean, "raw_symbol": raw, "type": "spot"}
                    
        # Инструменты Фьючерсов
        swap_tickers = self._fetch("deepcoin/market/tickers", params={"instType": "SWAP"})
        if isinstance(swap_tickers, list):
            for item in swap_tickers:
                raw = item.get("instId", "")
                if raw and "USDT" in raw:
                    clean = raw.replace("-", "").upper()
                    self._futures_raw_map[clean] = raw
                    if clean in merged:
                        merged[clean]["type"] = "both"
                    else:
                        merged[clean] = {"symbol": clean, "raw_symbol": raw, "type": "futures"}
                        
        self._instrument_cache = merged
        return merged

    def _get_books(self, inst_type: str):
        self.get_instruments()
        raw_map = self._spot_raw_map if inst_type == "SPOT" else self._futures_raw_map
        books = {}
        tickers = self._fetch("deepcoin/market/tickers", params={"instType": inst_type})
        if isinstance(tickers, list):
            for item in tickers:
                raw = item.get("instId", "")
                clean = raw.replace("-", "").upper()
                if clean in raw_map:
                    bid = item.get("bidPx")
                    ask = item.get("askPx")
                    if bid and ask:
                        try:
                            b, a = float(bid), float(ask)
                            if b > 0 and a > 0:
                                books[clean] = {
                                    "bid": b,
                                    "ask": a,
                                    "bid_size": float(item.get("bidSz", 1.0) or 1.0),
                                    "ask_size": float(item.get("askSz", 1.0) or 1.0),
                                }
                        except (TypeError, ValueError):
                            pass
        return books

    def get_orderbooks(self):
        return self._get_books("SWAP")

    def get_spot_orderbooks(self):
        return self._get_books("SPOT")

    @staticmethod
    def _hyphenated(symbol: str) -> str:
        return f"{symbol[:-4]}-USDT" if symbol.endswith("USDT") else symbol

    def spot_link(self, symbol: str) -> str:
        raw = self._spot_raw_map.get(symbol) or self._hyphenated(symbol)
        return f"https://www.deepcoin.com/en/spot/{raw}"

    def futures_link(self, symbol: str) -> str:
        raw = self._futures_raw_map.get(symbol) or self._hyphenated(symbol)
        return f"https://www.deepcoin.com/en/swap/{raw}"

    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        return f"DEEPCOIN:{symbol}{'' if is_spot else '.P'}"