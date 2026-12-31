import sys
from types import SimpleNamespace as Row
from unittest import TestCase
from unittest.mock import Mock, patch
from test_engines import Draft, site
with patch.dict(sys.modules, frappe=site):
    from engines import auth, catalog, pricing, orders, events, transactions, audit, payments


class Platform(TestCase):
    def setUp(self):
        site.reset_mock(side_effect=True)
        site.db.exists.return_value = False
        site.session.user = "staff@example.test"
        site._dict.side_effect = lambda **kw: Row(**kw)
        site.new_doc.side_effect = lambda kind: Draft(doctype=kind, docstatus=0, currency="INR",
            taxes=[], grand_total=315, net_total=300, total_taxes_and_charges=15)
        self.docs = {
            "Item": Row(item_code="TEA", stock_uom="Cup", is_sales_item=True, disabled=False, has_variants=False),
            "Customer": Row(name="Student",disabled=False),
            "Price List": Row(name="Cafe",enabled=True,selling=True,currency="INR"),
            "Item Price": Row(packing_unit=1),
            "Sales Order": Draft(docstatus=1,status="To Deliver and Bill"),
            "Sales Invoice": Row(docstatus=1,company="Cafe",currency="INR",outstanding_amount=315,is_return=False)}
        for kind, doc in self.docs.items():
            doc.doctype = kind
        site.get_doc.side_effect = lambda kind, name, **kwargs: self.docs[kind]
        self.match = Mock(return_value=[Row(name="P1",price_list_rate=100)])
        mod = Row(get_item_price=self.match)
        p = patch.dict(sys.modules, {"erpnext.stock.get_item_details":mod})
        p.start()
        self.addCleanup(p.stop)
        self.capture = payments.Capture("R1","INV1","Cafe","INR","315","2027-01-01","captured")
        self.entry = Draft(doctype="Payment Entry",docstatus=0,payment_type="Receive",
            paid_amount=315,received_amount=315,company="Cafe",paid_to_account_currency="INR",
            paid_from_account_currency="INR")

    def place(self):
        return orders.place("Cafe","Student","2027-01-02",{"TEA":3},"Cafe")

    def test_order_audit_and_event(self):
        doc = self.place()
        self.assertEqual(doc.items[0]["rate"],100)
        doc.calculate_taxes_and_totals.assert_called_once()
        doc.submit.assert_called_once()
        doc.add_comment.assert_called_once()
        site.publish_realtime.assert_not_called()
        site.db.after_commit.add.call_args.args[0]()
        self.assertEqual(site.publish_realtime.call_args.kwargs["user"],site.session.user)

    def test_guest(self):
        site.session.user = "Guest"
        with self.assertRaises(PermissionError):
            self.place()
        site.new_doc.assert_not_called()

    def test_denied(self):
        self.enterContext(patch.object(site, "has_permission", side_effect=PermissionError))
        with self.assertRaises(PermissionError):
            catalog.browse()
        site.get_list.assert_not_called()

    def test_catalog(self):
        catalog.browse("Beverages")
        self.assertEqual(site.get_list.call_args.kwargs["filters"]["disabled"],0)
        self.docs["Item"].disabled = True
        with self.assertRaises(ValueError):
            self.place()

    def test_discount(self):
        self.assertEqual(pricing.quote({"TEA":2},"Student","Cafe",discount="12.5")[0]["rate"],87.5)

    def test_no_price(self):
        self.match.return_value = []
        with self.assertRaises(ValueError):
            self.place()
        site.db.rollback.assert_called_once()
        site.db.after_commit.add.assert_not_called()

    def test_nested(self):
        with self.assertRaises(RuntimeError), transactions.atomic(), transactions.atomic():
            pass
        site.db.rollback.assert_called_once()

    def test_cancel(self):
        orders.advance("SO1","cancel").cancel.assert_called_once()

    def test_closed(self):
        self.docs["Sales Order"].status="Closed"
        with self.assertRaises(ValueError):
            orders.advance("SO1","invoice")

    def test_payment(self):
        with patch.object(payments.accounting,"payment",return_value=self.entry):
            entry = payments.settle("INV1","R1",lambda ref:self.capture)
            self.assertEqual(entry.reference_no,"R1")
            entry.submit.assert_called_once()
            self.docs["Sales Invoice"].outstanding_amount = 0
            with self.assertRaises(ValueError):
                payments.settle("INV1","R1",lambda ref:self.capture)
            entry.submit.assert_called_once()

    def test_bad_capture(self):
        from dataclasses import replace
        for change in [dict(invoice="INV2"),dict(status="pending"),dict(amount="314"),
                       dict(currency="USD"),dict(company="Other"),dict(reference="R2")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                payments.settle("INV1","R1",lambda ref:replace(self.capture,**change))

    def test_audit_failure(self):
        self.entry.add_comment.side_effect = RuntimeError
        with patch.object(payments.accounting,"payment",return_value=self.entry), self.assertRaises(RuntimeError):
            payments.settle("INV1","R1",lambda ref:self.capture)
        site.db.rollback.assert_called_once()
        site.db.after_commit.add.assert_not_called()

    def test_reused_reference(self):
        site.db.exists.return_value = "PE-1"
        with self.assertRaisesRegex(ValueError, "already recorded"):
            payments.settle("INV1","R1",lambda ref:self.capture)
