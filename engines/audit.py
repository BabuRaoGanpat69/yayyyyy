"""Timeline history, subject to normal Frappe comment retention."""
import frappe
from . import auth


def record(doc, action):
    actor = auth.require(doc.doctype, "read", doc)
    # Keep the comment in the same database transaction as the document change.
    return doc.add_comment("Comment", f"[yayyyyy] {action}", comment_by=actor)


def history(kind, name):
    auth.load(kind, name)
    # The marker is a search aid. Other editable comments can match it too.
    return frappe.get_list("Comment", filters={"reference_doctype": kind,
        "reference_name": name, "content": ["like", "%yayyyyy%"]},
        fields=["creation","owner","content"], order_by="creation desc", page_length=100)
