import requests
from core.exchange import Exchange


class Hyperliquid(Exchange):
    name = "Hyperliquid"
    BASE_URL = "https://api.hyperliquid.xyz/info"
    HEADERS = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}

    @staticmethod
    def _parts(symbol):
        if "_" in symbol:
            return symbol.rsplit("_", 1)
        for quote in ("USDT", "USDC"):
            if symbol.endswith(quote):
                return symbol[:-len(quote)], quote
        return symbol, "USDC"

    def get_orderbooks(self) -> dict[str, dict[str, float]]:
        """Fetch perpetual futures top-of-book quotes from Hyperliquid."""
        payload = {"type": "metaAndAssetCtxs"}
        result = {}
        try:
            resp = requests.post(self.BASE_URL, json=payload, headers=self.HEADERS, timeout=10)
            if resp.status_code != 200:
                return {}

            data = resp.json()
            if not isinstance(data, list) or len(data) < 2:
                return {}

            universe = data[0].get("universe", [])
            asset_ctxs = data[1]

            for i, coin_meta in enumerate(universe):
                raw_symbol = coin_meta.get("name")
                if not raw_symbol or i >= len(asset_ctxs):
                    continue

                ctx = asset_ctxs[i]
                bid_str = ctx.get("bidPr")
                ask_str = ctx.get("askPr")

                if not bid_str or not ask_str:
                    mid_str = ctx.get("midPx")
                    if not mid_str:
                        continue
                    bid = ask = float(mid_str)
                else:
                    bid = float(bid_str)
                    ask = float(ask_str)

                if bid <= 0 or ask <= 0 or bid > ask:
                    continue

                normalized_symbol = f"{raw_symbol.upper()}_USDC"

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
        """Fetch spot top-of-book quotes from Hyperliquid with token resolution."""
        payload = {"type": "spotMetaAndAssetCtxs"}
        result = {}
        try:
            resp = requests.post(self.BASE_URL, json=payload, headers=self.HEADERS, timeout=10)
            if resp.status_code != 200:
                return {}

            data = resp.json()
            if not isinstance(data, list) or len(data) < 2:
                return {}

            spot_meta = data[0]
            spot_asset_ctxs = data[1]

            tokens = {t["index"]: t["name"] for t in spot_meta.get("tokens", [])}
            universe = spot_meta.get("universe", [])

            for i, market in enumerate(universe):
                market_tokens = market.get("tokens", [])
                if len(market_tokens) < 2 or i >= len(spot_asset_ctxs):
                    continue

                base_name = tokens.get(market_tokens[0])
                quote_name = tokens.get(market_tokens[1])

                if not base_name or not quote_name:
                    continue

                ctx = spot_asset_ctxs[i]
                bid_str = ctx.get("bidPr")
                ask_str = ctx.get("askPr")

                if not bid_str or not ask_str:
                    mid_str = ctx.get("midPx")
                    if not mid_str:
                        continue
                    bid = ask = float(mid_str)
                else:
                    bid = float(bid_str)
                    ask = float(ask_str)

                if bid <= 0 or ask <= 0 or bid > ask:
                    continue

                normalized_symbol = f"{base_name.upper()}_{quote_name.upper()}"

                result[normalized_symbol] = {
                    "bid": bid,
                    "ask": ask,
                    "bid_size": 1.0,
                    "ask_size": 1.0
                }
        except Exception:
            pass
        return result

    def get_instruments(self) -> dict[str, dict[str, str]]:
        """Fetch instrument metadata for Hyperliquid."""
        instruments = {}
        perps = self.get_orderbooks()
        spot = self.get_spot_orderbooks()

        all_keys = set(perps.keys()).union(set(spot.keys()))
        for key in all_keys:
            base, quote = key.rsplit("_", 1)
            instruments[key] = {
                "base": base,
                "quote": quote,
                "raw_futures_symbol": base,
                "raw_spot_symbol": f"{base}/{quote}"
            }
        return instruments

    def futures_link(self, symbol: str) -> str:
        """Generate direct Web URL for trading perpetual futures."""
        base, _ = self._parts(symbol)
        return f"https://app.hyperliquid.xyz/trade/{base}"

    def spot_link(self, symbol: str) -> str:
        """Generate direct Web URL for trading spot market."""
        base, quote = self._parts(symbol)
        return f"https://app.hyperliquid.xyz/trade/{base}/{quote}"

    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        """Format TradingView ticker string."""
        base, quote = self._parts(symbol)
        if is_spot:
            return f"HYPERLIQUID:{base}{quote}"
        return f"HYPERLIQUID:{base}{quote}.P"
