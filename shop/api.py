"""Thin HTTP-ish entry point used by the storefront."""
from shop.cart import Cart
from shop.checkout import checkout


def handle_order(payload: dict) -> dict:
    cart = Cart()
    for item in payload["items"]:
        cart.add(item["product"], item.get("qty", 1))
    return checkout(cart, payload["country"], coupon=payload.get("coupon"))
