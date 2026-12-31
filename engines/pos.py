from .core import draft, positive, identifier


def checkout(company, customer, profile, items, payments):
    """payments is a mapping of mode of payment to amount tendered."""
    if not payments or not items:
        raise ValueError("Checkout requires items and tender")
    # Keep one tender row per payment mode. A draft can still have an unpaid balance.
    rows = [dict(mode_of_payment=identifier(mode), amount=positive(value))
            for mode, value in payments.items()]
    return draft("POS Invoice", company=company, customer=customer, is_pos=1,
                 pos_profile=profile, items=items, payments=rows, update_stock=1)
