from config import MAX_SPREAD, MIN_NET_SPREAD, MARKET_FUTURES, MARKET_SPOT, VIEW_RESULTS
from config import TAKER_FEES_PCT
from config import MAX_DATA_AGE_MS, MAX_CROSS_LEG_SKEW_MS
from core.symbols import flat_symbol
from core.models import valid_order_book
import time


def is_opportunity_visible(opp: dict) -> bool:
    buy_name = getattr(opp["buy_exchange"], "name", "")
    sell_name = getattr(opp["sell_exchange"], "name", "")
    return bool(VIEW_RESULTS.get(buy_name, 0)) or bool(VIEW_RESULTS.get(sell_name, 0))


def calc_spread(buy, sell):
    if buy <= 0:
        return 0.0
    return (sell - buy) / buy * 100


def fee_pct(exchange_name, market_type):
    return float(TAKER_FEES_PCT.get(exchange_name, {}).get(market_type, 0.0))


def calculate_net_spread(buy_price, sell_price, buy_fee_pct, sell_fee_pct):
    gross = (sell_price / buy_price - 1) * 100 if buy_price > 0 else 0.0
    total_fees = buy_fee_pct + sell_fee_pct
    return gross, total_fees, gross - total_fees


def is_snapshot_fresh(book, now_ms=None):
    """Return True for legacy test data or a snapshot within the age limit."""
    timestamp_ms = None
    if isinstance(book, dict):
        timestamp_ms = book.get("exchange_timestamp_ms") or book.get("received_timestamp_ms")
        if timestamp_ms is None:
            timestamp_ms = book.get("timestamp_ms")
    if timestamp_ms is None:
        return True
    now_ms = int(time.time() * 1000) if now_ms is None else int(now_ms)
    try:
        timestamp_ms = int(timestamp_ms)
    except (TypeError, ValueError):
        return False
    return 0 <= now_ms - timestamp_ms <= MAX_DATA_AGE_MS


def is_instrument_compatible(buy_data, sell_data, buy_market, sell_market):
    """Validate semantic identity after adapter-specific normalization."""
    buy_identity = buy_data.get("instrument_identity")
    sell_identity = sell_data.get("instrument_identity")
    if not buy_identity or not sell_identity:
        return True
    if not buy_identity.get("is_supported", False) or not sell_identity.get("is_supported", False):
        return False
    expected = {MARKET_SPOT: "crypto_spot", MARKET_FUTURES: "crypto_perpetual"}
    buy_category = buy_identity.get("product_category")
    sell_category = sell_identity.get("product_category")
    if buy_market == MARKET_FUTURES:
        if buy_category not in {"crypto_perpetual", "tradfi_perpetual"}:
            return False
    elif buy_category != expected.get(buy_market):
        return False
    if sell_market == MARKET_FUTURES:
        if sell_category not in {"crypto_perpetual", "tradfi_perpetual"}:
            return False
    elif sell_category != expected.get(sell_market):
        return False
    buy_family = "TRADFI" if buy_category == "tradfi_perpetual" else "CRYPTO"
    sell_family = "TRADFI" if sell_category == "tradfi_perpetual" else "CRYPTO"
    if buy_family != sell_family:
        return False
    if buy_identity.get("base") != sell_identity.get("base"):
        return False
    quotes = {buy_identity.get("quote"), sell_identity.get("quote")}
    if len(quotes) > 1 and not quotes.issubset({"USDT", "USDC"}):
        return False
    if buy_market == sell_market:
        if buy_identity.get("contract_type") and sell_identity.get("contract_type"):
            if buy_identity["contract_type"] != sell_identity["contract_type"]:
                return False
        if buy_identity.get("contract_unit") != sell_identity.get("contract_unit"):
            return False
    buy_subtype = tuple(buy_identity.get("underlying_subtype") or ())
    sell_subtype = tuple(sell_identity.get("underlying_subtype") or ())
    if (
        buy_category == "crypto_perpetual"
        and buy_subtype
        and sell_subtype
        and buy_subtype != sell_subtype
    ):
        return False
    return True


