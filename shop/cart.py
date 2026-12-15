"""Shopping cart."""
from shop.coupons import coupon_percent
from shop.pricing import apply_discount, unit_price_cents


class Cart:
    def __init__(self):
        # list of (product, qty) tuples; product = {"sku", "name", "price"}
        self.items = []

    def add(self, product: dict, qty: int = 1) -> None:
        if qty <= 0:
            raise ValueError("qty must be positive")
        self.items.append((product, qty))

    def subtotal(self) -> int:
        return sum(unit_price_cents(p) * q for p, q in self.items)

    def total(self, coupon: str | None = None) -> int:
        """Subtotal after coupon discount, in cents."""
        return apply_discount(self.subtotal(), coupon_percent(coupon))

    def item_count(self) -> int:
        return sum(q for _, q in self.items)
