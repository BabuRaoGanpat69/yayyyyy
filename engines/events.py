"""Private best-effort notifications. No business logic depends on delivery."""
import frappe
from .frappe_store import store


def emit(doc, action):
    # Capture the recipient now so the deferred callback uses the original actor.
    user = frappe.session.user
    payload = dict(doctype=doc.doctype, name=doc.name, action=action)
    payload["event_id"] = store().enqueue(dict(payload, user=user))

    def notify():
        try:
            frappe.publish_realtime("yayyyyy_change", payload, user=user)
        except Exception:
            frappe.logger().exception("Realtime notification failed")
    # Register only after the write. A rollback discards the pending notification.
    frappe.db.after_commit.add(notify)
