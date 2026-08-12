import requests
import time

from core.exchange import Exchange
from rate_limiter import RateLimiter

class Binance(Exchange):
    name = "Binance"
    
    SPOT_BASE = "https://api.binance.com"
    FAPI_BASE = "https://fapi.binance.com"
    
    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache = {}
        
    def _get_spot(self, path, **params):
        url = f"{self.SPOT_BASE}/{path}"
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(url, params=params, timeout=10)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as e:
                print(f"Binance Spot API ошибка {path} ({attempt + 1}/3): {e}")
                time.sleep(2)
            except Exception as e:
                print(f"Binance Spot обработка ошибка {path}: {e}")
                time.sleep(2)
        print(f"Binance Spot недоступен: {path}")
        return None

    def _get_fapi(self, path, **params):
        url = f"{self.FAPI_BASE}/{path}"
        for attempt in range(3):
            try:
                self._rate_limiter.wait()
                response = requests.get(url, params=params, timeout=10)
                response.raise_for_status()
                return response.json()
            except requests.exceptions.RequestException as e:
                print(f"Binance Futures API ошибка {path} ({attempt + 1}/3): {e}")
                time.sleep(2)
            except Exception as e:
                print(f"Binance Futures обработка ошибка {path}: {e}")
                time.sleep(2)
        print(f"Binance Futures недоступен: {path}")
        return None
        
    def _is_valid_symbol(self, symbol: str) -> bool:
        # Exclude leveraged tokens containing UP or DOWN
        return "UPUSDT" not in symbol and "DOWNUSDT" not in symbol

    def get_instruments(self):
        if not self._instrument_cache:
            instruments = {}
            
            spot_info = self._get_spot("api/v3/exchangeInfo")
            if spot_info and "symbols" in spot_info:
                for item in spot_info["symbols"]:
                    symbol = item["symbol"]
                    if item.get("quoteAsset") == "USDT" and self._is_valid_symbol(symbol):
                        instruments[symbol] = {
                            "symbol": symbol,
                            "base": item["baseAsset"],
                            "quote": item["quoteAsset"],
                            "type": "spot"
                        }
            
            fapi_info = self._get_fapi("fapi/v1/exchangeInfo")
            if fapi_info and "symbols" in fapi_info:
                for item in fapi_info["symbols"]:
                    symbol = item["symbol"]
                    if (item.get("quoteAsset") == "USDT" 
                        and item.get("contractType") == "PERPETUAL" 
                        and item.get("status") == "TRADING"
                        and self._is_valid_symbol(symbol)):
                        
                        if symbol not in instruments:
                            instruments[symbol] = {
                                "symbol": symbol,
                                "base": item["baseAsset"],
                                "quote": item["quoteAsset"],
                                "type": "futures"
                            }
                        else:
                            # It exists in both spot and futures
                            instruments[symbol]["type"] = "both"
                        
            self._instrument_cache = instruments
            
        return self._instrument_cache
        
    def get_orderbooks(self):
        instruments = self.get_instruments()
        books = {}
        
        tickers = self._get_fapi("fapi/v1/ticker/bookTicker")
        if not tickers:
            return books
            
        for item in tickers:
            symbol = item["symbol"]
            
            if symbol not in instruments:
                continue
                
            bid = item.get("bidPrice")
            ask = item.get("askPrice")
            
            if not bid or not ask:
                continue
                
            bid_float = float(bid)
            ask_float = float(ask)
            
            if bid_float <= 0 or ask_float <= 0:
                continue
                
            books[symbol] = {
                "bid": bid_float,
                "ask": ask_float,
                "bid_size": float(item.get("bidQty", 0)),
                "ask_size": float(item.get("askQty", 0)),
            }
            
        return books
        
    def get_spot_orderbooks(self):
        instruments = self.get_instruments()
        books = {}
        
        tickers = self._get_spot("api/v3/ticker/bookTicker")
        if not tickers:
            return books
            
        for item in tickers:
            symbol = item["symbol"]
            
            if symbol not in instruments:
                continue
                
            bid = item.get("bidPrice")
            ask = item.get("askPrice")
            
            if not bid or not ask:
                continue
                
            bid_float = float(bid)
            ask_float = float(ask)
            
            if bid_float <= 0 or ask_float <= 0:
                continue
                
            books[symbol] = {
                "bid": bid_float,
                "ask": ask_float,
                "bid_size": float(item.get("bidQty", 0)),
                "ask_size": float(item.get("askQty", 0)),
            }
            
        return books

    def spot_link(self, symbol):
        instruments = self.get_instruments()
        if symbol in instruments:
            base = instruments[symbol]["base"]
            quote = instruments[symbol]["quote"]
            return f"https://www.binance.com/en/trade/{base}_{quote}?type=spot"
        
        print(f"Warning: Symbol {symbol} not in instrument cache for Binance spot link")
        return f"https://www.binance.com/en/trade/{symbol}?type=spot"
        
    def futures_link(self, symbol):
        return f"https://www.binance.com/en/futures/{symbol}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"BINANCE:{symbol}{suffix}"