def _legs_within_skew(buy_data, sell_data):
    buy_exchange_ts = buy_data.get("exchange_timestamp_ms")
    sell_exchange_ts = sell_data.get("exchange_timestamp_ms")
    if buy_exchange_ts is not None and sell_exchange_ts is not None:
        try:
            return abs(int(buy_exchange_ts) - int(sell_exchange_ts)) <= MAX_CROSS_LEG_SKEW_MS
        except (TypeError, ValueError):
            return False
    buy_received_ts = buy_data.get("received_timestamp_ms")
    sell_received_ts = sell_data.get("received_timestamp_ms")
    if buy_received_ts is not None and sell_received_ts is not None:
        try:
            return abs(int(buy_received_ts) - int(sell_received_ts)) <= MAX_CROSS_LEG_SKEW_MS
        except (TypeError, ValueError):
            return False
    return True


def _quote(symbol):
    return symbol.rsplit("_", 1)[-1]


def _coin(symbol):
    return symbol.rsplit("_", 1)[0]


def make_tradingview_link(buy_exchange, sell_exchange, symbol,
                          buy_is_spot=False, sell_is_spot=False,
                          sell_symbol=None):
    buy_tv = buy_exchange.tradingview_symbol(flat_symbol(symbol), is_spot=buy_is_spot)
    sell_tv = sell_exchange.tradingview_symbol(flat_symbol(sell_symbol or symbol), is_spot=sell_is_spot)
    formula = f"{sell_tv}/{buy_tv}"
    return "https://www.tradingview.com/chart/?symbol=" + formula.replace(":", "%3A").replace("/", "%2F")


def _candidate(buy_exchange, sell_exchange, buy_symbol, sell_symbol,
               buy_data, sell_data, buy_market, sell_market,
               buy_is_spot=False, sell_is_spot=False):
    if not valid_order_book(buy_data) or not valid_order_book(sell_data):
        return None
    if not is_instrument_compatible(buy_data, sell_data, buy_market, sell_market):
        return None
    # Spot and perpetual snapshots from the same exchange are fetched by
    # separate rate-limited requests; their timestamps need not be adjacent.
    if buy_exchange != sell_exchange and not _legs_within_skew(buy_data, sell_data):
        return None
    buy_price = buy_data["ask"]
    sell_price = sell_data["bid"]
    buy_identity = buy_data.get("instrument_identity")
    buy_fee = fee_pct(buy_exchange.name, buy_market)
    sell_fee = fee_pct(sell_exchange.name, sell_market)
    spread, total_fees, net_spread = calculate_net_spread(
        buy_price, sell_price, buy_fee, sell_fee
    )
    if not is_snapshot_fresh(buy_data) or not is_snapshot_fresh(sell_data):
        return None
    if net_spread < MIN_NET_SPREAD:
        return None
    timestamp_values = [
        value.get("timestamp_ms")
        for value in (buy_data, sell_data)
        if isinstance(value, dict) and value.get("timestamp_ms") is not None
    ]
    status = "SUSPICIOUS" if net_spread > MAX_SPREAD else "NORMAL"
    max_quantity = min(
        float(buy_data.get("ask_size", 0) or 0),
        float(sell_data.get("bid_size", 0) or 0),
    )
    buy_funding = buy_data.get("funding") if buy_market == MARKET_FUTURES else None
    sell_funding = sell_data.get("funding") if sell_market == MARKET_FUTURES else None
    return {
        "coin": _coin(buy_symbol),
        "buy_quote": _quote(buy_symbol),
        "sell_quote": _quote(sell_symbol),
        "buy_exchange": buy_exchange,
        "sell_exchange": sell_exchange,
        "buy_market": buy_market,
        "sell_market": sell_market,
        "spread": spread,
        "gross_spread_pct": spread,
        "buy_fee_pct": buy_fee,
        "sell_fee_pct": sell_fee,
        "total_fee_pct": total_fees,
        "net_spread_pct": net_spread,
        "status": status,
        "instrument_category": "TRADFI" if buy_identity and buy_identity.get("product_category") == "tradfi_perpetual" else "CRYPTO",
        "buy": buy_data["ask"],
        "sell": sell_data["bid"],
        "buy_price": buy_data["ask"],
        "sell_price": sell_data["bid"],
        "buy_ask_qty": float(buy_data.get("ask_size", 0) or 0),
        "sell_bid_qty": float(sell_data.get("bid_size", 0) or 0),
        "max_executable_quantity": max_quantity,
        "timestamp_ms": min(timestamp_values) if timestamp_values else None,
        "buy_funding_rate": buy_funding.get("funding_rate") if buy_funding else None,
        "buy_next_funding_time": buy_funding.get("next_funding_time") if buy_funding else None,
        "sell_funding_rate": sell_funding.get("funding_rate") if sell_funding else None,
        "sell_next_funding_time": sell_funding.get("next_funding_time") if sell_funding else None,
        "buy_link": (buy_exchange.spot_link if buy_is_spot else buy_exchange.futures_link)(flat_symbol(buy_symbol)),
        "sell_link": (sell_exchange.spot_link if sell_is_spot else sell_exchange.futures_link)(flat_symbol(sell_symbol)),
        "tradingview_link": make_tradingview_link(buy_exchange, sell_exchange, buy_symbol, buy_is_spot, sell_is_spot, sell_symbol),
    }


