import unittest

from core.models import OrderBookSnapshot, valid_order_book
from core.symbols import canonicalize_key


class SymbolAndModelTests(unittest.TestCase):
    def test_symbol_normalization(self):
        self.assertEqual(canonicalize_key("BTCUSDT"), "BTC_USDT")
        self.assertEqual(canonicalize_key("BTC-USDT-SWAP"), "BTC_USDT")
        self.assertEqual(canonicalize_key("BTC", default_quote="USDC"), "BTC_USDC")

    def test_order_book_quantity(self):
        snapshot = OrderBookSnapshot(100.0, 101.0, 2.5, 3.0, 123)
        self.assertEqual(snapshot.max_executable_quantity, 2.5)
        self.assertEqual(snapshot.as_dict()["timestamp_ms"], 123)

    def test_invalid_books_are_rejected(self):
        base = {"bid": 100, "ask": 101, "bid_size": 1, "ask_size": 1}
        self.assertTrue(valid_order_book(base))
        for key, value in (("bid", 0), ("ask", -1), ("bid_size", 0), ("ask_size", float("nan"))):
            invalid = dict(base)
            invalid[key] = value
            self.assertFalse(valid_order_book(invalid))
        crossed = dict(base, bid=102)
        self.assertFalse(valid_order_book(crossed))


if __name__ == "__main__":
    unittest.main()
