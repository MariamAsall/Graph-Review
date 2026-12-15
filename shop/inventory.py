"""In-memory stock levels."""

STOCK = {"MUG": 20, "TSHIRT": 5, "STICKER": 100}


def get_stock(sku: str) -> int:
    return STOCK.get(sku, 0)


def reserve(sku: str, qty: int) -> bool:
    """Reserve `qty` units. Returns True on success, False if not enough stock."""
    if get_stock(sku) < qty:
        return False
    STOCK[sku] -= qty
    return True
