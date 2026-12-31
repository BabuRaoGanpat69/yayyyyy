# auth

Require a signed-in identity. Check access on the concrete record after loading it.

```python
auth.require(kind, action='read', doc=None)
auth.load(kind, name, action='read', *, lock=False)
```

[Implementation](../../engines/auth.py) · [All engines](README.md) · [Database lifecycle](../database.md)
