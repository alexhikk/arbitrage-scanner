from concurrent.futures import ThreadPoolExecutor
import time

from core.registry import EXCHANGES
from core.exchange import Exchange
from config import ENABLED_EXCHANGES
from core.symbols import canonicalize_key
from core.models import valid_order_book


def _canonicalize_books(exchange, market, data):
    if not isinstance(data, dict) or market == "instruments":
        return data
    default_quote = "USDC" if exchange.name in {"Hyperliquid", "dYdX", "Paradex", "GMX", "Aevo"} else "USDT"
    normalized = {}
    for raw_symbol, quote in data.items():
        symbol = canonicalize_key(raw_symbol, default_quote=default_quote)
        if symbol:
            if not isinstance(quote, dict) or not valid_order_book(quote):
                continue
            quote = dict(quote)
            received_timestamp = int(time.time() * 1000)
            quote["received_timestamp_ms"] = received_timestamp
            exchange_timestamp = quote.get("exchange_timestamp_ms")
            try:
                exchange_timestamp = int(exchange_timestamp) if exchange_timestamp is not None else None
            except (TypeError, ValueError):
                exchange_timestamp = None
            quote["exchange_timestamp_ms"] = exchange_timestamp
            quote["timestamp_ms"] = exchange_timestamp or received_timestamp
            normalized[symbol] = quote
    return normalized

def safe_fetch(exchange, fn):
    try:
        result = fn()
        if fn.__name__ in {"get_orderbooks", "get_spot_orderbooks"}:
            result = _canonicalize_books(exchange, fn.__name__, result)
        print(f"{exchange.name}.{fn.__name__}: OK")
        return result

    except Exception as e:
        print(f"{exchange.name}.{fn.__name__}: ERROR {e}")
        return {}

def load_markets():
    markets = {}
    active_exchanges = [
        exchange for exchange in EXCHANGES
        if ENABLED_EXCHANGES.get(exchange.name, True)
    ]

    if not active_exchanges:
        print("Загрузка завершена (нет активных бирж)")
        return markets

    # Discover and validate instruments before loading ticker data. Adapters
    # can then filter books against a stable supported instrument universe.
    with ThreadPoolExecutor(max_workers=len(active_exchanges)) as pool:
        instrument_results = pool.map(
            lambda exchange: (exchange, safe_fetch(exchange, exchange.get_instruments)),
            active_exchanges,
        )
        for exchange, data in instrument_results:
            markets[exchange] = {"instruments": data}

    tasks = []
    for exchange in active_exchanges:
        tasks.extend([
            (exchange, "futures", exchange.get_orderbooks),
            (exchange, "spot", exchange.get_spot_orderbooks),
        ])
        if exchange.__class__.get_funding_rates is not Exchange.get_funding_rates:
            tasks.append((exchange, "funding", exchange.get_funding_rates))

    with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
        results = pool.map(
            lambda item: (item[0], item[1], safe_fetch(item[0], item[2])),
            tasks,
        )
        for exchange, market, data in results:
            markets[exchange][market] = data

    for exchange, data in markets.items():
        funding = data.get("funding", {})
        for symbol, funding_data in funding.items():
            if symbol in data.get("futures", {}):
                data["futures"][symbol] = dict(data["futures"][symbol])
                data["futures"][symbol]["funding"] = funding_data


    print("Загрузка завершена")

    return markets
