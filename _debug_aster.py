import traceback

import requests


FUTURES_URL = "https://fapi.astherus.com/fapi/v1/ticker/bookTicker"
SPOT_URL = "https://api.astherus.com/api/v3/ticker/bookTicker"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def _test(url, label):
    print("\n" + "=" * 60)
    print(label)
    print("=" * 60)
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        print(f"HTTP Status: {response.status_code}")
        if response.status_code != 200:
            return {}
        data = response.json()
        if not isinstance(data, list):
            print(f"[ERROR] Unexpected payload structure: {type(data)}")
            return {}
        result = {}
        for item in data:
            symbol = item.get("symbol")
            if not symbol:
                continue
            try:
                bid = float(item.get("bidPrice", 0))
                ask = float(item.get("askPrice", 0))
                bid_qty = float(item.get("bidQty", 1.0))
                ask_qty = float(item.get("askQty", 1.0))
            except (TypeError, ValueError, OverflowError):
                continue
            if bid <= 0 or ask <= 0 or bid >= ask:
                continue
            normalized = symbol.upper().replace("USDC", "USDT")
            result[normalized] = {
                "bid": bid, "ask": ask,
                "bid_size": bid_qty, "ask_size": ask_qty,
            }
        print(f"SUCCESS: Successfully parsed {len(result)} Aster markets.")
        for symbol, item in list(result.items())[:5]:
            suffix = "" if "SPOT" in label else ".P"
            print(f"[{symbol}] Bid: {item['bid']} | Ask: {item['ask']}")
            print(f"   -> TradingView: ASTER:{symbol}{suffix}")
        return result
    except Exception as exc:
        print(f"[EXCEPT] Exception in Aster test: {exc}")
        traceback.print_exc()
        return {}


def test_aster_futures():
    return _test(FUTURES_URL, "1. TESTING ASTER DEX FUTURES")


def test_aster_spot():
    return _test(SPOT_URL, "2. TESTING ASTER DEX SPOT")


def main():
    futures = test_aster_futures()
    spot = test_aster_spot()
    common = set(futures) & set(spot)
    print("\n" + "=" * 60)
    print(f"INTERNAL SPOT VS PERP OVERLAP: {len(common)}")
    print("=" * 60)


if __name__ == "__main__":
    main()
