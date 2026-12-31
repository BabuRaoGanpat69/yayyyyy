"""Use the identity already authenticated by Frappe."""
import frappe


def require(kind, action="read", doc=None):
    user = frappe.session.user
    if not user or user == "Guest":
        raise PermissionError("Sign in first")
    if doc is not None and doc.doctype != kind:
        raise ValueError("Document type mismatch")
    frappe.has_permission(kind, ptype=action, doc=doc, throw=True)
    return user


def load(kind, name, action="read", *, lock=False):
    # Check general read access before fetching, then check this specific record.
    require(kind)
    # Writers can request a row lock while deciding how to update the record.
    doc = frappe.get_doc(kind, name, for_update=lock)
    require(kind, action, doc)
    return doc
