"""Checkout flow: reserve stock, apply coupon, add tax."""
from shop.cart import Cart
from shop.inventory import reserve
from shop.money import format_price, to_cents
from shop.pricing import bulk_price, tax_rate


def compute_tax(cents: int, country: str) -> int:
    return int(round(cents * tax_rate(country)))


def checkout(cart: Cart, country: str, coupon: str | None = None) -> dict:
    for product, qty in cart.items:
        if not reserve(product["sku"], qty):
            raise RuntimeError(f"out of stock: {product['sku']}")
    net = cart.total(coupon)
    tax = compute_tax(net, country)
    gross = net + tax
    return {"net": net, "tax": tax, "gross": gross, "display": format_price(gross)}


def quote_bulk(product: dict, qty: int) -> int:
    """Quote a B2B bulk order (no coupons), in cents."""
    return bulk_price(to_cents(product["price"]), qty)
