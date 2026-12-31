# How yayyyyy processes a sale

[README](README.md) · [Source](engines/) · [Workflow tests](test_platform.py)

A trusted Python caller runs these modules inside a Frappe request or background job.
All 15 modules share one Frappe site and its ERPNext documents. The library supplies
no public HTTP routes, browser UI, dedicated database or payment gateway.

**Choose the entry point by the effect you want.** Calling `selling.order` prepares a
draft. Calling `orders.place` attempts to submit a Sales Order. Neither collects money.

## Module map

Arrows show calls or dependencies. The diagram groups related modules for readability.
The same ERPNext installation handles all document types.

```mermaid
flowchart TD
    Caller[Trusted Frappe caller] --> Orders[orders]
    Caller --> Pay[payments]
    Caller --> Direct[Direct draft adapters]
    Pay --> Accounting[accounting]
    Pay -->|save| Orders
    Orders --> Requests[SQL request keys]
    Pay --> Requests
    Requests --> DB
    History --> Outbox[SQL outbox]
    Outbox --> DB
    Orders --> Quote[pricing]
    Quote --> Catalog[catalog]
    Orders --> Sales[selling and tax]
    Orders --> History[audit and events]
    Direct --> Supply[buying, inventory, manufacturing]
    Direct --> POS[pos]
    Accounting --> ERP[ERPNext controllers]
    Supply --> ERP
    POS --> ERP
    Sales --> ERP
    ERP --> DB[(Frappe site database)]
```

[auth](engines/auth.py) checks the current Frappe identity and permissions.
[transactions](engines/transactions.py) wraps the order and settlement workflows.
[core](engines/core.py) provides shared helpers for positive values, new documents and
submission. It is infrastructure shared by the 15 modules.

## Follow one order

Suppose a café sells three cups of tea at ₹100 each. With an illustrative 5% charge
and no other adjustments, the order totals ₹315. The site supplies tax rows.
The library does not hardcode a tax rate.

```mermaid
sequenceDiagram
    participant App as Trusted caller
    participant O as orders.place
    participant P as pricing and catalog
    participant E as ERPNext
    participant F as Frappe
    App->>O: Place order for three cups
    O->>F: Check Sales Order create permission
    O->>F: Reserve request ID or return authorized replay
    O->>P: Quote using server-selected price list
    P->>E: Read customer, items and prices
    P-->>O: Three units at ₹100 each
    O->>E: Build draft, fill defaults and calculate totals
    O->>E: Insert and submit Sales Order
    O->>F: Write comment and outbox row, register callback
    O-->>App: Submitted document
    App->>F: Finish successful write request
    F-->>App: Send realtime event to acting user after commit
```

1. [catalog](engines/catalog.py) lists saleable items. A menu listing says nothing about available stock.
2. [pricing](engines/pricing.py) checks the customer and INR selling list, then reads a price per stock unit. The caller must choose the discount on the server.
3. [selling](engines/selling.py) creates the draft. [orders](engines/orders.py) disables additional pricing rules and fills defaults. [tax](engines/tax.py) recalculates the draft in memory.
4. `orders.save` checks permissions and calls `core.submit`. ERPNext runs validation and document hooks. A submitted document can still roll back until Frappe commits.
5. [audit](engines/audit.py) writes a timeline comment in the transaction. [events](engines/events.py) defers a private notification to the acting user. Notification failure is logged after commit.

### What happens next

Use separate write requests for each operation. Keep the submitted order name.
In ERPNext a document's `name` is its identifier.

| Call | Result | Important boundary |
|---|---|---|
| `orders.advance(name, "deliver")` | Submitted Delivery Note | ERPNext selects deliverable rows and applies site allowances. |
| `orders.advance(name, "invoice")` | Submitted Sales Invoice | The mapper reads the Sales Order directly. Supply the returned invoice name to settlement. |
| `orders.advance(name, "cancel")` | Cancellation attempt | Existing linked documents can prevent cancellation. |
| `payments.settle(invoice, reference, verify)` | Submitted Payment Entry | Only a verified full outstanding INR amount is supported. |

## Payment verification and failure handling

```mermaid
flowchart TD
    A[Trusted job supplies payment reference] --> B[Server verifier reads provider capture]
    B --> C{Captured for this invoice in INR?}
    C -->|No| X[Reject before invoice lock]
    C -->|Yes| D[Lock invoice and compare outstanding balance]
    D --> E{Eligible and no submitted duplicate found?}
    E -->|No| R[Roll back local transaction]
    E -->|Yes| F[Map Payment Entry and check totals]
    F --> G[Submit, comment and queue event]
    F -->|Mismatch| R
    G -->|Write fails| R
    G -->|Request succeeds| H[Frappe commits and runs callback]
```

The caller supplies a trusted verifier to [payments](engines/payments.py). It must
check the provider's merchant and invoice binding. A browser receipt or success screen
is insufficient. [accounting](engines/accounting.py) asks ERPNext to prepare the payment
document. A database rollback cannot undo an external capture. If the provider succeeded
but local submission failed, reconcile the reference before trying again.

## Other document paths

| Module | Draft workflow | Who finishes it |
|---|---|---|
| [buying](engines/buying.py) | Prepare a Purchase Order, then map a submitted order to a receipt or bill. | Caller submits each document. |
| [inventory](engines/inventory.py) | Source only issues stock, target only receives stock, both transfer stock. | ERPNext applies valuation and stock ledger rules on submission. |
| [manufacturing](engines/manufacturing.py) | Expand a bill of materials into planned inputs and operations. Prepare transfers or a manufacture entry with `finish=True`. | Caller submits the Work Order and Stock Entries separately. |
| [pos](engines/pos.py) | Build a POS Invoice with a tender row per payment mode. | Caller checks the balance and manages the ERPNext POS session and closing. |
| [accounting](engines/accounting.py) | Prepare a balanced two-account journal or map an invoice to a Payment Entry. | Caller reviews the accounts and allocations before submission. |

Direct draft calls bypass the extra audit comments and events in `orders.save`.
Only the top-level workflows wrap their work in `atomic()`. That context rejects nesting.
An exception inside it rolls back the whole current transaction, including unrelated
earlier writes. Keep each request focused on a single business operation.

## Known limits and tests

- **Retries.** [Request keys](docs/database.md) coordinate orders and receipts. Only reuse an ID for the original purchase. The service checks remaining delivery quantities under an order lock. Stock reservation remains site-specific.
- **Payments.** The adapter validates customer, invoice allocations and totals before and after submission. Independent writers and external captures still need reconciliation.
- **Pricing.** The [menu adapter](engines/frappe_store.py) reads item and price batches. It checks up to 5,000 candidates and selects an eligible pack per item. Only INR stock units are supported.
- **Events.** Timeline comments are editable. A private notification runs after commit. The durable outbox needs a [worker](engines/outbox.py) with an idempotent consumer.

[Adapter tests](test_engines.py), [workflow tests](test_mock_workflows.py) and
[service tests](test_platform.py) use mocks. [Source tests](test_source.py) additionally
execute selected methods from a trusted ERPNext checkout. See the [test instructions](README.md#tests).
A live site is still needed to verify concurrent writes, stock movements, ledger balances,
permissions and provider reconciliation.
