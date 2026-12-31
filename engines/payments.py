"""Record a verified full INR capture against one submitted sales invoice."""
from dataclasses import dataclass
import frappe
from . import auth, core, accounting, orders
from .transactions import atomic
from .validation import identifier, positive, Conflict
from .repositories import remember
from .frappe_store import store


@dataclass(frozen=True)
class Capture:
    reference: str
    invoice: str
    company: str
    currency: str
    amount: str
    date: str
    status: str


def settle(invoice, reference, verify):
    # Trusted server adapter must retrieve the capture from the merchant's provider.
    identifier(invoice)
    identifier(reference)
    auth.require("Payment Entry", "create")
    # Finish the external lookup before acquiring the invoice lock.
    capture = verify(reference)
    if (not isinstance(capture, Capture) or capture.status != "captured"
            or capture.reference != reference or capture.invoice != invoice
            or capture.currency != "INR" or not capture.date):
        raise ValueError("Unverified or mismatched payment")
    amount = core.positive(capture.amount)
    with atomic():
        doc = auth.load("Sales Invoice", invoice, lock=True)
        if (doc.docstatus != 1 or doc.is_return or doc.company != capture.company
                or doc.currency != capture.currency or amount != core.positive(doc.outstanding_amount)):
            raise ValueError("Invoice is ineligible or amount differs")
        return _record(doc, capture, amount, invoice, reference)


def _record(doc, capture, amount, invoice, reference):
    created = []

    def create():
        if frappe.db.exists("Payment Entry", {"company": doc.company,
                "reference_no": reference, "docstatus": 1, "payment_type": "Receive"}):
            raise ValueError("Capture already recorded")
        # Payment schedules may split one invoice across several reference rows.
        entry = accounting.payment("Sales Invoice", invoice)
        if (entry.payment_type != "Receive" or entry.company != doc.company
                or entry.paid_to_account_currency != "INR" or entry.paid_from_account_currency != "INR"
                or core.positive(entry.paid_amount) != amount
                or core.positive(entry.received_amount) != amount):
            raise ValueError("Payment entry differs from capture")
        validate_allocation(entry, doc.customer, invoice, amount)
        entry.reference_no = reference
        entry.reference_date = capture.date
        orders.save(entry, "Verified payment recorded")
        validate_allocation(entry, doc.customer, invoice, amount)
        created.append(entry)
        return entry.name

    remember(store(), ("receipt", doc.company), reference, (invoice, amount), create)
    if not created:
        raise Conflict("Capture already recorded")
    return created[0]


def validate_allocation(entry, customer, invoice, amount):
    if (entry.party_type != "Customer" or entry.party != customer or not entry.references
            or positive(entry.unallocated_amount or 0, zero=True)):
        raise ValueError("Wrong customer or unallocated payment")
    total = 0
    for row in entry.references:
        if row.reference_doctype != "Sales Invoice" or row.reference_name != invoice:
            raise ValueError("Payment references another document")
        total += positive(row.allocated_amount)
    if total != amount:
        raise ValueError("Incorrect allocation total")
