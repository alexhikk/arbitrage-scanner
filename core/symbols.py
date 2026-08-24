"""Canonical quote-aware symbol helpers."""

KNOWN_QUOTES = ("USDT", "USDC")


def canonical_symbol(base: str, quote: str) -> str:
    return f"{str(base).upper()}_{str(quote).upper()}"


def split_symbol(symbol: str, default_quote: str | None = None) -> tuple[str, str] | None:
    if not isinstance(symbol, str) or not symbol:
        return None
    raw = symbol.upper().strip()
    for suffix in ("-SWAP", "-PERP", "_SWAP", "_PERP"):
        if raw.endswith(suffix):
            raw = raw[:-len(suffix)]
    raw = raw.replace("/", "").replace("-", "").replace("_", "")
    for quote in KNOWN_QUOTES:
        if raw.endswith(quote) and len(raw) > len(quote):
            return raw[:-len(quote)], quote
    if default_quote and raw.isalnum():
        return raw, default_quote.upper()
    return None


def canonicalize_key(symbol: str, default_quote: str | None = None) -> str | None:
    parsed = split_symbol(symbol, default_quote=default_quote)
    return canonical_symbol(*parsed) if parsed else None


def flat_symbol(symbol: str) -> str:
    return str(symbol).replace("_", "")
