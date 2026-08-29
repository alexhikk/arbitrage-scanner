
# SYSTEM ARCHITECTURE DOSSIER (v2.0 Updated)

## 1. Tech Stack & Environment

* **Runtime Environment**: Python 3.x (Synchronous multi-threaded execution model).
* **Core External Dependencies**:
  * `requests` (version `>=2.31.0`): HTTP REST client library for exchange REST API endpoints.
* **Standard Library Components**:
  * `concurrent.futures.ThreadPoolExecutor`: Parallel network fetching across exchanges and market types.
  * `threading.Lock`: Thread synchronization for API request rate limiters.
  * `abc.ABC`, `abc.abstractmethod`: Abstract base class definition for exchange adapters.
  * `time`: Rate limiting delays and request retry intervals.
* **Concurrency & Network Model**:
  * Multithreaded I/O concurrency via `ThreadPoolExecutor`.
  * Synchronous HTTP request execution per worker thread.
  * Rate-limiting synchronization via `RateLimiter` class per exchange.
* **Exchange Integration Targets (12 Total)**:
  * **CEX (11)**: Bybit, MEXC, Binance, OKX, Bitget, KuCoin, HTX (Huobi), Bitfinex, WOO X, CoinEx, Deepcoin.
  * **DEX (1)**: Hyperliquid (Layer 1 Orderbook Perpetual & Spot DEX).

---

## 2. Annotated Repository Map (Directory Tree)

```text
scanner_arbitrage_new/
├── .gitignore               # Git version control ignore rules.
├── config.py                # Global thresholds, strategy toggles, ENABLED_EXCHANGES, VIEW_RESULTS.
├── main.py                  # Main project entrypoint delegating directly to scanner.main().
├── scanner.py               # Orchestration pipeline executing data fetching & displaying top opportunities.
├── rate_limiter.py          # Thread-safe rate limiter implementation enforcing inter-request delays.
├── requirements.txt         # Project dependency manifest (requests>=2.31.0).
├── _verify_perp_spot.py     # Independent assertion test script for spread calculations & URL formats.
├── core/                    # Core scanner library modules.
│   ├── __init__.py          # Core package initializer.
│   ├── exchange.py          # Abstract Base Class (Exchange) declaring mandatory adapter interface.
│   ├── loader.py            # Multithreaded market data fetcher dispatching tasks via ThreadPoolExecutor.
│   ├── registry.py          # Central registry array instantiating active exchange adapter instances.
│   └── spreads.py           # Mathematical spread engine and candidate generators for all strategies.
└── exchanges/               # Exchange adapter implementations directory.
    ├── __init__.py          # Exchanges package initializer.
    ├── cex/                 # Centralized Exchange adapters.
    │   ├── __init__.py
    │   ├── bybit.py         # Bybit adapter (Spot & Linear Futures).
    │   ├── mexc.py          # MEXC adapter (Spot & Contract v1).
    │   ├── binance.py       # Binance adapter (Spot api/v3 & FAPI v1).
    │   ├── okx.py           # OKX adapter (Spot & SWAP v5 API).
    │   ├── bitget.py        # Bitget adapter (Spot & Mix v2 API).
    │   ├── kucoin.py        # KuCoin adapter (Spot & Futures API with XBT asset translation).
    │   ├── htx.py           # HTX / Huobi adapter (Spot & Linear Swap HBDM API).
    │   ├── bitfinex.py      # Bitfinex adapter (Spot & F0:UST0 Perpetuals REST v2).
    │   ├── woox.py          # WOO X adapter (Spot & Futures v1 API with Cloudflare WAF headers).
    │   ├── coinex.py        # CoinEx adapter (Spot & Futures v1/v2 API).
    │   └── deepcoin.py      # Deepcoin adapter (Spot & SWAP Market API).
    └── dex/                 # Decentralized Exchange adapters.
        ├── __init__.py
        └── hyperliquid.py   # Hyperliquid L1 Orderbook DEX adapter (Spot & MetaAndAssetCtxs Perpetuals).
```

---

## 3. Configuration & Settings Schema (`config.py`)

```python
MARKET_FUTURES = "F"
MARKET_SPOT = "S"

THRESHOLD = 0.5
MAX_SPREAD = 10.0

TOP_N = 5

# Active Exchanges fetching market data
ENABLED_EXCHANGES = [
    "Bybit",
    "MEXC",
    "Binance",
    "OKX",
    "Bitget",
    "KuCoin",
    "HTX",
    "Bitfinex",
    "WooX",
    "CoinEx",
    "Deepcoin",
    "Hyperliquid",
]

# Output Visibility Filters: 1 = Show in results, 0 = Hide from results
VIEW_RESULTS = {
    "Bybit": 1,
    "MEXC": 1,
    "Binance": 1,
    "OKX": 1,
    "Bitget": 1,
    "KuCoin": 1,
    "HTX": 1,
    "Bitfinex": 1,
    "WooX": 1,
    "CoinEx": 1,
    "Deepcoin": 1,
    "Hyperliquid": 1,
}

SHOW_FUTURES_FUTURES = True
SHOW_INTERNAL_SPOT_PERP = True
SHOW_EXTERNAL_SPOT_PERP = True
SHOW_SPOT_SPOT = True
```

