"""Trusted server-side calls only. The caller owns the Frappe transaction."""
import frappe
from decimal import Decimal


def positive(value):
    # Parse the displayed number without importing binary float noise.
    amount = Decimal(str(value))
    if not amount.is_finite() or amount <= 0:
        raise ValueError("Expected a positive finite quantity or amount")
    return amount


def draft(kind, **values):
    frappe.has_permission(kind, "create", throw=True)
    # Start with site defaults and let Frappe turn child dictionaries into rows.
    doc = frappe.new_doc(kind)
    doc.update(values)
    return doc


def submit(doc):
    if doc.docstatus != 0:
        raise ValueError("Expected a draft")
    # An existing draft already has a database row. Submission runs ERPNext hooks.
    if doc.is_new():
        doc.insert()
    doc.submit()
    return doc
