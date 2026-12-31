def preview(doc):
    """Recalculate a populated draft in memory, using its configured tax rows."""
    if doc.docstatus != 0:
        raise ValueError("Expected a draft")
    doc.calculate_taxes_and_totals()
    return dict(net=doc.net_total, charges=doc.total_taxes_and_charges,
                total=doc.grand_total, currency=doc.currency,
                rows=[(row.account_head, row.tax_amount) for row in doc.taxes])
