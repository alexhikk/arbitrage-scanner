import requests
from core.exchange import Exchange


class GMX(Exchange):
    name = "GMX"
    PRICES_URL = "https://gmx-server-mainnet.uw.r.appspot.com/prices"
    HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json"
    }

    # Arbitrum GMX token address mapping
    TOKEN_MAP = {
        "0x2f2a2543b76a4166549f7aab2e75bef0aefc5b0f": "BTC",
        "0x82af49447d8a07e3bd95bd0d56f35241523fbab1": "ETH",
        "0xf97f4df75117a78c1a5a0dbb814af92458539fb4": "LINK",
        "0xfa7f8980b0f1e64a2062791cc3b0871572f1f7f0": "UNI",
        "0xfe08822956f13e61731da294c6328e18f2f45fb1": "SOL",
        "0x912ce59144191c1204e64559fe8253a0e49e6548": "ARB",
        "0x6c2c06790b3e3e3c38e12ee22f8183b37a13ee55": "DPX",
        "0x13ad5150613f09209270b777260b93309a633cf5": "GMX"
    }

    def _parse_price(self, val) -> float:
        """Helper to convert GMX 30-decimal fixed point or float."""
        try:
            f = float(val)
            if f > 1e12:
                return f / 1e30
            return f
        except (ValueError, TypeError):
            return 0.0

    def get_orderbooks(self) -> dict[str, dict[str, float]]:
        """Fetch perpetual futures quotes from GMX."""
        result = {}
        try:
            resp = requests.get(self.PRICES_URL, headers=self.HEADERS, timeout=8)
            if resp.status_code != 200:
                return {}

            data = resp.json()
            if not isinstance(data, dict):
                return {}

            for token_addr, raw_price in data.items():
                addr_clean = token_addr.lower().strip()
                base_symbol = self.TOKEN_MAP.get(addr_clean)

                if not base_symbol:
                    continue

                price = self._parse_price(raw_price)
                if price <= 0:
                    continue

                normalized_symbol = f"{base_symbol}_USDC"

                result[normalized_symbol] = {
                    "bid": price,
                    "ask": price,
                    "bid_size": 1.0,
                    "ask_size": 1.0
                }
        except Exception:
            pass
        return result

    def get_spot_orderbooks(self) -> dict[str, dict[str, float]]:
        """GMX is a Perpetuals-only DEX."""
        return {}

    def get_instruments(self) -> dict[str, dict[str, str]]:
        """Fetch instrument metadata for GMX."""
        instruments = {}
        perps = self.get_orderbooks()
        for key in perps.keys():
            base = key.rsplit("_", 1)[0]
            instruments[key] = {
                "base": base,
                "quote": "USDC",
                "raw_futures_symbol": base,
                "raw_spot_symbol": ""
            }
        return instruments

    def futures_link(self, symbol: str) -> str:
        """Generate direct web URL for trading perpetual futures on GMX."""
        base = symbol.rsplit("_", 1)[0] if "_" in symbol else symbol.replace("USDT", "").replace("USDC", "")
        return f"https://app.gmx.io/#/trade?symbol={base}"

    def spot_link(self, symbol: str) -> str:
        """GMX has no spot orderbook markets."""
        return ""

    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        """Format TradingView ticker string."""
        base = symbol.rsplit("_", 1)[0] if "_" in symbol else symbol.replace("USDT", "").replace("USDC", "")
        return f"GMX:{base}USD.P"
