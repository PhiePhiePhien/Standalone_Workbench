"""Brokerless pull subscriptions. No inbound event ever executes a command."""
import json
import threading
from http.client import HTTPException

from app.connection import BASE, send
from app.unit import CONFIG


def poll(gateway, publisher, topics):
    # Read the discovery file again after every failure or restart.
    info = json.loads((BASE / "units" / publisher / "resident.json").read_text("utf8"))
    cursor = gateway.cursor(publisher)
    batch = send(info, {"action": "events", "topics": topics, **cursor}, "peer", timeout=1)
    if batch["publisher"] != publisher:
        raise ValueError("Publisher mismatch")
    gateway.receive(publisher, topics, batch)


def subscribe(gateway, done, publisher, topics):
    while not done.is_set():
        try:
            poll(gateway, publisher, topics)
        except (OSError, HTTPException, KeyError, ValueError, TypeError):
            # No checkpoint advance on failure. Local commands remain available.
            pass
        done.wait(.5)


def start(gateway):
    done = threading.Event()
    threads = []
    for peer, topics in CONFIG.get("subscribe", {}).items():
        worker = threading.Thread(target=subscribe, args=(gateway, done, peer, topics), daemon=True)
        worker.start()
        threads.append(worker)

    def stop():
        done.set()
        for thread in threads:
            thread.join()

    return stop
