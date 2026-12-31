# orders

Use one request key per order. Approval, delivery and billing obey ERPNext hooks.

```python
orders.save(doc, action, *, submit=True)
orders.place(company, customer, delivery_date, cart, price_list, *, request_id, discount=0)
orders.advance(name, action)
```

[Implementation](../../engines/orders.py) · [All engines](README.md) · [Database lifecycle](../database.md)
