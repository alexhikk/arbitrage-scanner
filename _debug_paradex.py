import sys
import traceback
import requests

if hasattr(sys.stdout, "reconfigure"):
    getattr(sys.stdout, "reconfigure")(encoding="utf-8")

MARKETS_URL = "https://api.prod.paradex.trade/v1/markets"
ORDERBOOK_BASE_URL = "https://api.prod.paradex.trade/v1/orderbook"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def test_paradex_perpetuals():
    print("\n" + "="*60)
    print("TESTING PARADEX DEX PERPETUALS (PERP Markets & Orderbooks)")
    print("="*60)

    try:
        # Step 1: Fetch all instrument metadata
        resp = requests.get(MARKETS_URL, headers=HEADERS, timeout=10)
        print(f"HTTP Status (/v1/markets): {resp.status_code}")

        if resp.status_code != 200:
            print(f"[ERROR] Non-200 HTTP status: {resp.status_code}")
            return {}

        data = resp.json()
        results = data.get("results", []) if isinstance(data, dict) else data

        # Step 2: Filter specifically for PERPETUAL futures
        perp_markets = []
        for item in results:
            asset_kind = item.get("asset_kind")
            symbol = item.get("symbol")
            if asset_kind == "PERP" or (symbol and symbol.endswith("-PERP")):
                perp_markets.append(item)

        print(f"Total Active PERP Markets Found: {len(perp_markets)}")

        if not perp_markets:
            print("[ERROR] No PERP markets found in response.")
            return {}

        parsed_data = {}
        
        # Step 3: Fetch Orderbook top-of-book for sample perp markets
        print("\n--- FETCHING TOP-OF-BOOK QUOTES FOR PERP MARKETS ---")
        for item in perp_markets[:10]: # Test top 10 perps
            raw_symbol = item.get("symbol")
            base = item.get("base_currency") or raw_symbol.split("-")[0]

            ob_url = f"{ORDERBOOK_BASE_URL}/{raw_symbol}"
            try:
                ob_resp = requests.get(ob_url, headers=HEADERS, timeout=5)
                if ob_resp.status_code != 200:
                    continue

                ob_data = ob_resp.json()
                bids = ob_data.get("bids", [])
                asks = ob_data.get("asks", [])

                if not bids or not asks:
                    continue

                # Best Bid and Best Ask
                best_bid = float(bids[0][0]) if isinstance(bids[0], list) else float(bids[0].get("price", 0))
                best_ask = float(asks[0][0]) if isinstance(asks[0], list) else float(asks[0].get("price", 0))

                if best_bid <= 0 or best_ask <= 0 or best_bid >= best_ask:
                    continue

                normalized_symbol = f"{base.upper()}USDT"
                parsed_data[normalized_symbol] = {
                    "bid": best_bid,
                    "ask": best_ask,
                    "raw_symbol": raw_symbol,
                    "base": base
                }

                print(f"-> SUCCESS [{normalized_symbol}] Raw: {raw_symbol} | Bid: {best_bid} | Ask: {best_ask}")

            except Exception as ob_err:
                print(f"Error fetching orderbook for {raw_symbol}: {ob_err}")
                continue

        print(f"\nSUCCESS: Successfully parsed top-of-book quotes for Paradex PERP markets.")

        print("\n--- SAMPLE PARSED PARADEX MARKETS ---")
        for sym in list(parsed_data.keys())[:5]:
            item = parsed_data[sym]
            tv = f"PARADEX:{item['base']}USD.P"
            link = f"https://app.paradex.trade/trade/{item['raw_symbol']}"
            print(f"[{sym}] Raw: {item['raw_symbol']} | Bid: {item['bid']} | Ask: {item['ask']}")
            print(f"   -> Link: {link}")
            print(f"   -> TradingView: {tv}")

        return parsed_data

    except Exception as e:
        print(f"[EXCEPT] Exception in Paradex test: {e}")
        traceback.print_exc()
        return {}


if __name__ == "__main__":
    test_paradex_perpetuals()