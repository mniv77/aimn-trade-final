
"""Controlled actual sequential acquisition evidence candidate.

Actual acceptance remains disabled until a separately
verified operational release.
"""

import hashlib
import json

from pathlib import Path
from datetime import datetime, timezone

from aimn_atomic_evidence_store import verify_published

from aimn_cohort_completion_gate import (
    eligible_at,
    completion_boundary
)

from aimn_controlled_evidence_replay import reconstruct

VERSION = "E005E.5.1E.10.7H.2"

ACTUAL_EVIDENCE_ACCEPTANCE_ENABLED = False

POLICY_PIN = (
    "118e54fed03ac5edd682776f73b9a5d64"
    "fb2ed04a08c7ad01a946b9053bf50f5"
)

PARENT_FIELDS = (
    "parent_database_sha256",
    "parent_checkpoint_sha256",
    "parent_receipt_sha256",
    "parent_sequence",
    "parent_head"
)


def require(condition, message):

    if not condition:
        raise ValueError(message)


def digest(path):

    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def validate_acquisition_metadata(
    bundle,
    policy,
    context,
    now
):

    require(
        bundle.get("synthetic") is False,
        "Synthetic evidence prohibited"
    )

    require(
        bundle.get("synthetic_republication", False) is False,
        "Synthetic republication prohibited"
    )

    name = context["cohort"]
    completed = context["completed_cohorts"]

    eligibility = eligible_at(
        policy,
        name,
        completed,
        now
    )

    require(
        eligibility["calendar_eligible"] is True,
        "Cohort calendar ineligible"
    )

    require(
        context["policy_sha256"] == POLICY_PIN,
        "Receipt policy fingerprint mismatch"
    )

    expected = {
        "cohort": name,
        "completed_cohorts": completed,
        "provider": "ALPACA",
        "feed": "iex",
        "adjustment": "raw",
        "timeframe": "5Min",
        "policy_sha256": POLICY_PIN,
        "transport": "RESTRICTED_AUTHENTICATED_HTTPS",
        "provider_authenticity_verified": False,
        "execution_authorized": False
    }

    for key in PARENT_FIELDS:

        expected[key] = context[key]

    for key, value in expected.items():

        require(
            key in bundle and bundle[key] == value,
            "Acquisition metadata mismatch: " + key
        )

    cohort = policy["cohorts"][len(completed)]

    require(
        cohort["name"] == name,
        "Incorrect next cohort"
    )

    boundary = completion_boundary(cohort)

    recorded_boundary = datetime.fromisoformat(
        context["completion_boundary_utc"]
    )

    require(
        recorded_boundary == boundary,
        "Receipt completion boundary mismatch"
    )

    started = datetime.fromisoformat(
        bundle["acquisition_started_utc"]
    )

    finished = datetime.fromisoformat(
        bundle["acquisition_finished_utc"]
    )

    require(
        started.utcoffset() is not None
        and finished.utcoffset() is not None,
        "Acquisition timezone required"
    )

    require(
        boundary <= started <= finished <= now,
        "Invalid actual acquisition chronology"
    )

    return started, finished


def load_actual_sequential_evidence(
    path,
    expected_commit,
    policy_path,
    context
):

    require(
        ACTUAL_EVIDENCE_ACCEPTANCE_ENABLED is True,
        "Actual sequential evidence acceptance remains sealed"
    )

    require(
        digest(policy_path) == POLICY_PIN,
        "Frozen policy fingerprint mismatch"
    )

    policy = json.loads(Path(policy_path).read_bytes())

    path = Path(path)

    require(
        path.is_dir() and not path.is_symlink(),
        "Invalid actual acquisition directory"
    )

    require(
        digest(path / "COMMIT.json") == expected_commit,
        "Acquisition commit fingerprint mismatch"
    )

    inventory = verify_published(path)

    bundle = json.loads(
        (path / "acquisition_evidence.json").read_bytes()
    )

    started, finished = validate_acquisition_metadata(
        bundle,
        policy,
        context,
        datetime.now(timezone.utc)
    )

    raw_paths = sorted(path.glob("raw_*.json"))

    require(
        bool(raw_paths),
        "Missing original raw responses"
    )

    require(
        [p.name for p in raw_paths] == [
            f"raw_{i:04d}.json"
            for i in range(len(raw_paths))
        ],
        "Raw response filename mismatch"
    )

    expected_files = {
        "acquisition_evidence.json",
        "normalized.json"
    } | {p.name for p in raw_paths}

    require(
        set(inventory["files"]) == expected_files,
        "Unexpected acquisition inventory"
    )

    bundle["raw_pages"] = [
        p.read_bytes() for p in raw_paths
    ]

    bundle["normalized_bytes"] = (
        path / "normalized.json"
    ).read_bytes()

    rebuilt = reconstruct(
        bundle,
        policy,
        context["cohort"],
        context["completed_cohorts"],
        finished,
        synthetic=False
    )

    require(
        rebuilt["exact_reconstruction"] is True
        and rebuilt["candles"] == 3120,
        "Incomplete actual evidence reconstruction"
    )

    require(
        digest(path / "COMMIT.json") == expected_commit
        and verify_published(path) == inventory,
        "Actual acquisition publication changed"
    )

    return {
        "data": json.loads(bundle["normalized_bytes"]),
        "acquisition": {
            "cohort": context["cohort"],
            "synthetic": False,
            "candles": rebuilt["candles"],
            "commit_sha256": expected_commit,
            "normalized_sha256": bundle["normalized_sha256"],
            "started_utc":
                started.astimezone(timezone.utc).isoformat(),
            "finished_utc":
                finished.astimezone(timezone.utc).isoformat()
        },
        "execution_authorized": False
    }
