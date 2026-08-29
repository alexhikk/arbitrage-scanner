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
import time


def format_funding(funding, exchange_name):
    if not funding:
        return ""

    rate_percent = funding["rate"] * 100
    rate_text = f"{rate_percent:.5f}".rstrip("0").rstrip(".")
    seconds_left = max(0, int(funding["next_time"] / 1000 - time.time()))
    hours, remainder = divmod(seconds_left, 3600)
    minutes, seconds = divmod(remainder, 60)
    interval = float(funding["interval_hours"])
    interval_text = (
        f"{int(interval)}h" if interval.is_integer() else f"{interval:g}h"
    )
    return (
        f"{exchange_name} {rate_text}% / "
        f"{hours:02d}:{minutes:02d}:{seconds:02d} ({interval_text})"
    )


def format_funding_line(item):
    parts = []
    if item["buy_market"] == MARKET_FUTURES:
        funding_text = format_funding(
            item["buy_data"].get("funding"), item["buy_exchange"].name
        )
        if funding_text:
            parts.append(f"BUY {funding_text}")
    if item["sell_market"] == MARKET_FUTURES:
        funding_text = format_funding(
            item["sell_data"].get("funding"), item["sell_exchange"].name
        )
        if funding_text:
            parts.append(f"SELL {funding_text}")
    return f"FUNDING: {' / '.join(parts)}\n" if parts else ""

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
                f"{format_funding_line(item)}"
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
                f"{format_funding_line(item)}"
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
                f"{format_funding_line(item)}"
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
                f"{format_funding_line(item)}"
                f"BUY: {item['buy_link']}\n"
                f"SELL: {item['sell_link']}\n"
                f"TV: {item['tradingview_link']}\n"
            )


if __name__ == "__main__":
    main()
