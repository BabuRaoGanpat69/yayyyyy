"""INR stock-unit prices. Price list and discount policy come from server configuration."""
from decimal import Decimal, ROUND_HALF_UP
import frappe
from . import catalog, auth
from .core import positive


def quote(cart, customer, price_list, *, discount=0):
    from erpnext.stock.get_item_details import get_item_price
    customer = auth.load("Customer", customer)
    prices = auth.load("Price List", price_list)
    if not prices.enabled or not prices.selling or prices.currency != "INR" or customer.disabled:
        raise ValueError("Invalid customer or INR selling list")
    pct = Decimal(str(discount))
    if not pct.is_finite() or not 0 <= pct < 100 or not cart:
        raise ValueError("Invalid cart or discount")
    auth.require("Item Price")
    rows = []
    for code, count in cart.items():
        item = catalog.product(code)
        qty = positive(count)
        ctx = frappe._dict(price_list=prices.name, uom=item.stock_uom,
                           customer=customer.name, transaction_date=frappe.utils.nowdate())
        # The default lookup returns one candidate. A different pack size may also fit.
        matches = get_item_price(ctx, item.item_code)
        if not matches:
            raise ValueError(f"No price for {code}")
        price = auth.load("Item Price", matches[0].name)
        if price.packing_unit and qty % positive(price.packing_unit):
            raise ValueError("Quantity is not a whole pack")
        base = positive(matches[0].price_list_rate)
        # Round the discounted unit rate to paise before ERPNext calculates line totals.
        rate = (base * (100-pct) / 100).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
        # Callers must bound quantities before conversion to the float fields used here.
        rows.append(dict(item_code=item.item_code, qty=float(qty), uom=item.stock_uom,
                         price_list_rate=float(base), rate=float(positive(rate)),
                         discount_percentage=float(pct)))
    return rows
