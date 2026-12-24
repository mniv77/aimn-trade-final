
"""First independent cohort launcher.

Research evaluation only.
No live or paper brokerage orders.
Requires final release authorization.
"""

import hashlib,json,os,fcntl,re,sys

from pathlib import Path
from datetime import datetime,timezone
from contextlib import contextmanager

VERSION="E005E.5.1E.10.3I.5B"

FINAL_RELEASE_ENABLED=False

ROOT=Path(__file__).resolve().parent


def require(condition,message):

    if not condition:
        raise ValueError(message)


def digest(path):

    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def _now():

    return datetime.now(timezone.utc)


def verify_runtime(expected_manifest):

    path=ROOT/"LAUNCHER_MANIFEST.json"

    require(
        digest(path)==expected_manifest,
        "Launcher manifest fingerprint mismatch"
    )

    manifest=json.loads(path.read_bytes())

    for name,pin in manifest["files"].items():

        target=ROOT/name

        require(
            target.is_file()
            and not target.is_symlink(),
            "Invalid runtime file: "+name
        )

        require(
            digest(target)==pin,
            "Runtime fingerprint mismatch: "+name
        )

    return manifest


@contextmanager
def operation_lock(parent):

    fd=os.open(
        parent/".operation.lock",
        os.O_CREAT|os.O_RDWR,
        0o600
    )

    try:

        fcntl.flock(fd,fcntl.LOCK_EX)

        yield

    finally:

        fcntl.flock(fd,fcntl.LOCK_UN)
        os.close(fd)



def receipt_context(
    expected_manifest, sealed_directory,
    historical, anchor, cohort, boundary
):
    sealed_directory = Path(sealed_directory)

    require(
        digest(ROOT / "policy.json")
        == digest(sealed_directory / "policy.json"),
        "Runtime policy mismatch"
    )

    return {
        "runtime_manifest_sha256": expected_manifest,
        "package_manifest_sha256": digest(
            sealed_directory / "PACKAGE_MANIFEST.json"
        ),
        "policy_sha256": digest(ROOT / "policy.json"),
        "historical_database_sha256": digest(
            Path(historical)
        ),
        "historical_anchor_sha256": digest(
            Path(anchor)
        ),
        "transport_sha256": digest(
            ROOT / "aimn_alpaca_readonly_transport.py"
        ),
        "acquisition_runner_sha256": digest(
            ROOT / "aimn_actual_acquisition_runner.py"
        ),
        "cohort": cohort,
        "completion_boundary_utc": boundary.astimezone(timezone.utc).isoformat()
    }


def receipt_acquisition(path, expected_commit, context):
    import json
    from aimn_private_operational_state import verify_tree
    from aimn_atomic_evidence_store import verify_published

    path = Path(path)

    verify_tree(path)
    verify_published(path)

    require(
        digest(path / "COMMIT.json") == expected_commit,
        "Receipt acquisition commit mismatch"
    )

    evidence = json.loads(
        (path / "acquisition_evidence.json").read_bytes()
    )

    required = {
        "cohort": context["cohort"],
        "provider": "ALPACA",
        "feed": "iex",
        "adjustment": "raw",
        "timeframe": "5Min",
        "transport": "RESTRICTED_AUTHENTICATED_HTTPS",
        "policy_sha256": context["policy_sha256"]
    }

    for key, value in required.items():
        require(
            evidence.get(key) == value,
            "Receipt evidence metadata mismatch: " + key
        )

    require(
        evidence.get("synthetic") is False,
        "Synthetic acquisition prohibited"
    )

    require(
        evidence.get("provider_authenticity_verified")
        is False,
        "Unexpected provider authenticity assertion"
    )

    normalized_pin = digest(path / "normalized.json")

    require(
        normalized_pin == evidence["normalized_sha256"],
        "Receipt normalized fingerprint mismatch"
    )

    return {
        "cohort": context["cohort"],
        "synthetic": False,
        "candles": evidence["normalized_candles"],
        "commit_sha256": expected_commit,
        "normalized_sha256": normalized_pin,
        "started_utc": evidence["acquisition_started_utc"],
        "finished_utc": evidence["acquisition_finished_utc"]
    }


