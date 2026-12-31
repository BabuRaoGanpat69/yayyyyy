"""Trusted server-side calls only. The caller owns the Frappe transaction."""
import frappe
from .validation import positive, identifier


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
