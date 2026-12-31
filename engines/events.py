"""Private best-effort notifications. No business logic depends on delivery."""
import frappe


def emit(doc, action):
    user = frappe.session.user
    payload = dict(doctype=doc.doctype, name=doc.name, action=action)
    def notify():
        try:
            frappe.publish_realtime("yayyyyy_change", payload, user=user)
        except Exception:
            frappe.logger().exception("Realtime notification failed")
    frappe.db.after_commit.add(notify)
