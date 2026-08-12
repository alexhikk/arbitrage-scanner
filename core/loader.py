from concurrent.futures import ThreadPoolExecutor

from core.registry import EXCHANGES
from config import ENABLED_EXCHANGES

def safe_fetch(exchange, fn):
    try:
        result = fn()
        print(f"{exchange.name}.{fn.__name__}: OK")
        return result

    except Exception as e:
        print(f"{exchange.name}.{fn.__name__}: ERROR {e}")
        return {}

def load_markets():

    markets = {}

    tasks = []

    for exchange in EXCHANGES:
        if not ENABLED_EXCHANGES.get(exchange.name, True):
            continue

        tasks.append(
            (
                exchange,
                "futures",
                exchange.get_orderbooks
            )
        )

        tasks.append(
            (
                exchange,
                "spot",
                exchange.get_spot_orderbooks
            )
        )

        tasks.append(
            (
                exchange,
                "instruments",
                exchange.get_instruments
            )
        )

    if not tasks:
        print("Загрузка завершена (нет активных бирж)")
        return markets


    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:

        results = pool.map(
            lambda item: (
                item[0],
                item[1],
                safe_fetch(item[0], item[2])
            ),
            tasks
        )


        for exchange, market, data in results:

            if exchange not in markets:
                markets[exchange] = {}

            markets[exchange][market] = data


    print("Загрузка завершена")

    return markets