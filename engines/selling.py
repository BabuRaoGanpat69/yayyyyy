from .core import draft


def order(company, customer, delivery_date, items):
    return draft("Sales Order", company=company, customer=customer,
                 delivery_date=delivery_date, items=items)


def deliver(order_name):
    from erpnext.selling.doctype.sales_order.mapper import make_delivery_note
    return make_delivery_note(order_name)


def invoice(order_name):
    from erpnext.selling.doctype.sales_order.mapper import make_sales_invoice
    return make_sales_invoice(order_name)
