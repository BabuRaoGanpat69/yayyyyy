"""Opt-in CI integration tests. Use only with an empty disposable database."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import os
from threading import Barrier
import unittest
from uuid import uuid4

from engines.storage import SQLStore
from engines.validation import Conflict

DIALECT = os.getenv("YAY_TEST_DATABASE")


@contextmanager
def connection():
    options = dict(host="127.0.0.1", user="runner", password=os.environ["YAY_TEST_PASSWORD"],
                   dbname="yay_ci")
    if DIALECT == "postgres":
        import psycopg
        db = psycopg.connect(**options, port=15432, connect_timeout=8)
    elif DIALECT == "mariadb":
        import pymysql
        options["database"] = options.pop("dbname")
        db = pymysql.connect(**options, port=13306, connect_timeout=8, read_timeout=20)
    else:
        raise ValueError("Select a disposable CI database")
    with closing(db), db.cursor() as cur:
        def execute(sql, params):
            cur.execute(sql, params)
            return cur.fetchall() if cur.description else []
        try:
            yield SQLStore(execute, DIALECT)
            db.commit()
        except BaseException:
            db.rollback()
            raise


@unittest.skipUnless(DIALECT, "Set YAY_TEST_DATABASE for disposable database tests")
class ServerDB(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with connection() as store:
            store.install()
            store.install()

    def test_concurrent_reservation(self):
        barrier = Barrier(8)
        key = uuid4().hex

        def reserve(_):
            with connection() as store:
                barrier.wait(timeout=15)
                return store.once(key, "payload", lambda: store.enqueue({"key": key}))

        with ThreadPoolExecutor(8) as pool:
            ids = list(pool.map(reserve, range(8)))
        self.assertEqual(len(set(ids)), 1)
        with connection() as store:
            rows = store.query("SELECT payload FROM yay_outbox")
            self.assertEqual(sum(key in row[0] for row in rows), 1)
        with self.assertRaises(Conflict), connection() as store:
            store.once(key, "changed", self.fail)

    def test_rollback_and_dispatch(self):
        key = uuid4().hex
        with self.assertRaises(RuntimeError), connection() as store:
            store.once(key, "original", lambda: store.enqueue({"failed": key}))
            raise RuntimeError("force rollback")
        with connection() as store:
            event = store.once(key, "retry", lambda: store.enqueue({"retry": key}))
        seen = []
        with self.assertRaises(RuntimeError), connection() as store:
            store.dispatch_batch(lambda k, payload: seen.append(k))
            raise RuntimeError("force rollback after callback")
        retried = []
        with connection() as store:
            store.dispatch_batch(lambda k, payload: retried.append(k))
            self.assertEqual(store.dispatch_batch(self.fail), 0)
            self.assertFalse(any(key in row[0] and "failed" in row[0]
                                 for row in store.query("SELECT payload FROM yay_outbox")))
        self.assertEqual(seen, retried)
        self.assertIn(event, seen)
