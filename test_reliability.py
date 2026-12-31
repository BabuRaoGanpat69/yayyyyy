"""Regression tests for pricing, retries and multi-worker outbox delivery."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from decimal import Decimal, ROUND_HALF_UP
from random import Random
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest

from engines.memory import MemoryMenu
from engines.pricing import quote
from engines.repositories import Price, Product
from engines.storage import SQLStore
from engines.validation import positive, Conflict


class QueueTests(unittest.TestCase):
    def setUp(self):
        path = self.enterContext(TemporaryDirectory())
        self.path = Path(path) / "site.db"
        self.db = self.enterContext(closing(sqlite3.connect(self.path)))
        self.store = SQLStore(self.db.execute, "sqlite")
        self.store.install()

    def populate(self, n):
        with self.db:
            return {self.store.enqueue({"i": i}) for i in range(n)}

    def test_upgrade_existing_site(self):
        self.db.execute("DROP INDEX yay_pending_events")
        before = self.populate(10)
        self.store.install()
        self.store.install()
        plan = self.db.execute("EXPLAIN QUERY PLAN SELECT event_id,payload FROM yay_outbox "
                               "WHERE sent=0 ORDER BY created_at,event_id LIMIT 50").fetchall()
        self.assertIn("yay_pending_events", str(plan))
        self.assertEqual(before, {r[0] for r in self.db.execute("SELECT event_id FROM yay_outbox")})

    def test_invalid_batch(self):
        for size in (0, -1, 501, 1.5, True, "10"):
            with self.subTest(size=size), self.assertRaises(ValueError):
                self.store.dispatch_batch(self.fail, size)

    def test_empty_batch(self):
        with self.db:
            self.assertEqual(self.store.dispatch_batch(self.fail), 0)

    def test_partial_failure_redelivers_same_ids(self):
        expected = self.populate(8)
        attempted = []
        def fail(key, payload):
            attempted.append(key)
            if len(attempted) == 3:
                raise RuntimeError("Receiver offline")
        with self.assertRaises(RuntimeError), self.db:
            self.store.dispatch_batch(fail)
        delivered = []
        with self.db:
            self.assertEqual(self.store.dispatch_batch(lambda k, p: delivered.append(k)), 8)
        self.assertEqual(attempted, delivered[:3])
        self.assertEqual(set(delivered), expected)

    def test_batch_statement_count(self):
        self.populate(500)
        statements = []
        self.db.set_trace_callback(statements.append)
        with self.db:
            self.assertEqual(self.store.dispatch_batch(lambda *_: None, 500), 500)
        operations = [s for s in statements if s.startswith(("SELECT", "UPDATE"))]
        self.assertEqual(len(operations), 3)

    def test_multiworker_dispatch(self):
        expected = self.populate(257)
        def drain(_):
            keys = []
            with closing(sqlite3.connect(self.path, timeout=15)) as db:
                store = SQLStore(db.execute, "sqlite")
                while True:
                    with db:
                        if not store.dispatch_batch(lambda k, p: keys.append(k), 11):
                            return keys
        with ThreadPoolExecutor(8) as pool:
            keys = [k for batch in pool.map(drain, range(8)) for k in batch]
        self.assertEqual(len(keys), len(expected))
        self.assertEqual(set(keys), expected)

    def test_competing_payloads(self):
        def submit(n):
            with closing(sqlite3.connect(self.path, timeout=15)) as db:
                store = SQLStore(db.execute, "sqlite")
                try:
                    with db:
                        return store.once("cart", str(n % 2), lambda: store.enqueue({"n": n}))
                except Conflict:
                    return None
        with ThreadPoolExecutor(10) as pool:
            results = list(pool.map(submit, range(100)))
        self.assertEqual(results.count(None), 50)
        self.assertEqual(len(set(results)), 2)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM yay_outbox").fetchone()[0], 1)

    def test_replay_preserves_original_result(self):
        with self.db:
            self.store.once("cart", "tea", lambda: "SO1")
        self.assertEqual(self.store.once("cart", "tea", self.fail), "SO1")
        with self.assertRaises(Conflict):
            self.store.once("cart", "cake", self.fail)

    def test_server_parameter_binding(self):
        for dialect in ("mariadb", "postgres"):
            commands = []
            def execute(sql, params):
                commands.append((sql, params))
                return [("a", "{}"), ("b", "{}")] if sql.startswith("SELECT") else []
            store = SQLStore(execute, dialect)
            self.assertEqual(store.dispatch_batch(lambda *_: None, 2), 2)
            self.assertIn("LIMIT %s FOR UPDATE", commands[0][0])
            self.assertEqual(commands[0][1], (2,))
            self.assertIn("IN (%s,%s)", commands[1][0])
            self.assertEqual(commands[1][1], ("a", "b"))


class PricingTests(unittest.TestCase):
    def test_randomized_decimal_parity(self):
        rng = Random(291)
        for _ in range(1000):
            base = Decimal(rng.randrange(100, 1000000)) / 100
            pct = Decimal(rng.randrange(0, 9901)) / 100
            expected = (base * (100-pct) / 100).quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)
            menu = MemoryMenu([Product("T", "Cup")], [Price("T","Cup",base)])
            line, = quote({"T":2}, "C", "Retail", discount=pct, menu=menu)
            self.assertEqual(Decimal(str(line["rate"])), expected)

    def test_boundary_values(self):
        for n in (1, 999999999, "0.000001", "999999999.999999"):
            self.assertEqual(positive(n), Decimal(n))
        for n in (True, False, 1000000000, "0.0000001", Decimal("NaN"), Decimal("Infinity")):
            with self.assertRaises(ValueError):
                positive(n)

    def test_early_exit_after_full_quote(self):
        def candidates():
            yield Price("T","Cup",50,6)
            yield Price("T","Cup",60,1)
            self.fail("Unnecessary price scan")
        menu = MemoryMenu([Product("T","Cup")],candidates())
        self.assertEqual(quote({"T":2}, "C", "Retail", menu=menu)[0]["rate"],60)
