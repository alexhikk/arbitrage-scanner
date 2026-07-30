import requests

from rate_limiter import RateLimiter

BASE = "https://contract.mexc.com/api/v1/contract"

# Limit to ~1 request every 3 seconds to avoid overloading the exchange
_rate_limiter = RateLimiter(interval_seconds=3.0)


def _get(path):
    _rate_limiter.wait()
    return requests.get(f"{BASE}/{path}", timeout=5).json()["data"]


def _norm(symbol):
    return symbol.replace("_", "")


def get_orderbooks():
    return {
        _norm(item["symbol"]): {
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


def get_instruments():
    return {
        f"{item['baseCoin']}_USDT": {
            "symbol": _norm(item["symbol"]),
            "base": item["baseCoin"],
        }
        for item in _get("detail")
        if item.get("quoteCoin") == "USDT"
    }


if __name__ == "__main__":
    instruments = get_instruments()
    print(f"Найдено пар: {len(instruments)}")
    print(list(instruments.keys())[:20])
