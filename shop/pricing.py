"""Pricing rules: unit prices, discounts and tax rates."""
from shop.money import to_cents

TAX_RATES = {"EG": 0.14, "US": 0.07, "DE": 0.19}


def tax_rate(country: str) -> float:
    """Return the VAT rate for a country. Unknown countries are tax-free."""
    return TAX_RATES.get(country, 0.0)


def apply_discount(cents: int, percent: float) -> int:
    """Apply a percentage discount. `percent` is in the range 0..100."""
    return int(cents * (1 - percent / 100))


def unit_price_cents(product: dict) -> int:
    """Price of one unit of a product, in cents."""
    return to_cents(product["price"])


def bulk_price(cents: int, qty: int) -> int:
    """Total for `qty` units; orders of 10+ units get 5% off."""
    total = cents * qty
    if qty >= 10:
        return apply_discount(total, 5)
    return total
