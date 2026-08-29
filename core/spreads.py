from config import (
    THRESHOLD,
    MAX_SPREAD,
    MARKET_FUTURES,
    MARKET_SPOT,
    VIEW_RESULTS,
)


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
