import requests
from core.exchange import Exchange


class Aevo(Exchange):
    name = "Aevo"
    URL = "https://api.aevo.xyz/markets?instrument_type=PERPETUAL"
    HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

    def get_orderbooks(self) -> dict[str, dict[str, float]]:
        """Fetch perpetual top-of-book quotes from Aevo DEX."""
        result = {}
        try:
            resp = requests.get(self.URL, headers=self.HEADERS, timeout=8)
            if resp.status_code != 200:
                return {}

            data = resp.json()
            if not isinstance(data, list):
                return {}

            for item in data:
                if not item.get("is_active", True):
                    continue

                instrument_name = item.get("instrument_name") or ""
                base = item.get("underlying_asset") or instrument_name.split("-")[0]
                if not base:
                    continue

                bid_val = item.get("best_bid") or item.get("mark_price") or item.get("price")
                ask_val = item.get("best_ask") or item.get("mark_price") or item.get("price")

                if not bid_val or not ask_val:
                    continue

                try:
                    bid = float(bid_val)
                    ask = float(ask_val)
                except (ValueError, TypeError):
                    continue

                if bid <= 0 or ask <= 0 or bid > ask:
                    continue

                normalized_symbol = f"{base.upper()}_USDC"

                result[normalized_symbol] = {
                    "bid": bid,
                    "ask": ask,
                    "bid_size": 1.0,
                    "ask_size": 1.0
                }
        except Exception:
            pass
        return result

    def get_spot_orderbooks(self) -> dict[str, dict[str, float]]:
        """Aevo is a Perpetuals-only DEX."""
        return {}

    def get_instruments(self) -> dict[str, dict[str, str]]:
        """Fetch instrument metadata for Aevo."""
        instruments = {}
        perps = self.get_orderbooks()
        for key in perps.keys():
            base = key.replace("USDT", "")
            instruments[key] = {
                "base": base,
                "quote": "USDT",
                "raw_futures_symbol": f"{base}-PERP",
                "raw_spot_symbol": ""
            }
        return instruments

    def futures_link(self, symbol: str) -> str:
        """Generate direct web URL for trading perpetual futures on Aevo."""
        base = symbol.rsplit("_", 1)[0].lower()
        return f"https://app.aevo.xyz/perpetual/{base}"

    def spot_link(self, symbol: str) -> str:
        """Aevo has no spot orderbook markets."""
        return ""

    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        """Format TradingView ticker string."""
        base = symbol.rsplit("_", 1)[0] if "_" in symbol else symbol.replace("USDT", "").replace("USDC", "")
        return f"AEVO:{base}USD.P"
