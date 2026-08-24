"""Shared market-data models.

The current adapters still expose dictionaries for compatibility. These models
provide a typed representation for new code without changing the existing
``markets`` container contract.
"""

from dataclasses import dataclass
from typing import Any
import math


@dataclass(frozen=True)
class Market:
    """A discovered tradable instrument."""

    exchange: str
    symbol: str
    base: str
    quote: str
    market_type: str
    status: str = "TRADING"
    price_precision: int | None = None
    quantity_precision: int | None = None
    tick_size: float | None = None
    step_size: float | None = None
    min_quantity: float | None = None
    product_category: str = ""
    contract_type: str = ""
    contract_unit: str = ""
    underlying_subtype: tuple[str, ...] = ()
    is_supported: bool = True


@dataclass(frozen=True)
class OrderBookSnapshot:
    """Top-of-book snapshot used by the executable spread calculation."""

    bid: float
    ask: float
    bid_size: float
    ask_size: float
    timestamp_ms: int

    @property
    def max_executable_quantity(self) -> float:
        return min(self.bid_size, self.ask_size)

    def as_dict(self) -> dict[str, Any]:
        """Return the legacy-compatible dictionary representation."""
        return {
            "bid": self.bid,
            "ask": self.ask,
            "bid_size": self.bid_size,
            "ask_size": self.ask_size,
            "timestamp_ms": self.timestamp_ms,
        }


def valid_order_book(data: dict[str, Any]) -> bool:
    """Validate the executable top-of-book boundary."""
    required = ("bid", "ask", "bid_size", "ask_size")
    if any(key not in data for key in required):
        return False
    try:
        values = [float(data[key]) for key in required]
    except (TypeError, ValueError, OverflowError):
        return False
    bid, ask, bid_size, ask_size = values
    return (
        all(math.isfinite(value) for value in values)
        and bid > 0
        and ask > 0
        and bid <= ask
        and bid_size > 0
        and ask_size > 0
    )
