from . import auth, audit, events, selling, pricing, core, tax
from .transactions import atomic


def save(doc, action, *, submit=True):
    auth.require(doc.doctype, "submit" if submit else "create", doc)
    if submit:
        core.submit(doc)
    else:
        doc.insert()
    # Write history now, but defer the realtime message until Frappe commits.
    audit.record(doc, action)
    events.emit(doc, action)
    return doc


def place(company, customer, delivery_date, cart, price_list, *, discount=0):
    with atomic():
        auth.require("Sales Order", "create")
        rows = pricing.quote(cart, customer, price_list, discount=discount)
        doc = selling.order(company, customer, delivery_date, rows)
        doc.selling_price_list = price_list
        doc.currency = "INR"
        # The quote already applied the percentage discount. Avoid applying pricing rules again.
        doc.ignore_pricing_rule = 1
        doc.set_missing_values()
        tax.preview(doc)
        return save(doc, "Order placed")


def advance(name, action):
    with atomic():
        if action not in ("cancel", "deliver", "invoice"):
            raise ValueError("Unknown action")
        # Lock this order while checking its state. This does not deduplicate requests.
        doc = auth.load("Sales Order", name, "cancel" if action == "cancel" else "read", lock=True)
        if doc.docstatus != 1 or doc.status in ("Closed", "On Hold", "Completed"):
            raise ValueError("Order is not active")
        if action == "cancel":
            doc.cancel()
            audit.record(doc, "Order cancelled")
            events.emit(doc, "Order cancelled")
            return doc
        if action == "deliver":
            return save(selling.deliver(name), "Delivery submitted")
        return save(selling.invoice(name), "Invoice submitted")
