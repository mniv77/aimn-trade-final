"""Interrupted sequential acquisition receipt recovery.

Recovery requires a separately preserved acquisition
commit fingerprint.

No provider transport.
No replacement acquisition.
No intelligence execution.
"""

import hashlib
import json

from pathlib import Path
from datetime import datetime, timezone


VERSION = "E005E.5.1E.10.7H.8B"

ACTUAL_RECEIPT_RECOVERY_ENABLED = False


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def fingerprint(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(
            c in "0123456789abcdef"
            for c in value
        )
    )


def recover_receipt_publication(
    acquisition_directory,
    receipt_parent,
    context,
    acquisition,
    expected_acquisition_commit,
    mode
):
    require(
        mode in (
            "SIMULATION_ONLY",
            "ACTUAL_ACQUISITION"
        ),
        "Invalid receipt recovery mode"
    )

    if mode == "ACTUAL_ACQUISITION":
        require(
            ACTUAL_RECEIPT_RECOVERY_ENABLED is True,
            "Actual receipt recovery remains sealed"
        )

    require(
        fingerprint(expected_acquisition_commit),
        "Independent acquisition fingerprint required"
    )

    from aimn_atomic_evidence_store import (
        publish,
        verify_published
    )

    from aimn_private_operational_state import (
        verify_tree
    )

    from aimn_sequential_acquisition_receipt import (
        build_receipt,
        verify_receipt
    )

    source = Path(acquisition_directory)
    parent = Path(receipt_parent)

    verify_tree(source)
    verify_tree(parent)

    require(
        digest(source / "COMMIT.json")
        == expected_acquisition_commit,
        "Acquisition commit fingerprint mismatch"
    )

    inventory = verify_published(source)

    require(
        acquisition["commit_sha256"]
        == expected_acquisition_commit,
        "Acquisition receipt binding mismatch"
    )

    require(
        source.name == context["cohort"]
        and acquisition["cohort"] == context["cohort"],
        "Receipt recovery cohort mismatch"
    )

    expected_data = build_receipt(
        context,
        acquisition,
        mode
    )

    expected_receipt_pin = hashlib.sha256(
        expected_data
    ).hexdigest()

    target = parent / context["cohort"]

    require(
        not target.is_symlink(),
        "Unsafe receipt destination"
    )

    reused = target.exists()

    if not reused:
        target = publish(
            parent,
            context["cohort"],
            {"receipt.json": expected_data}
        )

    verify_tree(target)

    receipt_inventory = verify_published(
        target
    )

    require(
        set(receipt_inventory["files"])
        == {"receipt.json"},
        "Unexpected receipt recovery inventory"
    )

    verify_receipt(
        (target / "receipt.json").read_bytes(),
        expected_receipt_pin,
        context,
        acquisition,
        mode
    )

    require(
        digest(source / "COMMIT.json")
        == expected_acquisition_commit
        and verify_published(source) == inventory,
        "Acquisition changed during receipt recovery"
    )

    verify_tree(parent)

    return {
        "cohort": context["cohort"],
        "acquisition_commit_sha256":
            expected_acquisition_commit,
        "receipt_sha256":
            expected_receipt_pin,
        "receipt_reused": reused,
        "receipt_recovered": not reused,
        "synthetic":
            mode == "SIMULATION_ONLY",
        "execution_authorized": False,
        "independent_anchor_preservation_required": True
    }


def recover_next_receipt(
    sealed_directory,
    runtime_directory,
    expected_runtime_manifest,
    historical_database,
    historical_anchor,
    state_directory,
    independent_anchors,
    requested_cohort,
    expected_acquisition_commit
):
    require(
        ACTUAL_RECEIPT_RECOVERY_ENABLED is True,
        "Actual receipt recovery remains sealed"
    )

    require(
        fingerprint(expected_acquisition_commit),
        "Independent acquisition fingerprint required"
    )

    from aimn_operational_predecessor import (
        derive_actual_parent
    )

    from aimn_actual_sequential_evidence import (
        load_actual_sequential_evidence
    )

    from aimn_actual_sequential_acquisition import (
        POLICY_PIN,
        prepare_acquisition
    )

    from aimn_private_operational_state import (
        verify_tree,
        private_directory
    )

    from aimn_sequential_operational_launcher import (
        verify_runtime
    )

    runtime = Path(runtime_directory).resolve()

    require(
        runtime == Path(__file__).resolve().parent,
        "Receipt recovery runtime identity mismatch"
    )

    runtime_manifest = verify_runtime(
        expected_runtime_manifest
    )

    require(
        runtime_manifest.get(
            "simulation_only", False
        ) is False,
        "Simulation runtime prohibited for actual recovery"
    )

    # The operational launcher must hold its private
    # operation lock throughout this procedure.

    verified = derive_actual_parent(
        sealed_directory,
        runtime,
        expected_runtime_manifest,
        historical_database,
        historical_anchor,
        state_directory,
        independent_anchors
    )

    require(
        verified["next_cohort"] is not None
        and requested_cohort == verified["next_cohort"],
        "Unexpected receipt recovery cohort"
    )

    context = verified["next_receipt_context"]

    policy_path = runtime / "policy.json"

    require(
        digest(policy_path) == POLICY_PIN,
        "Frozen recovery policy mismatch"
    )

    policy = json.loads(
        policy_path.read_bytes()
    )

    prepare_acquisition(
        policy,
        context,
        datetime.now(timezone.utc)
    )

    state = Path(state_directory)

    verify_tree(state)

    source = (
        state / "acquisitions" /
        requested_cohort
    )

    require(
        source.is_dir()
        and not source.is_symlink(),
        "Published acquisition unavailable for recovery"
    )

    # Reconstruct and verify the existing raw
    # acquisition evidence. No transport is invoked.

    acquired = load_actual_sequential_evidence(
        source,
        expected_acquisition_commit,
        policy_path,
        context
    )

    require(
        acquired["execution_authorized"] is False,
        "Unexpected execution authorization"
    )

    receipts = private_directory(
        state,
        "receipts"
    )

    result = recover_receipt_publication(
        source,
        receipts,
        context,
        acquired["acquisition"],
        expected_acquisition_commit,
        "ACTUAL_ACQUISITION"
    )

    require(
        digest(
            Path(verified["parent_database"])
        ) == context["parent_database_sha256"],
        "Operational parent changed during recovery"
    )

    verify_tree(state)

    return result
