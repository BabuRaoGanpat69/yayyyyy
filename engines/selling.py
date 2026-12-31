from .core import draft


def order(company, customer, delivery_date, items):
    # Create an unsaved order. The higher-level orders.place workflow submits it.
    return draft("Sales Order", company=company, customer=customer,
                 delivery_date=delivery_date, items=items)


def deliver(order_name):
    from erpnext.selling.doctype.sales_order.mapper import make_delivery_note
    # ERPNext determines deliverable rows using the order and site allowances.
    return make_delivery_note(order_name)


def invoice(order_name):
    from erpnext.selling.doctype.sales_order.mapper import make_sales_invoice
    # This mapper starts from the Sales Order, even when a delivery already exists.
    return make_sales_invoice(order_name)
