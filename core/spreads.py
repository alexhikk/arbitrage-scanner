from config import (
    THRESHOLD,
    MAX_SPREAD,
    MARKET_FUTURES,
    MARKET_SPOT,
    VIEW_RESULTS,
    MIN_FUNDING_RATE,
    FUNDING_TIME,
)
import re
import time


def _funding_time_seconds(value):
    """Преобразовать ЧЧ:ММ[:СС] в секунды."""
    try:
        parts = [int(part) for part in str(value).split(":")]
    except ValueError as error:
        raise ValueError("FUNDING_TIME должен быть в формате ЧЧ:ММ") from error

    if len(parts) == 2:
        hours, minutes = parts
        seconds = 0
    elif len(parts) == 3:
        hours, minutes, seconds = parts
    else:
        raise ValueError("FUNDING_TIME должен быть в формате ЧЧ:ММ")

    if hours < 0 or not 0 <= minutes < 60 or not 0 <= seconds < 60:
        raise ValueError("Некорректное значение FUNDING_TIME")
    return hours * 3600 + minutes * 60 + seconds


def _funding_time_range(value):
    pattern = r"^\s*(\d+(?::\d{2}){1,2})\s*(>=|>)\s*x\s*(<=|<)\s*(\d+(?::\d{2}){1,2})\s*$"
    match = re.fullmatch(pattern, str(value))
    if not match:
        raise ValueError(
            'FUNDING_TIME должен быть в формате "00:00 > x < 24:00"'
        )

    lower_text, lower_operator, upper_operator, upper_text = match.groups()
    lower = _funding_time_seconds(lower_text)
    upper = _funding_time_seconds(upper_text)
    if lower > upper:
        raise ValueError("Нижняя граница FUNDING_TIME больше верхней")
    return lower, lower_operator, upper_operator, upper


def filter_futures_by_funding(markets, now=None):
    """Leave only futures symbols matching the configured funding filters."""
    min_rate = max(0.0, float(MIN_FUNDING_RATE)) / 100
    min_remaining, lower_operator, upper_operator, max_remaining = (
        _funding_time_range(FUNDING_TIME)
    )
    current_time = time.time() if now is None else now
    filtered_markets = {}

    for exchange, data in markets.items():
        filtered_futures = {}
        for symbol, quote in data.get("futures", {}).items():
            funding = quote.get("funding")
            if not funding:
                continue

            try:
                rate = abs(float(funding["rate"]))
                next_time = float(funding["next_time"]) / 1000
            except (KeyError, TypeError, ValueError):
                continue

            remaining = next_time - current_time
            lower_matches = (
                remaining > min_remaining
                if lower_operator == ">"
                else remaining >= min_remaining
            )
            upper_matches = (
                remaining < max_remaining
                if upper_operator == "<"
                else remaining <= max_remaining
            )
            if rate < min_rate or not lower_matches or not upper_matches:
                continue
            filtered_futures[symbol] = quote

        filtered_markets[exchange] = {
            **data,
            "futures": filtered_futures,
        }

    return filtered_markets


def is_opportunity_visible(opp: dict) -> bool:
    """Return whether at least one leg's exchange is visible in the output."""
    buy_name = getattr(opp["buy_exchange"], "name", "")
    sell_name = getattr(opp["sell_exchange"], "name", "")

    return bool(VIEW_RESULTS.get(buy_name, 0)) or bool(
        VIEW_RESULTS.get(sell_name, 0)
    )

def calc_spread(buy, sell):
    if buy <= 0:
        return 0.0
    return (sell - buy) / buy * 100

def make_tradingview_link(
    buy_exchange,
    sell_exchange,
    symbol,
    buy_is_spot=False,
    sell_is_spot=False
):
    buy_tv = buy_exchange.tradingview_symbol(symbol, is_spot=buy_is_spot)
    sell_tv = sell_exchange.tradingview_symbol(symbol, is_spot=sell_is_spot)

    formula = f"{sell_tv}/{buy_tv}"

    return (
        "https://www.tradingview.com/chart/?symbol="
        + formula.replace(":", "%3A").replace("/", "%2F")
    )

