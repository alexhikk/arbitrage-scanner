from concurrent.futures import ThreadPoolExecutor

from core.registry import EXCHANGES

def safe_fetch(fn):
    try:
        result = fn()
        print(f"{fn.__name__}: OK")
        return result

    except Exception as e:
        print(f"{fn.__name__}: ERROR {e}")
        return {}

def load_markets():

    markets = {}

    tasks = []

    for exchange in EXCHANGES:

        tasks.append(
            (
                exchange.name,
                "futures",
                exchange.get_orderbooks
            )
        )

        tasks.append(
            (
                exchange.name,
                "spot",
                exchange.get_spot_orderbooks
            )
        )

        tasks.append(
            (
                exchange.name,
                "instruments",
                exchange.get_instruments
            )
        )


    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:

        results = pool.map(
            lambda item: (
                item[0],
                item[1],
                safe_fetch(item[2])
            ),
            tasks
        )


        for exchange, market, data in results:

            if exchange not in markets:
                markets[exchange] = {}

            markets[exchange][market] = data


    print("Загрузка завершена")

    return markets