def launch(
    phase,
    expected_manifest,
    sealed_directory,
    historical,
    anchor,
    state_directory,
    acquisition_commit=None,
    acquisition_receipt_pin=None
):

    require(
        FINAL_RELEASE_ENABLED is True,
        "Final release remains sealed"
    )

    require(
        phase in ("ACQUIRE","EVALUATE"),
        "Unknown launcher phase"
    )

    manifest=verify_runtime(
        expected_manifest
    )

    from aimn_independent_preflight import (
        first_cohort_preflight,
        verify_package
    )

    from aimn_cohort_completion_gate import (
        completion_boundary
    )

    _,policy=verify_package(
        sealed_directory
    )

    cohort=policy["cohorts"][0]

    name=cohort["name"]

    require(
        name=="AM3_AP",
        "Unexpected first cohort"
    )

    require(
        _now()>=completion_boundary(cohort),
        "Actual cohort not yet completed"
    )

    preflight=first_cohort_preflight(
        sealed_directory,
        historical,
        anchor,
        name
    )

    require(
        preflight["calendar_eligible"] is True,
        "Calendar eligibility required"
    )


    from aimn_private_operational_state import (
        verify_directory, private_directory, verify_tree
    )

    from aimn_acquisition_receipt_store import (
        publish_receipt, recover_receipt
    )

    state = Path(state_directory).absolute()

    require(
        state.resolve() == state,
        "Unsafe operational state path"
    )

    verify_directory(state.parent)
    verify_tree(state)

    with operation_lock(state):

        acquisitions = private_directory(
            state, "acquisitions"
        )

        checkpoints = private_directory(
            state, "checkpoints"
        )

        receipts = private_directory(
            state, "receipts"
        )

        context = receipt_context(
            expected_manifest,
            sealed_directory,
            historical,
            anchor,
            name,
            completion_boundary(cohort)
        )

        if phase=="ACQUIRE":

            require(
                acquisition_commit is None
                and acquisition_receipt_pin is None,
                "Unexpected acquisition fingerprint"
            )

            import aimn_actual_acquisition_runner as acquisition

            require(
                acquisition.ACTUAL_ACQUISITION_ENABLED
                is False,
                "Acquisition runner unexpectedly enabled"
            )

            acquisition.ACTUAL_ACQUISITION_ENABLED=True

            try:

                result=acquisition.acquire_first_cohort(
                    sealed_directory,
                    historical,
                    anchor,
                    acquisitions
                )

            finally:

                acquisition.ACTUAL_ACQUISITION_ENABLED=False

            evidence = receipt_acquisition(
                acquisitions / name,
                result["commit_sha256"],
                context
            )

            require(
                result["synthetic"] is False
                and result["execution_authorized"] is False
                and result["cohort"] == name
                and result["normalized_sha256"]
                    == evidence["normalized_sha256"]
                and result["candles"] == evidence["candles"],
                "Acquisition result receipt mismatch"
            )

            receipt = publish_receipt(
                receipts,
                context,
                evidence,
                "ACTUAL_ACQUISITION"
            )

            result["receipt_sha256"] = receipt["receipt_sha256"]

        else:

            require(
                isinstance(acquisition_commit,str)
                and re.fullmatch(
                    r"[0-9a-f]{64}",
                    acquisition_commit
                ) is not None,
                "Externally preserved acquisition fingerprint required"
            )

            require(
                isinstance(acquisition_receipt_pin, str)
                and re.fullmatch(
                    r"[0-9a-f]{64}", acquisition_receipt_pin
                ) is not None,
                "Independently preserved receipt fingerprint required"
            )

            evidence = receipt_acquisition(
                acquisitions / name,
                acquisition_commit,
                context
            )

            recover_receipt(
                receipts,
                acquisition_receipt_pin,
                context,
                evidence,
                "ACTUAL_ACQUISITION"
            )

            import aimn_actual_evaluation_runner as evaluation

            from aimn_scoped_runtime_authorization import (
                first_cohort_scope
            )

            require(
                evaluation.ACTUAL_EXECUTION_ENABLED
                is False,
                "Evaluation runner unexpectedly enabled"
            )

            with first_cohort_scope(
                ROOT/"policy.json",
                name
            ):

                evaluation.ACTUAL_EXECUTION_ENABLED=True

                try:

                    result=evaluation.execute_first_cohort(
                        sealed_directory,
                        historical,
                        anchor,
                        acquisitions/name,
                        acquisition_commit,
                        checkpoints
                    )

                finally:

                    evaluation.ACTUAL_EXECUTION_ENABLED=False

        verify_tree(state)
        verify_runtime(expected_manifest)

        return result
