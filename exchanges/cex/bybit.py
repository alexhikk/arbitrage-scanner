import requests
import time

from core.exchange import Exchange
from rate_limiter import RateLimiter
from core.symbols import canonical_symbol

BASE = "https://api.bybit.com/v5/market"
PARAMS = {"category": "linear"}
SPOT_PARAMS = {"category": "spot"}

# Limit to ~1 request every 3 seconds to avoid overloading the exchange
_rate_limiter = RateLimiter(interval_seconds=3.0)

def _request(path, params, category, attempts=3):
    for attempt in range(attempts):
        try:
            _rate_limiter.wait()
            response = requests.get(
                f"{BASE}/{path}",
                params={"category": category, **params},
                timeout=5,
            )
            response.raise_for_status()
            payload = response.json()
            if payload.get("retCode") != 0:
                raise RuntimeError(
                    f"Bybit API error retCode={payload.get('retCode')} "
                    f"retMsg={payload.get('retMsg')}"
                )
            return payload
        except (requests.exceptions.RequestException, ValueError, RuntimeError) as exc:
            if attempt == attempts - 1:
                raise RuntimeError(f"Bybit {category} {path} failed: {exc}") from exc
            time.sleep(1.0 * (attempt + 1))


def _get(path, **params):
    return _request(path, params, "linear")

def _get_spot(path, **params):
    return _request(path, params, "spot")

