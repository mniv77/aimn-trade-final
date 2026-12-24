
"""Generalized sequential historical market acquisition.

No broker orders or trading decisions.
Actual acquisition remains disabled until an
independently verified operational launcher authorizes it.
"""

import hashlib
import json

from pathlib import Path
from datetime import datetime, timezone

from aimn_cohort_completion_gate import (
    completion_boundary,
    eligible_at
)

from aimn_operational_predecessor import (
    derive_actual_parent
)

from aimn_controlled_response_core import (
    collect_responses,
    canonical
)

from aimn_controlled_evidence_replay import reconstruct

from aimn_alpaca_readonly_transport import ReadonlyTransport

from aimn_actual_sequential_evidence import (
    validate_acquisition_metadata,
    load_actual_sequential_evidence
)

from aimn_sequential_acquisition_receipt import (
    build_receipt,
    verify_receipt
)

from aimn_private_operational_state import (
    private_directory,
    verify_tree
)

from aimn_atomic_evidence_store import (
    publish,
    verify_published
)

VERSION = "E005E.5.1E.10.7H.4"

ACTUAL_ACQUISITION_ENABLED = False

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


def prepare_acquisition(
    policy,
    context,
    now
):

    name = context["cohort"]
    completed = context["completed_cohorts"]

    require(
        context["policy_sha256"] == POLICY_PIN,
        "Frozen acquisition policy mismatch"
    )

    result = eligible_at(
        policy,
        name,
        completed,
        now
    )

    require(
        result["calendar_eligible"] is True,
        "Cohort calendar ineligible"
    )

    cohort = policy["cohorts"][len(completed)]

    require(
        cohort["name"] == name,
        "Unexpected acquisition cohort"
    )

    boundary = completion_boundary(cohort)

    require(
        datetime.fromisoformat(
            context["completion_boundary_utc"]
        ) == boundary,
        "Acquisition completion boundary mismatch"
    )

    require(
        len(cohort["expected_full_sessions"]) == 20,
        "Incorrect acquisition calendar coverage"
    )

    require(
        context["parent_sequence"]
            == 35186 + len(completed) * 6280,
        "Acquisition parent sequence mismatch"
    )

    return cohort, boundary


def build_acquisition_metadata(
    bundle,
    context,
    started,
    finished
):

    require(
        bundle.get("synthetic") is False,
        "Synthetic response bundle prohibited"
    )

    require(
        bundle.get("cohort") == context["cohort"],
        "Response bundle cohort mismatch"
    )

    require(
        bundle.get("normalized_candles") == 3120,
        "Incomplete market acquisition"
    )

    require(
        finished >= started,
        "Acquisition clock reversal"
    )

    result = {
        key: value
        for key, value in bundle.items()
        if key not in ("raw_pages", "normalized_bytes")
    }

    result.update({
        "version": VERSION,
        "provider": "ALPACA",
        "feed": "iex",
        "adjustment": "raw",
        "timeframe": "5Min",
        "policy_sha256": POLICY_PIN,
        "transport": "RESTRICTED_AUTHENTICATED_HTTPS",
        "completed_cohorts": list(
            context["completed_cohorts"]
        ),
        "acquisition_started_utc":
            started.astimezone(timezone.utc).isoformat(),
        "acquisition_finished_utc":
            finished.astimezone(timezone.utc).isoformat(),
        "provider_authenticity_verified": False,
        "execution_authorized": False
    })

    for field in PARENT_FIELDS:

        result[field] = context[field]

    return result


def acquire_next_cohort(
    sealed_directory,
    runtime_directory,
    expected_runtime_manifest,
    historical_database,
    historical_anchor,
    state_directory,
    independent_anchors,
    requested_cohort
):

    require(
        ACTUAL_ACQUISITION_ENABLED is True,
        "Actual sequential acquisition remains sealed"
    )

    runtime = Path(runtime_directory).resolve()

    require(
        runtime == Path(__file__).resolve().parent,
        "Acquisition runtime identity mismatch"
    )

    # The final launcher must hold its private operation
    # lock throughout this operation.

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

    require(
        context["acquisition_runner_sha256"]
            == digest(Path(__file__)),
        "Acquisition software fingerprint mismatch"
    )

    policy_path = runtime / "policy.json"

    require(
        digest(policy_path) == POLICY_PIN,
        "Frozen acquisition policy mismatch"
    )

    policy = json.loads(policy_path.read_bytes())

    started = datetime.now(timezone.utc)

    cohort, boundary = prepare_acquisition(
        policy,
        context,
        started
    )

    name = cohort["name"]

    state = Path(state_directory)

    verify_tree(state)

    acquisitions = private_directory(
        state, "acquisitions"
    )

    receipts = private_directory(
        state, "receipts"
    )

    for target in (
        acquisitions / name,
        receipts / name
    ):

        require(
            not target.exists()
            and not target.is_symlink(),
            "Acquisition or receipt already exists"
        )

    transport = ReadonlyTransport(
        cohort["expected_full_sessions"],
        boundary,
        enabled=True
    )

    bundle = collect_responses(
        policy,
        name,
        context["completed_cohorts"],
        started,
        transport,
        synthetic=False
    )

    finished = datetime.now(timezone.utc)

    require(
        finished >= started,
        "Acquisition clock reversal"
    )

    rebuilt = reconstruct(
        bundle,
        policy,
        name,
        context["completed_cohorts"],
        finished,
        synthetic=False
    )

    require(
        rebuilt["exact_reconstruction"] is True
        and rebuilt["candles"] == 3120,
        "Actual acquisition reconstruction failed"
    )

    metadata = build_acquisition_metadata(
        bundle,
        context,
        started,
        finished
    )

    validate_acquisition_metadata(
        metadata,
        policy,
        context,
        finished
    )

    files = {
        "acquisition_evidence.json":
            canonical(metadata),

        "normalized.json":
            bundle["normalized_bytes"]
    }

    for index, body in enumerate(bundle["raw_pages"]):

        files[f"raw_{index:04d}.json"] = body

    published = publish(
        acquisitions,
        name,
        files
    )

    verify_published(published)

    acquisition_pin = digest(
        published / "COMMIT.json"
    )

    acquired = load_actual_sequential_evidence(
        published,
        acquisition_pin,
        policy_path,
        context
    )

    acquisition = acquired["acquisition"]

    require(
        acquisition["commit_sha256"] == acquisition_pin,
        "Verified acquisition fingerprint mismatch"
    )

    require(
        acquired["execution_authorized"] is False,
        "Unexpected execution authorization"
    )

    # Receipt publication is a separate operational phase.
    # The acquisition fingerprint must first be preserved
    # independently outside the operational state.

    verify_tree(state)

    require(
        digest(
            Path(verified["parent_database"])
        ) == context["parent_database_sha256"],
        "Operational parent intelligence changed"
    )

    return {
        "cohort": name,
        "acquisition_commit_sha256":
            acquisition_pin,
        "receipt_publication_required": True,
        "normalized_sha256":
            acquisition["normalized_sha256"],
        "candles":
            acquisition["candles"],
        "synthetic": False,
        "execution_authorized": False,
        "independent_anchor_preservation_required": True
    }
