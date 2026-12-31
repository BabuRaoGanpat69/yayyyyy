# How yayyyyy works, from a cup of tea to a paid invoice

Imagine running a campus café. Someone orders three teas, two slices of cake and
a sandwich. The cashier needs a price. The kitchen needs to know what to prepare.
The owner needs to know how much stock is left and whether the customer paid.
Those are separate questions. This guide shows which parts of the code answer
them, what gets saved, and what still needs an application around it.

**Follow the [erp-reliability branch](https://github.com/BabuRaoGanpat69/yayyyyy/tree/erp-reliability).**
That is the version explained here. The default `main` branch contains an earlier
implementation. If you only have ten minutes, do sections 1–3 first.

[Run the demo](#1-run-the-demo) · [Read the Python](#2-read-the-python) ·
[Pricing](#3-follow-the-price) · [ERPNext](#4-move-from-a-quote-to-a-real-site) ·
[Orders](#5-place-an-order) · [Retries](#6-handle-a-double-click) ·
[Delivery](#7-deliver-and-invoice) · [Payments](#8-record-a-payment) ·
[Stock](#9-replenish-the-kitchen) · [Events](#10-understand-what-happens-after-a-write) ·
[Tests](#11-test-your-understanding) · [File map](#12-find-your-way-around)

## 1. Run the demo

A **repository** is a project with its change history. A **branch** is a named
version of that project. `git clone` downloads a copy. `cd` changes the folder
your terminal is working in. The repository is public, so cloning needs no login.

Install Git and Python 3.11 or newer using the [platform instructions](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/RUN.md).
Open a terminal or Windows PowerShell and run these commands once.

```sh
git clone --branch erp-reliability https://github.com/BabuRaoGanpat69/yayyyyy.git
cd yayyyyy
```

If you already cloned the repository, go to its folder, check `git status` for
work you want to keep, then use `git fetch origin` and `git switch erp-reliability`.
If you downloaded a ZIP, open the extracted folder containing [demo.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/demo.py).

**Arch Linux, including Hyprland and Wayland**

```bash
python demo.py --menu
python demo.py
```

**Windows PowerShell with Python 3.14**

```powershell
py -3.14 demo.py --menu
py -3.14 demo.py
```

The first command lists available prices. The second prints this bill.

```text
TEA        3 x 100.00 = INR 300.00
CAKE       2 x 90.00 = INR 180.00
SANDWICH   1 x 120.00 = INR 120.00
Subtotal before tax: INR 600.00
```

**What just happened?** Python read a file, calculated prices in memory, printed
the result and exited. There is no web page to open. No order was saved, no
ingredients were deducted and no money changed hands. You can repeat the demo
without connecting to a database.

## 2. Read the Python

Open [restaurant.json](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/restaurant.json) beside [demo.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/demo.py). JSON is a
text format for storing data. The `cart` entry in this file looks like this.

```json
{"TEA": 3, "CAKE": 2, "SANDWICH": 1}
```

Python reads that object as a **dictionary**. Think of a lookup table. Each key
is an item code and its value is the quantity. `cart["TEA"]` returns `3`.
The cart deliberately contains quantities only. The pricing code looks up the
rates separately.

| Python you will see | How to read it |
|---|---|
| `from engines.pricing import quote` | Load the function named `quote` from the file `engines/pricing.py`. |
| `def main():` | Define a function, a named group of instructions. Indentation shows which lines belong to it. |
| `if __name__ == "__main__":` | Call the program's starting function when running this file directly. |
| `data = json.loads(...)` | Convert JSON text into Python values and give the result a name. |
| `Product(*p)` | Unpack a list. For `["TEA", "Cup"]` this calls `Product("TEA", "Cup")`. |
| `[Product(*p) for p in data["products"]]` | Build a new list by converting every product row. |
| `menu=menu` | Pass the local menu object to the function's named parameter. |
| `for row in rows:` | Run the indented lines once for each item in the result. |
| `return rows` | Send the result back to the caller. |
| `raise ValueError(...)` | Stop the current operation because an input is invalid. |
| `try` and `except` | Attempt an operation and handle a particular kind of failure. |

Try a smaller program. Start Python with `python` or `py -3.14` in the project
folder. Paste this example into the Python prompt.

```python
from engines.memory import MemoryMenu
from engines.repositories import Product, Price
from engines.pricing import quote

tea = Product("TEA", "Cup")
regular = Price("TEA", "Cup", 100)
menu = MemoryMenu([tea], [regular])
rows = quote({"TEA": 3}, "Walk-in", "Retail", menu=menu)
print(rows[0]["rate"])
print(rows[0]["qty"] * rows[0]["rate"])
```

Expected output is `100.0` followed by `300.0`. Python counts list positions
from zero, so `rows[0]` means the first item. Type `exit()` to return to the shell.

## 3. Follow the price

The menu contains two tea prices. `["TEA", "Cup", 80, 6]` means ₹80 **per cup**
when buying a multiple of six. It does not mean ₹80 for the entire pack.

```mermaid
flowchart TD
    A[Read cart and price rows] --> B[Validate quantities and discount]
    B --> C[Check the next price for this item]
    C --> D{Correct unit and pack size?}
    D -->|No| E{Another price available?}
    E -->|Yes| C
    E -->|No| F[Report missing eligible price]
    D -->|Yes| G[Discount and round the unit rate]
    G --> H[Demo multiplies rate by quantity]
```

In [pricing.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/pricing.py), `%` calculates the remainder after division.
Three cups leave a remainder of three when divided by six, so the ₹80 price is
skipped. Six cups leave zero, so the discount tier applies. The first eligible
price wins. The offline menu uses file order. On a site, customer-specific prices
take priority, followed by the most recent applicable start date.

Run `python demo.py --tea 6 --discount 10`, or use `py -3.14` instead of `python`
on Windows. Predict the subtotal before reading the last row.

| Item | Calculation | Amount |
|---|---|---:|
| Tea | 6 × ₹80 × 0.90 | ₹432 |
| Cake | 2 × ₹90 × 0.90 | ₹162 |
| Sandwich | 1 × ₹120 × 0.90 | ₹108 |
| **Subtotal** | **432 + 162 + 108** | **₹702** |

Why does the code use `Decimal`? Binary floating-point numbers cannot represent
every decimal fraction exactly. The code calculates the discount with decimal
arithmetic, rounds each unit rate to two decimal places, and then converts the
fields for ERPNext. For example, ₹10.05 at 10% off becomes ₹9.045, rounded to
₹9.05 per unit. Two units cost ₹18.10. Rounding only at the very end would give
₹18.09, so the point at which rounding happens matters.

[validation.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/validation.py) rejects blank identifiers, invalid numbers
and oversized carts. [config.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/config.py) defines the limits. Try
`python demo.py --tea 0`. The validation error is expected. To remove tea from
the basket, remove its key from the JSON cart instead of setting it to zero.

## 4. Move from a quote to a real site

An **ERP** is software that connects sales, purchases, inventory and accounts.
Here are the parts that work together when you move beyond the demo.

| Part | What it does in the café |
|---|---|
| Your application | Displays a menu, accepts a request and decides who the customer is. A QR frontend and HTTP server are outside this repository. |
| yayyyyy | Python functions that coordinate pricing, orders, payments and other workflows. An engine here is a module in one application. |
| ERPNext | Provides business documents and rules for stock, invoices, taxes and accounting. |
| Frappe | Runs ERPNext, identifies the signed-in user, checks permissions and manages database transactions. |
| Site | One configured Frappe installation with its own business records and settings. |
| Bench | The command-line tool used to manage apps and sites and start development processes. |
| Database | Persistent storage that keeps orders and other records after the Python process exits. |

A **DocType** describes the fields and behavior of a record. A **document** is
one instance of that type. For example, `Sales Order` is a DocType and `SO-001`
is an illustrative document name. The order has one customer and several child
rows, one per ordered product.

| Stage | Meaning |
|---|---|
| `frappe.new_doc(...)` | Create an object in memory with site defaults. |
| `doc.insert()` | Write a draft into the current transaction. |
| `doc.submit()` | Run ERPNext's checks and submission actions. |
| Commit | Make the transaction's database changes durable. |
| Rollback | Undo the transaction's uncommitted database changes. |

A draft has `docstatus = 0`, a submitted document has `1` and a cancelled
document has `2`. A submitted order may still be awaiting delivery or payment.

For a working site, follow [ERPNext setup](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/RUN.md#erpnext) and the [database
instructions](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/docs/database.md). Use a disposable site first. The supplied
ERPNext development version requires Python 3.14+ and matching Frappe 17.
The local demo works without those dependencies.

## 5. Place an order

Read [orders.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/orders.py) next. Start at `place`. This is an
illustrative call for a trusted backend with a configured test site. It can
submit an actual order. Do not paste it into the offline Python prompt.

```python
from engines import orders

order = orders.place(
    company="Campus Cafe",
    customer="Walk-in",
    delivery_date="2030-01-02",
    cart={"TEA": 3, "CAKE": 2, "SANDWICH": 1},
    price_list="Retail",
    request_id="checkout-0042",
)
print(order.name)
```

Replace the example date and names with valid site values. The site reads its
own prices and taxes. It never imports the demo menu automatically.

1. `atomic()` establishes a failure boundary for the request.
2. `auth.require` checks that the current user can create Sales Orders. Authentication answers “who are you?” Authorization answers “what may you do?”
3. `remember` looks for this checkout's request ID. Section 6 explains why.
4. For a new checkout, `_place` calls `pricing.quote`. The real adapter reads the customer and price list, then fetches products and prices in batches.
5. `selling.order` builds the draft. The service sets INR and disables additional pricing rules to avoid applying the same discount twice.
6. `set_missing_values` fills defaults. `tax.preview` asks the ERPNext controller to recalculate the draft. If the site applies only a hypothetical 5% charge to ₹600, the total becomes ₹630. The site decides the actual charges.
7. `save` checks permission, calls `core.submit`, adds a history comment and queues an event. Successful Frappe write requests normally commit after the handler finishes.

The inner function `create` is a **callback**. Writing `create` passes instructions
that can be invoked later. Writing `create()` would run them immediately. Delaying
creation lets `remember` decide whether an order already exists.

## 6. Handle a double click

Suppose the server saved the order but the customer's Wi-Fi disconnected before
the confirmation arrived. A retry should show the same order. This property is
called **idempotency**.

```mermaid
sequenceDiagram
    participant A as Application
    participant S as Order service
    participant D as Database
    A->>S: Checkout 0042, three teas
    S->>D: Reserve the request key
    S->>D: Save order SO-001 and the result name
    D-->>S: Commit succeeds
    S--xA: Connection drops
    A->>S: Retry 0042 with the same cart
    S->>D: Look up the stored result
    S-->>A: Return SO-001 after checking access
```

[repositories.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/repositories.py) creates two digests, short fixed-size
values derived from the input. One identifies the checkout using company,
customer and request ID. The other describes the date, cart, list and discount.
Reusing an ID for changed input raises `Conflict`. Keep numeric representations
consistent across retries. A genuinely new purchase needs a new ID.

[storage.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/storage.py) uses the unique primary key of `yay_requests`
to coordinate simultaneous attempts. A competing writer may wait for a commit or
rollback. If the first transaction fails, a later attempt can create the order.
The table stores the resulting document name. Different request IDs can create
two orders even if both baskets look identical.

The `with atomic():` block in [transactions.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/transactions.py) rolls
back the whole current transaction when an exception escapes. It does not commit
on its own. Keep unrelated writes in separate requests. The nesting guard is
local to the current execution context. Database constraints and locks coordinate
different workers.

## 7. Deliver and invoice

A Sales Order records what the café agreed to supply. A Delivery Note records
what was supplied. A Sales Invoice records what the customer owes. The three
documents can exist at different times.

| Action in a separate request | What the service does |
|---|---|
| `orders.advance(order.name, "deliver")` | Lock the order, check remaining amounts in units, map a Delivery Note and submit it. |
| `orders.advance(order.name, "invoice")` | Map a Sales Invoice from the Sales Order and submit it. |
| `orders.advance(order.name, "cancel")` | Ask ERPNext to cancel an eligible active order. Linked documents can prevent cancellation. |

A **mapper** creates one kind of document from another and carries across the
relevant fields. It saves the caller from retyping each item. For example, if
four sandwiches were ordered and two were delivered, there are two remaining.
The service subtracts each proposed delivery row from that amount. Two rows
for two and one sandwiches would exceed the limit and fail.

Advancing an order has different retry behavior from placing it. If a delivery
response is lost, inspect linked documents before retrying. An order lock also
does not reserve the last sandwich for a particular customer across all orders.

## 8. Record a payment

Imagine an invoice for ₹630. A payment provider reports that ₹630 was captured.
The provider handled the money. The ERP still needs to record which invoice
was paid.

1. A trusted server function called `verify` contacts the provider and checks the merchant and invoice binding. You supply this integration. A screenshot or browser success message is insufficient.
2. [payments.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/payments.py) checks the reference, captured status, invoice, company, currency and amount against the locked invoice.
3. A company-scoped request key guards the payment reference. A repeated capture is rejected.
4. [accounting.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/accounting.py) asks ERPNext to build a Payment Entry. The service checks the customer and every allocation before and after submission.

An **allocation** is how much of a payment belongs to a particular bill. Two
payment-term rows of ₹400 and ₹230 for the same invoice add up to ₹630. A ₹400
row for this invoice and ₹230 for another invoice fail even though the sum is
correct. The current service only accepts full INR settlement.

For a simplified credit sale, these entries show how the amounts balance.
Actual accounts depend on site configuration. Inventory costs are omitted.

| Event | Debit | Credit |
|---|---|---|
| Invoice | Customer receivable ₹630 | Sales ₹600 and tax payable ₹30 |
| Payment | Bank ₹630 | Customer receivable ₹630 |

A **receivable** is money owed to the café. The invoice increases it and the
payment clears it. A database rollback cannot reverse a payment already taken
by a provider. Match the provider reference to the ERP records before retrying.
That comparison is called **reconciliation**.

**Point of sale** means checkout at the counter. [pos.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/pos.py) can
create a POS Invoice draft with ₹200 cash and ₹430 UPI. Recording those amounts
alone proves neither provider capture nor complete settlement. The caller must
check the remaining balance and handle the POS session and closing.

## 9. Replenish the kitchen

Now trace the same café from the supplier's side.

| Module | Example | Result from the helper |
|---|---|---|
| [buying](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/buying.py) | Order 10 litres of milk at ₹50 each. | A Purchase Order draft. A submitted order can be mapped to a receipt or supplier invoice. |
| [inventory](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/inventory.py) | Receive 10 litres into Stores, transfer 4 to Kitchen, issue 1 for use. | Stock Entry drafts. After successful posting, the example leaves 6 in Stores and 3 in Kitchen, assuming zero starting balances. |
| [manufacturing](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/manufacturing.py) | Define one sandwich as two bread slices and one filling portion. | A Work Order based on a bill of materials. Ten sandwiches require 20 slices and 10 portions in this example. |

A **bill of materials**, or BOM, is a recipe for production. The work order
plans the work. `materials(..., finish=False)` prepares a transfer for production.
`finish=True` prepares a manufacture entry. The caller submits each draft.
A demo sale does not automatically consume a recipe's ingredients.

For inventory, a source alone means stock leaves, a target alone means it arrives,
and both mean a transfer. New receipts need a valuation rate. Outgoing stock
uses the site's ledger valuation. A **ledger** is a history of posted movements.

## 10. Understand what happens after a write

A successful order can produce three different records.

| Record | Question it answers |
|---|---|
| Sales Order | What did the customer order? |
| Timeline comment | Who performed this action? Comments are editable. |
| Outbox row | Which event still needs to be delivered to another system? |

[events.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/events.py) stores an event in `yay_outbox` in the same
transaction as the order and registers a private realtime notification after
commit. [outbox.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/outbox.py) lets a separate worker read pending events
and call a publisher supplied by your application.

Suppose a kitchen screen receives an event and the worker crashes before marking
it sent. The next worker may send it again. A kitchen application should remember
the event ID and ignore a duplicate. This is **at-least-once delivery**. A kitchen
screen, scheduler and publisher are integrations you would still need to build.

The index on `sent`, `created_at` and `event_id` helps find pending events
without scanning the entire history. Batching reduces database round trips.
A failed batch may replay several events, so keep each consumer safe to retry.

## 11. Test your understanding

Run these from the project root. Windows users can replace `python` with
`py -3.14`. No live café data is needed.

```bash
python -m unittest -v test_reliability.PricingTests
python -m unittest -v test_storage.Storage.test_concurrent_retry
python -m unittest discover -v
python benchmark.py --requests 1000 --workers 12
python profile_engines.py
```

| What you see | What it means |
|---|---|
| `ok` | That test's checks passed. |
| `skipped` | A dependency or optional environment was absent. Four skips are expected on a basic local run. |
| `FAIL` | A check got a different value than expected. |
| `ERROR` | The test raised an unexpected exception. Read the last line of the traceback first. |
| `unique_events` | The retry benchmark creates repeated requests. With 1,000 requests it expects 100 unique events. |
| `p95_ms` | About 95% of measured requests finished within this many milliseconds. |

A **mock** stands in for a real dependency. The workflow tests simulate Frappe
documents. SQLite tests use a real local database. CI also checks the SQL layer
on MariaDB and PostgreSQL. These tests do not prove that a live ERPNext site
posts the correct ledger entries. Use a disposable site to check those.

### Three exercises

1. Change the tea count to 5, then 6. Why does the subtotal fall from ₹800 to ₹780 before discounts? Check which pack price applies.
2. Change the sandwich price in a copy of `restaurant.json` from ₹120 to ₹150. Run the original basket again. It should total ₹630 before tax. Restore the fixture after experimenting.
3. Open [the retry test](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/test_storage.py) and find `range(100)`. Why are there 100 calls and one event? Follow the same key into `SQLStore.once`.

## 12. Find your way around

| Where to look | What to learn |
|---|---|
| [demo.py](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/demo.py), [restaurant.json](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/restaurant.json) | Program entry point and sample data |
| [catalog](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/catalog.py), [pricing](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/pricing.py), [tax](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/tax.py) | Available products, prices and charges |
| [selling](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/selling.py), [orders](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/orders.py), [pos](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/pos.py) | Customer transactions and checkout |
| [buying](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/buying.py), [inventory](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/inventory.py), [manufacturing](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/manufacturing.py) | Supplier and production workflows |
| [accounting](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/accounting.py), [payments](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/payments.py) | Journals, invoice payments and allocations |
| [auth](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/auth.py), [transactions](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/transactions.py), [audit](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/audit.py), [events](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/events.py) | Permissions, rollback, history and notifications |
| [core](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/core.py), [validation](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/validation.py), [config](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/config.py) | Shared document helpers, input checks and limits |
| [repositories](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/repositories.py), [memory](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/memory.py), [frappe_store](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/frappe_store.py) | The same menu or request interface can have different implementations. Tests can use memory instead of a site. |
| [storage](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/storage.py), [outbox](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/engines/outbox.py) | Database operations and event delivery |
| [Architecture](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/ARCHITECTURE.md), [API](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/docs/api.md), [database](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/docs/database.md) | Detailed design and installation requirements |
| [Performance](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/PERFORMANCE.md), [CI workflow](https://github.com/BabuRaoGanpat69/yayyyyy/blob/erp-reliability/.github/workflows/tests.yml) | Measurements and automatic checks run by GitHub |

If you get stuck, start at the last function whose output you understand. Print
its result in the offline example, change one input and predict what the next
function will receive. For the first experiment, try five cups versus six.
