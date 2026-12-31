# Trusted Python API

These functions run in a Frappe job or write request. There are no HTTP routes.
Authenticate callers and derive company, customer, discounts and list from server policy.

| Function | Contract |
|---|---|
| orders.place(company, customer, delivery_date, cart, price_list, *, request_id, discount=0) | Use a new ID for each checkout and reuse it on network retry. Same company, customer, key and payload returns the existing order after a read check. Different payload raises Conflict. Keep numeric representations stable across retries. |
| orders.advance(name, action) | cancel, deliver or invoice a submitted order. Full delivery and full billing are guarded. For a lost response inspect linked documents before retrying. |
| pricing.quote(cart, customer, price_list, *, discount=0, menu=None) | Ordered stock-unit rows with INR prices. Pass an in-memory menu only in tests. |
| payments.settle(invoice, reference, verify) | Verifier must independently check provider, merchant and binding to invoice. Requires fully allocated INR receipt. Replays raise an exception. |
| outbox.drain(publish, limit=50) | Worker only. Returns number dispatched. See [database guide](database.md). |

Use a dictionary of up to 100 item codes and positive quantities. Numeric
inputs allow six decimal places up to 999999999.999999 and must round-trip
through a float. Discounts are in [0,100). Fiscal rounding remains site-specific.
Input errors are ValueError subclasses. A Conflict indicates incompatible
state. Permission failures must propagate. Let failed writes unwind before retrying.
