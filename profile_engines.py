"""Repeatable microbenchmarks for menu pricing and outbox processing."""
import json
import sqlite3
from statistics import median
from time import perf_counter
from engines.storage import SQLStore
from engines.memory import MemoryMenu
from engines.pricing import quote
from engines.repositories import Price, Product


def run():
    products = [Product(str(i), "Cup") for i in range(100)]
    prices = [Price(str(i), "Cup", 100, 1) for i in range(100)]
    menu = MemoryMenu(products, prices)
    cart = dict.fromkeys((p.item_code for p in products), 3)
    start = perf_counter()
    for _ in range(250):
        rows = quote(cart, "C", "List", discount=5, menu=menu)
        assert len(rows) == 100 and rows[-1]["rate"] == 95
    pricing = perf_counter() - start
    db = sqlite3.connect(":memory:")
    store = SQLStore(db.execute, "sqlite")
    store.install()
    db.executemany("INSERT INTO yay_outbox(event_id,payload,sent) VALUES (?, '{}', 1)",
                   ((str(i),) for i in range(20000)))
    expected = {store.enqueue({"n": n}) for n in range(200)}
    db.commit()
    sent = []
    statements = 0

    def count(sql):
        nonlocal statements
        if sql.startswith(("SELECT", "UPDATE")):
            statements += 1

    db.set_trace_callback(count)
    publish = lambda key, payload: sent.append(key)
    start = perf_counter()
    with db:
        if hasattr(store, "dispatch_batch"):
            for _ in range(4):
                store.dispatch_batch(publish, 50)
        else:
            for _ in range(200):
                store.dispatch(publish)
    elapsed = perf_counter() - start
    db.close()
    assert len(sent) == 200 and set(sent) == expected
    return {"price_100_lines_ms": pricing * 1000 / 250,
            "send_200_ms": elapsed * 1000, "queue_select_update_count": statements}


if __name__ == "__main__":
    runs = [run() for _ in range(5)]
    print(json.dumps({k: round(median(r[k] for r in runs), 3) for k in runs[0]}))
