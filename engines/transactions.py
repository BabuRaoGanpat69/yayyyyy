"""Top-level request/job boundary. Frappe commits successful writes."""
from contextlib import contextmanager
from contextvars import ContextVar
import frappe

_active = ContextVar("yayyyyy_active", default=False)


@contextmanager
def atomic():
    if _active.get():
        raise RuntimeError("Use one transaction per request")
    # Track nesting in this execution context without sharing state across requests.
    token = _active.set(True)
    try:
        yield
    except Exception:
        # This undoes the entire request transaction, including earlier unrelated writes.
        frappe.db.rollback()
        raise
    finally:
        # Only reset the guard here. Frappe owns the successful commit.
        _active.reset(token)
