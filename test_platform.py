import sys
from types import SimpleNamespace as Row
from unittest import TestCase
from unittest.mock import Mock, patch
from test_engines import Draft, site
from engines.memory import MemoryRequests
with patch.dict(sys.modules, frappe=site):
    from engines import auth, catalog, pricing, orders, events, transactions, audit, payments


class Platform(TestCase):
    def setUp(self):
        site.reset_mock(side_effect=True)
        site.db.exists.return_value = False
        site.session.user = "staff@example.test"
        self.enterContext(patch.dict(sys.modules, frappe=site))
        self.requests = MemoryRequests()
        for module in (orders, payments):
            self.enterContext(patch.object(module, "store", return_value=self.requests))
        self.queue = self.enterContext(patch.object(events, "store")).return_value
        site.utils.nowdate.return_value = "2027-01-01"
        site._dict.side_effect = lambda **kw: Row(**kw)
        def new_doc(kind):
            doc = Draft(doctype=kind, docstatus=0, currency="INR", taxes=[],
                        grand_total=315, net_total=300, total_taxes_and_charges=15)
            doc.name = "SO1"
            return doc
        site.new_doc.side_effect = new_doc
        self.docs = {
            "Item": Row(item_code="TEA", stock_uom="Cup", is_sales_item=True, disabled=False, has_variants=False),
            "Customer": Row(name="Student",disabled=False),
            "Price List": Row(name="Cafe",enabled=True,selling=True,currency="INR"),
            "Item Price": Row(packing_unit=1),
            "Sales Order": Draft(docstatus=1,status="To Deliver and Bill"),
            "Sales Invoice": Row(docstatus=1,company="Cafe",currency="INR",customer="Student",outstanding_amount=315,is_return=False)}
        for kind, doc in self.docs.items():
            doc.doctype = kind
        site.get_doc.side_effect = lambda kind, name, **kwargs: self.docs[kind]
        self.prices = [Row(name="P1",item_code="TEA",price_list_rate=100,packing_unit=1,
                           uom="Cup",supplier=None,customer=None,batch_no=None,
                           valid_from=None,valid_upto=None)]
        def listing(kind, **kwargs):
            if kind == "Item":
                return [] if self.docs["Item"].disabled else [self.docs["Item"]]
            return self.prices
        site.get_list.side_effect = listing
        self.capture = payments.Capture("R1","INV1","Cafe","INR","315","2027-01-01","captured")
        self.entry = Draft(doctype="Payment Entry",docstatus=0,payment_type="Receive",
            paid_amount=315,received_amount=315,company="Cafe",paid_to_account_currency="INR",
            paid_from_account_currency="INR",party_type="Customer",party="Student",
            unallocated_amount=0,references=[Row(reference_doctype="Sales Invoice",
            reference_name="INV1",allocated_amount=315)])
        self.entry.name="PE1"

    def place(self):
        return orders.place("Cafe","Student","2027-01-02",{"TEA":3},"Cafe",request_id="cart-1")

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
        self.prices.clear()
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

    def test_replay_and_conflict(self):
        self.place()
        self.assertIs(self.place(), self.docs["Sales Order"])
        self.queue.enqueue.assert_called_once()
        site.new_doc.assert_called_once()
        with self.assertRaises(ValueError):
            orders.place("Cafe","Student","2027-01-02",{"TEA":4},"Cafe",request_id="cart-1")

    def test_fallback(self):
        from copy import copy
        first = copy(self.prices[0])
        first.customer, first.packing_unit, first.price_list_rate = "Student", 6, 80
        self.prices.append(first)
        for qty in range(1,13):
            row = pricing.quote({"TEA":qty},"Student","Cafe")[0]
            self.assertEqual(row["rate"], 80 if qty % 6 == 0 else 100)

    def test_batch(self):
        from copy import copy
        codes = [f"SKU{i}" for i in range(50)]
        items = [Row(item_code=code,stock_uom="Cup") for code in codes]
        prices = [copy(self.prices[0]) for _ in codes]
        for price, code in zip(prices,codes):
            price.item_code = code
        site.get_list.side_effect = [items, prices]
        self.assertEqual(len(pricing.quote(dict.fromkeys(codes,1),"Student","Cafe")),50)
        self.assertEqual(site.get_list.call_count,2)
        self.assertEqual(site.get_doc.call_count,2)

    def test_invalid_allocation(self):
        for key, value in [("party","Other"),("unallocated_amount",315),("references",[]),
                           ("references",[Row(reference_doctype="Sales Invoice",
                                              reference_name="INV2",allocated_amount=315)])]:
            with patch.object(self.entry,key,value), self.assertRaises(ValueError):
                payments.validate_allocation(self.entry,"Student","INV1",315)

    def test_delivery_guard(self):
        order = self.docs["Sales Order"]
        order.per_delivered = 100
        with patch.object(orders.selling,"deliver") as mapper, self.assertRaises(ValueError):
            orders.advance("SO1","deliver")
        mapper.assert_not_called()
        order.per_delivered = 50
        order.items = [Row(name="L",qty=4,delivered_qty=2)]
        delivery = Row(items=[Row(so_detail="L",qty=2),Row(so_detail="L",qty=1)])
        with patch.object(orders.selling,"deliver",return_value=delivery), self.assertRaises(ValueError):
            orders.advance("SO1","deliver")

    def test_unavailable_prices(self):
        for field, value in (("customer","Other"),("valid_from","2028-01-01"),
                             ("valid_upto","2026-12-31"),("supplier","S"),("batch_no","B")):
            with patch.object(self.prices[0],field,value), self.assertRaises(ValueError):
                self.place()

    def test_split_allocation(self):
        self.entry.references = [Row(reference_doctype="Sales Invoice",reference_name="INV1",
                                     allocated_amount=a) for a in (200,115)]
        payments.validate_allocation(self.entry,"Student","INV1",315)
        self.entry.references[0].allocated_amount = 199
        with self.assertRaises(ValueError):
            payments.validate_allocation(self.entry,"Student","INV1",315)
