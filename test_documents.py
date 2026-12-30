from uuid import uuid4
import json
import pytest
from documents import REQUEST, RESULT, connect, process, publish


def request():
    return dict(event_id=str(uuid4()), event_type="docs.request", schema_version=1,
                correlation_id=str(uuid4()), data=dict(operation_id=str(uuid4()), template="synthetic"))


def test_private_pdf():
    db = connect(":memory:")
    event = request()
    assert process(db, REQUEST, event)
    pdf, result = db.execute("select pdf,result from documents").fetchone()
    assert pdf.startswith(b"%PDF-")
    assert json.loads(result)["correlation_id"] == event["correlation_id"]
    assert not process(db, RESULT, json.loads(result))
    assert not process(db, "multi-partition", "old")
    for _ in range(100):
        assert not process(db, REQUEST, event)
    assert not process(db, REQUEST, dict(event, event_id=str(uuid4())))
    assert db.execute("select count(*) from documents").fetchone() == (1,)


def test_lost_ack():
    db = connect(":memory:")
    event = request()
    process(db, REQUEST, event, lambda _: b"%PDF-mock")
    seen = []

    class Broker:
        def produce(self, topic, key, value, on_delivery):
            assert topic == RESULT
            seen.append(value)
            if len(seen) == 2:
                on_delivery(None, None)

        def flush(self, timeout):
            return 0

    with pytest.raises(TimeoutError):
        publish(db, Broker())
    publish(db, Broker())
    publish(db, Broker())
    assert seen == [seen[0], seen[0]]
    assert db.execute("select sent from documents").fetchone() == (1,)


def test_reject():
    db = connect(":memory:")
    event = request()
    event["data"]["output_dir"] = "/tmp"
    with pytest.raises(ValueError):
        process(db, REQUEST, event)
    assert db.execute("select count(*) from requests").fetchone() == (0,)
