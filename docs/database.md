# Site database and rollout

Use a disposable ERPNext 17 site first. Install the Python package in the Bench
environment. Back up the site. In a System Manager site console run the following
once before accepting any workflow writes.

```python
from engines.frappe_store import install
install()
import frappe
frappe.db.commit()
```

This creates two ordinary tables via [DDL](../engines/storage.py). They are outside
the DocType migration system. Verify both tables in backups and restores. DDL can
commit independently. Never run installation in an order request. Keep these
tables if reverting the package. Reverting to the old code loses retry protection.

| Table | Key | Purpose |
|---|---|---|
| yay_requests | request_key | Digest of operation scope and request ID. Stores a payload fingerprint and resulting ERPNext document name. |
| yay_outbox | event_id | UUID hex, JSON text, sent flag and creation timestamp. The payload includes the receiving user. |
| ERPNext DocTypes | name | Orders, invoices, payments, comments and ledgers stay under ERPNext control. |

## Transaction and replay

```mermaid
flowchart TD
 A[Begin workflow] --> B[Insert key or wait for existing row]
 B --> C{Fingerprint matches?}
 C -->|No| D[Reject and roll back]
 C -->|Yes| E{Saved result?}
 E -->|Yes| F[Check permissions and return original order]
 E -->|No| G[Submit document and add comment]
 G --> H[Insert outbox event and store document name]
 H --> I[Frappe commits successful request]
```

The request key is unique within a site. Order scope includes company and
customer. Receipt scope includes company and the verified reference. Keep
references unique across providers per company. Payment replay is rejected.
Existing payments made outside these services have no key. A lookup checks
submitted receipts but cannot coordinate independent writers. Never prune keys
within the retry or reconciliation horizon. Removing keys permits reuse.

MariaDB uses InnoDB and duplicate-key handling. PostgreSQL uses ON CONFLICT.
Both use a locking read. Serialization errors or deadlocks require a fresh
transaction with the original key. SQLite tests use its own writer lock. They
cannot validate the other database drivers, Frappe permissions or GL posting.

## Outbox worker

Schedule a trusted Frappe background job to call `engines.outbox.drain(publish)`.
Provide a synchronous callback accepting event ID and payload. It must raise on
delivery failure and deduplicate by ID. A successful job lets Frappe commit.
A crash between publication and commit can replay an event. A failing oldest
event can block later ones. Monitor pending rows, process small batches and
resolve poison messages before retrying. Keep payloads private. The existing
private realtime callback is independent of this durable queue.

## Staging checks

Run two concurrent requests with one key, then change the cart and retry.
Expect one order, one comment, one outbox event and a conflict on the changed
cart. Force an exception after submit and verify rollback of all four writes.
Repeat with two invoices competing for one capture. Check customer, references,
GL, remaining stock and invoice balance. Exercise a failed publish and retry.
Test both database drivers in separate disposable sites before production.
