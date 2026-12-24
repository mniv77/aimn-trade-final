
"""Sequential independent intelligence evaluation.

Research replay only.
No intermediate economic reporting.
No paper or live broker orders.
Actual evaluation remains disabled.
"""

import hashlib
import json
import re
import tempfile

from pathlib import Path
from datetime import datetime, timezone

from aimn_operational_predecessor import derive_actual_parent

from aimn_actual_sequential_acquisition import (
    prepare_acquisition
)

from aimn_actual_sequential_evidence import (
    load_actual_sequential_evidence
)

from aimn_sequential_acquisition_receipt import verify_receipt

from aimn_sequential_checkpoint_receipt import verify_checkpoint

from aimn_sequential_recovery import recover_checkpoint

from aimn_scoped_runtime_authorization import (
    sequential_cohort_scope,
    runtime_allows
)

from aimn_independent_evaluation_runner import process_cohort

from aimn_cohort_checkpoint import verify_extension

from aimn_evidence_journal_binding import verify_binding

from aimn_private_operational_state import (
    private_directory,
    verify_tree
)

from aimn_atomic_evidence_store import (
    publish,
    verify_published
)

VERSION = "E005E.5.1E.10.7H.5"

ACTUAL_EVALUATION_ENABLED = False

POLICY_PIN = (
    "118e54fed03ac5edd682776f73b9a5d64"
    "fb2ed04a08c7ad01a946b9053bf50f5"
)


def require(condition, message):

    if not condition:
        raise ValueError(message)


def digest(path):

    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def canonical(value):

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False
    ).encode()


def fingerprint(value):

    return (
        isinstance(value, str)
        and re.fullmatch(r"[0-9a-f]{64}", value)
        is not None
    )


def prepare_evaluation(
    policy,
    context,
    requested_cohort,
    acquisition_commit,
    receipt_pin,
    now
):

    require(
        fingerprint(acquisition_commit),
        "Independent acquisition fingerprint required"
    )

    require(
        fingerprint(receipt_pin),
        "Independent receipt fingerprint required"
    )

    require(
        requested_cohort == context["cohort"],
        "Unexpected next evaluation cohort"
    )

    return prepare_acquisition(
        policy,
        context,
        now
    )


