"""Back-office reports."""
from shop.cart import Cart
from shop.money import format_price
from shop.pricing import unit_price_cents


def receipt_lines(cart: Cart) -> list[str]:
    lines = []
    for product, qty in cart.items:
        lines.append(f"{product['name']} x{qty}: {format_price(unit_price_cents(product) * qty)}")
    return lines


def daily_revenue(orders: list[dict]) -> str:
    return format_price(sum(o["gross"] for o in orders))


def average_order_value(orders: list[dict]) -> float:
    if not orders:
        return 0.0
    return sum(o["gross"] for o in orders) / len(orders) / 100
