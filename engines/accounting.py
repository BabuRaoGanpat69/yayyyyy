from .core import draft, positive


def journal(company, posting_date, debit, credit, amount):
    """Two accounts in company currency."""
    if debit == credit:
        raise ValueError("Choose distinct accounts")
    # Use the same amount on opposite sides so the two journal rows balance.
    amount = positive(amount)
    return draft("Journal Entry", company=company, voucher_type="Journal Entry",
                 posting_date=posting_date, accounts=[
                     dict(account=debit, debit_in_account_currency=amount),
                     dict(account=credit, credit_in_account_currency=amount)])


def payment(invoice_type, name):
    from erpnext.accounts.doctype.payment_entry.payment_entry import get_payment_entry
    if invoice_type not in ("Purchase Invoice", "Sales Invoice"):
        raise ValueError("Expected an invoice")
    # ERPNext builds a draft from the invoice. No money moves here.
    return get_payment_entry(invoice_type, name)
