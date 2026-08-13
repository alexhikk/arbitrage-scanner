import sys
import traceback
import requests

if hasattr(sys.stdout, "reconfigure"):
    getattr(sys.stdout, "reconfigure")(encoding="utf-8")

URLS = [
    "https://gmx-server-mainnet.uw.r.appspot.com/prices",
    "https://api.gmx.io/prices",
    "https://gmx-synthetics-api.gmx.io/prices/tickers"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Origin": "https://app.gmx.io",
    "Referer": "https://app.gmx.io/",
    "Accept": "application/json"
}


def parse_gmx_price(val) -> float:
    """Helper to convert GMX 30-decimal fixed point or float string."""
    try:
        f = float(val)
        if f > 1e12:
            return f / 1e30
        return f
    except (ValueError, TypeError):
        return 0.0


def test_gmx_perpetuals():
    print("\n" + "="*60)
    print("TESTING GMX DEX PERPETUALS (REST API)")
    print("="*60)

    data = None
    working_url = None

    for url in URLS:
        try:
            print(f"Testing URL: {url} ...")
            resp = requests.get(url, headers=HEADERS, timeout=8)
            print(f" -> HTTP Status: {resp.status_code}")
            if resp.status_code == 200:
                data = resp.json()
                working_url = url
                break
            else:
                print(f" -> Response Preview: {resp.text[:150]}")
        except Exception as e:
            print(f" -> Error connecting to {url}: {e}")

    if not data:
        print("[ERROR] Could not fetch data from GMX API endpoints.")
        return {}

    print(f"\nSUCCESS: Connected to {working_url}")

    parsed_data = {}

    # Handle array response
    if isinstance(data, list):
        for item in data:
            base = item.get("tokenSymbol") or item.get("symbol")
            if not base:
                continue

            min_p = parse_gmx_price(item.get("minPrice") or item.get("min"))
            max_p = parse_gmx_price(item.get("maxPrice") or item.get("max"))

            if min_p <= 0 or max_p <= 0 or min_p > max_p:
                continue

            norm_symbol = f"{base.upper()}USDT"
            parsed_data[norm_symbol] = {
                "bid": min_p,
                "ask": max_p,
                "base": base
            }

    # Handle dictionary response (GMX v1/v2 mainnet server)
    elif isinstance(data, dict):
        for token, raw_price in data.items():
            price = parse_gmx_price(raw_price)
            if price <= 0:
                continue

            # Token name clean up
            base = token.upper()
            if base in ["WETH", "ETH"]:
                base = "ETH"
            elif base in ["WBTC", "BTC"]:
                base = "BTC"

            norm_symbol = f"{base}USDT"
            parsed_data[norm_symbol] = {
                "bid": price,
                "ask": price,
                "base": base
            }

    print(f"SUCCESS: Successfully parsed {len(parsed_data)} active GMX markets.")

    print("\n--- SAMPLE PARSED GMX MARKETS (Top 5) ---")
    for sym in list(parsed_data.keys())[:5]:
        item = parsed_data[sym]
        tv = f"GMX:{item['base']}USD.P"
        link = f"https://app.gmx.io/#/trade?symbol={item['base']}"
        print(f"[{sym}] Base: {item['base']} | Bid: {item['bid']} | Ask: {item['ask']}")
        print(f"   -> Link: {link}")
        print(f"   -> TradingView: {tv}")

    return parsed_data


if __name__ == "__main__":
    test_gmx_perpetuals()