from concurrent.futures import ThreadPoolExecutor

from bybit import get_orderbooks as bybit_books, get_instruments as bybit_instruments
from mexc import get_orderbooks as mexc_books, get_instruments as mexc_instruments

MARKET_FUTURES = "F"
MARKET_SPOT = "S"

THRESHOLD = 1
MAX_SPREAD = 20
TOP_N = 30


def calc_spread(buy, sell):
    return (sell - buy) / buy * 100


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


def main():
    fetchers = [bybit_books, mexc_books, bybit_instruments, mexc_instruments]

    with ThreadPoolExecutor(max_workers=4) as pool:
        bybit_prices, mexc_prices, bybit_inst, mexc_inst = pool.map(
            lambda fn: fn(), fetchers
        )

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


if __name__ == "__main__":
    main()
