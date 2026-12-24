
"""Acquisition process receipt and independent anchor verification."""

import hashlib
import json
import re
from datetime import datetime, timedelta

VERSION = "E005E.5.1E.10.7C"

COHORTS = ("AM3_AP", "DUU", "CL5")

CONTEXT_PINS = (
    "runtime_manifest_sha256",
    "package_manifest_sha256",
    "policy_sha256",
    "historical_database_sha256",
    "historical_anchor_sha256",
    "transport_sha256",
    "acquisition_runner_sha256",
    "parent_database_sha256",
    "parent_head",
    "parent_checkpoint_sha256"
)

ACQUISITION_PINS = (
    "commit_sha256",
    "normalized_sha256"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return (
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False
        ) + "\n"
    ).encode("utf-8")


def fingerprint(value):
    return (
        isinstance(value, str)
        and re.fullmatch(r"[0-9a-f]{64}", value)
        is not None
    )


def timestamp(value):
    require(
        isinstance(value, str),
        "Invalid timestamp"
    )
    dt = datetime.fromisoformat(value)
    require(
        dt.utcoffset() == timedelta(0),
        "UTC timestamp required"
    )
    return dt


def build_receipt(context, acquisition, mode):
    require(
        mode in ("SIMULATION_ONLY", "ACTUAL_ACQUISITION"),
        "Invalid receipt mode"
    )

    require(
        set(context) == set(CONTEXT_PINS) | {
            "cohort", "completion_boundary_utc",
            "completed_cohorts", "parent_sequence",
            "parent_receipt_sha256"
        },
        "Invalid receipt context"
    )

    require(
        set(acquisition) == set(ACQUISITION_PINS) | {
            "cohort", "synthetic", "candles",
            "started_utc", "finished_utc"
        },
        "Invalid acquisition inventory"
    )

    for name in CONTEXT_PINS:
        require(
            fingerprint(context[name]),
            "Invalid context fingerprint: " + name
        )

    for name in ACQUISITION_PINS:
        require(
            fingerprint(acquisition[name]),
            "Invalid acquisition fingerprint: " + name
        )

    require(
        context["cohort"] in COHORTS
        and acquisition["cohort"] == context["cohort"],
        "Cohort mismatch"
    )

    index = COHORTS.index(context["cohort"])

    require(
        context["completed_cohorts"]
        == list(COHORTS[:index]),
        "Invalid completed cohort ancestry"
    )

    require(
        type(context["parent_sequence"]) is int
        and context["parent_sequence"]
            == 35186 + index * 6280,
        "Parent journal sequence mismatch"
    )

    if index == 0:
        require(
            context["parent_database_sha256"]
                == context["historical_database_sha256"]
            and context["parent_checkpoint_sha256"]
                == context["historical_anchor_sha256"]
            and context["parent_receipt_sha256"] is None,
            "Historical parent mismatch"
        )
    else:
        require(
            fingerprint(context["parent_receipt_sha256"]),
            "Previous receipt fingerprint required"
        )

    require(
        acquisition["synthetic"]
        is (mode == "SIMULATION_ONLY"),
        "Acquisition mode mismatch"
    )

    require(
        type(acquisition["candles"]) is int
        and acquisition["candles"] == 3120,
        "Incomplete acquisition"
    )

    boundary = timestamp(
        context["completion_boundary_utc"]
    )
    started = timestamp(acquisition["started_utc"])
    finished = timestamp(acquisition["finished_utc"])

    require(
        finished >= started >= boundary,
        "Acquisition chronology mismatch"
    )

    return canonical({
        "version": VERSION,
        "mode": mode,
        "context": context,
        "acquisition": acquisition,
        "provider_authenticity_verified": False,
        "execution_authorized": False
    })


def verify_receipt(
    data,
    external_pin,
    expected_context,
    expected_acquisition,
    expected_mode
):
    require(
        fingerprint(external_pin),
        "Independent receipt fingerprint required"
    )

    require(
        digest(data) == external_pin,
        "Receipt fingerprint mismatch"
    )

    record = json.loads(data)

    require(
        record.get("mode") == expected_mode,
        "Receipt mode mismatch"
    )

    expected = build_receipt(
        expected_context,
        expected_acquisition,
        expected_mode
    )

    require(
        data == expected,
        "Receipt context or acquisition mismatch"
    )

    return record
