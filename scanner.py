from core.loader import load_markets
from concurrent.futures import ThreadPoolExecutor, as_completed

from core.spreads import (
    find_exchange_spreads,
    find_internal_spot_perp_spreads,
    find_external_spot_perp_spreads,
    find_spot_spot_spreads,
    filter_futures_by_funding,
)

from config import (
    TOP_N,
    SHOW_FUTURES_FUTURES,
    SHOW_INTERNAL_SPOT_PERP,
    SHOW_EXTERNAL_SPOT_PERP,
    SHOW_SPOT_SPOT,
    MARKET_SPOT,
    MARKET_FUTURES,
    DEPTH_LEVELS,
    REALTIME_ENABLED,
    REALTIME_STARTUP_SECONDS,
    REALTIME_REFRESH_SECONDS,
    REALTIME_DB_PATH,
    REALTIME_STORAGE_ENABLED,
    REALTIME_PERSIST_INTERVAL_SECONDS,
    REALTIME_MAX_SYMBOLS_PER_MARKET,
)
import time
from core.realtime import RealtimeGateway
from core.storage import SQLiteStore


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
    return f"FUNDING: {' / '.join(parts)}" if parts else ""


def _depth_stats(depth, side):
    levels = (depth or {}).get("asks" if side == "buy" else "bids", [])
    if not levels:
        return None

    requested_levels = sorted({level for level in DEPTH_LEVELS if level > 0})
    stats = {}
    cumulative_volume = 0.0

    for level_number, (price, quantity) in enumerate(levels, start=1):
        cumulative_volume += price * quantity
        if level_number in requested_levels:
            stats[f"level_{level_number}_volume"] = cumulative_volume
            stats[f"level_{level_number}_price"] = price

    return stats


def enrich_volume_data(items, depth_cache):
    requests = {}

    for item in items[:TOP_N]:
        for side in ("buy", "sell"):
            market = item[f"{side}_market"]
            exchange = item[f"{side}_exchange"]
            market_type = "spot" if market == MARKET_SPOT else "futures"
            key = (exchange.name, market_type, item["coin"])

            embedded_depth = item[f"{side}_data"].get("depth")
            if embedded_depth:
                depth_cache[key] = embedded_depth

            if key not in depth_cache and key not in requests:
                requests[key] = (exchange, item["coin"], market_type)

    def fetch_depth(request):
        exchange, symbol, market_type = request
        getter = getattr(exchange, "get_orderbook_depth", None)
        if not getter:
            return {"bids": [], "asks": []}
        return getter(symbol, market_type, limit=max(DEPTH_LEVELS))

    if requests:
        with ThreadPoolExecutor(max_workers=min(16, len(requests))) as pool:
            futures = {
                pool.submit(fetch_depth, request): key
                for key, request in requests.items()
            }
            for future in as_completed(futures):
                key = futures[future]
                try:
                    depth_cache[key] = future.result()
                except Exception:
                    depth_cache[key] = {"bids": [], "asks": []}

    for item in items[:TOP_N]:
        for side in ("buy", "sell"):
            market = item[f"{side}_market"]
            exchange = item[f"{side}_exchange"]
            market_type = "spot" if market == MARKET_SPOT else "futures"
            key = (exchange.name, market_type, item["coin"])
            item[f"{side}_depth_stats"] = _depth_stats(
                depth_cache[key], side
            )


def format_volume_line(item):
    parts = []
    stats_by_side = {}

    for side in ("buy", "sell"):
        stats = item.get(f"{side}_depth_stats")
        if not stats:
            continue

        exchange = item[f"{side}_exchange"].name
        values = []
        for level in sorted({level for level in DEPTH_LEVELS if level > 0}):
            volume_key = f"level_{level}_volume"
            if volume_key in stats:
                values.append(f"(s{level}) ${stats[volume_key]:.0f}")
        if not values:
            continue
        text = f"{side.upper()} {exchange} " + ", ".join(values)
        parts.append(text)
        stats_by_side[side] = stats

    if not parts:
        return ""

    spread_text = ""
    buy_stats = stats_by_side.get("buy")
    sell_stats = stats_by_side.get("sell")
    if buy_stats and sell_stats:
        common_levels = sorted(
            set(DEPTH_LEVELS)
            & {
                int(key.split("_")[1])
                for key in buy_stats
                if key.startswith("level_") and key.endswith("_price")
            }
            & {
                int(key.split("_")[1])
                for key in sell_stats
                if key.startswith("level_") and key.endswith("_price")
            }
        )
        if common_levels:
            level = common_levels[-1]
            buy_price = buy_stats[f"level_{level}_price"]
            sell_price = sell_stats[f"level_{level}_price"]
        else:
            buy_price = sell_price = 0
        if buy_price > 0:
            stepped_spread = (sell_price - buy_price) / buy_price * 100
            spread_text = f" | spread {stepped_spread:.3f}%"

    return f"VOLUME: {' | '.join(parts)}{spread_text}"

