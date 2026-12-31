# yayyyyy

## New to the project?

**[Start here — how everything works](BEGINNERS.md)**

Price a café order, read the Python one step at a time, then follow a real
order through delivery, invoicing and payment. Includes diagrams, exercises
and a map of every engine.

## Run locally

[Arch Linux with Wayland](RUN.md#arch-linux-with-wayland) · [Windows PowerShell](RUN.md#windows-powershell) · [ERPNext and WSL](RUN.md#erpnext)

From the repository root, try `python demo.py` on Arch or `py -3.14 demo.py` on Windows. The offline demo prices the sample café basket without installing Frappe.

15 server-side modules for ERPNext 17.0.0-dev. The eight services below extend
the seven document adapters. Use only from trusted Frappe backend code.

## Upgrade to 0.2.0

**Before writes**, follow the [database setup](docs/database.md) and supply a
stable request ID for each checkout. Review the [Python API](docs/api.md),
[engine reference](docs/engines/README.md) and [changelog](CHANGELOG.md).
The new tables live in the same site database. Run the outbox worker separately.

## Architecture

[Read the architecture guide](ARCHITECTURE.md) for the module map, order and
payment sequences, transaction boundaries, and known limitations.

Start with [orders.place](engines/orders.py) to trace a submitted sale.
Use [selling.order](engines/selling.py) when you need an unsaved draft.
The supplied ERPNext 17 development snapshot requires Python 3.14+ and Frappe 17.
The package metadata alone does not enforce those runtime requirements.

## Cafe order example

Run in a Frappe write request or background job. Supply your own master names
and delivery date. Each line marked "separate request" starts a new unit of work.

```python
from engines import catalog, orders, audit
menu = catalog.browse("Beverages")
order = orders.place("Cafe", "Student", delivery_date, {"TEA": 3}, "Retail",
                     request_id="checkout-001")  # reuse only for this purchase
# In a separate request, using the saved order name
delivery = orders.advance(order.name, "deliver")
# In a separate request
invoice = orders.advance(order.name, "invoice")
history = audit.history("Sales Order", order.name)
```

| Module | Responsibility and limits |
|---|---|
| auth | Requires a signed-in Frappe session and checks DocType and document access. No separate login store. |
| catalog | Pages through enabled saleable items and variants. Availability requires a separate warehouse check. |
| pricing | Reads current customer or fallback Item Prices for INR stock units. Accepts one trusted percentage discount. No coupon stacking or pricing rules. |
| orders | Places and submits orders, maps deliveries and invoices, cancels active orders. ERPNext enforces linked document constraints. |
| payments | Records a full captured INR Sales Invoice payment via the configured default account. No gateway calls, refunds or partial payments built in. |
| transactions | Uses the current Frappe transaction, rolls back the whole request on failure and leaves success commit to Frappe. No nested calls. |
| events | Best-effort yayyyyy_change realtime notification to the actor after commit. A separate SQL outbox supports worker retries. |
| audit | Writes timeline comments in the same transaction. History shows up to 100 matching comments. Comments are editable, not a tamper-proof ledger. |

## Integration boundaries

Never expose these functions directly as guest endpoints. Set company, customer,
price list and discount server-side. Validate cart sizes and units in your API.
The original seven adapters remain available directly and do not automatically
run these new services.

Call `payments.settle(invoice_name, reference, verify)` from a trusted job.
Supply your own server function that looks up the payment with the provider,
checks the merchant and immutable invoice binding, and returns
`payments.Capture(reference, invoice, company, "INR", amount, date, "captured")`
with amount in rupees. Never construct this object from browser claims.
The service locks the invoice and checks outstanding balance and submitted
references. It reserves the company and provider reference in the request table.
Independent writers outside this service must coordinate separately. A local rollback cannot
reverse a provider capture. Reconcile failures before retrying.

## Tests
See [benchmarks, database tests and index upgrade notes](PERFORMANCE.md).

Run `python benchmark.py --requests 2000 --workers 24` for a disposable SQLite
retry benchmark using [mock menu data](restaurant.json). It measures local storage
and quoting only. The CI workflow checks Python 3.11 and 3.14 without Frappe.


Run `python -m unittest -v` for mock tests, or
`ERPNEXT_ROOT=/path/to/erpnext-develop python -m unittest -v` to additionally
execute selected tax and outstanding methods from a trusted uploaded source tree.
See MOCK_RESULTS.txt. Live site permissions, database locking, ledger effects,
gateway settlement and realtime delivery still require staging tests.

## Original adapters

Seven server-side Python adapters for the supplied ERPNext 17.0.0-dev snapshot.
Requires an initialized Frappe site with matching ERPNext installed. The controllers,
database, permissions and posting rules stay in ERPNext. No standalone database or HTTP routes.

From the Bench directory run `env/bin/python -m pip install -e /path/to/yayyyyy`.
Use a test site and a trusted backend caller. Replace the example master names and dates.

```python
from engines import selling, tax
from engines.core import submit

order = selling.order("Demo", "Walk-in", "2027-02-01",
                      [dict(item_code="TEA", qty=2, rate=30, warehouse="Stores - D")])
order.set_missing_values()
print(tax.preview(order))  # check configured taxes before submitting
# submit(order)
# invoice = selling.invoice(order.name)
# submit(invoice)
```

Drafts may need site-specific fields, taxes, warehouse defaults, accounting dimensions,
and price lists. Review before calling submit. The caller owns commit, rollback and
retry protection. Never forward raw client payloads. Payment rows record tender only.

| Module | Calls and ERPNext source under erpnext/ |
|---|---|
| accounting | journal and payment use accounts/doctype/journal_entry and payment_entry. Submission drives accounts/general_ledger.py. |
| buying | order, receive and bill use buying/doctype/purchase_order/mapper.py for receipt and invoice drafts from submitted orders. |
| inventory | move selects receipt, issue or transfer via stock/doctype/stock_entry. Submission updates stock/stock_ledger.py. |
| manufacturing | work_order loads BOM components and operations. materials uses manufacturing/doctype/work_order/mapper.py for transfer or finish=True for manufacture. |
| selling | order, deliver and invoice use selling/doctype/sales_order/mapper.py for delivery and billing from submitted orders. |
| pos | checkout builds accounts/doctype/pos_invoice drafts for an active POS profile and session. Use ERPNext closing and consolidation separately. |
| tax | preview invokes controllers/accounts_controller.py and controllers/taxes_and_totals.py on populated drafts. Charges can include freight. |

Run `python -m unittest` for isolated tests with mocked Frappe. Before deployment
submit a receipt, manufacture, sale and POS close on a disposable site. Check quantities
by warehouse, balanced GL entries, payment allocations and tax rows against Desk.
Test cancellation and rollback there too.

ERPNext by Frappe Technologies Pvt. Ltd. and contributors. GPL v3, see LICENSE.
