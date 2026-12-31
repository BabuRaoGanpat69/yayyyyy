from .core import draft


def order(company, supplier, schedule_date, items):
    return draft("Purchase Order", company=company, supplier=supplier,
                 schedule_date=schedule_date, items=items)


def receive(order_name):
    from erpnext.buying.doctype.purchase_order.mapper import make_purchase_receipt
    return make_purchase_receipt(order_name)


def bill(order_name):
    from erpnext.buying.doctype.purchase_order.mapper import make_purchase_invoice
    return make_purchase_invoice(order_name)
