"""Quote stock units at INR rates, using the first eligible pack per item."""
from decimal import Decimal, ROUND_HALF_UP
from .validation import basket, identifier, positive
from .repositories import Menu


def quote(cart, customer, price_list, *, discount=0, menu: Menu | None = None):
    quantities = basket(cart)
    pct = positive(discount, zero=True)
    if pct >= 100:
        raise ValueError("Discount must be below 100 percent")
    if menu is None:
        from .frappe_store import FrappeMenu
        menu = FrappeMenu()
    products, prices = menu.read(quantities, identifier(customer), identifier(price_list))
    chosen = {}
    for p in prices:
        code = p.item_code
        if code not in quantities or code not in products or code in chosen:
            continue
        if p.uom and p.uom != products[code].stock_uom:
            continue
        if p.packing_unit and quantities[code] % positive(p.packing_unit):
            continue
        chosen[code] = positive(p.price_list_rate)
        if len(chosen) == len(quantities):
            break
    rows = []
    multiplier = (100 - pct) / 100
    discount_value = float(pct)
    paise = Decimal(".01")
    for code, qty in quantities.items():
        if code not in chosen:
            raise ValueError(f"No eligible price for {code}")
        base = chosen[code]
        rate = (base * multiplier).quantize(paise, rounding=ROUND_HALF_UP)
        rows.append(dict(item_code=code, qty=float(qty), uom=products[code].stock_uom,
                         price_list_rate=float(base), rate=float(positive(rate)),
                         discount_percentage=discount_value))
    return rows
