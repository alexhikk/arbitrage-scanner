"""Small SQLite persistence layer for the real-time market-data gateway."""

import json
import sqlite3
import threading
import time


class SQLiteStore:
    """Persist the latest normalized state and scanner opportunities.

    SQLite is intentionally used as a compact local store. The scanner writes
    batches from one thread; paper-trading code can read the same file while
    WAL mode is enabled.
    """

    def __init__(self, path):
        self.path = path
        self._lock = threading.Lock()
        self._connection = sqlite3.connect(
            path, timeout=10, check_same_thread=False
        )
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=NORMAL")
        self._connection.execute("PRAGMA busy_timeout=10000")
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS market_state (
                exchange TEXT NOT NULL,
                market_type TEXT NOT NULL,
                symbol TEXT NOT NULL,
                timestamp_exchange REAL,
                timestamp_local REAL NOT NULL,
                bid REAL NOT NULL,
                ask REAL NOT NULL,
                bid_size REAL NOT NULL,
                ask_size REAL NOT NULL,
                funding_rate REAL,
                next_funding_time REAL,
                funding_interval_hours REAL,
                depth_json TEXT NOT NULL,
                PRIMARY KEY (exchange, market_type, symbol)
            );
            CREATE INDEX IF NOT EXISTS idx_market_state_symbol_time
                ON market_state(symbol, timestamp_local);
            CREATE TABLE IF NOT EXISTS opportunities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp_local REAL NOT NULL,
                category TEXT NOT NULL,
                symbol TEXT NOT NULL,
                buy_exchange TEXT NOT NULL,
                sell_exchange TEXT NOT NULL,
                spread REAL NOT NULL,
                payload_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_opportunities_lookup
                ON opportunities(timestamp_local, category, symbol);
            """
        )
        self._connection.commit()

    def save_markets(self, markets):
        now = time.time()
        rows = []
        for exchange, categories in markets.items():
            for market_type, quotes in categories.items():
                if market_type not in ("spot", "futures"):
                    continue
                for symbol, quote in quotes.items():
                    if not quote.get("bid") or not quote.get("ask"):
                        continue
                    funding = quote.get("funding") or {}
                    rows.append(
                        (
                            exchange.name,
                            market_type,
                            symbol,
                            quote.get("timestamp"),
                            now,
                            float(quote["bid"]),
                            float(quote["ask"]),
                            float(quote.get("bid_size", 0) or 0),
                            float(quote.get("ask_size", 0) or 0),
                            funding.get("rate"),
                            funding.get("next_time"),
                            funding.get("interval_hours"),
                            json.dumps(quote.get("depth", {}), separators=(",", ":")),
                        )
                    )
        if not rows:
            return
        with self._lock:
            self._connection.executemany(
                """
                INSERT INTO market_state VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(exchange, market_type, symbol) DO UPDATE SET
                    timestamp_exchange=excluded.timestamp_exchange,
                    timestamp_local=excluded.timestamp_local,
                    bid=excluded.bid, ask=excluded.ask,
                    bid_size=excluded.bid_size, ask_size=excluded.ask_size,
                    funding_rate=excluded.funding_rate,
                    next_funding_time=excluded.next_funding_time,
                    funding_interval_hours=excluded.funding_interval_hours,
                    depth_json=excluded.depth_json
                """,
                rows,
            )
            self._connection.commit()

    def save_opportunities(self, blocks):
        now = time.time()
        rows = []
        for category, items in blocks:
            for item in items:
                rows.append(
                    (
                        now,
                        category,
                        item["coin"],
                        item["buy_exchange"].name,
                        item["sell_exchange"].name,
                        float(item["spread"]),
                        json.dumps(
                            {
                                "buy_market": item["buy_market"],
                                "sell_market": item["sell_market"],
                                "buy": item.get("buy"),
                                "sell": item.get("sell"),
                                "buy_link": item.get("buy_link"),
                                "sell_link": item.get("sell_link"),
                            },
                            separators=(",", ":"),
                        ),
                    )
                )
        if not rows:
            return
        with self._lock:
            self._connection.executemany(
                """
                INSERT INTO opportunities
                (timestamp_local, category, symbol, buy_exchange,
                 sell_exchange, spread, payload_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            self._connection.commit()

    def latest_market_state(self, exchange=None, market_type=None, symbol=None):
        """Return the latest normalized rows for a paper-trading reader."""
        clauses = []
        values = []
        for name, value in (
            ("exchange", exchange),
            ("market_type", market_type),
            ("symbol", symbol),
        ):
            if value is not None:
                clauses.append(f"{name} = ?")
                values.append(value)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self._lock:
            rows = self._connection.execute(
                f"SELECT * FROM market_state {where} ORDER BY exchange, market_type, symbol",
                values,
            ).fetchall()
        return rows

    def recent_opportunities(self, limit=100):
        with self._lock:
            return self._connection.execute(
                """
                SELECT timestamp_local, category, symbol, buy_exchange,
                       sell_exchange, spread, payload_json
                FROM opportunities
                ORDER BY id DESC LIMIT ?
                """,
                (max(1, int(limit)),),
            ).fetchall()

    def close(self):
        with self._lock:
            self._connection.close()
