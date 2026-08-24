import requests
import time

from core.exchange import Exchange
from rate_limiter import RateLimiter
from core.symbols import canonical_symbol, canonicalize_key

class Binance(Exchange):
    name = "Binance"
    
    SPOT_BASE = "https://api.binance.com"
    FAPI_BASE = "https://fapi.binance.com"
    
    def __init__(self):
        self._rate_limiter = RateLimiter(interval_seconds=3.0)
        self._instrument_cache = {}
        self._instrument_by_raw = {}

    @staticmethod
    def _filter(item, filter_type):
        return next((f for f in item.get("filters", []) if f.get("filterType") == filter_type), {})

    @staticmethod
    def _precision(value):
        try:
            text = str(value)
            if "." in text:
                return len(text.rstrip("0").split(".", 1)[1])
            return int(value)
        except (TypeError, ValueError):
            return None

    @classmethod
    def _record(cls, item, market_type):
        symbol = item.get("symbol", "")
        base = item.get("baseAsset", "")
        quote = item.get("quoteAsset", "")
        price_filter = cls._filter(item, "PRICE_FILTER")
        lot_filter = cls._filter(item, "LOT_SIZE")
        tick_size = price_filter.get("tickSize")
        step_size = lot_filter.get("stepSize")
        raw_subtype = item.get("underlyingSubType") or []
        if isinstance(raw_subtype, str):
            raw_subtype = [raw_subtype]
        is_tradfi = (
            str(item.get("contractType", "")).upper() == "TRADIFI_PERPETUAL"
            or str(item.get("underlyingType", "")).upper() not in {"", "COIN", "CRYPTO"}
        )
        return {
            "symbol": canonical_symbol(base, quote),
            "raw_symbol": symbol,
            "base": base,
            "quote": quote,
            "market_type": market_type,
            "status": item.get("status", ""),
            "price_precision": item.get("quotePrecision") or cls._precision(tick_size),
            "quantity_precision": item.get("baseAssetPrecision") or cls._precision(step_size),
            "tick_size": float(tick_size) if tick_size else None,
            "step_size": float(step_size) if step_size else None,
            "min_quantity": float(lot_filter["minQty"]) if lot_filter.get("minQty") else None,
            "identity": {
                "base": base.upper(),
                "quote": quote.upper(),
                "market_type": market_type,
                "product_category": (
                    "crypto_spot" if market_type == "spot"
                    else ("tradfi_perpetual" if is_tradfi else "crypto_perpetual")
                ),
                "contract_type": item.get("contractType", "") or ("SPOT" if market_type == "spot" else ""),
                "contract_unit": "base_asset" if market_type == "spot" else "linear_base_asset",
                "underlying_subtype": tuple(str(value) for value in raw_subtype),
                "is_supported": True,
            },
        }
        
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
            raw_index = {}
            
            spot_info = self._get_spot("api/v3/exchangeInfo")
            if spot_info and "symbols" in spot_info:
                for item in spot_info["symbols"]:
                    symbol = item["symbol"]
                    if (item.get("quoteAsset") == "USDT"
                        and item.get("status") == "TRADING"
                        and self._is_valid_symbol(symbol)):
                        record = self._record(item, "spot")
                        key = record["symbol"]
                        instruments[key] = record
                        raw_index[symbol] = key
            
            fapi_info = self._get_fapi("fapi/v1/exchangeInfo")
            if fapi_info and "symbols" in fapi_info:
                for item in fapi_info["symbols"]:
                    symbol = item["symbol"]
                    if (item.get("quoteAsset") == "USDT" 
                        and item.get("contractType") in {"PERPETUAL", "TRADIFI_PERPETUAL"}
                        and item.get("status") == "TRADING"
                        and self._is_valid_symbol(symbol)):
                        
                        record = self._record(item, "perpetual")
                        key = record["symbol"]
                        if key not in instruments:
                            instruments[key] = record
                            raw_index[symbol] = key
                        else:
                            instruments[key]["market_type"] = "both"
                            instruments[key]["market_types"] = ["spot", "perpetual"]
                            instruments[key]["perpetual"] = record
                            raw_index[symbol] = key
                        
            self._instrument_cache = instruments
            self._instrument_by_raw = raw_index
            
        return self._instrument_cache
        
    def get_orderbooks(self):
        instruments = self.get_instruments()
        books = {}
        
        tickers = self._get_fapi("fapi/v1/ticker/bookTicker")
        if not tickers:
            return books
            
        for item in tickers:
            symbol = item["symbol"]
            
            if symbol not in self._instrument_by_raw:
                continue
                
            bid = item.get("bidPrice")
            ask = item.get("askPrice")
            
            if not bid or not ask:
                continue
                
            bid_float = float(bid)
            ask_float = float(ask)
            
            if bid_float <= 0 or ask_float <= 0:
                continue
                
            key = self._instrument_by_raw[item["symbol"]]
            record = self._instrument_cache[key].get("perpetual", self._instrument_cache[key])
            books[canonical_symbol(item["symbol"][:-4], "USDT")] = {
                "bid": bid_float,
                "ask": ask_float,
                "bid_size": float(item.get("bidQty", 0)),
                "ask_size": float(item.get("askQty", 0)),
                "instrument_identity": record["identity"],
                "exchange_timestamp_ms": item.get("time"),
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
            
            if symbol not in self._instrument_by_raw:
                continue
                
            bid = item.get("bidPrice")
            ask = item.get("askPrice")
            
            if not bid or not ask:
                continue
                
            bid_float = float(bid)
            ask_float = float(ask)
            
            if bid_float <= 0 or ask_float <= 0:
                continue
                
            key = self._instrument_by_raw[item["symbol"]]
            record = self._instrument_cache[key].get("spot", self._instrument_cache[key])
            books[canonical_symbol(item["symbol"][:-4], "USDT")] = {
                "bid": bid_float,
                "ask": ask_float,
                "bid_size": float(item.get("bidQty", 0)),
                "ask_size": float(item.get("askQty", 0)),
                "instrument_identity": record["identity"],
                "exchange_timestamp_ms": item.get("time"),
            }
            
        return books

    def get_funding_rates(self):
        funding = {}
        rows = self._get_fapi("fapi/v1/premiumIndex") or []
        for item in rows:
            raw_symbol = item.get("symbol", "")
            if not raw_symbol.endswith("USDT"):
                continue
            try:
                rate = float(item.get("lastFundingRate"))
            except (TypeError, ValueError):
                continue
            next_time = item.get("nextFundingTime")
            funding[canonical_symbol(raw_symbol[:-4], "USDT")] = {
                "funding_rate": rate,
                "next_funding_time": int(next_time) if next_time else None,
            }
        return funding

    def spot_link(self, symbol):
        instruments = self.get_instruments()
        key = canonicalize_key(symbol, default_quote="USDT")
        if key in instruments:
            base = instruments[key]["base"]
            quote = instruments[key]["quote"]
            return f"https://www.binance.com/en/trade/{base}_{quote}?type=spot"
        
        print(f"Warning: Symbol {symbol} not in instrument cache for Binance spot link")
        return f"https://www.binance.com/en/trade/{symbol}?type=spot"
        
    def futures_link(self, symbol):
        return f"https://www.binance.com/en/futures/{symbol}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"BINANCE:{symbol}{suffix}"
