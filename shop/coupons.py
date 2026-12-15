"""Coupon codes."""

COUPONS = {"WELCOME10": 10, "VIP25": 25}


def parse_coupon(code: str) -> float:
    """Return the discount percent for a coupon code. Raises ValueError if unknown."""
    code = code.strip().upper()
    if code not in COUPONS:
        raise ValueError(f"unknown coupon: {code}")
    return COUPONS[code]


def coupon_percent(code: str | None) -> float:
    """Discount percent (0..100) for an optional coupon code."""
    if not code:
        return 0.0
    return parse_coupon(code)
