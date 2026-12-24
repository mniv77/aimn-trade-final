"""Private atomic final report publication.

Actual publication remains sealed.
Simulation publications are explicitly distinguished.
No orders or intermediate reporting.
"""

import hashlib
import json

from pathlib import Path

from aimn_actual_final_reporting import (
    COHORTS,
    FINAL_SEQUENCE,
    POLICY_PIN,
    PROTOCOL_PIN,
    valid_pin
)

from aimn_final_report_schema import (
    validate_final_report
)

VERSION = "E005E.5.1E.10.7H.7C"

ACTUAL_PUBLICATION_ENABLED = False


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def canonical(value):
    return (
        json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False
        ) + "\n"
    ).encode("utf-8")


def validate_mode(mode):
    require(
        mode in (
            "SIMULATION_ONLY",
            "ACTUAL_FINAL_REPORT"
        ),
        "Invalid publication mode"
    )

    if mode == "ACTUAL_FINAL_REPORT":
        require(
            ACTUAL_PUBLICATION_ENABLED is True,
            "Actual report publication remains sealed"
        )


def validate_envelope(
    result,
    expected_runtime_manifest,
    independent_anchors,
    mode
):
    validate_mode(mode)

    from aimn_operational_predecessor import (
        validate_anchor_list
    )

    validate_anchor_list(independent_anchors)

    require(
        tuple(
            item["cohort"]
            for item in independent_anchors
        ) == COHORTS,
        "All three independent anchors required"
    )

    require(
        result["completed_cohorts"]
        == list(COHORTS),
        "Incomplete final report history"
    )

    require(
        result["final_sequence"] == FINAL_SEQUENCE,
        "Final report sequence mismatch"
    )

    require(
        valid_pin(result["final_head"])
        and valid_pin(
            result["final_database_sha256"]
        ),
        "Invalid final intelligence identity"
    )

    require(
        valid_pin(expected_runtime_manifest)
        and result["runtime_manifest_sha256"]
            == expected_runtime_manifest,
        "Report runtime fingerprint mismatch"
    )

    require(
        result["policy_sha256"] == POLICY_PIN
        and result["protocol_sha256"] == PROTOCOL_PIN,
        "Frozen reporting context mismatch"
    )

    require(
        result["independent_anchors"]
        == list(independent_anchors),
        "Report independent anchor mismatch"
    )

    require(
        result["synthetic"]
        is (mode == "SIMULATION_ONLY"),
        "Report publication mode mismatch"
    )

    require(
        result["research_only"] is True
        and result["orders"] is False,
        "Invalid report research state"
    )

    validate_final_report(result["report"])


def verify_final_publication(
    path,
    expected_commit,
    expected_runtime_manifest,
    independent_anchors,
    mode="ACTUAL_FINAL_REPORT"
):
    validate_mode(mode)

    from aimn_atomic_evidence_store import (
        verify_published
    )

    from aimn_private_operational_state import (
        verify_tree
    )

    folder = Path(path)

    require(
        valid_pin(expected_commit),
        "Independent report commit required"
    )

    verify_tree(folder)

    require(
        digest(folder / "COMMIT.json")
        == expected_commit,
        "Final report commit fingerprint mismatch"
    )

    verify_published(folder)

    require(
        set(p.name for p in folder.iterdir())
        == {"report.json", "COMMIT.json"},
        "Unexpected report publication inventory"
    )

    payload = json.loads(
        (folder / "report.json").read_bytes()
    )

    require(
        payload["publication_mode"] == mode,
        "Published report mode mismatch"
    )

    require(
        payload["publication_version"] == VERSION,
        "Report publication version mismatch"
    )

    validate_envelope(
        payload["result"],
        expected_runtime_manifest,
        independent_anchors,
        mode
    )

    return {
        "publication": str(folder),
        "report_commit_sha256":
            expected_commit,
        "report_sha256":
            digest(folder / "report.json"),
        "final_sequence": FINAL_SEQUENCE,
        "synthetic":
            mode == "SIMULATION_ONLY",
        "research_only": True,
        "orders": False
    }


def publish_final_report(
    state_directory,
    result,
    expected_runtime_manifest,
    independent_anchors,
    mode="ACTUAL_FINAL_REPORT"
):
    validate_mode(mode)

    from aimn_sequential_operational_launcher import (
        verify_runtime
    )

    from aimn_private_operational_state import (
        verify_directory,
        verify_tree
    )

    from aimn_atomic_evidence_store import (
        publish
    )

    runtime_manifest = verify_runtime(
        expected_runtime_manifest
    )

    require(
        bool(runtime_manifest.get(
            "simulation_only", False
        )) == (mode == "SIMULATION_ONLY"),
        "Publication runtime mode mismatch"
    )

    validate_envelope(
        result,
        expected_runtime_manifest,
        independent_anchors,
        mode
    )

    state = Path(state_directory)

    verify_directory(state.parent)
    verify_tree(state)

    parent = state / "final_reports"

    parent.mkdir(
        mode=0o700,
        exist_ok=True
    )

    verify_tree(parent)

    name = (
        "SIMULATION_FINAL"
        if mode == "SIMULATION_ONLY"
        else "FINAL"
    )

    target = parent / name

    require(
        not target.exists()
        and not target.is_symlink(),
        "Final report already published"
    )

    payload = {
        "publication_version": VERSION,
        "publication_mode": mode,
        "result": result
    }

    publish(
        parent,
        name,
        {
            "report.json": canonical(payload)
        }
    )

    commit = digest(
        target / "COMMIT.json"
    )

    verified = verify_final_publication(
        target,
        commit,
        expected_runtime_manifest,
        independent_anchors,
        mode
    )

    verify_tree(state)

    return verified
