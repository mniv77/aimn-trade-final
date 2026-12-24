"""Final-only independent economic reporting.

Research only.
All three independently verified cohorts required.
No intermediate profitability examination.
No orders.
"""

import hashlib
import json
import tempfile

from pathlib import Path
from datetime import datetime, timezone


VERSION = "E005E.5.1E.10.7H.7A"

ACTUAL_REPORTING_ENABLED = False

COHORTS = ("AM3_AP", "DUU", "CL5")

FINAL_SEQUENCE = 54026

POLICY_PIN = (
    "118e54fed03ac5edd682776f73b9a5d64"
    "fb2ed04a08c7ad01a946b9053bf50f5"
)

PROTOCOL_PIN = (
    "c88368721cddcb87f503c8cd663d97a1"
    "6b78b7c806779c13756f0121b7575581"
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def valid_pin(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(
            c in "0123456789abcdef"
            for c in value
        )
    )


def prepare_final_reporting(policy, anchors, now):
    from aimn_operational_predecessor import (
        validate_anchor_list
    )

    from aimn_cohort_completion_gate import (
        completion_boundary
    )

    require(
        tuple(
            item["name"]
            for item in policy["cohorts"]
        ) == COHORTS,
        "Frozen cohort calendar mismatch"
    )

    require(
        isinstance(anchors, (list, tuple)),
        "Invalid independent anchor inventory"
    )

    require(
        tuple(
            item.get("cohort")
            for item in anchors
        ) == COHORTS,
        "All three ordered cohorts required"
    )

    validate_anchor_list(anchors)

    require(
        isinstance(now, datetime)
        and now.utcoffset() is not None,
        "Timezone-aware clock required"
    )

    boundary = completion_boundary(
        policy["cohorts"][-1]
    )

    require(
        now >= boundary,
        "Final cohort not yet completed"
    )

    return {
        "completed_cohorts": list(COHORTS),
        "expected_final_sequence": FINAL_SEQUENCE,
        "completion_boundary": boundary.isoformat(),
        "reporting_authorized": False
    }


def validate_final_parent(verified):
    require(
        tuple(verified["completed_cohorts"])
        == COHORTS,
        "Incomplete verified cohort history"
    )

    require(
        verified["next_cohort"] is None,
        "Unfinished sequential evaluation"
    )

    operational_parent = verified["parent"]

    require(
        set(operational_parent) == {
            "parent_database_sha256",
            "parent_checkpoint_sha256",
            "parent_receipt_sha256",
            "parent_sequence",
            "parent_head"
        },
        "Invalid operational parent inventory"
    )

    require(
        valid_pin(
            operational_parent["parent_checkpoint_sha256"]
        )
        and valid_pin(
            operational_parent["parent_receipt_sha256"]
        ),
        "Invalid final checkpoint or receipt fingerprint"
    )

    parent = {
        "sequence":
            operational_parent["parent_sequence"],
        "head":
            operational_parent["parent_head"],
        "database_sha256":
            operational_parent["parent_database_sha256"]
    }

    require(
        parent["sequence"] == FINAL_SEQUENCE,
        "Final journal sequence mismatch"
    )

    require(
        valid_pin(parent["head"]),
        "Invalid final journal head"
    )

    require(
        valid_pin(parent["database_sha256"]),
        "Invalid final database fingerprint"
    )

    return parent


def report_final(
    sealed_directory,
    runtime_directory,
    expected_runtime_manifest,
    historical_database,
    historical_anchor,
    state_directory,
    independent_anchors
):
    require(
        ACTUAL_REPORTING_ENABLED is True,
        "Actual final reporting remains sealed"
    )

    runtime = Path(runtime_directory)
    state = Path(state_directory)

    policy_path = runtime / "policy.json"
    protocol_path = runtime / "protocol.json"

    require(
        digest(policy_path) == POLICY_PIN,
        "Frozen policy fingerprint mismatch"
    )

    require(
        digest(protocol_path) == PROTOCOL_PIN,
        "Frozen protocol fingerprint mismatch"
    )

    policy = json.loads(
        policy_path.read_bytes()
    )

    protocol = json.loads(
        protocol_path.read_bytes()
    )

    prepare_final_reporting(
        policy,
        independent_anchors,
        datetime.now(timezone.utc)
    )

    from aimn_operational_predecessor import (
        derive_actual_parent
    )

    from aimn_sequential_recovery import (
        recover_checkpoint
    )

    from aimn_independent_evaluation_runner import (
        economic_report
    )

    from aimn_final_report_schema import (
        validate_final_report
    )

    from aimn_private_operational_state import (
        verify_tree
    )

    verify_tree(state)

    verified = derive_actual_parent(
        sealed_directory,
        runtime,
        expected_runtime_manifest,
        historical_database,
        historical_anchor,
        state,
        independent_anchors
    )

    parent = validate_final_parent(verified)

    source = Path(
        verified["parent_database"]
    )

    require(
        source.resolve()
        == (
            state / "checkpoints" /
            "CL5" / "intelligence.sqlite3"
        ).resolve(),
        "Unexpected final checkpoint location"
    )

    require(
        digest(source) == parent["database_sha256"],
        "Final checkpoint fingerprint mismatch"
    )

    with tempfile.TemporaryDirectory(
        prefix=".final-report-recovery-",
        dir=state
    ) as temporary:

        destination = (
            Path(temporary) /
            "intelligence.sqlite3"
        )

        journal = recover_checkpoint(
            source,
            destination,
            policy_path,
            list(COHORTS),
            parent,
            mode="ACTUAL_EVALUATION"
        )

        try:
            require(
                journal.sequence == FINAL_SEQUENCE,
                "Recovered final sequence mismatch"
            )

            require(
                journal.head == parent["head"],
                "Recovered final journal head mismatch"
            )

            report = economic_report(
                journal,
                policy,
                protocol,
                list(COHORTS)
            )

            validate_final_report(report)

            require(
                report["research_only"] is True
                and report["orders"] is False,
                "Invalid final research reporting state"
            )

        finally:
            journal.close()

    require(
        digest(source) == parent["database_sha256"],
        "Final intelligence changed during reporting"
    )

    require(
        digest(policy_path) == POLICY_PIN
        and digest(protocol_path) == PROTOCOL_PIN,
        "Frozen reporting context changed"
    )

    verify_tree(state)

    return {
        "version": VERSION,
        "completed_cohorts": list(COHORTS),
        "final_sequence": FINAL_SEQUENCE,
        "final_head": parent["head"],
        "final_database_sha256":
            parent["database_sha256"],
        "runtime_manifest_sha256":
            expected_runtime_manifest,
        "policy_sha256": POLICY_PIN,
        "protocol_sha256": PROTOCOL_PIN,
        "independent_anchors":
            list(independent_anchors),
        "report": report,
        "synthetic": False,
        "research_only": True,
        "orders": False
    }
