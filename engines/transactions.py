"""Top-level request/job boundary. Frappe commits successful writes."""
from contextlib import contextmanager
from contextvars import ContextVar
import frappe

_active = ContextVar("yayyyyy_active", default=False)


@contextmanager
def atomic():
    if _active.get():
        raise RuntimeError("Use one transaction per request")
    token = _active.set(True)
    try:
        yield
    except Exception:
        frappe.db.rollback()
        raise
    finally:
        _active.reset(token)
