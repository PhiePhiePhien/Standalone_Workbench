"""Persistent state for one resident. The gateway defines transaction boundaries."""
import json
import sqlite3
from uuid import uuid4


class SQLiteStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS stream(id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS outbox(
                seq INTEGER PRIMARY KEY, session TEXT, topic TEXT, cid TEXT, payload TEXT);
            CREATE TABLE IF NOT EXISTS inbox(
                publisher TEXT, stream TEXT, seq INTEGER, session TEXT, event TEXT,
                PRIMARY KEY(publisher,stream,seq));
            CREATE TABLE IF NOT EXISTS cursors(
                publisher TEXT PRIMARY KEY, stream TEXT, seq INTEGER);
            CREATE TABLE IF NOT EXISTS drafts(session TEXT PRIMARY KEY, draft TEXT);
            CREATE TABLE IF NOT EXISTS receipts(
                seq INTEGER PRIMARY KEY, session TEXT, id TEXT, request TEXT, result TEXT,
                UNIQUE(session,id));
        """)
        with self.db:
            self.db.execute("INSERT INTO stream SELECT ? WHERE NOT EXISTS(SELECT 1 FROM stream)",
                            (uuid4().hex,))
        self.stream = self.db.execute("SELECT id FROM stream").fetchone()[0]

    def transaction(self):
        return self.db

    def close(self):
        self.db.close()

    def receipt(self, session, cid, request=None):
        row = self.db.execute("SELECT request,result FROM receipts WHERE session=? AND id=?",
                              (session, cid)).fetchone()
        if row is None:
            return None
        if request is not None and row[0] != request:
            raise ValueError("command_id already used with different input")
        return json.loads(row[1])

    def record(self, session, cid, request, result):
        self.db.execute("INSERT INTO receipts(session,id,request,result) VALUES(?,?,?,?)",
                        (session, cid, request, json.dumps(result)))

    def draft(self, session):
        row = self.db.execute("SELECT draft FROM drafts WHERE session=?", (session,)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, session, command):
        self.db.execute("INSERT OR REPLACE INTO drafts VALUES(?,?)", (session, json.dumps(command)))

    def history(self, session):
        rows = self.db.execute(
            "SELECT result FROM receipts WHERE session=? ORDER BY seq DESC LIMIT 10", (session,))
        return [json.loads(row[0]) for row in rows]

    def publish(self, topic, result):
        self.db.execute("INSERT INTO outbox(session,topic,cid,payload) VALUES(?,?,?,?)",
                        (result["session"], topic, result["command_id"], json.dumps(result["output"])))

    def events(self, stream, after, topics):
        start = after if stream == self.stream else 0
        rows = self.db.execute(
            "SELECT seq,session,topic,cid,payload FROM outbox WHERE seq>? ORDER BY seq LIMIT 16", (start,))
        events = []
        for seq, session, topic, cid, payload in rows:
            start = seq
            if topic in topics:
                events.append(dict(seq=seq, session=session, topic=topic, command_id=cid,
                                   payload=json.loads(payload)))
        return {"stream": self.stream, "after": start, "events": events}

    def cursor(self, publisher):
        row = self.db.execute("SELECT stream,seq FROM cursors WHERE publisher=?", (publisher,)).fetchone()
        return {"stream": row[0], "after": row[1]} if row else {"stream": "", "after": 0}

    def receive(self, publisher, topics, batch):
        stream = batch["stream"]
        for event in batch["events"]:
            if event["topic"] not in topics:
                raise ValueError("Unexpected topic")
            self.db.execute("INSERT OR IGNORE INTO inbox VALUES(?,?,?,?,?)",
                            (publisher, stream, event["seq"], event["session"], json.dumps(event)))
        self.db.execute("INSERT OR REPLACE INTO cursors VALUES(?,?,?)",
                        (publisher, stream, batch["after"]))

    def inbox(self, session):
        rows = self.db.execute("SELECT publisher,event FROM inbox WHERE session=? ORDER BY rowid DESC LIMIT 10",
                               (session,))
        return [dict(publisher=publisher, **json.loads(event)) for publisher, event in rows]
