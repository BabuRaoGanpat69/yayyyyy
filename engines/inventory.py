from .core import draft, positive, identifier


def move(company, item, qty, *, source=None, target=None, rate=None):
    for value in (company, item, source, target):
        if value is not None:
            identifier(value)
    if source == target:
        raise ValueError("Specify at least one warehouse and distinct endpoints")
    # Both endpoints mean transfer. A source alone issues stock, a target alone receives it.
    purpose = "Material Transfer" if source and target else (
        "Material Issue" if source else "Material Receipt")
    row = dict(item_code=item, qty=positive(qty), s_warehouse=source, t_warehouse=target)
    # Only incoming stock without a source needs a supplied valuation rate.
    if not source:
        if not target or rate is None:
            raise ValueError("Receipt requires warehouse and rate")
        row.update(basic_rate=positive(rate), set_basic_rate_manually=1)
    elif rate is not None:
        raise ValueError("Outgoing stock uses ledger valuation")
    doc = draft("Stock Entry", company=company, purpose=purpose, items=[row])
    doc.set_stock_entry_type()
    return doc
