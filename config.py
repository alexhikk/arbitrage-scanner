MARKET_FUTURES = "F"
MARKET_SPOT = "S"

THRESHOLD = 0.1
MAX_SPREAD = 10
# Keep the previous scanner visibility level while still accounting for fees.
# Opportunities below this net value remain hidden as unprofitable.
MIN_NET_SPREAD = 0

# Assumed taker fees, expressed in percentage points. Replace with the
# account's actual fee tier before using net spread for trading decisions.
BYBIT_SPOT_TAKER_FEE = 0.100
BYBIT_PERP_TAKER_FEE = 0.055
BINANCE_SPOT_TAKER_FEE = 0.100
BINANCE_PERP_TAKER_FEE = 0.050

TAKER_FEES_PCT = {
    "Bybit": {"S": BYBIT_SPOT_TAKER_FEE, "F": BYBIT_PERP_TAKER_FEE},
    "Binance": {"S": BINANCE_SPOT_TAKER_FEE, "F": BINANCE_PERP_TAKER_FEE},
}

TOP_N = 7
POLL_INTERVAL = 10.0
CONTINUOUS_MODE = False
# REST snapshots are loaded in parallel, but each exchange rate limiter may
# serialize several calls during the initial batch. Tighten this for faster
# polling or WebSocket mode when the deployment can provide fresher data.
MAX_DATA_AGE_MS = 30000
# REST requests are rate-limited independently per exchange. Allow the two
# legs to arrive within the same polling window without hiding valid pairs.
MAX_CROSS_LEG_SKEW_MS = 30000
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
    "ApeX": 0, # — not working correctly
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
    "ApeX": 0, # — not working correctly
}

SHOW_FUTURES_FUTURES = True
SHOW_SPOT_SPOT = True
SHOW_INTERNAL_SPOT_PERP = True
SHOW_CROSS_SPOT_PERP = True

# Isolated quote-currency scanning pools.
SCAN_USDT_USDT = 1
SCAN_USDC_USDC = 1
SCAN_USDT_USDC_CROSS = 1
