import os
import json
from confluent_kafka import Consumer, Producer
from documents import REQUEST, connect, process, publish


def start_consuming():
    if os.getenv("BILLING_TEST") != "yes":
        raise RuntimeError("Integration only")
    os.umask(0o077)
    db = connect("/state/documents.db")
    cfg = {"bootstrap.servers": os.environ.get("KAFKA_BROKER_URL", "kafka:9092")}
    producer = Producer({**cfg, "enable.idempotence": True, "acks": "all"})
    consumer = Consumer({**cfg, "group.id": "docs-v4", "auto.offset.reset": "error",
                         "enable.auto.commit": False, "enable.auto.offset.store": False})
    consumer.subscribe([REQUEST])
    try:
        while True:
            publish(db, producer)
            msg = consumer.poll(1)
            if msg is None:
                continue
            if msg.error() or not msg.value() or len(msg.value()) > 16384:
                raise RuntimeError("Inspect partition before resuming")
            process(db, msg.topic(), json.loads(msg.value()))
            if any(p.error for p in consumer.commit(message=msg, asynchronous=False)):
                raise RuntimeError("Offset commit failed")
    finally:
        consumer.close()
        db.close()
