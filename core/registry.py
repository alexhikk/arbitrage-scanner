from exchanges.cex.bybit import Bybit
from exchanges.cex.mexc import Mexc
from exchanges.cex.binance import Binance
from exchanges.cex.okx import OKX
from exchanges.cex.bitget import Bitget
from exchanges.cex.kucoin import KuCoin
from exchanges.cex.htx import HTX
from exchanges.cex.bitfinex import Bitfinex
from exchanges.cex.woox import WooX

EXCHANGES = [
    Bybit(),
    Mexc(),
    Binance(),
    OKX(),
    Bitget(),
    KuCoin(),
    HTX(),
    Bitfinex(),
    WooX()
]
