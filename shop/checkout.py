from shop.cart import cart_total


def checkout(prices):
    return cart_total(prices, 10)