from core.loader import load_markets

from core.spreads import (
    find_exchange_spreads,
    find_internal_spot_perp_spreads,
    find_cross_spot_perp_spreads
)

from config import TOP_N, SHOW_CROSS_SPOT_PERP, MARKET_SPOT, MARKET_FUTURES

def main():

    markets = load_markets()

    spreads = find_exchange_spreads(markets)

    print(f"Найдено Futures-Futures: {len(spreads)}")
    print("Топ возможностей:\n")

    for item in spreads[:TOP_N]:
        print(
            f"{item['coin']} | "
            f"({item['buy_market']}){item['buy_exchange'].name} -> "
            f"({item['sell_market']}){item['sell_exchange'].name} | "
            f"Spread: {item['spread']:.3f}%\n"
            f"BUY: {item['buy_link']}\n"
            f"SELL: {item['sell_link']}\n"
            f"TV: {item['tradingview_link']}\n"
        )


    internal_spot_perp = find_internal_spot_perp_spreads(markets)

    print(f"\nНайдено Internal Spot-Perp: {len(internal_spot_perp)}")
    print("Топ возможностей:\n")

    for item in internal_spot_perp[:TOP_N]:
        if item["buy_market"] == MARKET_SPOT:
            direction = (
                f"{item['buy_exchange'].name} Spot -> "
                f"{item['sell_exchange'].name} Futures"
            )
        else:
            direction = (
                f"{item['buy_exchange'].name} Futures -> "
                f"{item['sell_exchange'].name} Spot"
            )

        print(
            f"{item['coin']} | "
            f"{direction} | "
            f"Spread: {item['spread']:.3f}%\n"
            f"BUY: {item['buy_link']}\n"
            f"SELL: {item['sell_link']}\n"
            f"TV: {item['tradingview_link']}\n"
        )


    if SHOW_CROSS_SPOT_PERP:
        cross_spot_perp = find_cross_spot_perp_spreads(markets)

        print(f"\nНайдено Cross Spot-Perp: {len(cross_spot_perp)}")
        print("Топ возможностей:\n")

        for item in cross_spot_perp[:TOP_N]:
            if item["buy_market"] == MARKET_SPOT:
                direction = (
                    f"SPOT BUY: {item['buy_exchange'].name} -> "
                    f"PERP SELL: {item['sell_exchange'].name}"
                )
            else:
                direction = (
                    f"PERP BUY: {item['buy_exchange'].name} -> "
                    f"SPOT SELL: {item['sell_exchange'].name}"
                )

            print(
                f"{item['coin']} | "
                f"{direction} | "
                f"Spread: {item['spread']:.3f}%\n"
                f"BUY: {item['buy_link']}\n"
                f"SELL: {item['sell_link']}\n"
                f"TV: {item['tradingview_link']}\n"
            )


if __name__ == "__main__":
    main()
