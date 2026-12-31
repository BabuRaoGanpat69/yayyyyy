from . import auth, audit, events, selling, pricing, core, tax
from .transactions import atomic
from .frappe_store import store
from .repositories import remember
from .validation import basket, identifier, positive, Conflict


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


def place(company, customer, delivery_date, cart, price_list, *, request_id, discount=0):
    with atomic():
        auth.require("Sales Order", "create")
        scope = ("order", identifier(company), identifier(customer))
        payload = (str(delivery_date), basket(cart), identifier(price_list), positive(discount, zero=True))
        created = []

        def create():
            doc = _place(company, customer, delivery_date, cart, price_list, discount)
            created.append(doc)
            return doc.name

        name = remember(store(), scope, identifier(request_id), payload, create)
        return created[0] if created else auth.load("Sales Order", name)


def _place(company, customer, delivery_date, cart, price_list, discount):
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
            if float(doc.per_delivered or 0) >= 100:
                raise Conflict("Order already delivered")
            delivery = selling.deliver(name)
            remaining = {i.name: positive(i.qty) - positive(i.delivered_qty or 0, zero=True)
                         for i in doc.items}
            if not delivery or not delivery.items:
                raise Conflict("Nothing to deliver")
            for row in delivery.items:
                key = row.so_detail
                if key not in remaining or positive(row.qty) > remaining[key]:
                    raise Conflict("Delivery exceeds remaining quantity")
                remaining[key] -= positive(row.qty)
            return save(delivery, "Delivery submitted")
        if float(doc.per_billed or 0) >= 100:
            raise Conflict("Order already billed")
        return save(selling.invoice(name), "Invoice submitted")
