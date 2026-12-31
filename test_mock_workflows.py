"""Run alongside test_engines.py with python -m unittest -v."""
import sys
from types import SimpleNamespace as Row
from unittest import TestCase
from unittest.mock import Mock, patch
from test_engines import site, Draft
from engines import accounting, buying, core, inventory, manufacturing, pos, selling, tax


class Workflows(TestCase):
    def setUp(self):
        site.reset_mock(side_effect=True)
        site.new_doc.side_effect = lambda kind: Draft(doctype=kind, docstatus=0)
        site.get_doc.side_effect = lambda data: Row(**data)
        self.items = [dict(item_code="Tea", qty=3, rate=40), dict(item_code="Cake", qty=2, rate=90)]
        self.company = "Campus Cafe"
        self.date = "2027-01-01"

    def mapped(self, path, method, func, args, expected):
        mapper = Mock(return_value=expected)
        with patch.dict(sys.modules, {"erpnext." + path: Row(**{method:mapper})}):
            result = func(*args)
        mapper.assert_called_once_with(*args)
        self.assertIs(result, expected)

    def test_purchase(self):
        doc = buying.order(self.company, "Farm", self.date, [dict(item_code="Milk", qty=10, rate=50)])
        self.assertEqual(doc.doctype, "Purchase Order")
        self.assertEqual(doc.items[0]["qty"] * doc.items[0]["rate"], 500)
        for fn, method in [(buying.receive,"make_purchase_receipt"), (buying.bill,"make_purchase_invoice")]:
            self.mapped("buying.doctype.purchase_order.mapper",method,fn,("PO-001",),Row())

    def test_sales(self):
        doc = selling.order(self.company, "Student", self.date, self.items)
        self.assertEqual(doc.doctype, "Sales Order")
        self.assertEqual(sum(i["qty"]*i["rate"] for i in doc.items),300)
        for fn, method in [(selling.deliver,"make_delivery_note"), (selling.invoice,"make_sales_invoice")]:
            self.mapped("selling.doctype.sales_order.mapper",method,fn,("SO-001",),Row())

    def test_payment(self):
        for kind in ["Purchase Invoice","Sales Invoice"]:
            self.mapped("accounts.doctype.payment_entry.payment_entry","get_payment_entry",
                        accounting.payment,(kind,"INV-001"),Row())

    def test_materials(self):
        for finish, purpose in [(True,"Manufacture"),(False,"Material Transfer for Manufacture")]:
            fn = Mock(return_value=dict(doctype="Stock Entry",purpose=purpose))
            with patch.dict(sys.modules,{"erpnext.manufacturing.doctype.work_order.mapper":Row(make_stock_entry=fn)}):
                doc = manufacturing.materials("WO-1", 4, finish=finish)
            fn.assert_called_once_with("WO-1",purpose,4.0)
            self.assertEqual(doc.purpose,purpose)

    def test_stock_rows(self):
        balances = dict(Store=0, Kitchen=0)
        for qty, params in [(10,dict(target="Store",rate=50)),(4,dict(source="Store",target="Kitchen")),
                            (1,dict(source="Kitchen"))]:
            row = inventory.move(self.company,"Milk",qty,**params).items[0]
            if row["s_warehouse"]:
                balances[row["s_warehouse"]] -= row["qty"]
            if row["t_warehouse"]:
                balances[row["t_warehouse"]] += row["qty"]
        self.assertEqual(balances,dict(Store=6,Kitchen=3))

    def test_tender(self):
        doc = pos.checkout(self.company,"Student","Counter",self.items,{"Cash":100,"UPI":215})
        self.assertEqual({r["mode_of_payment"]:r["amount"] for r in doc.payments},{"Cash":100,"UPI":215})
        self.assertEqual(doc.update_stock,1)

    def test_denied(self):
        with patch.object(site,"has_permission",side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                inventory.move(self.company,"Milk",1,source="Store")
        site.new_doc.assert_not_called()

    def test_failed_insert(self):
        doc = Draft(docstatus=0)
        doc.insert.side_effect = ValueError("missing company")
        with self.assertRaises(ValueError):
            core.submit(doc)
        doc.submit.assert_not_called()

    def test_existing_draft(self):
        doc = Draft(docstatus=0)
        doc.is_new.return_value = False
        core.submit(doc)
        doc.insert.assert_not_called()
        doc.submit.assert_called_once()

    def test_invalid_inputs(self):
        for fn,args in [(tax.preview,(Row(docstatus=1),)),
                        (pos.checkout,(self.company,"Student","Counter",self.items,{})),
                        (accounting.journal,(self.company,self.date,"Cash","Cash",10)),
                        (inventory.move,(self.company,"Milk",1))]:
            with self.subTest(fn=fn), self.assertRaises(ValueError):
                fn(*args)
