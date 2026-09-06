# Fees for spot and futures trading on different exchanges. 
# 0.1 fees = 0.1% of the trade value. For example, a trade of $1000 with a 0.1 fee would cost $1 in fees.

SPOT_MAKER_FEE = {
    "Binance": 0.1,
    "Bybit": 0.1,
}

SPOT_TAKER_FEE = {
    "Binance": 0.1,
    "Bybit": 0.1,
}

FUTURES_USD_M_MAKER_FEE = {
    "Binance": 0.020,
    "Bybit": 0.020,
}

FUTURES_USD_M_TAKER_FEE = {
    "Binance": 0.050,
    "Bybit": 0.055,
}