def format_direction(item):
    buy_m = "SPOT" if item["buy_market"] == MARKET_SPOT else "PERP"
    sell_m = "SPOT" if item["sell_market"] == MARKET_SPOT else "PERP"
    return f"{buy_m} BUY: {item['buy_exchange'].name} -> {sell_m} SELL: {item['sell_exchange'].name}"

def format_opportunity_block(title, items):
    lines = [f"Найдено {title}: {len(items)}", "Топ возможностей:"]
    for item in items[:TOP_N]:
        lines.extend([
            "",
            f"{item['coin']} | {format_direction(item)} | "
            f"Spread: {item['spread']:.3f}%",
        ])
        funding_line = format_funding_line(item)
        volume_line = format_volume_line(item)
        if funding_line:
            lines.append(funding_line)
        if volume_line:
            lines.append(volume_line)
        lines.extend([
            f"BUY: {item['buy_link']}",
            f"SELL: {item['sell_link']}",
            f"TV: {item['tradingview_link']}",
        ])
    return "\n".join(lines)


def main():
    markets = filter_futures_by_funding(load_markets())
    depth_cache = {}
    blocks = []

    comparisons = [
        (SHOW_FUTURES_FUTURES, "Futures-Futures", find_exchange_spreads),
        (
            SHOW_INTERNAL_SPOT_PERP,
            "Internal Spot-Perp",
            find_internal_spot_perp_spreads,
        ),
        (
            SHOW_EXTERNAL_SPOT_PERP,
            "External Spot-Perp",
            find_external_spot_perp_spreads,
        ),
        (SHOW_SPOT_SPOT, "Spot-Spot", find_spot_spot_spreads),
    ]

    for enabled, title, finder in comparisons:
        if not enabled:
            continue
        items = finder(markets)
        enrich_volume_data(items, depth_cache)
        blocks.append(format_opportunity_block(title, items))

    print("\n\n".join(blocks))


def realtime_main():
    """Run the scanner from Binance/Bybit WebSocket state."""
    bootstrap = load_markets()
    subscription_markets = filter_futures_by_funding(bootstrap)
    gateway = RealtimeGateway(
        subscription_markets,
        max_symbols=REALTIME_MAX_SYMBOLS_PER_MARKET,
    )
    gateway.start()
    print(
        f"Realtime WebSocket запущен. Ожидание первичных snapshot: "
        f"{REALTIME_STARTUP_SECONDS} сек."
    )
    time.sleep(REALTIME_STARTUP_SECONDS)

    store = SQLiteStore(REALTIME_DB_PATH) if REALTIME_STORAGE_ENABLED else None
    depth_cache = {}
    last_persist = 0.0
    try:
        while True:
            current_markets = gateway.snapshot()
            # REST-only exchanges, if enabled, remain available from bootstrap.
            for exchange, data in bootstrap.items():
                if exchange.name not in ("Binance", "Bybit"):
                    current_markets.setdefault(exchange, data)

            filtered_markets = filter_futures_by_funding(current_markets)
            blocks = []
            comparisons = [
                (SHOW_FUTURES_FUTURES, "Futures-Futures", find_exchange_spreads),
                (SHOW_INTERNAL_SPOT_PERP, "Internal Spot-Perp", find_internal_spot_perp_spreads),
                (SHOW_EXTERNAL_SPOT_PERP, "External Spot-Perp", find_external_spot_perp_spreads),
                (SHOW_SPOT_SPOT, "Spot-Spot", find_spot_spot_spreads),
            ]
            for enabled, title, finder in comparisons:
                if not enabled:
                    continue
                items = finder(filtered_markets)
                enrich_volume_data(items, depth_cache)
                blocks.append((title, items))

            output = [format_opportunity_block(title, items) for title, items in blocks]
            print("\n\n".join(output))

            now = time.time()
            if store and now - last_persist >= REALTIME_PERSIST_INTERVAL_SECONDS:
                store.save_markets(current_markets)
                store.save_opportunities(blocks)
                last_persist = now
            time.sleep(REALTIME_REFRESH_SECONDS)
    except KeyboardInterrupt:
        print("\nRealtime WebSocket остановлен")
    finally:
        if store:
            store.close()


if __name__ == "__main__":
    realtime_main() if REALTIME_ENABLED else main()
