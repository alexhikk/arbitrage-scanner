from core.loader import load_markets

from core.spreads import (
    find_exchange_spreads,
    find_internal_spot_perp_spreads,
    find_external_spot_perp_spreads,
    find_spot_spot_spreads,
)

from config import (
    TOP_N,
    SHOW_FUTURES_FUTURES,
    SHOW_INTERNAL_SPOT_PERP,
    SHOW_EXTERNAL_SPOT_PERP,
    SHOW_SPOT_SPOT,
    MARKET_SPOT,
    MARKET_FUTURES
)

def format_direction(item):
    buy_m = "SPOT" if item["buy_market"] == MARKET_SPOT else "PERP"
    sell_m = "SPOT" if item["sell_market"] == MARKET_SPOT else "PERP"
    return f"{buy_m} BUY: {item['buy_exchange'].name} -> {sell_m} SELL: {item['sell_exchange'].name}"

def main():

    markets = load_markets()

    if SHOW_FUTURES_FUTURES:
        spreads = find_exchange_spreads(markets)

        print(f"Найдено Futures-Futures: {len(spreads)}")
        print("Топ возможностей:\n")

        for item in spreads[:TOP_N]:
            print(
                f"{item['coin']} | "
                f"{format_direction(item)} | "
                f"Spread: {item['spread']:.3f}%\n"
                f"BUY: {item['buy_link']}\n"
                f"SELL: {item['sell_link']}\n"
                f"TV: {item['tradingview_link']}\n"
            )


    if SHOW_INTERNAL_SPOT_PERP:
        internal_spot_perp = find_internal_spot_perp_spreads(markets)

        print(f"\nНайдено Internal Spot-Perp: {len(internal_spot_perp)}")
        print("Топ возможностей:\n")

        for item in internal_spot_perp[:TOP_N]:
            print(
                f"{item['coin']} | "
                f"{format_direction(item)} | "
                f"Spread: {item['spread']:.3f}%\n"
                f"BUY: {item['buy_link']}\n"
                f"SELL: {item['sell_link']}\n"
                f"TV: {item['tradingview_link']}\n"
            )


    if SHOW_EXTERNAL_SPOT_PERP:
        external_spot_perp = find_external_spot_perp_spreads(markets)

        print(f"\nНайдено External Spot-Perp: {len(external_spot_perp)}")
        print("Топ возможностей:\n")

        for item in external_spot_perp[:TOP_N]:
            print(
                f"{item['coin']} | "
                f"{format_direction(item)} | "
                f"Spread: {item['spread']:.3f}%\n"
                f"BUY: {item['buy_link']}\n"
                f"SELL: {item['sell_link']}\n"
                f"TV: {item['tradingview_link']}\n"
            )

    if SHOW_SPOT_SPOT:
        spot_spot = find_spot_spot_spreads(markets)

        print(f"\nНайдено Spot-Spot: {len(spot_spot)}")
        print("Топ возможностей:\n")

        for item in spot_spot[:TOP_N]:
            print(
                f"{item['coin']} | "
                f"{format_direction(item)} | "
                f"Spread: {item['spread']:.3f}%\n"
                f"BUY: {item['buy_link']}\n"
                f"SELL: {item['sell_link']}\n"
                f"TV: {item['tradingview_link']}\n"
            )


if __name__ == "__main__":
    main()
