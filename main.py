from concurrent.futures import ThreadPoolExecutor

from bybit import (
    get_orderbooks as bybit_books,
    get_spot_orderbooks as bybit_spot_books,
    get_instruments as bybit_instruments
)
from mexc import (
    get_orderbooks as mexc_books,
    get_spot_orderbooks as mexc_spot_books,
    get_instruments as mexc_instruments
)

MARKET_FUTURES = "F"
MARKET_SPOT = "S"

THRESHOLD = 0.1
MAX_SPREAD = 20
TOP_N = 30



def calc_spread(buy, sell):
    return (sell - buy) / buy * 100


def find_bybit_spot_perp_spreads(spot_prices, futures_prices):
    spreads = []

    common = set(spot_prices) & set(futures_prices)

    for coin in common:

        spot = spot_prices[coin]
        perp = futures_prices[coin]

        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:
            spreads.append({
                "coin": coin,

                "buy_market": "S",
                "sell_market": "F",

                "buy_exchange": "Bybit",
                "sell_exchange": "Bybit",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],

                "spot_link": f"https://www.bybit.com/trade/spot/{coin}",
                "futures_link": f"https://www.bybit.com/trade/usdt/{coin}",
            })

    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )


def find_mexc_spot_perp_spreads(spot_prices, futures_prices):
    spreads = []

    for coin in set(spot_prices) & set(futures_prices):

        spot = spot_prices[coin]
        perp = futures_prices[coin]

        # купить spot, продать futures
        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:
            spreads.append({
                "coin": coin,

                "buy_market": "S",
                "sell_market": "F",

                "buy_exchange": "MEXC",
                "sell_exchange": "MEXC",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],

                "spot_link": f"https://www.mexc.com/exchange/{coin}",
                "futures_link": f"https://futures.mexc.com/exchange/{coin}",

                "tradingview_link": make_mexc_spot_perp_tradingview_link(coin),
            })

    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )


def find_cross_spot_perp_spreads(
    mexc_spot_prices,
    bybit_spot_prices,
    mexc_futures_prices,
    bybit_futures_prices
):

    spreads = []

    # MEXC spot -> Bybit futures
    for coin in set(mexc_spot_prices) & set(bybit_futures_prices):

        spot = mexc_spot_prices[coin]
        perp = bybit_futures_prices[coin]

        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:

            spreads.append({
                "coin": coin,

                "buy_exchange": "MEXC",
                "sell_exchange": "Bybit",

                "buy_market": "S",
                "sell_market": "F",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],
            })


    # Bybit spot -> MEXC futures
    for coin in set(bybit_spot_prices) & set(mexc_futures_prices):

        spot = bybit_spot_prices[coin]
        perp = mexc_futures_prices[coin]

        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:

            spreads.append({
                "coin": coin,

                "buy_exchange": "Bybit",
                "sell_exchange": "MEXC",

                "buy_market": "S",
                "sell_market": "F",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],
            })


    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )


def find_spreads(bybit_prices, mexc_prices, bybit_inst, mexc_inst):
    spreads = []

    for coin in set(bybit_inst) & set(mexc_inst):
        bybit_sym = bybit_inst[coin]["symbol"]
        mexc_sym = mexc_inst[coin]["symbol"]

        if bybit_sym not in bybit_prices or mexc_sym not in mexc_prices:
            continue

        b, m = bybit_prices[bybit_sym], mexc_prices[mexc_sym]

        for buy_exchange, sell_exchange, buy_data, sell_data in (
            ("MEXC", "Bybit", m, b),
            ("Bybit", "MEXC", b, m),
        ):
            spread = calc_spread(buy_data["ask"], sell_data["bid"])

            if THRESHOLD < spread <= MAX_SPREAD:
                spreads.append({
                    "coin": coin,

                    "buy_exchange": buy_exchange,
                    "sell_exchange": sell_exchange,

                    "buy_market": MARKET_FUTURES,
                    "sell_market": MARKET_FUTURES,

                    "spread": spread,

                    "buy": buy_data["ask"],
                    "sell": sell_data["bid"],

                    "buy_link": make_exchange_link(
                        buy_exchange,
                        coin
                    ),

                    "sell_link": make_exchange_link(
                        sell_exchange,
                        coin
                    ),

                    "tradingview_link": make_tradingview_link(
                        buy_exchange,
                        sell_exchange,
                        coin
                    ),
                })

    return sorted(spreads, key=lambda x: x["spread"], reverse=True)


