from exchanges.cex.bybit import Bybit
from exchanges.cex.mexc import Mexc


EXCHANGES = [
    Bybit(),
    Mexc()
]