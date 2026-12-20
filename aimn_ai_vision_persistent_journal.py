
"""Persistent event journal research candidate."""

import json
import sqlite3
import hashlib
import os

from pathlib import Path

from aimn_ai_vision_separated_events import (
    SeparatedLearning,
    VERSION as ENGINE_VERSION
)

VERSION = "E005E.5.1E.9N.1E"

MODE = "PERSISTENT_JOURNAL_RESEARCH_ONLY"

GENESIS = "0" * 64


def canonical(value):

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False
    )


def digest(value):

    return hashlib.sha256(
        canonical(value).encode("utf-8")
    ).hexdigest()


class PersistentJournal:

    def __init__(self, path, create=False):

        self.path = Path(path).resolve()

        self.failed = False

        self.engine = SeparatedLearning()

        self.sequence = 0

        self.head = GENESIS

        self.db = None

        if create:

            fd = os.open(
                self.path,
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
                0o600
            )

            os.close(fd)

        elif not self.path.is_file():

            raise FileNotFoundError(self.path)

        try:

            self.db = sqlite3.connect(
                self.path,
                isolation_level=None,
                timeout=5
            )

            self.db.execute(
                "PRAGMA journal_mode=DELETE"
            )

            self.db.execute(
                "PRAGMA synchronous=FULL"
            )

            if create:

                self.initialize()

            self.verify_metadata()

            self.replay()

        except BaseException:

            self.failed = True

            if self.db is not None:

                self.db.close()

                self.db = None

            raise

    def initialize(self):

        self.db.execute("BEGIN IMMEDIATE")

        try:

            self.db.execute("""
                CREATE TABLE metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)

            self.db.execute("""
                CREATE TABLE events (
                    sequence INTEGER PRIMARY KEY,
                    event_id TEXT UNIQUE NOT NULL,
                    body TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL
                )
            """)

            self.db.execute("""
                CREATE TABLE journal_head (
                    singleton INTEGER PRIMARY KEY
                        CHECK(singleton=1),
                    sequence INTEGER NOT NULL
                        CHECK(sequence>=0),
                    event_hash TEXT NOT NULL
                )
            """)

            self.db.execute(
                "INSERT INTO journal_head VALUES (1,0,?)",
                (GENESIS,)
            )

            self.db.executemany(
                "INSERT INTO metadata VALUES (?,?)",
                [
                    ("journal_version", VERSION),
                    ("engine_version", ENGINE_VERSION),
                    ("mode", MODE),
                    ("development_cutoff", "2026-11-30")
                ]
            )

            self.db.execute("COMMIT")

        except BaseException:

            self.db.execute("ROLLBACK")

            raise

    def verify_metadata(self):

        metadata = dict(
            self.db.execute(
                "SELECT key,value FROM metadata"
            )
        )

        expected = {
            "journal_version": VERSION,
            "engine_version": ENGINE_VERSION,
            "mode": MODE,
            "development_cutoff": "2026-11-30"
        }

        if metadata != expected:

            raise RuntimeError(
                "Journal metadata mismatch"
            )

        result = self.db.execute(
            "PRAGMA integrity_check"
        ).fetchall()

        if result != [("ok",)]:

            raise RuntimeError(
                "SQLite integrity failure"
            )

    def require_healthy(self):

        if self.failed or self.db is None:

            raise RuntimeError(
                "Journal requires recovery"
            )

        self.engine.require_healthy()

    @staticmethod
    def identity(body):

        kind = body["kind"]

        if kind == "BEGIN":

            return canonical([
                kind, body["day"]
            ])

        if kind == "FINISH":

            return canonical([
                kind, body["day"]
            ])

        if kind == "OPEN":

            return canonical([
                kind,
                body["symbol"],
                body["cohort"],
                body["timestamp"]
            ])

        if kind == "CLOSE":

            return canonical([
                kind,
                body["symbol"],
                body["cohort"],
                body["candle"]["timestamp"]
            ])

        raise ValueError("Unknown event type")

    @staticmethod
    def validate(body):

        if not isinstance(body, dict):

            raise ValueError("Invalid event")

        fields = {
            "BEGIN": {
                "kind", "day", "sources"
            },
            "OPEN": {
                "kind", "symbol", "cohort",
                "timestamp", "opening"
            },
            "CLOSE": {
                "kind", "symbol", "cohort",
                "candle", "available_time"
            },
            "FINISH": {
                "kind", "day"
            }
        }

        kind = body.get("kind")

        if kind not in fields:

            raise ValueError("Unknown event type")

        if set(body) != fields[kind]:

            raise ValueError("Invalid event fields")

        if kind == "CLOSE":

            expected = {
                "timestamp", "open", "high",
                "low", "close", "volume"
            }

            if not isinstance(body["candle"], dict):

                raise ValueError("Invalid candle")

            if set(body["candle"]) != expected:

                raise ValueError("Invalid candle fields")

        canonical(body)

    def apply(self, body):

        kind = body["kind"]

        if kind == "BEGIN":

            return self.engine.begin_day(
                body["day"],
                body["sources"]
            )

        if kind == "OPEN":

            return self.engine.on_open(
                body["symbol"],
                body["cohort"],
                body["timestamp"],
                body["opening"]
            )

        if kind == "CLOSE":

            return self.engine.on_completed_candle(
                body["symbol"],
                body["cohort"],
                body["candle"],
                body["available_time"]
            )

        if kind == "FINISH":

            if self.engine.day != body["day"]:

                raise ValueError(
                    "Finish session mismatch"
                )

            return self.engine.finish_day()

        raise ValueError("Unknown event")

    def fingerprint(
        self, sequence, event_id, body, previous
    ):

        return digest({
            "sequence": sequence,
            "event_id": event_id,
            "body": body,
            "previous_hash": previous
        })

    def verify_head(self):

        rows = self.db.execute(
            "SELECT singleton,sequence,event_hash "
            "FROM journal_head"
        ).fetchall()

        if rows != [(1,self.sequence,self.head)]:

            raise RuntimeError(
                "Persistent journal head mismatch"
            )

    def replay(self):

        self.require_healthy()

        self.db.execute("BEGIN")

        try:

            records = self.db.execute("""
                SELECT sequence,event_id,body,
                       previous_hash,event_hash
                FROM events
                ORDER BY sequence
            """)

            for seq, eid, raw, prev, current in records:

                if seq != self.sequence + 1:

                    raise RuntimeError(
                        "Journal sequence gap"
                    )

                if prev != self.head:

                    raise RuntimeError(
                        "Journal chain mismatch"
                    )

                body = json.loads(raw)

                self.validate(body)

                if canonical(body) != raw:

                    raise RuntimeError(
                        "Noncanonical event body"
                    )

                if self.identity(body) != eid:

                    raise RuntimeError(
                        "Event identity mismatch"
                    )

                if self.fingerprint(
                    seq, eid, body, prev
                ) != current:

                    raise RuntimeError(
                        "Event fingerprint mismatch"
                    )

                self.apply(body)

                self.sequence = seq

                self.head = current

            self.verify_head()

            self.db.execute("COMMIT")

        except BaseException:

            if self.db.in_transaction:

                self.db.execute("ROLLBACK")

            self.failed = True

            raise

    def append(self, body):

        self.require_healthy()

        self.validate(body)

        raw = canonical(body)

        body = json.loads(raw)

        eid = self.identity(body)

        self.db.execute("BEGIN IMMEDIATE")

        mutation_started = False

        try:

            try:

                self.verify_head()

            except BaseException:

                self.failed = True
                raise

            latest = self.db.execute("""
                SELECT sequence,event_hash
                FROM events
                ORDER BY sequence DESC
                LIMIT 1
            """).fetchone()

            expected = (
                (self.sequence, self.head)
                if self.sequence else None
            )

            if latest != expected:

                self.failed = True

                raise RuntimeError(
                    "Stale journal writer"
                )

            existing = self.db.execute(
                "SELECT body FROM events "
                "WHERE event_id=?",
                (eid,)
            ).fetchone()

            if existing is not None:

                if existing[0] != raw:

                    raise ValueError(
                        "Conflicting duplicate event"
                    )

                self.db.execute("ROLLBACK")

                return {
                    "status": "ALREADY_COMMITTED",
                    "event_id": eid
                }

            seq = self.sequence + 1

            current = self.fingerprint(
                seq, eid, body, self.head
            )

            self.db.execute(
                "INSERT INTO events "
                "VALUES (?,?,?,?,?)",
                (seq, eid, raw, self.head, current)
            )

            mutation_started = True

            result = self.apply(body)

            updated = self.db.execute(
                "UPDATE journal_head "
                "SET sequence=?,event_hash=? "
                "WHERE singleton=1 "
                "AND sequence=? AND event_hash=?",
                (seq,current,self.sequence,self.head)
            )

            if updated.rowcount != 1:

                raise RuntimeError(
                    "Journal head update failed"
                )

            self.db.execute("COMMIT")

            self.sequence = seq

            self.head = current

            return {
                "status": "COMMITTED",
                "sequence": seq,
                "event_id": eid,
                "result": result
            }

        except BaseException:

            if self.db.in_transaction:

                self.db.execute("ROLLBACK")

            if mutation_started:

                self.failed = True

            raise

    def close(self):

        if self.db is not None:

            self.db.close()

            self.db = None
