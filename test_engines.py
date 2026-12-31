import sys
import unittest
from unittest.mock import MagicMock
from contextlib import contextmanager
from types import SimpleNamespace

site = MagicMock()


@contextmanager
def fake_site():
    # Restore only frappe. Restoring all of sys.modules reloads Decimal and
    # application classes imported inside this block on some Python versions.
    missing = object()
    old = sys.modules.get("frappe", missing)
    sys.modules["frappe"] = site
    try:
        yield
    finally:
        if old is missing:
            del sys.modules["frappe"]
        else:
            sys.modules["frappe"] = old


with fake_site():
    from engines import accounting, buying, inventory, manufacturing, selling, pos, tax, core


class Draft(MagicMock):
    def update(self, values):
        self.__dict__.update(values)


class Tests(unittest.TestCase):
    def setUp(self):
        site.new_doc.side_effect = lambda kind: Draft(doctype=kind, docstatus=0)

    def test_balanced(self):
        a, b = accounting.journal("C", "2026-01-01", "A", "B", "9.10").accounts
        self.assertEqual(a["debit_in_account_currency"], b["credit_in_account_currency"])

    def test_invalid(self):
        for n in ("NaN", 0, -1, "Infinity"):
            with self.assertRaises(ValueError):
                core.positive(n)

    def test_orders(self):
        rows = [dict(item_code="R", qty=2)]
        self.assertEqual(buying.order("C", "S", "2026-01-01", rows).supplier, "S")
        self.assertEqual(selling.order("C", "K", "2026-01-01", rows).customer, "K")

    def test_stock(self):
        for params, kind in [(dict(source="A"), "Issue"), (dict(target="B", rate=5), "Receipt"),
                             (dict(source="A", target="B"), "Transfer")]:
            self.assertEqual(inventory.move("C", "X", 2, **params).purpose, "Material " + kind)
        with self.assertRaises(ValueError):
            inventory.move("C", "X", 2, source="A", target="A")

    def test_bom(self):
        doc = manufacturing.work_order("C", "X", "BOM", 3, "W", "F")
        doc.set_required_items.assert_called_once()
        doc.set_work_order_operations.assert_called_once()

    def test_split(self):
        doc = pos.checkout("C", "K", "P", [dict(item_code="X", qty=1)], {"Cash": 2, "Card": 3})
        self.assertEqual(sum(p["amount"] for p in doc.payments), 5)

    def test_tax(self):
        doc = Draft(docstatus=0, net_total=100, grand_total=105, currency="INR",
                    total_taxes_and_charges=5, taxes=[SimpleNamespace(account_head="T", tax_amount=5)])
        self.assertEqual(tax.preview(doc)["rows"], [("T", 5)])
        doc.calculate_taxes_and_totals.assert_called_once()

    def test_submission(self):
        doc = Draft(docstatus=0)
        core.submit(doc)
        doc.insert.assert_called_once()
        doc.submit.assert_called_once()
        doc.docstatus = 1
        with self.assertRaises(ValueError):
            core.submit(doc)
