MARKET_FUTURES = "F"
MARKET_SPOT = "S"

THRESHOLD = 0.1
MAX_SPREAD = 5

# Минимальный модуль funding в процентах. 0 отключает фильтр по ставке. 0.1 = 0.1%
MIN_FUNDING_RATE = 0
# Диапазон оставшегося времени до funding.
# Варианты: "00:00 > x < 24:00" или "00:00 >= x <= 24:00".
FUNDING_TIME = "1:00 > x <= 6:00"

TOP_N = 5

# Уровни стакана для вывода накопленного notional-объёма.
# Например, (1, 2, 3, 4, 10) выведет s1, s2, s3, s4 и s10.
DEPTH_LEVELS = (1, 2)

# 0 - false; 1 - true
ENABLED_EXCHANGES = {
    "Binance": 1,
    "Bybit": 1,
    "OKX": 0,
    "MEXC": 0,
    "Bitget": 0,
    "KuCoin": 0,
    "HTX": 0,
    "Bitfinex": 0,
    "WooX": 0,
    "CoinEx": 0,
    "Deepcoin": 0,
    "Hyperliquid": 0,
    "dYdX": 0,
    "Aster": 0,
    "Paradex": 0,
    "GMX": 0,
    "Aevo": 0,
}

# Output visibility toggles: 1 = Show in results, 0 = Hide from results
VIEW_RESULTS = {
    "Binance": 1,
    "Bybit": 1,
    "OKX": 0,
    "MEXC": 0,
    "Bitget": 0,
    "KuCoin": 0,
    "HTX": 0,
    "Bitfinex": 0,
    "WooX": 0,
    "CoinEx": 0,
    "Deepcoin": 0,
    "Hyperliquid": 0,
    "dYdX": 0,
    "Aster": 0,
    "Paradex": 0,
    "GMX": 0,
    "Aevo": 0,
}

SHOW_FUTURES_FUTURES = True
SHOW_INTERNAL_SPOT_PERP = True
SHOW_EXTERNAL_SPOT_PERP = True
SHOW_SPOT_SPOT = True
