import sys
import traceback
import requests

# Fix Pylance reportAttributeAccessIssue for UTF-8 encoding
if hasattr(sys.stdout, "reconfigure"):
    getattr(sys.stdout, "reconfigure")(encoding="utf-8")

BASE_URL = "https://api.hyperliquid.xyz/info"
HEADERS = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}


def test_perpetuals():
    print("\n" + "="*60)
    print("1. TESTING HYPERLIQUID PERPETUALS (metaAndAssetCtxs)")
    print("="*60)

    payload = {"type": "metaAndAssetCtxs"}
    try:
        resp = requests.post(BASE_URL, json=payload, headers=HEADERS, timeout=10)
        print(f"HTTP Status: {resp.status_code}")
        
        if resp.status_code != 200:
            print(f"[ERROR] Non-200 status code received: {resp.status_code}")
            return {}

        data = resp.json()
        if not isinstance(data, list) or len(data) < 2:
            print("[ERROR] Invalid JSON structure received")
            return {}

        universe = data[0].get("universe", [])
        asset_ctxs = data[1]
        print(f"Total Perp Universe Items: {len(universe)}")
        print(f"Total Perp Asset Contexts: {len(asset_ctxs)}")

        result = {}
        for i, coin_meta in enumerate(universe):
            raw_symbol = coin_meta.get("name")
            if not raw_symbol or i >= len(asset_ctxs):
                continue

            ctx = asset_ctxs[i]
            bid_str = ctx.get("bidPr")
            ask_str = ctx.get("askPr")

            if not bid_str or not ask_str:
                mid_str = ctx.get("midPx")
                if not mid_str:
                    continue
                bid = ask = float(mid_str)
            else:
                bid = float(bid_str)
                ask = float(ask_str)

            if bid <= 0 or ask <= 0 or bid > ask:
                continue

            normalized_symbol = f"{raw_symbol.upper()}USDT"
            result[normalized_symbol] = {
                "bid": bid,
                "ask": ask,
                "raw": raw_symbol
            }

        print(f"SUCCESS: Successfully parsed {len(result)} perpetual markets.")
        
        # Display top 5 parsed symbols
        print("\n--- SAMPLE PARSED PERPETUALS (Top 5) ---")
        for sym in list(result.keys())[:5]:
            item = result[sym]
            tv = f"HYPERLIQUID:{item['raw']}USDC.P"
            link = f"https://app.hyperliquid.xyz/trade/{item['raw']}"
            print(f"[{sym}] Raw: {item['raw']} | Bid: {item['bid']} | Ask: {item['ask']}")
            print(f"   -> Link: {link}")
            print(f"   -> TradingView: {tv}")

        return result

    except Exception as e:
        print(f"[EXCEPT] Exception in test_perpetuals: {e}")
        traceback.print_exc()
        return {}


def test_spot():
    print("\n" + "="*60)
    print("2. TESTING HYPERLIQUID SPOT (spotMetaAndAssetCtxs)")
    print("="*60)

    payload = {"type": "spotMetaAndAssetCtxs"}
    try:
        resp = requests.post(BASE_URL, json=payload, headers=HEADERS, timeout=10)
        print(f"HTTP Status: {resp.status_code}")

        if resp.status_code != 200:
            print(f"[ERROR] Non-200 status code received: {resp.status_code}")
            return {}

        data = resp.json()
        if not isinstance(data, list) or len(data) < 2:
            print("[ERROR] Invalid JSON structure received")
            return {}

        spot_meta = data[0]
        spot_asset_ctxs = data[1]

        tokens = {t["index"]: t["name"] for t in spot_meta.get("tokens", [])}
        universe = spot_meta.get("universe", [])

        print(f"Total Spot Tokens Resolved: {len(tokens)}")
        print(f"Total Spot Universe Markets: {len(universe)}")

        result = {}
        for i, market in enumerate(universe):
            market_tokens = market.get("tokens", [])
            if len(market_tokens) < 2 or i >= len(spot_asset_ctxs):
                continue

            base_name = tokens.get(market_tokens[0])
            quote_name = tokens.get(market_tokens[1])

            if not base_name or not quote_name:
                continue

            raw_pair = f"{base_name}/{quote_name}"

            ctx = spot_asset_ctxs[i]
            bid_str = ctx.get("bidPr")
            ask_str = ctx.get("askPr")

            if not bid_str or not ask_str:
                mid_str = ctx.get("midPx")
                if not mid_str:
                    continue
                bid = ask = float(mid_str)
            else:
                bid = float(bid_str)
                ask = float(ask_str)

            if bid <= 0 or ask <= 0 or bid > ask:
                continue

            # Replace USDC -> USDT for internal normalization
            norm_quote = "USDT" if quote_name == "USDC" else quote_name
            normalized_symbol = f"{base_name.upper()}{norm_quote.upper()}"

            result[normalized_symbol] = {
                "bid": bid,
                "ask": ask,
                "raw_base": base_name,
                "raw_quote": quote_name,
                "raw_pair": raw_pair
            }

        print(f"SUCCESS: Successfully parsed {len(result)} spot markets.")

        # Display top 5 parsed symbols
        print("\n--- SAMPLE PARSED SPOT (Top 5) ---")
        for sym in list(result.keys())[:5]:
            item = result[sym]
            tv = f"HYPERLIQUID:{item['raw_base']}USDC"
            link = f"https://app.hyperliquid.xyz/trade/{item['raw_base']}/{item['raw_quote']}"
            print(f"[{sym}] Raw Pair: {item['raw_pair']} | Bid: {item['bid']} | Ask: {item['ask']}")
            print(f"   -> Link: {link}")
            print(f"   -> TradingView: {tv}")

        return result

    except Exception as e:
        print(f"[EXCEPT] Exception in test_spot: {e}")
        traceback.print_exc()
        return {}


def main():
    print("============================================================")
    print("         HYPERLIQUID DEX DIAGNOSTIC STANDALONE TEST         ")
    print("============================================================")

    perps = test_perpetuals()
    spot = test_spot()

    # Intersections (Internal Spot/Perp Arb opportunities)
    common_symbols = set(perps.keys()).intersection(set(spot.keys()))

    print("\n" + "="*60)
    print("3. INTERNAL SPOT VS PERP OVERLAP CHECK")
    print("="*60)
    print(f"Total Overlapping Internal Keys (Spot + Perp on Hyperliquid): {len(common_symbols)}")
    if common_symbols:
        print(f"Sample Matching Symbols: {list(common_symbols)[:10]}")
    print("============================================================")


if __name__ == "__main__":
    main()