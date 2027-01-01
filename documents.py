"""Private integration store for synthetic non-fiscal documents."""
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from uuid import UUID, uuid4

REQUEST = "docs.request.v1"
RESULT = "docs.result.v1"


def connect(path):
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS requests(event TEXT PRIMARY KEY, digest TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS documents(operation TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
        pdf BLOB NOT NULL, result TEXT NOT NULL, sent INTEGER NOT NULL DEFAULT 0);
    """)
    return db


def render(operation):
    from weasyprint import HTML
    return HTML(string=f"<h1>Test document</h1><p>{operation}</p><p>Not a fiscal receipt</p>").write_pdf()


def process(db, topic, event, renderer=render):
    if topic != REQUEST:
        return False
    if (not isinstance(event, dict) or event.get("event_type") != "docs.request"
            or type(event.get("schema_version")) is not int or event["schema_version"] != 1
            or set(event["data"]) != {"operation_id", "template"}
            or event["data"]["template"] != "synthetic"):
        raise ValueError("Unsupported request")
    op = str(UUID(event["data"]["operation_id"]))
    eid = str(UUID(event["event_id"]))
    correlation = str(UUID(event["correlation_id"]))
    digest = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
    with db:
        db.execute("INSERT OR IGNORE INTO requests VALUES (?,?)", (eid, digest))
        if db.execute("SELECT digest FROM requests WHERE event=?", (eid,)).fetchone() != (digest,):
            raise ValueError("Event conflict")
        previous = db.execute("SELECT fingerprint FROM documents WHERE operation=?", (op,)).fetchone()
        if previous:
            if previous != (correlation,):
                raise ValueError("Operation conflict")
            return False
        pdf = renderer(op)
        if not pdf.startswith(b"%PDF-"):
            raise ValueError("Invalid output")
        result = dict(event_id=str(uuid4()), event_type="docs.result", schema_version=1,
                      correlation_id=correlation, causation_id=eid, aggregate_id=op,
                      occurred_at=datetime.now(timezone.utc).isoformat(),
                      data=dict(operation_id=op, status="generated"))
        db.execute("INSERT INTO documents VALUES (?,?,?,?,0)", (op, correlation, pdf, json.dumps(result)))
    return True


def publish(db, producer):
    row = db.execute("SELECT operation,result FROM documents WHERE sent=0 ORDER BY rowid LIMIT 1").fetchone()
    if not row:
        return
    ack = []
    producer.produce(RESULT, key=row[0], value=row[1], on_delivery=lambda err, msg: ack.append(err is None))
    if producer.flush(20) or ack != [True]:
        raise TimeoutError("Result not confirmed")
    with db:
        db.execute("UPDATE documents SET sent=1 WHERE operation=?", (row[0],))
