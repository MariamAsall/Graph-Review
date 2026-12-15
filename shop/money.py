"""Money helpers. All internal amounts are integer cents."""


def to_cents(amount: float) -> int:
    """Convert a decimal amount (e.g. 19.99) to integer cents."""
    return int(round(amount * 100))


def format_price(cents: int, currency: str = "USD") -> str:
    """Format integer cents for display, e.g. 1999 -> 'USD 19.99'."""
    return f"{currency} {cents / 100:.2f}"
