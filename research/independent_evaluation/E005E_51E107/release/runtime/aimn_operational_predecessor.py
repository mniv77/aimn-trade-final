
"""Sequential operational parent verification.

Actual predecessor acceptance remains sealed.
Independent fingerprints are required for every
completed acquisition, receipt and checkpoint.
"""

import hashlib
import json
import re

from pathlib import Path
from datetime import timezone

from aimn_cohort_completion_gate import completion_boundary

from aimn_independent_preflight import (
    verify_package,
    verify_historical
)

from aimn_private_operational_state import verify_tree

from aimn_atomic_evidence_store import verify_published

import aimn_actual_sequential_evidence as evidence_loader

import aimn_sequential_checkpoint_receipt as checkpoint_verifier

VERSION = "E005E.5.1E.10.7H.3"

ACTUAL_PARENT_ACCEPTANCE_ENABLED = False

COHORTS = ("AM3_AP", "DUU", "CL5")

ANCHOR_FIELDS = {
    "cohort",
    "acquisition_commit_sha256",
    "receipt_sha256",
    "checkpoint_commit_sha256"
}

SOFTWARE_FIELDS = {
    "runtime_manifest_sha256",
    "package_manifest_sha256",
    "policy_sha256",
    "historical_database_sha256",
    "historical_anchor_sha256",
    "transport_sha256",
    "acquisition_runner_sha256"
}


def require(condition, message):

    if not condition:
        raise ValueError(message)


def fingerprint(value):

    return (
        isinstance(value, str)
        and re.fullmatch(r"[0-9a-f]{64}", value)
        is not None
    )


def digest(path):

    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def validate_anchor_list(anchors):

    require(
        isinstance(anchors, (list, tuple)),
        "Independent anchor sequence required"
    )

    require(
        len(anchors) <= len(COHORTS),
        "Excessive checkpoint history"
    )

    names = []

    for index, item in enumerate(anchors):

        require(
            isinstance(item, dict)
            and set(item) == ANCHOR_FIELDS,
            "Incomplete independent anchor inventory"
        )

        require(
            item["cohort"] == COHORTS[index],
            "Nonchronological checkpoint ancestry"
        )

        for field in ANCHOR_FIELDS - {"cohort"}:

            require(
                fingerprint(item[field]),
                "Independent fingerprint required: " + field
            )

        names.append(item["cohort"])

    for field in ANCHOR_FIELDS - {"cohort"}:

        values = [item[field] for item in anchors]

        require(
            len(set(values)) == len(values),
            "Repeated independent anchor: " + field
        )

    return names


def build_context(
    policy,
    software,
    parent,
    completed,
    cohort_name
):

    require(
        set(software) == SOFTWARE_FIELDS,
        "Invalid software fingerprint inventory"
    )

    require(
        all(fingerprint(v) for v in software.values()),
        "Invalid software fingerprint"
    )

    index = len(completed)

    require(
        index < len(COHORTS)
        and list(completed) == list(COHORTS[:index])
        and cohort_name == COHORTS[index],
        "Unexpected next operational cohort"
    )

    require(
        set(parent) == {
            "parent_database_sha256",
            "parent_checkpoint_sha256",
            "parent_receipt_sha256",
            "parent_sequence",
            "parent_head"
        },
        "Invalid operational parent inventory"
    )

    require(
        parent["parent_sequence"] == 35186 + index * 6280,
        "Operational parent sequence mismatch"
    )

    for field in (
        "parent_database_sha256",
        "parent_checkpoint_sha256",
        "parent_head"
    ):

        require(
            fingerprint(parent[field]),
            "Invalid parent fingerprint: " + field
        )

    if index == 0:

        require(
            parent["parent_database_sha256"]
                == software["historical_database_sha256"]
            and parent["parent_checkpoint_sha256"]
                == software["historical_anchor_sha256"]
            and parent["parent_receipt_sha256"] is None,
            "Invalid historical parent"
        )

    else:

        require(
            fingerprint(parent["parent_receipt_sha256"]),
            "Previous independent receipt required"
        )

    cohort = policy["cohorts"][index]

    require(
        cohort["name"] == cohort_name,
        "Frozen policy cohort mismatch"
    )

    return {
        **software,
        **parent,
        "cohort": cohort_name,
        "completed_cohorts": list(completed),
        "completion_boundary_utc":
            completion_boundary(cohort)
            .astimezone(timezone.utc).isoformat()
    }


