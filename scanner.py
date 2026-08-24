from core.loader import load_markets

from core.spreads import (
    find_exchange_spreads,
    find_spot_spot_spreads,
    find_internal_spot_perp_spreads,
    find_cross_spot_perp_spreads,
    calculate_net_spread,
    fee_pct,
)

from config import (
    TOP_N,
    SHOW_FUTURES_FUTURES,
    SHOW_SPOT_SPOT,
    SHOW_INTERNAL_SPOT_PERP,
    SHOW_CROSS_SPOT_PERP,
    MARKET_SPOT,
    MARKET_FUTURES
)
from config import SCAN_USDT_USDT, SCAN_USDC_USDC, SCAN_USDT_USDC_CROSS
from config import CONTINUOUS_MODE, POLL_INTERVAL
import time

def format_direction(item):
    buy_m = "SPOT" if item["buy_market"] == MARKET_SPOT else "PERP"
    sell_m = "SPOT" if item["sell_market"] == MARKET_SPOT else "PERP"
    return f"{buy_m} BUY: {item['buy_exchange'].name} -> {sell_m} SELL: {item['sell_exchange'].name}"


def print_results(title, spreads):
    print(f"{title}: {len(spreads)}")
    print("Топ возможностей:\n")
    for item in spreads[:TOP_N]:
        print(
            f"{item['coin']} | {item['buy_quote']} BUY -> {item['sell_quote']} SELL | "
            f"{format_direction(item)} | {item['status']} | "
            f"Gross: {item['gross_spread_pct']:.3f}%\n"
            f"Fees: {item['total_fee_pct']:.3f}% | Net: {item['net_spread_pct']:.3f}%\n"
            f"BUY price: {item['buy']} | SELL price: {item['sell']}\n"
            f"Max Qty: {item['max_executable_quantity']} | Timestamp: {item['timestamp_ms']}\n"
            f"Funding: BUY {item['buy_funding_rate']} @ {item['buy_next_funding_time']} | "
            f"SELL {item['sell_funding_rate']} @ {item['sell_next_funding_time']}\n"
            f"BUY: {item['buy_link']}\n"
            f"SELL: {item['sell_link']}\n"
            f"TV: {item['tradingview_link']}\n"
        )


def _instrument_market_types(instrument):
    """Return the concrete market types represented by an instrument record."""
    market_types = set(instrument.get("market_types", [])) if isinstance(instrument, dict) else set()
    market_type = instrument.get("market_type") if isinstance(instrument, dict) else None
    if market_type == "both":
        market_types.update(("spot", "perpetual"))
    elif market_type:
        market_types.add(market_type)
    if isinstance(instrument, dict):
        if instrument.get("spot"):
            market_types.add("spot")
        if instrument.get("perpetual"):
            market_types.add("perpetual")
    return market_types


def _market_coverage(markets, quote):
    coverage = {
        "futures": {"CRYPTO": [], "TRADFI": []},
        "spot": {"CRYPTO": [], "TRADFI": []},
    }
    for exchange, payload in markets.items():
        instruments = payload.get("instruments", {}) if isinstance(payload, dict) else {}
        counts = {
            "futures": {"CRYPTO": 0, "TRADFI": 0},
            "spot": {"CRYPTO": 0, "TRADFI": 0},
        }
        for instrument in instruments.values():
            if not isinstance(instrument, dict) or instrument.get("quote", "").upper() != quote:
                continue
            nested_records = [instrument.get("spot"), instrument.get("perpetual")]
            records = [record for record in nested_records if isinstance(record, dict)]
            if not records:
                records = [instrument]
            for record in records:
                if not isinstance(record, dict):
                    continue
                identity = record.get("identity") or {}
                category = "TRADFI" if identity.get("product_category") == "tradfi_perpetual" else "CRYPTO"
                if record.get("market_type") == "perpetual":
                    counts["futures"][category] += 1
                elif record.get("market_type") == "spot":
                    counts["spot"][category] += 1
        for market_type in coverage:
            for category in coverage[market_type]:
                if counts[market_type][category]:
                    coverage[market_type][category].append(
                        f"{exchange.name} ({counts[market_type][category]})"
                    )
    return coverage


def print_market_coverage(markets, quote, label=None):
    title = label or quote
    coverage = _market_coverage(markets, quote)
    print(f"\nMARKET AVAILABILITY [{title}]")
    print(f"  FUTURES / CRYPTO: {', '.join(coverage['futures']['CRYPTO']) or 'none'}")
    print(f"  FUTURES / TRADFI: {', '.join(coverage['futures']['TRADFI']) or 'none'}")
    print(f"  SPOT / CRYPTO:    {', '.join(coverage['spot']['CRYPTO']) or 'none'}")
    print(f"  SPOT / TRADFI:    {', '.join(coverage['spot']['TRADFI']) or 'none'}")


def print_category_results(title, categories):
    total = sum(len(spreads) for _, spreads in categories)
    print(f"\n{title} | TOTAL OPPORTUNITIES: {total}")
    for category, spreads in categories:
        print_results(f"  [{category}]", spreads)
        tradfi = [item for item in spreads if item.get("instrument_category") == "TRADFI"]
        if tradfi:
            print(f"    [TRADFI SUBSET]: {len(tradfi)}")


