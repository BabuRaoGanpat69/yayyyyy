def preview(doc):
    """Recalculate a populated draft in memory, using its configured tax rows."""
    if doc.docstatus != 0:
        raise ValueError("Expected a draft")
    # The controller mutates the draft. Read totals only after recalculation.
    doc.calculate_taxes_and_totals()
    # Charges include any non-tax rows such as shipping.
    return dict(net=doc.net_total, charges=doc.total_taxes_and_charges,
                total=doc.grand_total, currency=doc.currency,
                rows=[(row.account_head, row.tax_amount) for row in doc.taxes])