def find_exchange_spreads(markets):
    spreads = []

    exchanges = list(markets.keys())

    for buy_exchange in exchanges:
        for sell_exchange in exchanges:
            if buy_exchange == sell_exchange:
                continue

            buy_market = markets[buy_exchange]["futures"]
            sell_market = markets[sell_exchange]["futures"]

            common = set(buy_market) & set(sell_market)

            for symbol in common:

                buy_data = buy_market[symbol]
                sell_data = sell_market[symbol]

                spread = calc_spread(
                    buy_data["ask"],
                    sell_data["bid"]
                )

                if THRESHOLD < spread <= MAX_SPREAD:

                    spreads.append({
                        "coin": symbol,

                        "buy_exchange": buy_exchange,
                        "sell_exchange": sell_exchange,

                        "buy_market": MARKET_FUTURES,
                        "sell_market": MARKET_FUTURES,

                        "spread": spread,

                        "buy": buy_data["ask"],
                        "sell": sell_data["bid"],
                        "buy_data": buy_data,
                        "sell_data": sell_data,

                        "buy_link": buy_exchange.futures_link(symbol),
                        "sell_link": sell_exchange.futures_link(symbol),

                        "tradingview_link": make_tradingview_link(
                            buy_exchange,
                            sell_exchange,
                            symbol
                        )
                    })

    return sorted(
        [opp for opp in spreads if is_opportunity_visible(opp)],
        key=lambda x: x["spread"],
        reverse=True
    )

def find_internal_spot_perp_spreads(markets):

    spreads = []

    for exchange, data in markets.items():

        spot = data["spot"]
        futures = data["futures"]

        common = set(spot) & set(futures)

        for symbol in common:

            spot_data = spot[symbol]
            futures_data = futures[symbol]

            spread = calc_spread(
                spot_data["ask"],
                futures_data["bid"]
            )

            if THRESHOLD < spread <= MAX_SPREAD:

                spreads.append({
                    "coin": symbol,

                    "buy_exchange": exchange,
                    "sell_exchange": exchange,

                    "buy_market": MARKET_SPOT,
                    "sell_market": MARKET_FUTURES,

                    "spread": spread,

                    "buy": spot_data["ask"],
                    "sell": futures_data["bid"],
                    "buy_data": spot_data,
                    "sell_data": futures_data,

                    "buy_link": exchange.spot_link(symbol),
                    "sell_link": exchange.futures_link(symbol),

                    "tradingview_link": make_tradingview_link(
                        exchange,
                        exchange,
                        symbol,
                        buy_is_spot=True,
                        sell_is_spot=False
                    )
                })

            spread = calc_spread(
                futures_data["ask"],
                spot_data["bid"]
            )

            if THRESHOLD < spread <= MAX_SPREAD:

                spreads.append({
                    "coin": symbol,

                    "buy_exchange": exchange,
                    "sell_exchange": exchange,

                    "buy_market": MARKET_FUTURES,
                    "sell_market": MARKET_SPOT,

                    "spread": spread,

                    "buy": futures_data["ask"],
                    "sell": spot_data["bid"],
                    "buy_data": futures_data,
                    "sell_data": spot_data,

                    "buy_link": exchange.futures_link(symbol),
                    "sell_link": exchange.spot_link(symbol),

                    "tradingview_link": make_tradingview_link(
                        exchange,
                        exchange,
                        symbol,
                        buy_is_spot=False,
                        sell_is_spot=True
                    )
                })


    return sorted(
        [opp for opp in spreads if is_opportunity_visible(opp)],
        key=lambda x: x["spread"],
        reverse=True
    )

