# Performance and regression checks

Baseline commit 11f874a on erp-reliability. The same Python 3.12 host ran both
versions. These measurements exclude Frappe, HTTP and external delivery costs.

| Local median | Before | After |
|---|---:|---:|
| 100-line in-memory quote | 1.327 ms | 0.690 ms |
| Drain 200 pending events behind 20,000 sent rows | 211.971 ms | 2.705 ms |
| SQLite SELECT and UPDATE statements per drain | 400 | 12 |
| 24-worker retry workload, requests per second | 1,277.3 | 1,217.2 |
| 24-worker retry workload, p95 per run | 79.44 ms | 80.55 ms |

Run `python profile_engines.py` for five samples of pricing and dispatch. Copy
that script into the baseline checkout for comparison. Each sample quotes 250
carts and drains one in-memory SQLite queue with a local callback. Batches contain
50 events. Timing varies by machine. No network delivery is measured.

For the retry test run `python benchmark.py --requests 2000 --workers 24`.
Five alternating baseline and candidate trials each produced 200 unique events.
Throughput varied substantially (949–1,663 baseline and 1,102–1,314 candidate).
The median declined by 4.7%. This write-heavy test opens a connection per request
and maintains an additional index. No overall throughput improvement is claimed.

## Rollout

Rerun [install](docs/database.md) in a maintenance window to create the
yay_pending_events index on existing sites. The index adds write cost and storage.
Limit batch size for slow callbacks. A crash can replay every event in the batch.
Consumers must deduplicate by event ID. Database locks are held through commit.

## Tests

- test_reliability.py covers 1,000 deterministic pricing cases, partial failure,
  competing payloads, index upgrade and concurrent SQLite consumers.
- test_server_db.py uses disposable PostgreSQL and MariaDB services in CI with
  eight concurrent connections. It tests the SQL layer through native drivers.
  Never point this suite at a live site. It dispatches all pending test events.
- Local discovery skips the two server checks. Two additional tests require
  ERPNEXT_ROOT pointing to a trusted ERPNext source tree. Frappe transactions,
  accounting and stock hooks still need separate live-site integration checks.
