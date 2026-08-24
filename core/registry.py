from exchanges.cex.bybit import Bybit
from exchanges.cex.mexc import Mexc
from exchanges.cex.binance import Binance
from exchanges.cex.okx import OKX
from exchanges.cex.bitget import Bitget
from exchanges.cex.kucoin import KuCoin
from exchanges.cex.htx import HTX
from exchanges.cex.bitfinex import Bitfinex
from exchanges.cex.woox import WooX
from exchanges.cex.coinex import CoinEx
from exchanges.cex.deepcoin import Deepcoin
from exchanges.dex.hyperliquid import Hyperliquid
from exchanges.dex.dydx import dYdX
from exchanges.dex.aster import Aster
from exchanges.dex.paradex import Paradex
from exchanges.dex.gmx import GMX
from exchanges.dex.aevo import Aevo
from exchanges.dex.apex import ApeX

EXCHANGES = [
    Bybit(),
    Mexc(),
    Binance(),
    OKX(),
    Bitget(),
    KuCoin(),
    HTX(),
    Bitfinex(),
    WooX(),
    CoinEx(),
    Deepcoin(),
    Hyperliquid(),
    dYdX(),
    Aster(),
    Paradex(),
    GMX(),
    Aevo(),
    ApeX(),
]
