"""Record a verified full INR capture against one submitted sales invoice."""
from dataclasses import dataclass
import frappe
from . import auth, core, accounting, orders
from .transactions import atomic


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
    if not reference or not reference.strip():
        raise ValueError("Missing provider reference")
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
        # This checks submitted receipts only. Concurrent writers need a unique constraint.
        if frappe.db.exists("Payment Entry", {"company": doc.company,
                "reference_no": reference, "docstatus": 1, "payment_type": "Receive"}):
            raise ValueError("Capture already recorded")
        # ERPNext maps the party and invoice allocations. The checks below cover totals only.
        entry = accounting.payment("Sales Invoice", invoice)
        if (entry.payment_type != "Receive" or entry.company != doc.company
                or entry.paid_to_account_currency != "INR" or entry.paid_from_account_currency != "INR"
                or core.positive(entry.paid_amount) != amount
                or core.positive(entry.received_amount) != amount):
            raise ValueError("Payment entry differs from capture")
        entry.reference_no = reference
        entry.reference_date = capture.date
        return orders.save(entry, "Verified payment recorded")
