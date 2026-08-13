import sys
import traceback
import requests

if hasattr(sys.stdout, "reconfigure"):
    getattr(sys.stdout, "reconfigure")(encoding="utf-8")

URL = "https://api.aevo.xyz/markets?instrument_type=PERPETUAL"
HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def test_aevo_perpetuals():
    print("\n" + "="*60)
    print("TESTING AEVO DEX PERPETUALS (REST API)")
    print("="*60)

    try:
        resp = requests.get(URL, headers=HEADERS, timeout=8)
        print(f"HTTP Status: {resp.status_code}")

        if resp.status_code != 200:
            print(f"[ERROR] Non-200 HTTP status: {resp.status_code}")
            return {}

        data = resp.json()
        if not isinstance(data, list):
            print(f"[ERROR] Unexpected JSON structure: {type(data)}")
            return {}

        print(f"Total Raw Items Returned: {len(data)}")

        if not data:
            print("[ERROR] Empty list returned from Aevo API")
            return {}

        # PRINT FIRST ITEM KEYS & VALUES FOR INSPECTION
        print("\n--- FIRST ITEM SAMPLE DATA ---")
        print(data[0])
        print("------------------------------\n")

        parsed_data = {}
        for item in data:
            # Check instrument_name or underlying_asset or asset
            instrument_name = item.get("instrument_name") or ""
            base = item.get("underlying_asset") or instrument_name.split("-")[0]
            
            if not base:
                continue

            # Check prices
            bid_val = item.get("best_bid") or item.get("price") or item.get("mark_price")
            ask_val = item.get("best_ask") or item.get("price") or item.get("mark_price")

            if not bid_val or not ask_val:
                continue

            try:
                bid = float(bid_val)
                ask = float(ask_val)
            except (ValueError, TypeError):
                continue

            if bid <= 0 or ask <= 0:
                continue

            normalized_symbol = f"{base.upper()}USDT"
            parsed_data[normalized_symbol] = {
                "bid": bid,
                "ask": ask,
                "raw_symbol": instrument_name,
                "base": base
            }

        print(f"SUCCESS: Successfully parsed {len(parsed_data)} active Aevo markets.")

        print("\n--- SAMPLE PARSED AEVO MARKETS (Top 5) ---")
        for sym in list(parsed_data.keys())[:5]:
            item = parsed_data[sym]
            tv = f"AEVO:{item['base']}USD.P"
            link = f"https://app.aevo.xyz/perpetual/{item['base'].lower()}"
            print(f"[{sym}] Raw: {item['raw_symbol']} | Bid: {item['bid']} | Ask: {item['ask']}")
            print(f"   -> Link: {link}")
            print(f"   -> TradingView: {tv}")

        return parsed_data

    except Exception as e:
        print(f"[EXCEPT] Exception in Aevo test: {e}")
        traceback.print_exc()
        return {}


if __name__ == "__main__":
    test_aevo_perpetuals()