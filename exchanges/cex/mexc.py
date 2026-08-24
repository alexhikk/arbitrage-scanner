import requests
import time

from core.exchange import Exchange
from rate_limiter import RateLimiter
from core.symbols import canonical_symbol

BASE = "https://contract.mexc.com/api/v1/contract"
SPOT_BASE = "https://api.mexc.com/api/v3"

# Limit to ~1 request every 3 seconds to avoid overloading the exchange
_rate_limiter = RateLimiter(interval_seconds=3.0)


def _get(path):

    url = f"{BASE}/{path}"

    for attempt in range(3):

        try:
            _rate_limiter.wait()

            response = requests.get(
                url,
                timeout=10
            )

            response.raise_for_status()

            return response.json()["data"]

        except requests.exceptions.RequestException as e:

            print(
                f"MEXC Futures API ошибка {path} "
                f"({attempt + 1}/3): {e}"
            )

            time.sleep(2)

        except Exception as e:

            print(
                f"MEXC Futures обработка ошибка {path}: {e}"
            )

            time.sleep(2)


    print(f"MEXC Futures недоступен: {path}")

    return []

def _get_spot(path):

    url = f"{SPOT_BASE}/{path}"

    for attempt in range(3):

        try:
            _rate_limiter.wait()

            response = requests.get(
                url,
                timeout=10
            )

            response.raise_for_status()

            return response.json()

        except requests.exceptions.RequestException as e:

            print(
                f"MEXC Spot API ошибка {path} "
                f"({attempt + 1}/3): {e}"
            )

            time.sleep(2)

        except Exception as e:

            print(
                f"MEXC Spot обработка ошибка {path}: {e}"
            )

            time.sleep(2)


    print(f"MEXC Spot недоступен: {path}")

    return []

def _norm(symbol):
    return symbol.replace("_", "")

class Mexc(Exchange):
    
    name = "MEXC"


    def get_orderbooks(self):
        return {
            canonical_symbol(_norm(item["symbol"])[:-4], "USDT"): {
                "bid": float(item["bid1"]),
                "ask": float(item["ask1"]),
                "bid_size": float(item.get("bid1Vol", 0)),
                "ask_size": float(item.get("ask1Vol", 0)),
            }
            for item in _get("ticker")
            if _norm(item["symbol"]).endswith("USDT")
            and item.get("bid1") and item.get("ask1")
            and item["bid1"] > 0 and item["ask1"] > 0
        }

    def get_instruments(self):
        return {
            f"{item['baseCoin']}_USDT": {
                "symbol": _norm(item["symbol"]),
                "base": item["baseCoin"],
            }
            for item in _get("detail")
            if item.get("quoteCoin") == "USDT"
        }

    def get_spot_orderbooks(self):
        books = {}

        for item in _get_spot("ticker/bookTicker"):

            symbol = item["symbol"]

            if not symbol.endswith("USDT"):
                continue

            bid = item.get("bidPrice")
            ask = item.get("askPrice")

            if not bid or not ask:
                continue

            books[canonical_symbol(symbol[:-4], "USDT")] = {
                "bid": float(bid),
                "ask": float(ask),
                "bid_size": float(item.get("bidQty", 0)),
                "ask_size": float(item.get("askQty", 0)),
            }

        return books

    def futures_link(self, symbol):
        return f"https://futures.mexc.com/exchange/{symbol}"

    def spot_link(self, symbol):
        return f"https://www.mexc.com/exchange/{symbol}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"MEXC:{symbol.replace('_', '')}{suffix}"
    
if __name__ == "__main__":

    exchange = Mexc()

    spot = exchange.get_spot_orderbooks()

    print(f"Spot пар: {len(spot)}")
    print(list(spot.items())[:5])