def evaluate_next_cohort(
    sealed_directory,
    runtime_directory,
    expected_runtime_manifest,
    historical_database,
    historical_anchor,
    state_directory,
    independent_anchors,
    requested_cohort,
    acquisition_commit,
    receipt_pin
):

    require(
        ACTUAL_EVALUATION_ENABLED is True,
        "Actual sequential evaluation remains sealed"
    )

    runtime = Path(runtime_directory).resolve()

    require(
        runtime == Path(__file__).resolve().parent,
        "Evaluation runtime identity mismatch"
    )

    # Caller must hold the verified private operation lock.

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
        verified["next_cohort"] is not None,
        "All cohorts already completed"
    )

    require(
        requested_cohort == verified["next_cohort"],
        "Unexpected next operational cohort"
    )

    context = verified["next_receipt_context"]

    completed = verified["completed_cohorts"]

    policy_path = runtime / "policy.json"

    require(
        digest(policy_path) == POLICY_PIN,
        "Frozen policy fingerprint mismatch"
    )

    policy = json.loads(policy_path.read_bytes())

    cohort, boundary = prepare_evaluation(
        policy,
        context,
        requested_cohort,
        acquisition_commit,
        receipt_pin,
        datetime.now(timezone.utc)
    )

    name = cohort["name"]

    state = Path(state_directory)

    verify_tree(state)

    acquisition_path = (
        state / "acquisitions" / name
    )

    receipt_path = (
        state / "receipts" / name
    )

    receipt_inventory = verify_published(receipt_path)

    require(
        set(receipt_inventory["files"]) == {
            "receipt.json"
        },
        "Unexpected receipt inventory"
    )

    receipt_data = (
        receipt_path / "receipt.json"
    ).read_bytes()

    acquired = load_actual_sequential_evidence(
        acquisition_path,
        acquisition_commit,
        policy_path,
        context
    )

    verify_receipt(
        receipt_data,
        receipt_pin,
        context,
        acquired["acquisition"],
        "ACTUAL_ACQUISITION"
    )

    require(
        acquired["acquisition"]["synthetic"] is False,
        "Synthetic acquisition prohibited"
    )

    checkpoints = private_directory(
        state, "checkpoints"
    )

    target = checkpoints / name

    require(
        not target.exists()
        and not target.is_symlink(),
        "Evaluation checkpoint already exists"
    )

    dates = [
        day
        for item in policy["cohorts"]
        for day in item["expected_full_sessions"]
    ]

    require(
        len(set(dates)) == 60,
        "Protected calendar mismatch"
    )

    require(
        not any(runtime_allows(day) for day in dates),
        "Unexpected open evaluation authorization"
    )

    parent_database = Path(
        verified["parent_database"]
    )

    expected_parent = {
        "database_sha256":
            context["parent_database_sha256"],
        "sequence":
            context["parent_sequence"],
        "head":
            context["parent_head"]
    }

    with tempfile.TemporaryDirectory(
        prefix=".evaluation-",
        dir=state
    ) as temporary:

        working = (
            Path(temporary) / "intelligence.sqlite3"
        )

        journal = recover_checkpoint(
            parent_database,
            working,
            policy_path,
            completed,
            expected_parent,
            mode="ACTUAL_EVALUATION"
        )

        try:

            require(
                not any(
                    runtime_allows(day) for day in dates
                ),
                "Recovery authorization remains active"
            )

            with sequential_cohort_scope(
                policy_path,
                name,
                completed
            ):

                allowed = {
                    day for day in dates
                    if runtime_allows(day)
                }

                require(
                    allowed == set(
                        cohort["expected_full_sessions"]
                    ),
                    "Incorrect evaluation date scope"
                )

                process_cohort(
                    journal,
                    acquired["data"],
                    policy,
                    name,
                    completed
                )

            require(
                journal.sequence
                    == expected_parent["sequence"] + 6280,
                "Incomplete evaluation journal"
            )

        finally:

            journal.close()

        require(
            not any(runtime_allows(day) for day in dates),
            "Evaluation authorization not restored"
        )

        checkpoint = verify_extension(
            parent_database,
            working,
            cohort
        )

        binding = verify_binding(
            parent_database,
            working,
            acquired["data"],
            policy,
            name,
            acquired["acquisition"]["normalized_sha256"]
        )

        require(
            binding["exact_binding"] is True,
            "Exact journal evidence binding failed"
        )

        require(
            digest(parent_database)
                == expected_parent["database_sha256"],
            "Original parent intelligence changed"
        )

        require(
            digest(acquisition_path / "COMMIT.json")
                == acquisition_commit,
            "Acquisition evidence anchor changed"
        )

        require(
            digest(receipt_path / "receipt.json")
                == receipt_pin,
            "Acquisition receipt changed"
        )

        checkpoint.update({
            "synthetic": False,
            "policy_sha256": POLICY_PIN,
            "acquisition_commit_sha256":
                acquisition_commit,
            "acquisition_receipt_sha256":
                receipt_pin,
            "normalized_sha256":
                acquired["acquisition"]["normalized_sha256"]
        })

        published = publish(
            checkpoints,
            name,
            {
                "intelligence.sqlite3":
                    working.read_bytes(),

                "checkpoint.json":
                    canonical(checkpoint),

                "binding.json":
                    canonical(binding)
            }
        )

        checkpoint_pin = digest(
            published / "COMMIT.json"
        )

        accepted = verify_checkpoint(
            parent_database,
            published,
            checkpoint_pin,
            policy_path,
            acquired["data"],
            receipt_data,
            receipt_pin,
            context,
            acquired["acquisition"],
            mode="ACTUAL_ACQUISITION"
        )

    verify_tree(state)

    require(
        not any(runtime_allows(day) for day in dates),
        "Final protected-date restrictions not restored"
    )

    return {
        "cohort": name,
        "acquisition_commit_sha256":
            acquisition_commit,
        "receipt_sha256":
            receipt_pin,
        "checkpoint_commit_sha256":
            checkpoint_pin,
        "sequence": accepted["sequence"],
        "head": accepted["head"],
        "synthetic": False,
        "economic_reporting": False,
        "live_orders": False,
        "independent_checkpoint_anchor_required": True
    }
