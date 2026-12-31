"""SQL primitives. The outer request owns commit and rollback."""
import json
from uuid import uuid4
from .validation import Conflict, identifier

DDL = (
    """CREATE TABLE IF NOT EXISTS yay_requests (
        request_key VARCHAR(64) PRIMARY KEY, fingerprint VARCHAR(64) NOT NULL,
        result_name VARCHAR(140), created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS yay_outbox (
        event_id VARCHAR(32) PRIMARY KEY, payload TEXT NOT NULL,
        sent INTEGER NOT NULL DEFAULT 0, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""",
)


class SQLStore:
    def __init__(self, execute, dialect):
        if dialect not in ("sqlite", "mariadb", "postgres"):
            raise ValueError("Unsupported database")
        self.execute = execute
        self.dialect = dialect
        self.lock = "" if dialect == "sqlite" else " FOR UPDATE"

    def query(self, sql, params=()):
        if self.dialect != "sqlite":
            sql = sql.replace("?", "%s")
        return self.execute(sql, params)

    def install(self):
        for sql in DDL:
            self.query(sql + (" ENGINE=InnoDB" if self.dialect == "mariadb" else ""))

        # Also upgrade installations that already have the original tables.
        self.query("CREATE INDEX IF NOT EXISTS yay_pending_events "
                   "ON yay_outbox(sent, created_at, event_id)")

    def once(self, key, fingerprint, create):
        # A competing insert waits for the winner to commit or roll back.
        suffix = (" ON DUPLICATE KEY UPDATE request_key=request_key"
                  if self.dialect == "mariadb" else " ON CONFLICT(request_key) DO NOTHING")
        self.query("INSERT INTO yay_requests(request_key,fingerprint) VALUES (?,?)" + suffix,
                   (key, fingerprint))
        row, = self.query("SELECT fingerprint,result_name FROM yay_requests WHERE request_key=?" +
                          self.lock, (key,))
        if row[0] != fingerprint:
            raise Conflict("Request key reused with different input")
        if row[1] is not None:
            return row[1]
        name = identifier(create())
        self.query("UPDATE yay_requests SET result_name=? WHERE request_key=?", (name, key))
        return name

    def enqueue(self, payload):
        event_id = uuid4().hex
        self.query("INSERT INTO yay_outbox(event_id,payload) VALUES (?,?)",
                   (event_id, json.dumps(payload)))
        return event_id

    def dispatch(self, publish):
        return bool(self.dispatch_batch(publish, 1))

    def dispatch_batch(self, publish, limit=50):
        """Publish a bounded batch. The caller rolls back on any failure."""
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("Invalid batch size")
        # Both server databases lock rows until commit. SQLite has no
        # row locks, so reserve the writer before invoking an external callback.
        if self.dialect == "sqlite":
            self.query("UPDATE yay_outbox SET sent=sent WHERE 0")
        rows = list(self.query("SELECT event_id,payload FROM yay_outbox WHERE sent=0 "
                               "ORDER BY created_at,event_id LIMIT ?" + self.lock, (limit,)))
        if not rows:
            return 0
        # A failed batch may redeliver a prefix. Consumers deduplicate by ID.
        for key, raw in rows:
            publish(key, json.loads(raw))
        marks = ",".join("?" for _ in rows)
        self.query(f"UPDATE yay_outbox SET sent=1 WHERE event_id IN ({marks})",
                   tuple(key for key, _ in rows))
        return len(rows)
