import unittest

from core.spreads import (
    calculate_net_spread,
    find_cross_spot_perp_spreads,
    find_exchange_spreads,
    find_spot_spot_spreads,
    is_snapshot_fresh,
)


class FakeExchange:
    def __init__(self, name):
        self.name = name

    def futures_link(self, symbol):
        return f"futures:{self.name}:{symbol}"

    def spot_link(self, symbol):
        return f"spot:{self.name}:{symbol}"

    def tradingview_symbol(self, symbol, is_spot=False):
        suffix = "" if is_spot else ".P"
        return f"{self.name}:{symbol}{suffix}"


def books(exchange_a, exchange_b):
    return {
        exchange_a: {"futures": {}, "spot": {
            "BTC_USDT": {"bid": 99.0, "ask": 100.0, "bid_size": 2.0, "ask_size": 3.0}
        }},
        exchange_b: {"futures": {}, "spot": {
            "BTC_USDT": {"bid": 101.0, "ask": 102.0, "bid_size": 4.0, "ask_size": 5.0}
        }},
    }


class SpreadTests(unittest.TestCase):
    def test_net_spread_uses_executable_prices_and_fees(self):
        gross, fees, net = calculate_net_spread(100.0, 101.0, 0.1, 0.1)
        self.assertAlmostEqual(gross, 1.0)
        self.assertAlmostEqual(fees, 0.2)
        self.assertAlmostEqual(net, 0.8)

    def test_spot_spot_uses_ask_bid_and_liquidity(self):
        buy = FakeExchange("Bybit")
        sell = FakeExchange("Binance")
        result = find_spot_spot_spreads(books(buy, sell))
        self.assertEqual(len(result), 1)
        item = result[0]
        self.assertEqual(item["buy"], 100.0)
        self.assertEqual(item["sell"], 101.0)
        self.assertEqual(item["max_executable_quantity"], 3.0)
        self.assertAlmostEqual(item["net_spread_pct"], 0.8)

    def test_large_spread_is_retained_as_suspicious(self):
        buy = FakeExchange("Bybit")
        sell = FakeExchange("Binance")
        data = books(buy, sell)
        data[sell]["spot"]["BTC_USDT"]["bid"] = 110.0
        data[sell]["spot"]["BTC_USDT"]["ask"] = 111.0
        result = find_spot_spot_spreads(data)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["status"], "SUSPICIOUS")

    def test_fee_can_remove_an_opportunity_below_minimum(self):
        buy = FakeExchange("Bybit")
        sell = FakeExchange("Binance")
        data = books(buy, sell)
        data[sell]["spot"]["BTC_USDT"]["bid"] = 100.2
        self.assertEqual(find_spot_spot_spreads(data), [])

    def test_stale_snapshot_is_rejected(self):
        self.assertFalse(is_snapshot_fresh({"timestamp_ms": 1}, now_ms=100000))

    def test_stock_and_crypto_identity_collision_is_rejected(self):
        bybit = FakeExchange("Bybit")
        binance = FakeExchange("Binance")
        stock = {
            "base": "ON", "quote": "USDT", "market_type": "perpetual",
            "product_category": "unsupported_stock", "contract_type": "PERPETUAL",
            "contract_unit": "linear_base_asset", "is_supported": False,
        }
        crypto = {
            "base": "ON", "quote": "USDT", "market_type": "perpetual",
            "product_category": "crypto_perpetual", "contract_type": "PERPETUAL",
            "contract_unit": "linear_base_asset", "is_supported": True,
        }
        data = {
            bybit: {"futures": {"ON_USDT": {"bid": 71, "ask": 72, "bid_size": 1, "ask_size": 1, "instrument_identity": stock}}, "spot": {}},
            binance: {"futures": {"ON_USDT": {"bid": 0.25, "ask": 0.26, "bid_size": 1, "ask_size": 1, "instrument_identity": crypto}}, "spot": {}},
        }
        self.assertEqual(find_exchange_spreads(data), [])

    def test_cross_exchange_usdt_spot_perpetual(self):
        buy_exchange = FakeExchange("Bybit")
        sell_exchange = FakeExchange("Binance")
        data = {
            buy_exchange: {"spot": {"BTC_USDT": {"bid": 99, "ask": 100, "bid_size": 2, "ask_size": 3}}, "futures": {}},
            sell_exchange: {"spot": {}, "futures": {"BTC_USDT": {"bid": 101, "ask": 102, "bid_size": 4, "ask_size": 5}}},
        }
        result = find_cross_spot_perp_spreads(data, "USDT", "USDT")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["buy_market"], "S")
        self.assertEqual(result[0]["sell_market"], "F")

    def test_cross_stablecoin_quotes_remain_supported(self):
        buy_exchange = FakeExchange("Bybit")
        sell_exchange = FakeExchange("Binance")
        data = {
            buy_exchange: {"spot": {"BTC_USDT": {"bid": 99, "ask": 100, "bid_size": 2, "ask_size": 3}}, "futures": {}},
            sell_exchange: {"spot": {}, "futures": {"BTC_USDC": {"bid": 101, "ask": 102, "bid_size": 4, "ask_size": 5}}},
        }
        result = find_cross_spot_perp_spreads(data, "USDT", "USDC")
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["buy_quote"], "USDT")
        self.assertEqual(result[0]["sell_quote"], "USDC")

    def test_invalid_quantity_is_rejected(self):
        buy = FakeExchange("Bybit")
        sell = FakeExchange("Binance")
        data = books(buy, sell)
        data[buy]["spot"]["BTC_USDT"]["ask_size"] = 0
        self.assertEqual(find_spot_spot_spreads(data), [])

    def test_exchange_timestamp_skew_is_rejected(self):
        buy = FakeExchange("Bybit")
        sell = FakeExchange("Binance")
        data = books(buy, sell)
        data[buy]["spot"]["BTC_USDT"]["exchange_timestamp_ms"] = 1000
        data[sell]["spot"]["BTC_USDT"]["exchange_timestamp_ms"] = 40000
        self.assertEqual(find_spot_spot_spreads(data), [])


if __name__ == "__main__":
    unittest.main()
