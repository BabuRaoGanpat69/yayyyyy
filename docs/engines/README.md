# Engine reference

Each page links to the implementation and lists Python signatures. See the [workflow guide](../../ARCHITECTURE.md).

- [accounting](accounting.md) — Prepare balanced journals or payment drafts. Validate the target account before submitting.
- [audit](audit.md) — Add a searchable timeline comment. Users with edit permissions may change it.
- [auth](auth.md) — Require a signed-in identity. Check access on the concrete record after loading it.
- [buying](buying.md) — Create purchase orders and map submitted orders to receipt or billing drafts.
- [catalog](catalog.md) — Page through enabled saleable items. Item listing does not reserve stock.
- [events](events.md) — Persist an outbox payload in the write transaction and queue a private notification.
- [inventory](inventory.md) — Use source and target for transfers. Supply a rate only on incoming receipts.
- [manufacturing](manufacturing.md) — Expand a BOM and prepare material transfers or finished goods entries.
- [orders](orders.md) — Use one request key per order. Approval, delivery and billing obey ERPNext hooks.
- [payments](payments.md) — Require a trusted provider capture. Verify receipt totals, invoice references and customer.
- [pos](pos.md) — Build split tender rows. A positive payment alone does not prove full settlement.
- [pricing](pricing.md) — Resolve stock-unit rates and round a server-authorized discount to paise.
- [selling](selling.md) — Prepare sales drafts without committing them. Use orders for managed submissions.
- [tax](tax.md) — Recalculate a populated draft. Charges can include freight and other adjustments.
- [transactions](transactions.md) — Guard the current request against nesting. Failure rolls back all writes in that transaction.
