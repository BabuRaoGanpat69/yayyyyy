# transactions

Guard the current request against nesting. Failure rolls back all writes in that transaction.

```python
transactions.atomic()
```

[Implementation](../../engines/transactions.py) · [All engines](README.md) · [Database lifecycle](../database.md)
