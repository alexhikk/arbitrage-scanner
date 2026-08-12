from exchanges.cex.bybit import Bybit
from exchanges.cex.mexc import Mexc
from exchanges.cex.binance import Binance
from exchanges.cex.okx import OKX

EXCHANGES = [
    Bybit(),
    Mexc(),
    Binance(),
    OKX()
]
