import concurrent.futures
import requests
from core.exchange import Exchange


class Paradex(Exchange):
    name = "Paradex"
    MARKETS_URL = "https://api.prod.paradex.trade/v1/markets"
    ORDERBOOK_BASE_URL = "https://api.prod.paradex.trade/v1/orderbook"
    HEADERS = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

    def _fetch_single_orderbook(self, item: dict) -> tuple[str, dict[str, float]] | None:
        """Fetch top-of-book for a single Paradex PERP market."""
        raw_symbol = item.get("symbol")
        if not raw_symbol:
            return None

        base = item.get("base_currency") or raw_symbol.split("-")[0]
        ob_url = f"{self.ORDERBOOK_BASE_URL}/{raw_symbol}"

        try:
            resp = requests.get(ob_url, headers=self.HEADERS, timeout=4)
            if resp.status_code != 200:
                return None

            ob_data = resp.json()
            bids = ob_data.get("bids", [])
            asks = ob_data.get("asks", [])

            if not bids or not asks:
                return None

            best_bid = float(bids[0][0]) if isinstance(bids[0], list) else float(bids[0].get("price", 0))
            best_ask = float(asks[0][0]) if isinstance(asks[0], list) else float(asks[0].get("price", 0))

            if best_bid <= 0 or best_ask <= 0 or best_bid >= best_ask:
                return None

            # Normalize base symbol: "ETH-USD-PERP" -> "ETHUSDT"
            # Normalize kSHIB -> SHIB if needed, or keep standard base
            clean_base = base.upper().replace("K", "1000") if base.lower().startswith("k") and len(base) > 2 else base.upper()
            normalized_symbol = f"{clean_base}_USDC"

            return normalized_symbol, {
                "bid": best_bid,
                "ask": best_ask,
                "bid_size": 1.0,
                "ask_size": 1.0
            }
        except Exception:
            return None

    def get_orderbooks(self) -> dict[str, dict[str, float]]:
        """Fetch perpetual top-of-book quotes from Paradex concurrently."""
        result = {}
        try:
            resp = requests.get(self.MARKETS_URL, headers=self.HEADERS, timeout=8)
            if resp.status_code != 200:
                return {}

            data = resp.json()
            results = data.get("results", []) if isinstance(data, dict) else data

            perp_markets = [
                m for m in results
                if m.get("asset_kind") == "PERP" or (m.get("symbol") and m.get("symbol").endswith("-PERP"))
            ]

            if not perp_markets:
                return {}

            # Parallel fetching of top-of-book orderbooks
            with concurrent.futures.ThreadPoolExecutor(max_workers=15) as executor:
                futures = [executor.submit(self._fetch_single_orderbook, market) for market in perp_markets]
                for future in concurrent.futures.as_completed(futures):
                    res = future.result()
                    if res:
                        sym, quote = res
                        result[sym] = quote

        except Exception:
            pass
        return result

    def get_spot_orderbooks(self) -> dict[str, dict[str, float]]:
        """Paradex is a Perpetuals-only DEX."""
        return {}

    def get_instruments(self) -> dict[str, dict[str, str]]:
        """Fetch instrument metadata for Paradex."""
        instruments = {}
        perps = self.get_orderbooks()
        for key in perps.keys():
            base = key.rsplit("_", 1)[0]
            instruments[key] = {
                "base": base,
                "quote": "USDC",
                "raw_futures_symbol": f"{base}-USD-PERP",
                "raw_spot_symbol": ""
            }
        return instruments

    def futures_link(self, symbol: str) -> str:
        """Generate direct web URL for trading perpetual futures on Paradex."""
        base = symbol.rsplit("_", 1)[0] if "_" in symbol else symbol.replace("USDT", "").replace("USDC", "")
        return f"https://app.paradex.trade/trade/{base}-USD-PERP"

    def spot_link(self, symbol: str) -> str:
        """Paradex has no spot markets."""
        return ""

    def tradingview_symbol(self, symbol: str, is_spot: bool = False) -> str:
        """Format TradingView ticker string."""
        base = symbol.replace("USDT", "")
        return f"PARADEX:{base}USD.P"
