from concurrent.futures import ThreadPoolExecutor

from core.spreads import (
    find_spreads,
    find_mexc_spot_perp_spreads,
    find_bybit_spot_perp_spreads,
    find_cross_spot_perp_spreads
)

from exchanges.cex.bybit import (
    get_orderbooks as bybit_books,
    get_spot_orderbooks as bybit_spot_books,
    get_instruments as bybit_instruments
)
from exchanges.cex.mexc import (
    get_orderbooks as mexc_books,
    get_spot_orderbooks as mexc_spot_books,
    get_instruments as mexc_instruments
)

from config import TOP_N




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
            #f"BUY: {item['buy_link']} | "
            #f"SELL: {item['sell_link']} | "
            #f"TV: {item['tradingview_link']}"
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
            f"SELL: {item['sell']}"
            #f"SPOT: {item['spot_link']}\n"
            #f"FUTURES: {item['futures_link']}\n"
            #f"TV: {item['tradingview_link']}\n"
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