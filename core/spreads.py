from config import (
    THRESHOLD,
    MAX_SPREAD,
    MARKET_FUTURES,
    MARKET_SPOT
)

def calc_spread(buy, sell):
    return (sell - buy) / buy * 100

def find_bybit_spot_perp_spreads(spot_prices, futures_prices):
    spreads = []

    common = set(spot_prices) & set(futures_prices)

    for coin in common:

        spot = spot_prices[coin]
        perp = futures_prices[coin]

        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:
            spreads.append({
                "coin": coin,

                "buy_market": "S",
                "sell_market": "F",

                "buy_exchange": "Bybit",
                "sell_exchange": "Bybit",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],

                "spot_link": f"https://www.bybit.com/trade/spot/{coin}",
                "futures_link": f"https://www.bybit.com/trade/usdt/{coin}",
            })

    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )

def find_mexc_spot_perp_spreads(spot_prices, futures_prices):
    spreads = []

    for coin in set(spot_prices) & set(futures_prices):

        spot = spot_prices[coin]
        perp = futures_prices[coin]

        # купить spot, продать futures
        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:
            spreads.append({
                "coin": coin,

                "buy_market": "S",
                "sell_market": "F",

                "buy_exchange": "MEXC",
                "sell_exchange": "MEXC",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],

                "spot_link": f"https://www.mexc.com/exchange/{coin}",
                "futures_link": f"https://futures.mexc.com/exchange/{coin}",

                "tradingview_link": make_mexc_spot_perp_tradingview_link(coin),
            })

    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )

def find_cross_spot_perp_spreads(
    mexc_spot_prices,
    bybit_spot_prices,
    mexc_futures_prices,
    bybit_futures_prices
):

    spreads = []

    # MEXC spot -> Bybit futures
    for coin in set(mexc_spot_prices) & set(bybit_futures_prices):

        spot = mexc_spot_prices[coin]
        perp = bybit_futures_prices[coin]

        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:

            spreads.append({
                "coin": coin,

                "buy_exchange": "MEXC",
                "sell_exchange": "Bybit",

                "buy_market": "S",
                "sell_market": "F",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],
            })


    # Bybit spot -> MEXC futures
    for coin in set(bybit_spot_prices) & set(mexc_futures_prices):

        spot = bybit_spot_prices[coin]
        perp = mexc_futures_prices[coin]

        spread = calc_spread(
            spot["ask"],
            perp["bid"]
        )

        if THRESHOLD < spread <= MAX_SPREAD:

            spreads.append({
                "coin": coin,

                "buy_exchange": "Bybit",
                "sell_exchange": "MEXC",

                "buy_market": "S",
                "sell_market": "F",

                "spread": spread,

                "buy": spot["ask"],
                "sell": perp["bid"],
            })


    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )

def find_spreads(bybit_prices, mexc_prices, bybit_inst, mexc_inst):
    spreads = []

    for coin in set(bybit_inst) & set(mexc_inst):
        bybit_sym = bybit_inst[coin]["symbol"]
        mexc_sym = mexc_inst[coin]["symbol"]

        if bybit_sym not in bybit_prices or mexc_sym not in mexc_prices:
            continue

        b, m = bybit_prices[bybit_sym], mexc_prices[mexc_sym]

        for buy_exchange, sell_exchange, buy_data, sell_data in (
            ("MEXC", "Bybit", m, b),
            ("Bybit", "MEXC", b, m),
        ):
            spread = calc_spread(buy_data["ask"], sell_data["bid"])

            if THRESHOLD < spread <= MAX_SPREAD:
                spreads.append({
                    "coin": coin,

                    "buy_exchange": buy_exchange,
                    "sell_exchange": sell_exchange,

                    "buy_market": MARKET_FUTURES,
                    "sell_market": MARKET_FUTURES,

                    "spread": spread,

                    "buy": buy_data["ask"],
                    "sell": sell_data["bid"],

                    "buy_link": make_exchange_link(
                        buy_exchange,
                        coin
                    ),

                    "sell_link": make_exchange_link(
                        sell_exchange,
                        coin
                    ),

                    "tradingview_link": make_tradingview_link(
                        buy_exchange,
                        sell_exchange,
                        coin
                    ),
                })

    return sorted(spreads, key=lambda x: x["spread"], reverse=True)

def make_exchange_link(exchange, symbol):
    if exchange == "Bybit":
        return f"https://www.bybit.com/trade/usdt/{symbol.replace('_', '')}"

    if exchange == "MEXC":
        return f"https://futures.mexc.com/exchange/{symbol}"

    return ""

def make_tradingview_link(
    buy_exchange,
    sell_exchange,
    symbol
):

    formula = (
        f"{sell_exchange.tradingview_symbol(symbol)}/"
        f"{buy_exchange.tradingview_symbol(symbol)}"
    )

    return (
        "https://www.tradingview.com/chart/?symbol="
        + formula.replace(":", "%3A").replace("/", "%2F")
    )

def make_mexc_spot_perp_tradingview_link(symbol):

    symbol_clean = symbol.replace("_", "")

    formula = (
        f"MEXC:{symbol_clean}.P/"
        f"MEXC:{symbol_clean}"
    )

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

                        "buy_market": "F",
                        "sell_market": "F",

                        "spread": spread,

                        "buy": buy_data["ask"],
                        "sell": sell_data["bid"],

                        "buy_link": make_exchange_link(
                            buy_exchange,
                            symbol
                        ),

                        "sell_link": make_exchange_link(
                            sell_exchange,
                            symbol
                        ),

                        "tradingview_link": make_tradingview_link(
                            buy_exchange,
                            sell_exchange,
                            symbol
                        )
                    })

    return sorted(
        spreads,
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

                    "buy_market": "S",
                    "sell_market": "F",

                    "spread": spread,

                    "buy": spot_data["ask"],
                    "sell": futures_data["bid"],

                    "buy_link": exchange.spot_link(symbol),
                    "sell_link": exchange.futures_link(symbol),

                    "tradingview_link": make_tradingview_link(
                        exchange,
                        exchange,
                        symbol
                    )
                })


    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )

def find_cross_spot_perp_spreads(markets):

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

                        "buy_market": "S",
                        "sell_market": "F",

                        "spread": spread,

                        "buy": spot_data["ask"],
                        "sell": futures_data["bid"],

                        "buy_link": buy_exchange.spot_link(symbol),

                        "sell_link": sell_exchange.futures_link(symbol),

                        "tradingview_link": make_tradingview_link(
                            sell_exchange,
                            buy_exchange,
                            symbol
                        )
                    })


    return sorted(
        spreads,
        key=lambda x: x["spread"],
        reverse=True
    )