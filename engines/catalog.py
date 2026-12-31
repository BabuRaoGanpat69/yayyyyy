import frappe
from .auth import require, load


def browse(group=None, start=0, limit=30):
    require("Item")
    if not 1 <= limit <= 100 or start < 0:
        raise ValueError("Invalid page")
    # Exclude templates with variants so the cart references a specific SKU.
    filters = dict(disabled=0, is_sales_item=1, has_variants=0)
    if group:
        filters["item_group"] = group
    return frappe.get_list("Item", filters=filters, fields=[
        "item_code", "item_name", "item_group", "stock_uom", "image"],
        order_by="item_code asc", start=start, page_length=limit)


def product(code):
    # Recheck eligibility when quoting. A cached menu can outlive an item change.
    item = load("Item", code)
    if item.disabled or not item.is_sales_item or item.has_variants:
        raise ValueError("Choose an active saleable item or variant")
    return item
