"""Database and concurrency checks using independent SQLite connections."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from engines.storage import SQLStore
from engines.validation import Conflict, positive, identifier
from engines.repositories import remember, Product, Price
from engines.memory import MemoryMenu
from engines.pricing import quote


def open_store(connection):
    return SQLStore(connection.execute, "sqlite")


class Storage(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "site.db"
        self.conn = self.enterContext(closing(sqlite3.connect(self.path)))
        self.store = open_store(self.conn)
        self.store.install()
        self.store.install()

    def test_concurrent_retry(self):
        def submit(_):
            with closing(sqlite3.connect(self.path,timeout=15)) as db, db:
                service = open_store(db)
                return remember(service, "cafe", "1", {"tea":3},
                                lambda: service.enqueue({"item":"tea"}))
        with ThreadPoolExecutor(12) as pool:
            ids = list(pool.map(submit,range(100)))
        self.assertEqual(len(set(ids)),1)
        self.assertEqual(self.conn.execute("SELECT count(*) FROM yay_outbox").fetchone()[0],1)
        with self.assertRaises(Conflict), self.conn:
            remember(self.store,"cafe","1",{"tea":4},lambda:"unexpected")

    def test_rollback(self):
        def failure():
            self.store.enqueue({"order":1})
            raise RuntimeError
        with self.assertRaises(RuntimeError), self.conn:
            self.store.once("same","input",failure)
        self.assertFalse(self.store.dispatch(self.fail))
        with self.conn:
            self.assertEqual(self.store.once("same","new",lambda:"SO1"),"SO1")

    def test_retry_event(self):
        with self.conn:
            key = self.store.enqueue({"order":1})
        with self.assertRaises(RuntimeError), self.conn:
            self.store.dispatch(lambda *_: self.fail_send())
        sent = []
        with self.conn:
            self.assertTrue(self.store.dispatch(lambda k,p: sent.append((k,p))))
            self.assertFalse(self.store.dispatch(self.fail))
        self.assertEqual(sent,[(key,{"order":1})])

    def fail_send(self):
        raise RuntimeError("offline")

    def test_limits(self):
        for value in ("1e400","1e-400",True,"NaN",0,-1,"no",9007199254740993):
            with self.assertRaises(ValueError):
                positive(value)
        for name in (" ", "", " Cafe", None):
            with self.assertRaises(ValueError):
                identifier(name)

    def test_menu(self):
        menu = MemoryMenu([Product("Tea","Cup")],[Price("Tea","Cup",80,6),Price("Tea","Cup",100)])
        self.assertEqual(quote({"Tea":2},"C","P",menu=menu)[0]["rate"],100)
