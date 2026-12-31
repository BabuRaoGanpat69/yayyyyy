import frappe
from .core import draft, positive


def work_order(company, product, bom, qty, wip, finished):
    doc = draft("Work Order", company=company, production_item=product,
                bom_no=bom, qty=positive(qty), wip_warehouse=wip, fg_warehouse=finished)
    # Expand the bill of materials into planned inputs before preparing operations.
    doc.set_required_items()
    doc.set_work_order_operations()
    return doc


def materials(order_name, qty, *, finish=False):
    from erpnext.manufacturing.doctype.work_order.mapper import make_stock_entry
    purpose = "Manufacture" if finish else "Material Transfer for Manufacture"
    # The mapper returns a dictionary. Restore a Stock Entry document for submission.
    return frappe.get_doc(make_stock_entry(order_name, purpose, float(positive(qty))))
