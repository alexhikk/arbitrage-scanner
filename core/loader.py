from concurrent.futures import ThreadPoolExecutor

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

def safe_fetch(fn):
    try:
        result = fn()
        print(f"{fn.__name__}: OK")
        return result

    except Exception as e:
        print(f"{fn.__name__}: ERROR {e}")
        return {}

def load_markets():

    fetchers = [
        bybit_books,
        bybit_spot_books,
        mexc_books,
        mexc_spot_books,
        bybit_instruments,
        mexc_instruments
    ]

    with ThreadPoolExecutor(max_workers=6) as pool:

        (
            bybit_prices,
            bybit_spot_prices,
            mexc_prices,
            mexc_spot_prices,
            bybit_inst,
            mexc_inst
        ) = pool.map(
            safe_fetch,
            fetchers
        )

    print("Загрузка завершена")

    return {
        "bybit": {
            "futures": bybit_prices,
            "spot": bybit_spot_prices,
            "instruments": bybit_inst
        },

        "mexc": {
            "futures": mexc_prices,
            "spot": mexc_spot_prices,
            "instruments": mexc_inst
        }
    }