def make_exchange_link(exchange, symbol):
    if exchange == "Bybit":
        return f"https://www.bybit.com/trade/usdt/{symbol.replace('_', '')}"

    if exchange == "MEXC":
        return f"https://futures.mexc.com/exchange/{symbol}"

    return ""


def make_tradingview_link(buy_exchange, sell_exchange, symbol):
    symbol_clean = symbol.replace("_", "")

    formula = (
        f"{sell_exchange}:{symbol_clean}.P/"
        f"{buy_exchange}:{symbol_clean}.P"
    )

    return (
        "https://www.tradingview.com/chart/?symbol="
        + formula.replace(":", "%3A").replace("/", "%2F")
    )


def make_mexc_spot_perp_tradingview_link(symbol):
    symbol_clean = symbol.replace("_", "")

    formula = (
        f"MEXC:{symbol_clean}.P/"
        f"MEXC:{symbol_clean}"
    )

    return (
        "https://www.tradingview.com/chart/?symbol="
        + formula.replace(":", "%3A").replace("/", "%2F")
    )


def safe_fetch(fn):
    try:
        result = fn()
        print(f"{fn.__name__}: OK")
        return result

    except Exception as e:
        print(f"{fn.__name__}: ERROR {e}")
        return {}


def main():
    fetchers = [
        bybit_books,
        bybit_spot_books,
        mexc_books,
        mexc_spot_books,
        bybit_instruments,
        mexc_instruments
]

    with ThreadPoolExecutor(max_workers=6) as pool:
        bybit_prices, bybit_spot_prices, mexc_prices, mexc_spot_prices, bybit_inst, mexc_inst = pool.map(
            safe_fetch,
            fetchers
        )
        print("Загрузка завершена")

    common = set(bybit_inst) & set(mexc_inst)
    print(f"Bybit prices: {len(bybit_prices)}")
    print(f"MEXC prices: {len(mexc_prices)}")
    print(f"Общих инструментов: {len(common)}")

    spreads = find_spreads(bybit_prices, mexc_prices, bybit_inst, mexc_inst)

    print(f"Найдено: {len(spreads)}")
    print("Топ возможностей:\n")
    for item in spreads[:TOP_N]:
        print(
            f"{item['coin']} | "
            f"({item['buy_market']}){item['buy_exchange']} (Buy) -> "
            f"({item['sell_market']}){item['sell_exchange']} (Sell) | "
            f"Spread: {item['spread']:.3f}% | "
            f"BUY: {item['buy_link']} | "
            f"SELL: {item['sell_link']} | "
            f"TV: {item['tradingview_link']}"
        )
    spot_perp = find_mexc_spot_perp_spreads(
    mexc_spot_prices,
    mexc_prices
)

    print(f"\nMEXC Spot-Perp найдено: {len(spot_perp)}")
    print("Топ Spot-Perp возможностей:\n")

    for item in spot_perp[:TOP_N]:
        print(
            f"{item['coin']} | "
            f"MEXC Spot -> MEXC Futures | "
            f"Spread: {item['spread']:.3f}% | "
            f"BUY: {item['buy']} | "
            f"SELL: {item['sell']}\n"
            f"SPOT: {item['spot_link']}\n"
            f"FUTURES: {item['futures_link']}\n"
            f"TV: {item['tradingview_link']}\n"
        )

    bybit_spot_perp = find_bybit_spot_perp_spreads(
    bybit_spot_prices,
    bybit_prices
)

    print(f"\nBybit Spot-Perp найдено: {len(bybit_spot_perp)}")
    print("Топ Bybit Spot-Perp:\n")

    for item in bybit_spot_perp[:TOP_N]:
        print(
            f"{item['coin']} | "
            f"Bybit Spot -> Bybit Futures | "
            f"Spread: {item['spread']:.3f}%\n"
            f"SPOT: {item['spot_link']}\n"
            f"FUTURES: {item['futures_link']}\n"
        )

    cross_spot_perp = find_cross_spot_perp_spreads(
    mexc_spot_prices,
    bybit_spot_prices,
    mexc_prices,
    bybit_prices
)

    print(
        f"\nCross Spot-Perp найдено: {len(cross_spot_perp)}"
    )

    for item in cross_spot_perp[:TOP_N]:

        print(
            f"{item['coin']} | "
            f"{item['buy_exchange']} Spot -> "
            f"{item['sell_exchange']} Futures | "
            f"Spread: {item['spread']:.3f}% | "
            f"BUY: {item['buy']} | "
            f"SELL: {item['sell']}"
        )

if __name__ == "__main__":
    main()
