"""Call drain from a dedicated trusted Frappe worker, never from a write request."""
import json
import logging
from .frappe_store import store


def drain(publish, limit=50):

    def send(key, payload):
        publish(key, payload)
        logging.getLogger("yayyyyy").info(json.dumps({"event_id": key, "action": "published"}))

    return store().dispatch_batch(send, limit)
