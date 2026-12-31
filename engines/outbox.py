"""Call drain from a dedicated trusted Frappe worker, never from a write request."""
import json
import logging
from .frappe_store import store


def drain(publish, limit=50):
    if not 1 <= limit <= 500:
        raise ValueError("Invalid batch size")

    def send(key, payload):
        publish(key, payload)
        logging.getLogger("yayyyyy").info(json.dumps({"event_id": key, "action": "published"}))

    db = store()
    count = 0
    while count < limit and db.dispatch(send):
        count += 1
    return count