class Bybit(Exchange):

    name = "Bybit"

    def __init__(self):
        self._instruments = {}
        self._futures_allowed = set()
        self._spot_allowed = set()

    @staticmethod
    def _number(value, default=None):
        try:
            return float(value) if value not in (None, "") else default
        except (TypeError, ValueError):
            return default

    @classmethod
    def _instrument_record(cls, item, market_type):
        base = item.get("baseCoin", "")
        quote = item.get("quoteCoin", "")
        if not base or not quote:
            return None, None

        symbol = canonical_symbol(base, quote)
        price_filter = item.get("priceFilter") or {}
        lot_filter = item.get("lotSizeFilter") or {}
        min_qty = lot_filter.get("minOrderQty") or lot_filter.get("minOrderSize")
        raw_symbol_type = str(item.get("symbolType") or "").lower()
        is_tradfi = raw_symbol_type in {"stock", "etf", "commodity", "forex", "index"}
        if market_type == "spot":
            product_category = "crypto_spot"
        else:
            product_category = "tradfi_perpetual" if is_tradfi else "crypto_perpetual"
        record = {
            "symbol": symbol,
            "raw_symbol": item.get("symbol", ""),
            "base": base,
            "quote": quote,
            "market_type": market_type,
            "status": item.get("status", ""),
            "price_precision": cls._precision(item.get("priceScale")),
            "quantity_precision": cls._precision(lot_filter.get("qtyStep")),
            "tick_size": cls._number(price_filter.get("tickSize")),
            "step_size": cls._number(lot_filter.get("qtyStep")),
            "min_quantity": cls._number(min_qty),
            "identity": {
                "base": base.upper(),
                "quote": quote.upper(),
                "market_type": market_type,
                "product_category": product_category,
                "contract_type": "SPOT" if market_type == "spot" else "PERPETUAL",
                "contract_unit": "base_asset" if market_type == "spot" else "linear_base_asset",
                "underlying_subtype": raw_symbol_type or None,
                "is_supported": True,
            },
        }
        return symbol, record

    @staticmethod
    def _precision(value):
        if value in (None, ""):
            return None
        try:
            text = str(value)
            if "." in text:
                return len(text.rstrip("0").split(".", 1)[1])
            return int(value)
        except (TypeError, ValueError):
            return None

    def get_orderbooks(self):
        books = {}

        if not self._futures_allowed:
            self.get_instruments()

        response = _get("tickers")
        for item in response["result"]["list"]:
            raw_symbol = item.get("symbol", "")
            if raw_symbol not in self._futures_allowed:
                continue

            bid = item.get("bid1Price")
            ask = item.get("ask1Price")

            if bid in (None, "") or ask in (None, ""):
                continue

            try:
                symbol = canonical_symbol(raw_symbol[:-4], "USDT")
                record = self._instruments[symbol]["perpetual"]
                books[symbol] = {
                    "bid": float(bid),
                    "ask": float(ask),
                    "bid_size": float(item.get("bid1Size", 0) or 0),
                    "ask_size": float(item.get("ask1Size", 0) or 0),
                    "instrument_identity": record["identity"],
                    "exchange_timestamp_ms": response.get("time"),
                }
            except (KeyError, TypeError, ValueError, OverflowError):
                continue

        return books

    def get_instruments(self):
        if self._instruments:
            return self._instruments
        instruments = {}
        futures_response = _get("instruments-info", limit=1000)
        for item in futures_response.get("result", {}).get("list", []):
            if item.get("quoteCoin") != "USDT":
                continue
            if item.get("status") not in (None, "Trading"):
                continue
            symbol, record = self._instrument_record(item, "perpetual")
            if symbol and record["identity"]["is_supported"]:
                instruments[symbol] = record
                instruments[symbol]["perpetual"] = record
                self._futures_allowed.add(item.get("symbol", ""))

        spot_response = _get_spot("instruments-info", limit=1000)
        for item in spot_response.get("result", {}).get("list", []):
            if item.get("quoteCoin") != "USDT":
                continue
            if item.get("status") not in (None, "Trading"):
                continue
            symbol, record = self._instrument_record(item, "spot")
            if not symbol:
                continue
            if not record["identity"]["is_supported"]:
                continue
            if symbol in instruments:
                instruments[symbol]["market_type"] = "both"
                instruments[symbol]["market_types"] = ["perpetual", "spot"]
                instruments[symbol]["spot"] = record
            else:
                instruments[symbol] = record
            self._spot_allowed.add(item.get("symbol", ""))

        self._instruments = instruments
        return self._instruments

    def get_spot_orderbooks(self):
        books = {}

        if not self._spot_allowed:
            self.get_instruments()

        response = _get_spot("tickers")

        for item in response["result"]["list"]:

            symbol = item["symbol"]

            if symbol not in self._spot_allowed:
                continue

            bid = item.get("bid1Price")
            ask = item.get("ask1Price")

            if bid in (None, "") or ask in (None, ""):
                continue

            try:
                normalized = canonical_symbol(symbol[:-4], "USDT")
                books[normalized] = {
                    "bid": float(bid),
                    "ask": float(ask),
                    "bid_size": float(item.get("bid1Size", 0) or 0),
                    "ask_size": float(item.get("ask1Size", 0) or 0),
                    "instrument_identity": self._instruments[normalized]["identity"],
                    "exchange_timestamp_ms": response.get("time"),
                }
            except (KeyError, TypeError, ValueError, OverflowError):
                continue

        return books

    def get_funding_rates(self):
        funding = {}
        response = _get("tickers")
        for item in response.get("result", {}).get("list", []):
            raw_symbol = item.get("symbol", "")
            if not raw_symbol.endswith("USDT"):
                continue
            try:
                rate = float(item.get("fundingRate"))
            except (TypeError, ValueError):
                continue
            next_time = item.get("nextFundingTime")
            funding[canonical_symbol(raw_symbol[:-4], "USDT")] = {
                "funding_rate": rate,
                "next_funding_time": int(next_time) if next_time else None,
            }
        return funding

    def futures_link(self, symbol):
        return f"https://www.bybit.com/trade/usdt/{symbol.replace('_', '')}"

    def spot_link(self, symbol):
        return f"https://www.bybit.com/trade/spot/{symbol}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"Bybit:{symbol.replace('_', '')}{suffix}"

if __name__ == "__main__":

    exchange = Bybit()

    spot = exchange.get_spot_orderbooks()

    print(f"Bybit Spot пар: {len(spot)}")
    print(list(spot.items())[:5])
