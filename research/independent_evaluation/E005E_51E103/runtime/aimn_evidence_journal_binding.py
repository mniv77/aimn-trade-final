
"""Exact normalized candle to journal binding.

Independent evaluation integrity only.
No acquisition or trading decisions.
"""

import hashlib
import json

from datetime import datetime,timedelta

from aimn_cohort_checkpoint import (
    inspect,
    verify_extension
)

from aimn_independent_data_intake import (
    validate_cohort
)

VERSION="E005E.5.1E.10.3I.2"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def canonical(value):

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",",":"),
        allow_nan=False
    ).encode()


def expected_events(validated):

    name=validated["cohort"]

    for day,session in sorted(
        validated["sessions"].items()
    ):

        symbols=sorted(session)

        yield {
            "kind":"BEGIN",
            "day":day,
            "sources":[
                [symbol,name]
                for symbol in symbols
            ]
        }

        for i in range(78):

            for symbol in symbols:

                candle=session[symbol][i]

                yield {
                    "kind":"OPEN",
                    "symbol":symbol,
                    "cohort":name,
                    "timestamp":candle["timestamp"],
                    "opening":candle["open"]
                }

            for symbol in symbols:

                candle=session[symbol][i]

                available=(
                    datetime.fromisoformat(
                        candle["timestamp"]
                    )+timedelta(minutes=5)
                ).isoformat()

                yield {
                    "kind":"CLOSE",
                    "symbol":symbol,
                    "cohort":name,
                    "candle":candle,
                    "available_time":available
                }

        yield {
            "kind":"FINISH",
            "day":day
        }


def verify_binding(
    parent,
    child,
    data,
    policy,
    cohort_name,
    expected_data_sha256
):

    data_hash=hashlib.sha256(
        canonical(data)
    ).hexdigest()

    require(
        data_hash==expected_data_sha256,
        "Normalized data fingerprint mismatch"
    )

    validated=validate_cohort(
        data,policy,cohort_name
    )

    cohort=next(
        c for c in policy["cohorts"]
        if c["name"]==cohort_name
    )

    checkpoint=verify_extension(
        parent,child,cohort
    )

    parent_state=inspect(parent)
    child_state=inspect(child)

    added=child_state["rows"][
        parent_state["sequence"]:
    ]

    expected=list(
        expected_events(validated)
    )

    require(
        len(added)==len(expected),
        "Event count mismatch"
    )

    counts={}

    for row,event in zip(added,expected):

        actual=json.loads(row[2])

        require(
            canonical(actual)==canonical(event),
            "Market evidence mismatch at sequence "
            +str(row[0])
        )

        kind=event["kind"]

        counts[kind]=counts.get(kind,0)+1

    return {
        "version":VERSION,
        "cohort":cohort_name,
        "normalized_sha256":data_hash,
        "parent_head":checkpoint["parent_head"],
        "checkpoint_head":checkpoint["head"],
        "database_sha256":
            checkpoint["database_sha256"],
        "verified_events":len(expected),
        "event_counts":counts,
        "verified_candles":validated["candles"],
        "exact_binding":True
    }
