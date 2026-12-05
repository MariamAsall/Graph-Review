from shop.pricing import apply_discount


def cart_total(prices, percent):
    subtotal = sum(prices)
    return apply_discount(subtotal, percent)