def derive_actual_parent(
    sealed_directory,
    runtime_directory,
    expected_runtime_manifest,
    historical_database,
    historical_anchor,
    state_directory,
    independent_anchors
):

    require(
        ACTUAL_PARENT_ACCEPTANCE_ENABLED is True,
        "Actual predecessor acceptance remains sealed"
    )

    completed = validate_anchor_list(
        independent_anchors
    )

    runtime = Path(runtime_directory)

    require(
        fingerprint(expected_runtime_manifest)
        and digest(runtime / "LAUNCHER_MANIFEST.json")
            == expected_runtime_manifest,
        "Runtime manifest fingerprint mismatch"
    )

    runtime_manifest = json.loads(
        (runtime / "LAUNCHER_MANIFEST.json").read_bytes()
    )

    for name, pin in runtime_manifest["files"].items():

        target = runtime / name

        require(
            target.is_file()
            and not target.is_symlink()
            and digest(target) == pin,
            "Runtime software fingerprint mismatch: " + name
        )

    package, policy = verify_package(
        sealed_directory
    )

    root = verify_historical(
        historical_database,
        historical_anchor
    )

    software = {
        "runtime_manifest_sha256":
            expected_runtime_manifest,

        "package_manifest_sha256":
            digest(
                Path(sealed_directory)
                / "PACKAGE_MANIFEST.json"
            ),

        "policy_sha256": package["policy_sha256"],

        "historical_database_sha256":
            root["database_sha256"],

        "historical_anchor_sha256":
            root["anchor_sha256"],

        "transport_sha256":
            digest(
                runtime / "aimn_alpaca_readonly_transport.py"
            ),

        "acquisition_runner_sha256":
            digest(
                runtime / "aimn_actual_sequential_acquisition.py"
            )
    }

    state = Path(state_directory).absolute()

    require(
        state.resolve() == state,
        "Unsafe operational state path"
    )

    verify_tree(state)

    parent = {
        "parent_database_sha256":
            root["database_sha256"],
        "parent_checkpoint_sha256":
            root["anchor_sha256"],
        "parent_receipt_sha256": None,
        "parent_sequence": root["sequence"],
        "parent_head": root["head"]
    }

    previous_database = Path(historical_database)

    history = []

    for item in independent_anchors:

        name = item["cohort"]

        context = build_context(
            policy,
            software,
            parent,
            history,
            name
        )

        acquired = evidence_loader.load_actual_sequential_evidence(
            state / "acquisitions" / name,
            item["acquisition_commit_sha256"],
            runtime / "policy.json",
            context
        )

        receipt_path = (
            state / "receipts" / name
        )

        receipt_inventory = verify_published(
            receipt_path
        )

        require(
            set(receipt_inventory["files"]) == {
                "receipt.json"
            },
            "Unexpected receipt publication inventory"
        )

        receipt_data = (
            receipt_path / "receipt.json"
        ).read_bytes()

        checkpoint = (
            state / "checkpoints" / name
        )

        verified = checkpoint_verifier.verify_checkpoint(
            previous_database,
            checkpoint,
            item["checkpoint_commit_sha256"],
            runtime / "policy.json",
            acquired["data"],
            receipt_data,
            item["receipt_sha256"],
            context,
            acquired["acquisition"],
            mode="ACTUAL_ACQUISITION"
        )

        require(
            verified["synthetic"] is False
            and verified["exact_binding"] is True
            and verified["sequence"]
                == parent["parent_sequence"] + 6280,
            "Invalid actual predecessor checkpoint"
        )

        previous_database = (
            checkpoint / "intelligence.sqlite3"
        )

        parent = {
            "parent_database_sha256":
                verified["database_sha256"],

            "parent_checkpoint_sha256":
                item["checkpoint_commit_sha256"],

            "parent_receipt_sha256":
                item["receipt_sha256"],

            "parent_sequence":
                verified["sequence"],

            "parent_head":
                verified["head"]
        }

        history.append(name)

    require(
        history == completed,
        "Operational ancestry mismatch"
    )

    checkpoint_root = state / "checkpoints"

    if checkpoint_root.exists():

        actual_names = {
            p.name
            for p in checkpoint_root.iterdir()
            if p.is_dir()
        }

    else:

        actual_names = set()

    require(
        actual_names == set(completed),
        "Unanchored or missing checkpoint publication"
    )

    require(
        digest(previous_database)
            == parent["parent_database_sha256"],
        "Final parent database fingerprint mismatch"
    )

    next_cohort = (
        COHORTS[len(completed)]
        if len(completed) < len(COHORTS)
        else None
    )

    next_context = None

    if next_cohort is not None:

        next_context = build_context(
            policy,
            software,
            parent,
            completed,
            next_cohort
        )

    return {
        "completed_cohorts": completed,
        "next_cohort": next_cohort,
        "parent_database": str(previous_database),
        "parent": parent,
        "next_receipt_context": next_context,
        "execution_authorized": False
    }
