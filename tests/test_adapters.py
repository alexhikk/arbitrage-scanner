import unittest
from unittest.mock import Mock, patch

from core.loader import _canonicalize_books
from exchanges.cex.bybit import Bybit, _get
from exchanges.cex.binance import Binance


class AdapterTests(unittest.TestCase):
    def test_bybit_stock_instrument_is_tradfi(self):
        key, record = Bybit._instrument_record(
            {
                "symbol": "ONUSDT",
                "baseCoin": "ON",
                "quoteCoin": "USDT",
                "status": "Trading",
                "contractType": "LinearPerpetual",
                "symbolType": "stock",
                "priceScale": "2",
                "priceFilter": {"tickSize": "0.01"},
                "lotSizeFilter": {"qtyStep": "0.01", "minOrderQty": "0.01"},
            },
            "perpetual",
        )
        self.assertEqual(key, "ON_USDT")
        self.assertTrue(record["identity"]["is_supported"])
        self.assertEqual(record["identity"]["product_category"], "tradfi_perpetual")

    def test_bybit_crypto_instrument_is_supported(self):
        _, record = Bybit._instrument_record(
            {
                "symbol": "BTCUSDT",
                "baseCoin": "BTC",
                "quoteCoin": "USDT",
                "status": "Trading",
                "contractType": "LinearPerpetual",
                "symbolType": "",
                "priceScale": "2",
                "priceFilter": {"tickSize": "0.1"},
                "lotSizeFilter": {"qtyStep": "0.001", "minOrderQty": "0.001"},
            },
            "perpetual",
        )
        self.assertTrue(record["identity"]["is_supported"])

    def test_bybit_commodity_is_tradfi(self):
        _, record = Bybit._instrument_record(
            {
                "symbol": "XAUUSDT",
                "baseCoin": "XAU",
                "quoteCoin": "USDT",
                "status": "Trading",
                "contractType": "LinearPerpetual",
                "symbolType": "commodity",
            },
            "perpetual",
        )
        self.assertTrue(record["identity"]["is_supported"])
        self.assertEqual(record["identity"]["product_category"], "tradfi_perpetual")

    def test_binance_tradfi_contract_is_tradfi(self):
        record = Binance._record(
            {
                "symbol": "XAUUSDT",
                "baseAsset": "XAU",
                "quoteAsset": "USDT",
                "status": "TRADING",
                "contractType": "TRADIFI_PERPETUAL",
                "underlyingType": "COMMODITY",
                "filters": [],
            },
            "perpetual",
        )
        self.assertEqual(record["identity"]["product_category"], "tradfi_perpetual")

    def test_loader_rejects_invalid_books_and_adds_received_timestamp(self):
        exchange = Mock(name="Bybit")
        exchange.name = "Bybit"
        data = {
            "BTCUSDT": {"bid": 100, "ask": 101, "bid_size": 1, "ask_size": 1},
            "BADUSDT": {"bid": 0, "ask": 101, "bid_size": 1, "ask_size": 1},
        }
        result = _canonicalize_books(exchange, "get_orderbooks", data)
        self.assertIn("BTC_USDT", result)
        self.assertNotIn("BAD_USDT", result)
        self.assertIn("received_timestamp_ms", result["BTC_USDT"])

    @patch("exchanges.cex.bybit.time.sleep")
    @patch("exchanges.cex.bybit._rate_limiter.wait")
    @patch("exchanges.cex.bybit.requests.get")
    def test_bybit_nonzero_retcode_raises(self, get, wait, sleep):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"retCode": 10001, "retMsg": "Not supported symbols"}
        get.return_value = response
        with self.assertRaises(RuntimeError):
            _get("tickers", symbol="BADUSDT")
        self.assertEqual(get.call_count, 3)


if __name__ == "__main__":
    unittest.main()
