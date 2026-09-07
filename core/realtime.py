"""Binance/Bybit WebSocket market-data gateway.

The gateway keeps normalized top-of-book and configurable depth levels in
memory. REST is used only for instrument discovery, funding metadata and
Binance order-book bootstrap; continuous updates arrive over WebSocket.
"""

import json
import threading
import time
from collections import defaultdict

try:
    import websocket
except ImportError:  # REST mode remains usable before dependency installation.
    websocket = None

from config import DEPTH_LEVELS, REALTIME_DEPTH_LEVELS


def _number(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class LocalBook:
    def __init__(self, max_levels):
        self.max_levels = max(1, int(max_levels))
        self.bids = {}
        self.asks = {}
        self.timestamp = None
        self.last_update_id = None
        self._seen_update = False
        self._lock = threading.Lock()

    def reset(self, bids, asks, update_id=None, timestamp=None):
        with self._lock:
            self.bids = {_number(p): _number(q) for p, q in bids if _number(q) > 0}
            self.asks = {_number(p): _number(q) for p, q in asks if _number(q) > 0}
            self.last_update_id = update_id
            self._seen_update = False
            self.timestamp = timestamp or time.time() * 1000

    def apply(self, bids, asks, update_id=None, first_update_id=None, timestamp=None):
        with self._lock:
            if (
                update_id is not None
                and self.last_update_id is not None
                and update_id <= self.last_update_id
            ):
                return False
            if (
                first_update_id is not None
                and self.last_update_id is not None
                and first_update_id > self.last_update_id + 1
                and self._seen_update
            ):
                return False
            for price, quantity in bids:
                self._apply_level(self.bids, price, quantity)
            for price, quantity in asks:
                self._apply_level(self.asks, price, quantity)
            self.last_update_id = update_id or self.last_update_id
            self._seen_update = True
            self.timestamp = timestamp or time.time() * 1000
            return True

    def update_top(self, bid_price, bid_quantity, ask_price, ask_quantity, timestamp=None):
        """Update only BBO without destroying deeper locally synchronized levels."""
        with self._lock:
            bid_price = _number(bid_price)
            ask_price = _number(ask_price)
            if bid_price <= 0 or ask_price <= 0:
                return
            if self.bids:
                self.bids.pop(max(self.bids), None)
            if self.asks:
                self.asks.pop(min(self.asks), None)
            if _number(bid_quantity) > 0:
                self.bids[bid_price] = _number(bid_quantity)
            if _number(ask_quantity) > 0:
                self.asks[ask_price] = _number(ask_quantity)
            self.timestamp = timestamp or time.time() * 1000

    @staticmethod
    def _apply_level(side, price, quantity):
        price = _number(price)
        quantity = _number(quantity)
        if price <= 0:
            return
        if quantity <= 0:
            side.pop(price, None)
        else:
            side[price] = quantity

    def snapshot(self):
        with self._lock:
            bids = sorted(self.bids.items(), reverse=True)[: self.max_levels]
            asks = sorted(self.asks.items())[: self.max_levels]
            return {
                "bids": [[p, q] for p, q in bids],
                "asks": [[p, q] for p, q in asks],
                "timestamp": self.timestamp,
            }


class RealtimeState:
    def __init__(self, depth_levels=None):
        self.depth_levels = depth_levels or max(DEPTH_LEVELS)
        self.books = {}
        self.funding = {}
        self._lock = threading.RLock()

    def book(self, exchange, market_type, symbol):
        key = (exchange, market_type, symbol)
        with self._lock:
            if key not in self.books:
                self.books[key] = LocalBook(self.depth_levels)
            return self.books[key]

    def set_funding(self, exchange, symbol, funding):
        with self._lock:
            self.funding[(exchange, symbol)] = funding

    def update_book(self, exchange, market_type, symbol, bids, asks,
                    update_id=None, first_update_id=None, timestamp=None,
                    snapshot=False):
        book = self.book(exchange, market_type, symbol)
        if snapshot:
            book.reset(bids, asks, update_id, timestamp)
            return True
        return book.apply(bids, asks, update_id, first_update_id, timestamp)

    def update_top(self, exchange, market_type, symbol, bid_price, bid_quantity,
                   ask_price, ask_quantity, timestamp=None):
        self.book(exchange, market_type, symbol).update_top(
            bid_price, bid_quantity, ask_price, ask_quantity, timestamp
        )

    def markets(self, exchange_objects):
        result = defaultdict(lambda: {"spot": {}, "futures": {}})
        with self._lock:
            for (exchange_name, market_type, symbol), book in self.books.items():
                data = book.snapshot()
                if not data["bids"] or not data["asks"]:
                    continue
                bids, asks = data["bids"], data["asks"]
                funding = self.funding.get((exchange_name, symbol))
                result[exchange_objects[exchange_name]][market_type][symbol] = {
                    "bid": bids[0][0],
                    "ask": asks[0][0],
                    "bid_size": bids[0][1],
                    "ask_size": asks[0][1],
                    "depth": {"bids": bids, "asks": asks},
                    "funding": funding,
                    "timestamp": data["timestamp"],
                }
        return dict(result)


class BinanceWebSocketAdapter:
    name = "Binance"
    SPOT_URL = "wss://data-stream.binance.com/stream"
    FUTURES_URL = "wss://fstream.binance.com/stream"
    STREAMS_PER_CONNECTION = 300

    def __init__(self, state, rest_exchange, symbols):
        self.state = state
        self.rest = rest_exchange
        self.symbols = symbols
        self._threads = []
        self._resyncing = set()
        self._resync_lock = threading.Lock()

    def _schedule_resync(self, symbol, market_type):
        key = (market_type, symbol)
        with self._resync_lock:
            if key in self._resyncing:
                return
            self._resyncing.add(key)

        def worker():
            try:
                depth = self.rest.get_orderbook_depth(
                    symbol, market_type, limit=REALTIME_DEPTH_LEVELS
                )
                self.state.update_book(
                    self.name, market_type, symbol,
                    depth.get("bids", []), depth.get("asks", []),
                    update_id=depth.get("last_update_id"),
                    snapshot=True,
                )
            except Exception as error:
                print(f"Binance book resync {symbol}: {error}")
            finally:
                with self._resync_lock:
                    self._resyncing.discard(key)

        threading.Thread(
            target=worker,
            daemon=True,
            name=f"binance-resync-{market_type}-{symbol}",
        ).start()

    def start(self):
        if websocket is None:
            raise RuntimeError(
                "Для REALTIME_ENABLED установите зависимость websocket-client"
            )
        for market_type, url in (("spot", self.SPOT_URL), ("futures", self.FUTURES_URL)):
            symbols = sorted(self.symbols.get(market_type, set()))
            if not symbols:
                continue
            streams = []
            for symbol in symbols:
                lower = symbol.lower()
                streams.extend([f"{lower}@depth@100ms", f"{lower}@bookTicker"])
                if market_type == "futures":
                    streams.append(f"{lower}@markPrice@1s")
            # Keep connections well below the stream limit. Subscriptions are
            # sent as frames after the short handshake, avoiding HTTP 414.
            for offset in range(0, len(streams), self.STREAMS_PER_CONNECTION):
                thread = threading.Thread(
                    target=self._run,
                    args=(url, streams[offset:offset + self.STREAMS_PER_CONNECTION], market_type),
                    daemon=True,
                    name=f"binance-{market_type}-ws-{offset}",
                )
                thread.start()
                self._threads.append(thread)
                time.sleep(0.1)

    def _run(self, url, streams, market_type):
        endpoint = url.replace("/stream", "/ws")

        def on_open(ws):
            ws.send(json.dumps({
                "method": "SUBSCRIBE",
                "params": streams,
                "id": int(time.time() * 1000) % 2_000_000_000,
            }))

        def on_message(_, raw):
            try:
                payload = json.loads(raw)
                data = payload.get("data", payload)
                event = data.get("e")
                symbol = data.get("s")
                if not symbol:
                    return
                timestamp = data.get("E")
                if event == "depthUpdate":
                    accepted = self.state.update_book(
                        self.name, market_type, symbol,
                        data.get("b", []), data.get("a", []),
                        update_id=data.get("u"),
                        first_update_id=data.get("U"),
                        timestamp=timestamp,
                    )
                    if not accepted:
                        self._schedule_resync(symbol, market_type)
                elif event == "markPriceUpdate":
                    previous = self.state.funding.get((self.name, symbol), {})
                    self.state.set_funding(self.name, symbol, {
                        "rate": _number(data.get("r")),
                        "next_time": int(_number(data.get("T")) or 0),
                        "interval_hours": previous.get("interval_hours", 8.0),
                    })
                elif event == "bookTicker" or (
                    event is None
                    and {"s", "b", "B", "a", "A"}.issubset(data)
                ):
                    self.state.update_top(
                        self.name, market_type, symbol,
                        data.get("b"), data.get("B"),
                        data.get("a"), data.get("A"), timestamp,
                    )
            except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                return

        def on_error(_, error):
            print(f"Binance {market_type} WebSocket: {error}")

        def on_close(_, code, message):
            print(f"Binance {market_type} WebSocket closed: {code} {message}")

        while True:
            try:
                ws = websocket.WebSocketApp(
                    endpoint, on_open=on_open, on_message=on_message,
                    on_error=on_error, on_close=on_close,
                )
                ws.run_forever(ping_interval=20, ping_timeout=10)
            except Exception as error:
                print(f"Binance {market_type} WebSocket reconnect: {error}")
            time.sleep(2)


class BybitWebSocketAdapter:
    name = "Bybit"
    SPOT_URL = "wss://stream.bybit.com/v5/public/spot"
    FUTURES_URL = "wss://stream.bybit.com/v5/public/linear"
    TOPICS_PER_CONNECTION = 100
    SPOT_TOPICS_PER_REQUEST = 10

    def __init__(self, state, symbols):
        self.state = state
        self.symbols = symbols
        self._threads = []

    def start(self):
        if websocket is None:
            raise RuntimeError(
                "Для REALTIME_ENABLED установите зависимость websocket-client"
            )
        for market_type, url in (("spot", self.SPOT_URL), ("futures", self.FUTURES_URL)):
            symbols = sorted(self.symbols.get(market_type, set()))
            if not symbols:
                continue
            topics = []
            depth = max(1, int(REALTIME_DEPTH_LEVELS))
            for symbol in symbols:
                topics.append(f"orderbook.{depth}.{symbol}")
                if market_type == "futures":
                    topics.append(f"tickers.{symbol}")
            for offset in range(0, len(topics), self.TOPICS_PER_CONNECTION):
                thread = threading.Thread(
                    target=self._run,
                    args=(url, market_type, topics[offset:offset + self.TOPICS_PER_CONNECTION]),
                    daemon=True,
                    name=f"bybit-{market_type}-ws-{offset}",
                )
                thread.start()
                self._threads.append(thread)
                time.sleep(0.1)

    def _run(self, url, market_type, topics):

        def on_open(ws):
            batch_size = (
                self.SPOT_TOPICS_PER_REQUEST
                if market_type == "spot"
                else self.TOPICS_PER_CONNECTION
            )
            for i in range(0, len(topics), batch_size):
                ws.send(json.dumps({"op": "subscribe", "args": topics[i:i + batch_size]}))
            def ping_loop():
                while ws.keep_running:
                    time.sleep(20)
                    try:
                        ws.send(json.dumps({"op": "ping"}))
                    except Exception:
                        break
            threading.Thread(target=ping_loop, daemon=True).start()

        def on_message(ws, raw):
            try:
                payload = json.loads(raw)
                if payload.get("success") is False or payload.get("retCode", 0) not in (0, None):
                    print(f"Bybit {market_type} WebSocket subscription error: {payload}")
                    return
                topic = payload.get("topic", "")
                data = payload.get("data") or {}
                if topic.startswith("orderbook."):
                    symbol = data.get("s")
                    if not symbol:
                        return
                    self.state.update_book(
                        self.name, market_type, symbol,
                        data.get("b", []), data.get("a", []),
                        update_id=data.get("u"), timestamp=payload.get("ts"),
                        snapshot=payload.get("type") == "snapshot",
                    )
                elif topic.startswith("tickers."):
                    symbol = data.get("symbol")
                    if symbol:
                        self.state.set_funding(self.name, symbol, {
                            "rate": _number(data.get("fundingRate")),
                            "next_time": int(_number(data.get("nextFundingTime")) or 0),
                            "interval_hours": _number(data.get("fundingIntervalHour"), 8.0),
                        })
            except (ValueError, TypeError, KeyError, json.JSONDecodeError):
                return

        def on_error(_, error):
            print(f"Bybit {market_type} WebSocket: {error}")

        def on_close(_, code, message):
            print(f"Bybit {market_type} WebSocket closed: {code} {message}")

        while True:
            try:
                ws = websocket.WebSocketApp(
                    url, on_open=on_open, on_message=on_message,
                    on_error=on_error, on_close=on_close,
                )
                ws.run_forever(ping_interval=20, ping_timeout=10)
            except Exception as error:
                print(f"Bybit {market_type} WebSocket reconnect: {error}")
            time.sleep(2)


class RealtimeGateway:
    def __init__(self, markets, max_symbols=0):
        self.initial_markets = markets
        self.state = RealtimeState()
        self.adapters = []
        self.exchange_objects = {exchange.name: exchange for exchange in markets}
        self.max_symbols = max_symbols

    def _symbols(self, exchange_name, market_type):
        exchange = self.exchange_objects[exchange_name]
        available = set(self.initial_markets.get(exchange, {}).get(market_type, {}))
        if self.max_symbols > 0:
            return set(sorted(available)[: self.max_symbols])
        return available

    def start(self):
        for exchange_name, exchange in self.exchange_objects.items():
            if exchange_name == "Binance":
                symbols = {
                    "spot": self._symbols(exchange_name, "spot"),
                    "futures": self._symbols(exchange_name, "futures"),
                }
                adapter = BinanceWebSocketAdapter(self.state, exchange, symbols)
            elif exchange_name == "Bybit":
                symbols = {
                    "spot": self._symbols(exchange_name, "spot"),
                    "futures": self._symbols(exchange_name, "futures"),
                }
                adapter = BybitWebSocketAdapter(self.state, symbols)
            else:
                continue
            # initial_markets keys are Exchange objects — use exchange object, not name string
            for market_type in ("spot", "futures"):
                for symbol, quote in self.initial_markets.get(exchange, {}).get(
                    market_type, {}
                ).items():
                    if symbol not in symbols[market_type]:
                        continue
                    if quote.get("funding"):
                        self.state.set_funding(
                            exchange_name, symbol, quote["funding"]
                        )
                    # Seed initial BBO from bootstrap so books are immediately usable
                    # before the first WebSocket packet arrives, without firing hundreds of REST calls.
                    if quote.get("bid") and quote.get("ask"):
                        self.state.update_top(
                            exchange_name, market_type, symbol,
                            quote["bid"], quote.get("bid_size", 0),
                            quote["ask"], quote.get("ask_size", 0),
                        )
            self.adapters.append(adapter)
            adapter.start()

    def snapshot(self):
        return self.state.markets(self.exchange_objects)