def print_pool_status():
    print("\nSCAN POOLS")
    pools = (
        ("USDT / USDT", SCAN_USDT_USDT),
        ("USDC / USDC", SCAN_USDC_USDC),
        ("USDT <-> USDC", SCAN_USDT_USDC_CROSS),
    )
    for name, enabled in pools:
        print(f"  {name}: {'ENABLED' if enabled else 'DISABLED in config.py'}")


def print_tradfi_comparisons(markets, quote="USDT"):
    rows = []
    exchanges = list(markets)
    for buy_exchange in exchanges:
        for sell_exchange in exchanges:
            if buy_exchange == sell_exchange:
                continue
            buy_books = markets[buy_exchange].get("futures", {})
            sell_books = markets[sell_exchange].get("futures", {})
            for symbol in set(buy_books) & set(sell_books):
                if symbol.rsplit("_", 1)[-1] != quote:
                    continue
                buy = buy_books[symbol]
                sell = sell_books[symbol]
                buy_identity = buy.get("instrument_identity") or {}
                sell_identity = sell.get("instrument_identity") or {}
                if (
                    buy_identity.get("product_category") != "tradfi_perpetual"
                    or sell_identity.get("product_category") != "tradfi_perpetual"
                ):
                    continue
                gross, fees, net = calculate_net_spread(
                    buy["ask"],
                    sell["bid"],
                    fee_pct(buy_exchange.name, MARKET_FUTURES),
                    fee_pct(sell_exchange.name, MARKET_FUTURES),
                )
                rows.append((net, symbol, buy_exchange, sell_exchange, gross, fees, buy, sell))

    rows.sort(reverse=True, key=lambda row: row[0])
    print(f"\nTRADFI COMPARISONS [{quote}] | {len(rows)} directed comparisons")
    if not rows:
        print("  No common TradFi futures symbols loaded.")
        return
    for net, symbol, buy_exchange, sell_exchange, gross, fees, buy, sell in rows[:TOP_N]:
        print(
            f"  {symbol} | PERP BUY: {buy_exchange.name} {buy['ask']} "
            f"-> PERP SELL: {sell_exchange.name} {sell['bid']} | "
            f"Gross: {gross:.3f}% | Fees: {fees:.3f}% | Net: {net:.3f}% | "
            f"{'PROFITABLE' if net >= 0 else 'UNPROFITABLE'}"
        )


def run_once():
    markets = load_markets()
    print_pool_status()

    pools = []
    if SCAN_USDT_USDT:
        pools.append(("USDT / USDT (Pure Arbitrage)", "USDT"))
    if SCAN_USDC_USDC:
        pools.append(("USDC / USDC (Pure Arbitrage)", "USDC"))

    if pools:
        total = len(pools) + (1 if SCAN_USDT_USDC_CROSS else 0)
    else:
        total = 1 if SCAN_USDT_USDC_CROSS else 0

    index = 0
    for title, quote in pools:
        index += 1
        print(f"\n>>> [{index}/{total}] SCANNING {title}")
        print_market_coverage(markets, quote)
        categories = []
        if SHOW_FUTURES_FUTURES:
            categories.append(("FUTURES-FUTURES", find_exchange_spreads(markets, quote=quote)))
        if SHOW_SPOT_SPOT:
            categories.append(("SPOT-SPOT", find_spot_spot_spreads(markets, quote=quote)))
        if SHOW_INTERNAL_SPOT_PERP:
            categories.append(("SPOT-PERPETUAL", find_internal_spot_perp_spreads(markets, quote=quote)))
        if SHOW_CROSS_SPOT_PERP:
            categories.append(("CROSS SPOT-PERPETUAL", find_cross_spot_perp_spreads(markets, quote, quote)))
        print_category_results(f"Найдено {title}", categories)
        print_tradfi_comparisons(markets, quote)

    if SCAN_USDT_USDC_CROSS:
        index += 1
        print(f"\n>>> [{index}/{total}] SCANNING USDT <-> USDC (Cross-Stablecoin Arbitrage)")
        print_market_coverage(markets, "USDT", "USDT LEG")
        print_market_coverage(markets, "USDC", "USDC LEG")
        cross_spot_perp = find_cross_spot_perp_spreads(markets, "USDT", "USDC") if SHOW_CROSS_SPOT_PERP else []
        print_category_results("Найдено USDT <-> USDC Cross", [("CROSS SPOT-PERPETUAL", cross_spot_perp)])


def main():
    if not CONTINUOUS_MODE:
        run_once()
        return

    while True:
        started = time.time()
        try:
            run_once()
        except KeyboardInterrupt:
            print("Остановка сканера")
            return
        except Exception as exc:
            print(f"Ошибка цикла сканирования: {exc}")
        elapsed = time.time() - started
        time.sleep(max(0.0, POLL_INTERVAL - elapsed))


if __name__ == "__main__":
    main()
