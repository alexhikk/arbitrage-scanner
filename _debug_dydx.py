import traceback

import requests


URL = "https://indexer.dydx.trade/v4/perpetualMarkets"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def test_dydx_perpetuals():
    print("\n" + "=" * 60)
    print("TESTING DYDX V4 PERPETUALS (perpetualMarkets)")
    print("=" * 60)
    try:
        response = requests.get(URL, headers=HEADERS, timeout=10)
        print(f"HTTP Status: {response.status_code}")
        if response.status_code != 200:
            print(f"[ERROR] Non-200 HTTP status: {response.status_code}")
            return {}
        data = response.json()
        markets = data.get("markets", {})
        print(f"Total Raw Perpetual Markets Found: {len(markets)}")
        result = {}
        for ticker, info in markets.items():
            if info.get("status") != "ACTIVE" or not ticker.endswith("-USD"):
                continue
            try:
                price = float(info.get("oraclePrice"))
            except (TypeError, ValueError, OverflowError):
                continue
            if price <= 0:
                continue
            base = ticker[:-4]
            result[f"{base.upper()}USDT"] = {
                "bid": price, "ask": price, "raw": ticker, "base": base,
            }
        print(f"SUCCESS: Successfully parsed {len(result)} active dYdX markets.")
        for symbol, item in list(result.items())[:5]:
            print(f"[{symbol}] Raw: {item['raw']} | Price: {item['bid']}")
            print(f"   -> Link: https://dydx.trade/trade/{item['raw']}")
            print(f"   -> TradingView: DYDX:{item['base']}USD.P")
        return result
    except Exception as exc:
        print(f"[EXCEPT] Exception in dYdX test: {exc}")
        traceback.print_exc()
        return {}


if __name__ == "__main__":
    test_dydx_perpetuals()
