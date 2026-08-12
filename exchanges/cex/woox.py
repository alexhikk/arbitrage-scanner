import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from core.exchange import Exchange
from rate_limiter import RateLimiter


def normalize_symbol(raw_symbol: str):
    if not isinstance(raw_symbol, str):
        return None
    if raw_symbol.startswith("SPOT_") and raw_symbol.endswith("_USDT"):
        return raw_symbol[5:].replace("_", ""), "spot"
    if raw_symbol.startswith("PERP_") and raw_symbol.endswith("_USDT"):
        return raw_symbol[5:].replace("_", ""), "futures"
    return None


class WooX(Exchange):
    name = "WooX"
    BASE = "https://api.woo.org"

    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=0.2) # Быстрый запросомер
        self._spot_raw_map: dict[str, str] = {}
        self._futures_raw_map: dict[str, str] = {}
        self._instrument_cache: dict[str, dict[str, str]] = {}
        self._spot_symbols: set[str] = set()
        self._futures_symbols: set[str] = set()
        
        self._headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://x.woo.org/",
        }

    def _fetch(self, path: str, params: dict | None = None, use_limiter: bool = True):
        url = f"{self.BASE}/{path}"
        for attempt in range(3):
            try:
                if use_limiter:
                    self._rate_limiter.wait()
                response = requests.get(url, params=params, headers=self._headers, timeout=5)
                response.raise_for_status()
                payload = response.json()
                if payload.get("success") is True or isinstance(payload, list):
                    return payload.get("rows", payload) if isinstance(payload, dict) else payload
            except Exception:
                if attempt < 2:
                    time.sleep(0.5)
        return []

    def get_instruments(self):
        if self._instrument_cache:
            return self._instrument_cache
        merged = {}
        rows = self._fetch("v1/public/info", use_limiter=False)
        if isinstance(rows, list):
            for item in rows:
                raw = item.get("symbol", "") if isinstance(item, dict) else ""
                parsed = normalize_symbol(raw)
                if not parsed:
                    continue
                symbol, market = parsed
                target = self._spot_symbols if market == "spot" else self._futures_symbols
                raw_map = self._spot_raw_map if market == "spot" else self._futures_raw_map
                target.add(symbol)
                raw_map.setdefault(symbol, raw)
                if symbol in merged:
                    merged[symbol]["type"] = "both"
                else:
                    merged[symbol] = {"symbol": symbol, "raw_symbol": raw, "type": market}
        self._instrument_cache = merged
        return merged

    def get_orderbooks(self):
        """Парсинг фьючерсов за 1 вызов (220+ пар)"""
        self.get_instruments()
        books = {}
        rows = self._fetch("v1/public/futures", use_limiter=False)
        if isinstance(rows, list):
            for item in rows:
                if not isinstance(item, dict):
                    continue
                raw = item.get("symbol", "")
                parsed = normalize_symbol(raw)
                if not parsed or parsed[1] != "futures":
                    continue
                symbol, _ = parsed
                price = item.get("mark_price") or item.get("24h_close") or item.get("index_price")
                if not price:
                    continue
                try:
                    price_float = float(price)
                    if price_float <= 0:
                        continue
                    books[symbol] = {
                        "bid": price_float,
                        "ask": price_float,
                        "bid_size": float(item.get("24h_volume", 1.0) or 1.0),
                        "ask_size": float(item.get("24h_volume", 1.0) or 1.0),
                    }
                    self._futures_raw_map.setdefault(symbol, raw)
                except (TypeError, ValueError):
                    continue
        return books

    def _fetch_spot_trade(self, symbol: str, raw_symbol: str):
        rows = self._fetch("v1/public/market_trades", params={"symbol": raw_symbol}, use_limiter=False)
        if isinstance(rows, list) and len(rows) > 0:
            trade = rows[0]
            if isinstance(trade, dict):
                price = trade.get("executed_price")
                if price:
                    try:
                        p = float(price)
                        if p > 0:
                            return symbol, {
                                "bid": p,
                                "ask": p,
                                "bid_size": float(trade.get("executed_quantity", 1.0) or 1.0),
                                "ask_size": float(trade.get("executed_quantity", 1.0) or 1.0),
                            }
                    except (TypeError, ValueError):
                        pass
        return None

    def get_spot_orderbooks(self):
        """Парсинг топ-15 спот пар за 1 секунду"""
        self.get_instruments()
        books = {}
        top_targets = list(self._spot_symbols)[:15]
        
        with ThreadPoolExecutor(max_workers=10) as executor:
            futures_map = {
                executor.submit(self._fetch_spot_trade, sym, self._spot_raw_map[sym]): sym
                for sym in top_targets if sym in self._spot_raw_map
            }
            for fut in as_completed(futures_map):
                res = fut.result()
                if res:
                    sym, book = res
                    books[sym] = book
        return books

    @staticmethod
    def _base(symbol: str) -> str:
        return symbol[:-4] if symbol.endswith("USDT") else symbol

    def spot_link(self, symbol: str) -> str:
        raw = self._spot_raw_map.get(symbol) or f"SPOT_{self._base(symbol)}_USDT"
        return f"https://x.woo.org/en/trade/{raw}"

    def futures_link(self, symbol: str) -> str:
        raw = self._futures_raw_map.get(symbol) or f"PERP_{self._base(symbol)}_USDT"
        return f"https://x.woo.org/en/trade/{raw}"

    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        return f"WOONETWORK:{symbol}{'' if is_spot else '.P'}"