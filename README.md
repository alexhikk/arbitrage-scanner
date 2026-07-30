# Scanner Arbitrage

A cryptocurrency arbitrage scanner that compares futures prices between Bybit and MEXC to identify profitable spread opportunities.

## Features

- Fetches orderbook data (best bid/ask) from Bybit and MEXC futures markets
- Identifies arbitrage opportunities where the spread exceeds a configurable threshold
- Displays top opportunities sorted by spread percentage
- Includes direct trading links and TradingView chart links for each opportunity

## Project Structure

```
scanner_arbitrage_new/
├── main.py            # Main scanner logic and arbitrage detection
├── bybit.py           # Bybit API integration
├── mexc.py            # MEXC API integration
├── rate_limiter.py    # Thread-safe rate limiter (3s interval)
├── requirements.txt   # Python dependencies
├── .gitignore
└── README.md
```

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Run the scanner:

```bash
python main.py
```

## Configuration

Key parameters in `main.py`:

| Parameter   | Description                                  | Default |
|-------------|----------------------------------------------|---------|
| `THRESHOLD` | Minimum spread percentage to consider        | 1       |
| `MAX_SPREAD`| Maximum spread percentage (filters outliers) | 20      |
| `TOP_N`     | Number of top opportunities to display       | 30      |

## Rate Limiting

The scanner enforces a **3-second interval** between API requests to each exchange to avoid overloading their servers. This is implemented via a thread-safe `RateLimiter` (`rate_limiter.py`) that coordinates across concurrent threads.