---

## 4. Core Abstractions & Interface Contracts

### Base Exchange Class (`Exchange`)

Defined in [`core/exchange.py`](file:///c:/Users/Kets3ro/OneDrive/Desktop/scanner_arbitrage_new/core/exchange.py):

```python
from abc import ABC, abstractmethod

class Exchange(ABC):
    name = None

    @abstractmethod
    def get_orderbooks(self) -> dict[str, dict[str, float]]:
        """Fetch perpetual/futures top-of-book quotes.
        Returns dict: { "BTCUSDT": { "bid": float, "ask": float, "bid_size": float, "ask_size": float } }
        """
        pass

    @abstractmethod
    def get_spot_orderbooks(self) -> dict[str, dict[str, float]]:
        """Fetch spot top-of-book quotes.
        Returns dict: { "BTCUSDT": { "bid": float, "ask": float, "bid_size": float, "ask_size": float } }
        """
        pass

    @abstractmethod
    def get_instruments(self) -> dict[str, dict[str, str]]:
        """Fetch exchange instrument specifications and base assets."""
        pass

    @abstractmethod
    def futures_link(self, symbol: str) -> str:
        """Generate direct web URL for trading the perpetual/futures market for the symbol."""
        pass

    @abstractmethod
    def spot_link(self, symbol: str) -> str:
        """Generate direct web URL for trading the spot market for the symbol."""
        pass

    @abstractmethod
    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        """Format TradingView ticker symbol string (e.g. 'BINANCE:BTCUSDT.P')."""
        pass
```

---

## 5. Exchange Normalization Matrix

| Exchange | Type | Raw Spot Symbol Format | Raw Futures Symbol Format | Normalized Internal Key | TradingView Ticker Format |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Bybit** | CEX | `BTCUSDT` | `BTCUSDT` | `BTCUSDT` | `BYBIT:BTCUSDT.P` |
| **MEXC** | CEX | `BTCUSDT` | `BTC_USDT` | `BTCUSDT` | `MEXC:BTCUSDT.P` |
| **Binance** | CEX | `BTCUSDT` | `BTCUSDT` | `BTCUSDT` | `BINANCE:BTCUSDT.P` |
| **OKX** | CEX | `BTC-USDT` | `BTC-USDT-SWAP` | `BTCUSDT` | `OKX:BTCUSDT.P` |
| **Bitget** | CEX | `BTCUSDT` | `BTCUSDT` | `BTCUSDT` | `BITGET:BTCUSDT.P` |
| **KuCoin** | CEX | `BTC-USDT` | `XBTUSDTM` | `BTCUSDT` (`XBT`$\rightarrow$`BTC`) | `KUCOIN:BTCUSDT.P` |
| **HTX** | CEX | `btcusdt` | `BTC-USDT` | `BTCUSDT` | `HTX:BTCUSDT.P` |
| **Bitfinex** | CEX | `tBTCUST` / `tLINK:UST` | `tBTCF0:UST0` | `BTCUSDT` (`UST`$\rightarrow$`USDT`) | `BITFINEX:BTCUSDT.P` |
| **WOO X** | CEX | `SPOT_BTC_USDT` | `PERP_BTC_USDT` | `BTCUSDT` | `WOONETWORK:BTCUSDT.P` |
| **CoinEx** | CEX | `BTCUSDT` | `BTCUSDT` | `BTCUSDT` | `COINEX:BTCUSDT.P` |
| **Deepcoin** | CEX | `BTC-USDT` | `BTC-USDT` | `BTCUSDT` | `DEEPCOIN:BTCUSDT.P` |
| **Hyperliquid**| DEX | `BTC/USDC` | `BTC` | `BTCUSDT` (`USDC`$\rightarrow$`USDT`) | `HYPERLIQUID:BTCUSDC.P` |

---

## 6. Mathematical Spread & Link Model

$$\text{Spread \%} = \frac{\text{Bid}_{\text{SELL}} - \text{Ask}_{\text{BUY}}}{\text{Ask}_{\text{BUY}}} \times 100\%$$

* **TradingView Formula**: Ratio chart formula generated as `SELL_EXCHANGE_TV / BUY_EXCHANGE_TV` (e.g. `BINANCE:BTCUSDT.P / BYBIT:BTCUSDT`).
* **Filtering Chain**:
  1. $THRESHOLD < \text{Spread} \le MAX\_SPREAD$
  2. `is_opportunity_visible(opp)` check against `VIEW_RESULTS` configuration.
  3. Descending sort by spread $\rightarrow$ Cap output at `TOP_N`.
