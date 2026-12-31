"""Process-local fixtures. Never use these to coordinate multiple workers."""
from threading import RLock
from .validation import Conflict


class MemoryRequests:
    def __init__(self):
        self.lock = RLock()
        self.rows = {}

    def once(self, key, fingerprint, create):
        with self.lock:
            if key not in self.rows:
                self.rows[key] = fingerprint, create()
            saved, name = self.rows[key]
            if saved != fingerprint:
                raise Conflict("Request key reused with different input")
            return name


class MemoryMenu:
    def __init__(self, products, prices):
        self.products = {p.item_code: p for p in products}
        self.prices = prices

    def read(self, codes, customer, price_list):
        return self.products, self.prices
