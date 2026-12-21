
"""Independent cohort checkpoint verification.

No market acquisition or trading decisions.
Verify complete journal ancestry before publication.
"""

import hashlib
import json
import sqlite3

from pathlib import Path
from datetime import datetime,timedelta

VERSION="E005E.5.1E.10.3H.2"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def canonical(value):

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",",":"),
        allow_nan=False
    )


def inspect(path):

    path=Path(path).resolve()

    conn=sqlite3.connect(
        path.as_uri()+"?mode=ro",
        uri=True
    )

    try:

        require(
            conn.execute(
                "PRAGMA integrity_check"
            ).fetchall()==[("ok",)],
            "SQLite integrity failure"
        )

        metadata=dict(conn.execute(
            "SELECT key,value FROM metadata"
        ))

        heads=conn.execute(
            "SELECT singleton,sequence,event_hash "
            "FROM journal_head"
        ).fetchall()

        require(
            len(heads)==1 and heads[0][0]==1,
            "Invalid journal head"
        )

        _,sequence,head=heads[0]

        rows=conn.execute(
            "SELECT sequence,event_id,body,"
            "previous_hash,event_hash "
            "FROM events ORDER BY sequence"
        ).fetchall()

        require(
            len(rows)==sequence,
            "Journal sequence mismatch"
        )

        previous="0"*64

        for expected,row in enumerate(rows,1):

            seq,eid,raw,prev,current=row

            require(
                seq==expected and prev==previous,
                "Broken journal ancestry"
            )

            body=json.loads(raw)

            require(
                canonical(body)==raw,
                "Noncanonical journal event"
            )

            calculated=hashlib.sha256(
                canonical({
                    "sequence":seq,
                    "event_id":eid,
                    "body":body,
                    "previous_hash":prev
                }).encode()
            ).hexdigest()

            require(
                calculated==current,
                "Journal event fingerprint mismatch"
            )

            previous=current

        require(
            previous==head,
            "Journal head fingerprint mismatch"
        )

        return {
            "metadata":metadata,
            "sequence":sequence,
            "head":head,
            "rows":rows
        }

    finally:

        conn.close()


def expected_schedule(cohort):

    name=cohort["name"]

    symbols=sorted(cohort["expected_symbols"])

    for day in cohort["expected_full_sessions"]:

        yield (
            "BEGIN",
            day,
            [[s,name] for s in symbols]
        )

        start=datetime.fromisoformat(
            day+"T09:30:00"
        )

        for i in range(78):

            dt=start+timedelta(minutes=5*i)

            stamp=dt.isoformat()

            available=(
                dt+timedelta(minutes=5)
            ).isoformat()

            for symbol in symbols:

                yield (
                    "OPEN",symbol,name,stamp
                )

            for symbol in symbols:

                yield (
                    "CLOSE",symbol,name,
                    stamp,available
                )

        yield ("FINISH",day)


def event_identity(body):

    kind=body["kind"]

    if kind=="BEGIN":

        return (
            kind,body["day"],body["sources"]
        )

    if kind=="OPEN":

        return (
            kind,body["symbol"],
            body["cohort"],body["timestamp"]
        )

    if kind=="CLOSE":

        return (
            kind,body["symbol"],
            body["cohort"],
            body["candle"]["timestamp"],
            body["available_time"]
        )

    if kind=="FINISH":

        return kind,body["day"]

    raise ValueError("Unknown journal event")


def verify_extension(parent,child,cohort):

    a=inspect(parent)
    b=inspect(child)

    require(
        a["metadata"]==b["metadata"],
        "Journal metadata mismatch"
    )

    require(
        b["rows"][:a["sequence"]]==a["rows"],
        "Accepted parent history modified"
    )

    added=b["rows"][a["sequence"]:]

    expected=list(expected_schedule(cohort))

    require(
        len(added)==len(expected),
        "Incomplete or excessive cohort events"
    )

    for row,identity in zip(added,expected):

        body=json.loads(row[2])

        require(
            event_identity(body)==identity,
            "Cohort event schedule mismatch"
        )

    return {
        "version":VERSION,
        "cohort":cohort["name"],
        "parent_sequence":a["sequence"],
        "parent_head":a["head"],
        "sequence":b["sequence"],
        "head":b["head"],
        "added_events":len(added),
        "calendar_sessions":len(
            cohort["expected_full_sessions"]
        ),
        "database_sha256":hashlib.sha256(
            Path(child).read_bytes()
        ).hexdigest(),
        "parent_database_sha256":hashlib.sha256(
            Path(parent).read_bytes()
        ).hexdigest(),
        "complete":True
    }
