# yayyyyy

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
