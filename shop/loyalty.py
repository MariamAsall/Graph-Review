"""Loyalty program: 1 point per full currency unit spent."""
from shop.cart import Cart


def loyalty_points(cart: Cart, coupon: str | None = None) -> int:
    return cart.total(coupon) // 100
