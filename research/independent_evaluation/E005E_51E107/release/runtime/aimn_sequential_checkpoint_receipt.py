
"""Sequential receipt and journal extension verification.

Synthetic verification only. No actual authorization.
"""

import hashlib
import json
from pathlib import Path

from aimn_atomic_evidence_store import verify_published
from aimn_private_operational_state import verify_tree
from aimn_cohort_checkpoint import verify_extension
from aimn_evidence_journal_binding import verify_binding
from aimn_sequential_acquisition_receipt import verify_receipt

VERSION = "E005E.5.1E.10.7D.2"

ACTUAL_CHECKPOINT_ACCEPTANCE = False

POLICY_PIN = (
    "118e54fed03ac5edd682776f73b9a5d64fb2ed04a08c7ad01a946b9053bf50f5"
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


ACTUAL_CHECKPOINT_ACCEPTANCE_ENABLED = False

def verify_checkpoint(
    parent_database,
    checkpoint_path,
    checkpoint_commit,
    policy_path,
    data,
    receipt_data,
    receipt_pin,
    context,
    acquisition,
    mode="SIMULATION_ONLY"
):
    require(
        mode == "SIMULATION_ONLY"
        or (
            mode == "ACTUAL_ACQUISITION"
            and ACTUAL_CHECKPOINT_ACCEPTANCE_ENABLED is True
        ),
        "Actual checkpoint acceptance remains sealed"
    )

    synthetic = mode == "SIMULATION_ONLY"

    require(
        digest(policy_path) == POLICY_PIN,
        "Frozen policy fingerprint mismatch"
    )

    require(
        context["policy_sha256"] == POLICY_PIN,
        "Receipt policy mismatch"
    )

    policy = json.loads(
        Path(policy_path).read_bytes()
    )

    verify_receipt(
        receipt_data,
        receipt_pin,
        context,
        acquisition,
        mode
    )

    path = Path(checkpoint_path)

    verify_tree(path)

    require(
        digest(path / "COMMIT.json") == checkpoint_commit,
        "Checkpoint commit fingerprint mismatch"
    )

    inventory = verify_published(path)

    require(
        set(inventory["files"]) == {
            "intelligence.sqlite3",
            "checkpoint.json",
            "binding.json"
        },
        "Unexpected checkpoint inventory"
    )

    report = json.loads(
        (path / "checkpoint.json").read_bytes()
    )

    require(
        report.get("synthetic") is synthetic,
        "Checkpoint mode mismatch"
    )

    require(
        report.get("acquisition_receipt_sha256")
            == receipt_pin,
        "Checkpoint receipt fingerprint mismatch"
    )

    require(
        report.get("acquisition_commit_sha256")
            == acquisition["commit_sha256"],
        "Checkpoint acquisition mismatch"
    )

    name = context["cohort"]

    cohort = next(
        item for item in policy["cohorts"]
        if item["name"] == name
    )

    if not synthetic:

        from datetime import datetime, timezone

        from aimn_cohort_completion_gate import (
            completion_boundary
        )

        boundary = completion_boundary(cohort)

        recorded_boundary = datetime.fromisoformat(
            context["completion_boundary_utc"]
        )

        started = datetime.fromisoformat(
            acquisition["started_utc"]
        )

        finished = datetime.fromisoformat(
            acquisition["finished_utc"]
        )

        require(
            recorded_boundary == boundary,
            "Actual checkpoint calendar boundary mismatch"
        )

        require(
            boundary <= started <= finished
            <= datetime.now(timezone.utc),
            "Invalid actual checkpoint chronology"
        )

    child = path / "intelligence.sqlite3"

    verified = verify_extension(
        parent_database, child, cohort
    )

    for key in (
        "parent_sequence",
        "parent_head",
        "parent_database_sha256"
    ):
        require(
            verified[key] == context[key],
            "Verified parent mismatch: " + key
        )

    expected = dict(verified)

    expected.update({
        "synthetic": synthetic,
        "policy_sha256": POLICY_PIN,
        "acquisition_commit_sha256":
            acquisition["commit_sha256"],
        "acquisition_receipt_sha256":
            receipt_pin,
        "normalized_sha256":
            acquisition["normalized_sha256"]
    })

    require(
        report == expected,
        "Checkpoint report mismatch"
    )

    binding = verify_binding(
        parent_database,
        child,
        data,
        policy,
        name,
        acquisition["normalized_sha256"]
    )

    require(
        binding["exact_binding"] is True,
        "Exact journal evidence binding required"
    )

    require(
        json.loads(
            (path / "binding.json").read_bytes()
        ) == binding,
        "Checkpoint binding report mismatch"
    )

    require(
        digest(path / "COMMIT.json") == checkpoint_commit
        and verify_published(path) == inventory,
        "Checkpoint publication changed"
    )

    return {
        "cohort": name,
        "sequence": verified["sequence"],
        "head": verified["head"],
        "database_sha256":
            verified["database_sha256"],
        "checkpoint_commit_sha256":
            checkpoint_commit,
        "acquisition_receipt_sha256":
            receipt_pin,
        "synthetic": synthetic,
        "exact_binding": True,
        "execution_authorized": False
    }
