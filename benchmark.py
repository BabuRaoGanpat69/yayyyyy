"""Exercise storage retries against a disposable local database."""
import argparse
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from engines.memory import MemoryMenu
from engines.pricing import quote
from engines.repositories import Price, Product, remember
from engines.storage import SQLStore


def benchmark(requests, workers):
    if not 1 <= workers <= 64 or not 1 <= requests <= 100000:
        raise ValueError("Use 1–64 workers and 1–100000 requests")
    data = json.loads(Path(__file__).with_name("restaurant.json").read_text())
    menu = MemoryMenu([Product(*r) for r in data["products"]], [Price(*r) for r in data["prices"]])
    unique = max(1, requests // 10)
    with TemporaryDirectory() as folder:
        path = Path(folder) / "bench.sqlite"
        with closing(sqlite3.connect(path)) as db:
            SQLStore(db.execute, "sqlite").install()

        def run(index):
            started = perf_counter()
            with closing(sqlite3.connect(path, timeout=30)) as conn, conn:
                store = SQLStore(conn.execute, "sqlite")

                def create():
                    rows = quote(data["cart"], data["customer"], data["price_list"], menu=menu)
                    return store.enqueue({"items": rows})

                key = remember(store, data["company"], index % unique, data["cart"], create)
            return key, (perf_counter() - started) * 1000

        start = perf_counter()
        with ThreadPoolExecutor(workers) as pool:
            results = list(pool.map(run, range(requests)))
        elapsed = perf_counter() - start
        with closing(sqlite3.connect(path)) as db:
            count = db.execute("SELECT COUNT(*) FROM yay_outbox").fetchone()[0]
        if count != unique or len(set(k for k, _ in results)) != unique:
            raise AssertionError("Lost or duplicated records")
        times = sorted(t for _, t in results)
        print(json.dumps(dict(requests=requests, workers=workers, unique_events=count,
                              requests_per_second=round(requests/elapsed,1),
                              p95_ms=round(times[int(0.95*(requests-1))],2))))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--requests", type=int, default=1000)
    benchmark(**vars(parser.parse_args()))
