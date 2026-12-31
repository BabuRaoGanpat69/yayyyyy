from decimal import Decimal, InvalidOperation
from .config import MAX_VALUE, MAX_DECIMALS, MAX_LINES


class InvalidInput(ValueError):
    """A caller-supplied field is invalid."""


class Conflict(ValueError):
    """A previously used key or document state conflicts with this operation."""


def identifier(value):
    if (not isinstance(value, str) or not value or value.strip() != value
            or len(value) > 140 or not value.isprintable()):
        raise InvalidInput("Expected a nonblank identifier of at most 140 characters")
    return value


def positive(value, *, zero=False):
    # Bounded integers fit exactly in both Decimal and binary64.
    if type(value) is int and (0 if zero else 1) <= value <= MAX_VALUE:
        return Decimal(value)
    try:
        amount = value if type(value) is Decimal else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise InvalidInput("Invalid number") from exc
    if (not amount.is_finite() or amount < 0 or (not zero and not amount)
            or amount > MAX_VALUE or amount.as_tuple().exponent < -MAX_DECIMALS
            or Decimal(str(float(amount))) != amount):
        raise InvalidInput("Number outside supported range or precision")
    return amount


def basket(cart):
    if not isinstance(cart, dict) or not 1 <= len(cart) <= MAX_LINES:
        raise InvalidInput("Invalid cart size")
    return {identifier(code): positive(qty) for code, qty in cart.items()}
