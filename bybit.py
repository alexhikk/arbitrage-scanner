import requests

from rate_limiter import RateLimiter

BASE = "https://api.bybit.com/v5/market"
PARAMS = {"category": "linear"}

# Limit to ~1 request every 3 seconds to avoid overloading the exchange
_rate_limiter = RateLimiter(interval_seconds=3.0)


def _get(path, **params):
    _rate_limiter.wait()
    return requests.get(f"{BASE}/{path}", params={**PARAMS, **params}, timeout=5).json()


def get_orderbooks():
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
            }
        except ValueError:
            continue

    return books


def get_instruments():
    return {
        f"{item['baseCoin']}_USDT": {
            "symbol": item["symbol"],
            "base": item["baseCoin"],
        }
        for item in _get("instruments-info", limit=1000)["result"]["list"]
        if item["quoteCoin"] == "USDT"
    }


if __name__ == "__main__":
    instruments = get_instruments()
    print(f"Найдено пар: {len(instruments)}")
    print(list(instruments.keys())[:20])