def _finish(items):
    return sorted([item for item in items if item and is_opportunity_visible(item)], key=lambda x: x["net_spread_pct"], reverse=True)


def _same_quote_pairs(left, right, quote):
    return {s for s in left if _quote(s) == quote} & {s for s in right if _quote(s) == quote}


def find_exchange_spreads(markets, quote="USDT"):
    spreads = []
    exchanges = list(markets)
    for buy_exchange in exchanges:
        for sell_exchange in exchanges:
            if buy_exchange == sell_exchange:
                continue
            buy_books = markets[buy_exchange]["futures"]
            sell_books = markets[sell_exchange]["futures"]
            for symbol in _same_quote_pairs(buy_books, sell_books, quote):
                spreads.append(_candidate(buy_exchange, sell_exchange, symbol, symbol,
                                           buy_books[symbol], sell_books[symbol],
                                           MARKET_FUTURES, MARKET_FUTURES))
    return _finish(spreads)


def find_spot_spot_spreads(markets, quote="USDT"):
    """Find both directed Spot-Spot opportunities across exchanges."""
    spreads = []
    exchanges = list(markets)
    for buy_exchange in exchanges:
        for sell_exchange in exchanges:
            if buy_exchange == sell_exchange:
                continue
            buy_books = markets[buy_exchange]["spot"]
            sell_books = markets[sell_exchange]["spot"]
            for symbol in _same_quote_pairs(buy_books, sell_books, quote):
                spreads.append(_candidate(buy_exchange, sell_exchange, symbol, symbol,
                                          buy_books[symbol], sell_books[symbol],
                                          MARKET_SPOT, MARKET_SPOT, True, True))
    return _finish(spreads)


def find_internal_spot_perp_spreads(markets, quote="USDT"):
    spreads = []
    for exchange, data in markets.items():
        spot, futures = data["spot"], data["futures"]
        for symbol in _same_quote_pairs(spot, futures, quote):
            spreads.append(_candidate(exchange, exchange, symbol, symbol,
                                      spot[symbol], futures[symbol], MARKET_SPOT,
                                      MARKET_FUTURES, True, False))
            spreads.append(_candidate(exchange, exchange, symbol, symbol,
                                      futures[symbol], spot[symbol], MARKET_FUTURES,
                                      MARKET_SPOT, False, True))
    return _finish(spreads)


def find_cross_spot_perp_spreads(markets, buy_quote="USDT", sell_quote="USDC"):
    spreads = []
    exchanges = list(markets)
    for buy_exchange in exchanges:
        for sell_exchange in exchanges:
            if buy_exchange == sell_exchange:
                continue

            spot = markets[buy_exchange]["spot"]
            futures = markets[sell_exchange]["futures"]
            spot_by_coin = {_coin(s): s for s in spot if _quote(s) == buy_quote}
            futures_by_coin = {_coin(s): s for s in futures if _quote(s) == sell_quote}
            for coin in spot_by_coin.keys() & futures_by_coin.keys():
                spot_symbol, futures_symbol = spot_by_coin[coin], futures_by_coin[coin]
                spreads.append(_candidate(buy_exchange, sell_exchange,
                                          spot_symbol, futures_symbol,
                                          spot[spot_symbol], futures[futures_symbol],
                                          MARKET_SPOT, MARKET_FUTURES, True, False))

            futures = markets[buy_exchange]["futures"]
            spot = markets[sell_exchange]["spot"]
            futures_by_coin = {_coin(s): s for s in futures if _quote(s) == buy_quote}
            spot_by_coin = {_coin(s): s for s in spot if _quote(s) == sell_quote}
            for coin in futures_by_coin.keys() & spot_by_coin.keys():
                futures_symbol, spot_symbol = futures_by_coin[coin], spot_by_coin[coin]
                spreads.append(_candidate(buy_exchange, sell_exchange,
                                          futures_symbol, spot_symbol,
                                          futures[futures_symbol], spot[spot_symbol],
                                          MARKET_FUTURES, MARKET_SPOT, False, True))
    return _finish(spreads)
