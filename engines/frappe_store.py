"""Frappe-specific storage. Install the two tables once per site before writes."""
import frappe
from . import auth
from .config import MAX_PRICE_ROWS
from .repositories import Product, Price
from .storage import SQLStore


def store():
    return SQLStore(frappe.db.sql, frappe.conf.get("db_type") or "mariadb")


def install():
    frappe.only_for("System Manager")
    store().install()


class FrappeMenu:
    def read(self, codes, customer, price_list):
        buyer = auth.load("Customer", customer)
        prices = auth.load("Price List", price_list)
        if buyer.disabled or not prices.enabled or not prices.selling or prices.currency != "INR":
            raise ValueError("Inactive customer or invalid INR selling price list")
        auth.require("Item")
        auth.require("Item Price")
        items = frappe.get_list("Item", filters=dict(item_code=["in", list(codes)],
            disabled=0, is_sales_item=1, has_variants=0),
            fields=["item_code","stock_uom"], page_length=len(codes))
        products = {i.item_code: Product(i.item_code, i.stock_uom) for i in items}
        rows = frappe.get_list("Item Price",
            filters=dict(item_code=["in", list(codes)], price_list=price_list),
            fields=["name","item_code","uom","price_list_rate","packing_unit","customer",
                    "supplier","batch_no","valid_from","valid_upto"], page_length=MAX_PRICE_ROWS+1)
        if len(rows) > MAX_PRICE_ROWS:
            raise ValueError("Too many price candidates")
        today = frappe.utils.nowdate()
        # Prefer customer-specific prices, then the newest applicable starting date.
        valid = [r for r in rows if not r.supplier and not r.batch_no
                 and (not r.customer or r.customer == customer)
                 and (not r.valid_from or str(r.valid_from) <= today)
                 and (not r.valid_upto or str(r.valid_upto) >= today)]
        valid.sort(key=lambda r: (bool(r.customer), str(r.valid_from or ""), r.name), reverse=True)
        return products, [Price(r.item_code, r.uom, r.price_list_rate, r.packing_unit) for r in valid]
