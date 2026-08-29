import requests

from core.exchange import Exchange
from rate_limiter import RateLimiter

BASE = "https://api.bybit.com/v5/market"
PARAMS = {"category": "linear"}
SPOT_PARAMS = {"category": "spot"}

# Bybit HTTP IP limit: 600 запросов за 5 секунд на IP.
# Для Unified Account лимит Spot — 20 запросов в секунду,
# Futures — 10 запросов в секунду.
# Интервалы ниже оставляют запас 5 мс и суммарно остаются далеко ниже
# общего IP-лимита 600 запросов за 5 секунд.
_linear_rate_limiter = RateLimiter(interval_seconds=0.105)
_spot_rate_limiter = RateLimiter(interval_seconds=0.055)

def _get(path, **params):
    _linear_rate_limiter.wait()
    return requests.get(f"{BASE}/{path}", params={**PARAMS, **params}, timeout=5).json()

def _get_spot(path, **params):
    _spot_rate_limiter.wait()

    return requests.get(
        f"{BASE}/{path}",
        params={**SPOT_PARAMS, **params},
        timeout=5
    ).json()

class Bybit(Exchange):

    name = "Bybit"

    def get_orderbooks(self):
        books = {}

        for item in _get("tickers")["result"]["list"]:
            if not item["symbol"].endswith("USDT"):
                continue

            bid = item.get("bid1Price")
            ask = item.get("ask1Price")

            if not bid or not ask:
                continue

            try:
                books[item["symbol"]] = {
                    "bid": float(bid),
                    "ask": float(ask),
                    "bid_size": float(item.get("bid1Size", 0) or 0),
                    "ask_size": float(item.get("ask1Size", 0) or 0),
                    "funding": {
                        "rate": float(item.get("fundingRate", 0) or 0),
                        "next_time": int(item.get("nextFundingTime", 0) or 0),
                        "interval_hours": float(
                            item.get("fundingIntervalHour", 8) or 8
                        ),
                    },
                }
            except ValueError:
                continue

        return books

    def get_instruments(self):
        return {
        f"{item['baseCoin']}_USDT": {
            "symbol": item["symbol"],
            "base": item["baseCoin"],
        }
        for item in _get("instruments-info", limit=1000)["result"]["list"]
        if item["quoteCoin"] == "USDT"
    }

    def get_spot_orderbooks(self):
        books = {}

        response = _get_spot("tickers")

        for item in response["result"]["list"]:

            symbol = item["symbol"]

            if not symbol.endswith("USDT"):
                continue

            bid = item.get("bid1Price")
            ask = item.get("ask1Price")

            if not bid or not ask:
                continue

            books[symbol] = {
                "bid": float(bid),
                "ask": float(ask),
                "bid_size": float(item.get("bid1Size", 0) or 0),
                "ask_size": float(item.get("ask1Size", 0) or 0),
            }

        return books

    def get_orderbook_depth(self, symbol, market_type, limit=3):
        """Return the first depth levels for a spot or linear market."""
        getter = _get_spot if market_type == "spot" else _get
        response = getter("orderbook", symbol=symbol, limit=limit)
        result = response.get("result", {}) if response else {}

        try:
            return {
                "bids": [[float(price), float(quantity)] for price, quantity in result.get("b", [])],
                "asks": [[float(price), float(quantity)] for price, quantity in result.get("a", [])],
            }
        except (TypeError, ValueError):
            return {"bids": [], "asks": []}

    def futures_link(self, symbol):
        return f"https://www.bybit.com/trade/usdt/{symbol.replace('_', '')}"

    def spot_link(self, symbol):
        return f"https://www.bybit.com/trade/spot/{symbol.replace('_', '')}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"BYBIT:{symbol.replace('_', '')}{suffix}"

if __name__ == "__main__":

    exchange = Bybit()

    spot = exchange.get_spot_orderbooks()

    print(f"Bybit Spot пар: {len(spot)}")
    print(list(spot.items())[:5])