def find_external_spot_perp_spreads(markets):

    spreads = []

    exchanges = list(markets.keys())

    for buy_exchange in exchanges:

        for sell_exchange in exchanges:

            if buy_exchange == sell_exchange:
                continue

            spot = markets[buy_exchange]["spot"]
            futures = markets[sell_exchange]["futures"]

            common = set(spot) & set(futures)

            for symbol in common:

                spot_data = spot[symbol]
                futures_data = futures[symbol]

                spread = calc_spread(
                    spot_data["ask"],
                    futures_data["bid"]
                )

                if THRESHOLD < spread <= MAX_SPREAD:

                    spreads.append({
                        "coin": symbol,

                        "buy_exchange": buy_exchange,
                        "sell_exchange": sell_exchange,

                        "buy_market": MARKET_SPOT,
                        "sell_market": MARKET_FUTURES,

                        "spread": spread,

                        "buy": spot_data["ask"],
                        "sell": futures_data["bid"],
                        "buy_data": spot_data,
                        "sell_data": futures_data,

                        "buy_link": buy_exchange.spot_link(symbol),
                        "sell_link": sell_exchange.futures_link(symbol),

                        "tradingview_link": make_tradingview_link(
                            buy_exchange,
                            sell_exchange,
                            symbol,
                            buy_is_spot=True,
                            sell_is_spot=False
                        )
                    })

            futures = markets[buy_exchange]["futures"]
            spot = markets[sell_exchange]["spot"]

            common = set(futures) & set(spot)

            for symbol in common:

                futures_data = futures[symbol]
                spot_data = spot[symbol]

                spread = calc_spread(
                    futures_data["ask"],
                    spot_data["bid"]
                )

                if THRESHOLD < spread <= MAX_SPREAD:

                    spreads.append({
                        "coin": symbol,

                        "buy_exchange": buy_exchange,
                        "sell_exchange": sell_exchange,

                        "buy_market": MARKET_FUTURES,
                        "sell_market": MARKET_SPOT,

                        "spread": spread,

                        "buy": futures_data["ask"],
                        "sell": spot_data["bid"],
                        "buy_data": futures_data,
                        "sell_data": spot_data,

                        "buy_link": buy_exchange.futures_link(symbol),
                        "sell_link": sell_exchange.spot_link(symbol),

                        "tradingview_link": make_tradingview_link(
                            buy_exchange,
                            sell_exchange,
                            symbol,
                            buy_is_spot=False,
                            sell_is_spot=True
                        )
                    })


    return sorted(
        [opp for opp in spreads if is_opportunity_visible(opp)],
        key=lambda x: x["spread"],
        reverse=True
    )


def find_spot_spot_spreads(markets):
    """Find opportunities between spot markets on different exchanges."""
    spreads = []
    exchanges = list(markets.keys())

    for buy_exchange in exchanges:
        for sell_exchange in exchanges:
            if buy_exchange == sell_exchange:
                continue

            buy_market = markets[buy_exchange]["spot"]
            sell_market = markets[sell_exchange]["spot"]

            for symbol in set(buy_market) & set(sell_market):
                buy_data = buy_market[symbol]
                sell_data = sell_market[symbol]
                spread = calc_spread(buy_data["ask"], sell_data["bid"])

                if THRESHOLD < spread <= MAX_SPREAD:
                    spreads.append({
                        "coin": symbol,
                        "buy_exchange": buy_exchange,
                        "sell_exchange": sell_exchange,
                        "buy_market": MARKET_SPOT,
                        "sell_market": MARKET_SPOT,
                        "spread": spread,
                        "buy": buy_data["ask"],
                        "sell": sell_data["bid"],
                        "buy_data": buy_data,
                        "sell_data": sell_data,
                        "buy_link": buy_exchange.spot_link(symbol),
                        "sell_link": sell_exchange.spot_link(symbol),
                        # Для Spot-Spot обе котировки должны быть спотовыми.
                        "tradingview_link": make_tradingview_link(
                            buy_exchange,
                            sell_exchange,
                            symbol,
                            buy_is_spot=True,
                            sell_is_spot=True,
                        ),
                    })

    return sorted(
        [opp for opp in spreads if is_opportunity_visible(opp)],
        key=lambda x: x["spread"],
        reverse=True,
    )
