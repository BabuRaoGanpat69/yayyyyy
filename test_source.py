"""Optional checks using selected controller methods from a trusted ERPNext checkout."""
import ast
import os
from pathlib import Path
from types import SimpleNamespace as Row
from unittest import TestCase, skipUnless
from unittest.mock import Mock
from test_engines import Draft, pos, tax, site

root = os.getenv("ERPNEXT_ROOT")


def methods(path, names):
    source = Path(root, "erpnext", path)
    tree = ast.parse(source.read_text())
    funcs = [f for c in tree.body if isinstance(c, ast.ClassDef)
             for f in c.body if isinstance(f, ast.FunctionDef) and f.name in names]
    scope = dict(flt=lambda n, p=None: float(n) if p is None else round(float(n),p),
                 cint=int, NOT_APPLICABLE_TAX=object())
    exec(compile(ast.Module(body=funcs, type_ignores=[]), str(source), "exec"),scope)
    return type("Controller", (), {name: scope[name] for name in names})


@skipUnless(root, "Set ERPNEXT_ROOT to a trusted ERPNext checkout")
class SourceTests(TestCase):
    def test_basket(self):
        calc = methods("controllers/taxes_and_totals.py", [
            "calculate_net_total","get_current_tax_and_net_amount","_get_tax_rate","calculate_totals"])()
        site.new_doc.side_effect = lambda kind: Draft(doctype=kind, docstatus=0)
        doc = pos.checkout("Cafe","Student","Counter",
                           [dict(qty=3,rate=40),dict(qty=2,rate=90)], {"Cash":100,"UPI":215})
        calc.doc = doc
        doc.currency = "INR"
        doc.conversion_rate = 1
        doc.precision.return_value = 2
        doc.get.side_effect = lambda key: getattr(doc,key)
        calc._items = [Row(qty=i["qty"], amount=n, base_amount=n, net_amount=n, base_net_amount=n)
                       for i in doc.items for n in [i["qty"]*i["rate"]]]
        calc.grand_total_diff = 0
        calc._set_in_company_currency = calc.set_rounded_total = calc.set_item_wise_tax = Mock()
        def recalculate():
            calc.calculate_net_total()
            subtotal = doc.net_total
            for row in doc.taxes:
                row.tax_amount = sum(calc.get_current_tax_and_net_amount(i,row,{})[1] for i in calc._items)
                subtotal += row.tax_amount
                row.total = subtotal
            calc.calculate_totals()
        doc.calculate_taxes_and_totals.side_effect = recalculate
        for rates, expected in [([],300),([5],315),([2.5,2.5],315),([18],354)]:
            with self.subTest(rates=rates):
                doc.taxes = [Row(rate=r,account_head=str(i),charge_type="On Net Total",
                                 included_in_print_rate=0,get=lambda key:False) for i,r in enumerate(rates)]
                result = tax.preview(doc)
                self.assertEqual((result["net"],result["charges"],result["total"]),(300,expected-300,expected))
                if expected == 315:
                    self.assertEqual(sum(p["amount"] for p in doc.payments),result["total"])

    def test_outstanding(self):
        doc = methods("accounts/doctype/pos_invoice/pos_invoice.py",["set_outstanding_amount"])()
        doc.precision = lambda field: 2
        doc.rounded_total = doc.write_off_amount = 0
        doc.grand_total = 300
        for doc.paid_amount, expected in [(1,299),(300,0),(310,0)]:
            doc.set_outstanding_amount()
            self.assertEqual(doc.outstanding_amount, expected)
