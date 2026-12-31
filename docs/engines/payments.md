# payments

Require a trusted provider capture. Verify receipt totals, invoice references and customer.

```python
payments.settle(invoice, reference, verify)
payments.validate_allocation(entry, customer, invoice, amount)
```

[Implementation](../../engines/payments.py) · [All engines](README.md) · [Database lifecycle](../database.md)
