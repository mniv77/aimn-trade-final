"""Sealed sequential AIMn research launcher.

No broker orders.
No intermediate economic reporting.
Independent evidence anchors required.
"""

import hashlib
import json
import os
import stat
import fcntl
import threading

from pathlib import Path
from datetime import datetime, timezone
from contextlib import contextmanager


VERSION = "E005E.5.1E.10.7H.8C.2B"

FINAL_RELEASE_ENABLED = False

ROOT = Path(__file__).resolve().parent

_scope_lock = threading.Lock()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def _now():
    return datetime.now(timezone.utc)


def valid_pin(value):
    return (
        isinstance(value, str)
        and len(value) == 64
        and all(
            c in "0123456789abcdef"
            for c in value
        )
    )


def verify_runtime(expected_manifest):
    require(
        valid_pin(expected_manifest),
        "Independent runtime fingerprint required"
    )

    path = ROOT / "LAUNCHER_MANIFEST.json"

    require(
        path.is_file()
        and not path.is_symlink(),
        "Invalid runtime manifest"
    )

    require(
        digest(path) == expected_manifest,
        "Runtime manifest fingerprint mismatch"
    )

    manifest = json.loads(path.read_bytes())

    require(
        manifest["actual_release_enabled"] is False
        and manifest["actual_acquisition_enabled"] is False
        and manifest["actual_execution_enabled"] is False,
        "Runtime manifest authorization mismatch"
    )

    expected = set(manifest["files"]) | {
        "LAUNCHER_MANIFEST.json"
    }

    actual = set()

    for item in ROOT.rglob("*"):
        require(
            not item.is_symlink(),
            "Runtime symbolic link prohibited"
        )

        if item.is_file():
            actual.add(
                str(item.relative_to(ROOT))
            )
        elif not item.is_dir():
            raise RuntimeError(
                "Invalid runtime filesystem object"
            )

    require(
        actual == expected,
        "Runtime inventory mismatch"
    )

    for name, pin in manifest["files"].items():
        target = ROOT / name

        require(
            target.is_file()
            and not target.is_symlink()
            and target.stat().st_nlink == 1,
            "Invalid runtime file: " + name
        )

        require(
            digest(target) == pin,
            "Runtime fingerprint mismatch: " + name
        )

    return manifest


def prepare_launch(
    policy,
    phase,
    anchors,
    requested_cohort,
    now,
    acquisition_commit=None,
    receipt_pin=None
):
    from aimn_operational_predecessor import (
        validate_anchor_list
    )
    from aimn_cohort_completion_gate import (
        eligible_at
    )

    require(
        phase in ("ACQUIRE", "RECEIPT", "EVALUATE"),
        "Invalid operational phase"
    )

    validate_anchor_list(anchors)

    completed = [
        item["cohort"] for item in anchors
    ]

    eligible_at(
        policy,
        requested_cohort,
        completed,
        now
    )

    if phase == "ACQUIRE":
        require(
            acquisition_commit is None
            and receipt_pin is None,
            "Unexpected acquisition anchors"
        )
    else:
        require(
            valid_pin(acquisition_commit),
            "Independent acquisition fingerprint required"
        )

        if phase == "RECEIPT":
            require(
                receipt_pin is None,
                "Unexpected existing receipt anchor"
            )
        else:
            require(
                valid_pin(receipt_pin),
                "Independent receipt fingerprint required"
            )

    return {
        "phase": phase,
        "cohort": requested_cohort,
        "completed_cohorts": completed,
        "calendar_eligible": True,
        "execution_authorized": False
    }


@contextmanager
def operation_lock(state):
    state = Path(state)

    path = state / ".operation.lock"

    fd = os.open(
        path,
        os.O_CREAT
        | os.O_RDWR
        | os.O_NOFOLLOW,
        0o600
    )

    locked = False

    try:
        info = os.fstat(fd)

        require(
            stat.S_ISREG(info.st_mode)
            and info.st_uid == os.getuid()
            and stat.S_IMODE(info.st_mode) == 0o600
            and info.st_nlink == 1,
            "Unsafe operational lock"
        )

        fcntl.flock(fd, fcntl.LOCK_EX)
        locked = True

        yield

    finally:
        if locked:
            fcntl.flock(fd, fcntl.LOCK_UN)

        os.close(fd)


@contextmanager
def scoped_flags(all_flags, selected_flags):
    require(
        _scope_lock.acquire(blocking=False),
        "Nested operational authorization prohibited"
    )

    activated = []

    try:
        for module, name in all_flags:
            require(
                getattr(module, name) is False,
                "Operational flag already enabled: " + name
            )

        for module, name in selected_flags:
            setattr(module, name, True)
            activated.append((module, name))

        yield

    finally:
        for module, name in reversed(activated):
            setattr(module, name, False)

        _scope_lock.release()


def launch(
    phase,
    expected_manifest,
    sealed_directory,
    historical_database,
    historical_anchor,
    state_directory,
    independent_anchors,
    requested_cohort,
    acquisition_commit=None,
    receipt_pin=None
):
    require(
        FINAL_RELEASE_ENABLED is True,
        "Actual sequential release remains sealed"
    )

    verify_runtime(expected_manifest)

    if phase == "REPORT":
        return launch_final_report(
            expected_manifest,
            sealed_directory,
            historical_database,
            historical_anchor,
            state_directory,
            independent_anchors,
            requested_cohort,
            acquisition_commit,
            receipt_pin
        )

    import aimn_operational_predecessor as predecessor
    import aimn_actual_sequential_evidence as evidence
    import aimn_sequential_checkpoint_receipt as checkpoint
    import aimn_actual_sequential_acquisition as acquisition
    import aimn_actual_sequential_evaluation as evaluation
    import aimn_sequential_recovery as recovery
    import aimn_interrupted_receipt_recovery as receipt_recovery

    import aimn_actual_final_reporting as reporting
    import aimn_final_report_publication as publication

    from aimn_private_operational_state import (
        verify_directory,
        verify_tree
    )

    modules = (
        predecessor,
        evidence,
        checkpoint,
        acquisition,
        evaluation,
        recovery,
        receipt_recovery,
        reporting,
        publication
    )

    for module in modules:
        require(
            Path(module.__file__).resolve().parent == ROOT,
            "Operational import isolation failure"
        )

    policy = json.loads(
        (ROOT / "policy.json").read_bytes()
    )

    prepare_launch(
        policy,
        phase,
        independent_anchors,
        requested_cohort,
        _now(),
        acquisition_commit,
        receipt_pin
    )

    state = Path(state_directory)

    verify_directory(state.parent)
    verify_tree(state)

    common = [
        (
            predecessor,
            "ACTUAL_PARENT_ACCEPTANCE_ENABLED"
        ),
        (
            evidence,
            "ACTUAL_EVIDENCE_ACCEPTANCE_ENABLED"
        ),
        (
            checkpoint,
            "ACTUAL_CHECKPOINT_ACCEPTANCE_ENABLED"
        )
    ]

    acquire_flag = (
        acquisition,
        "ACTUAL_ACQUISITION_ENABLED"
    )

    evaluate_flag = (
        evaluation,
        "ACTUAL_EVALUATION_ENABLED"
    )

    recover_flag = (
        recovery,
        "ACTUAL_RECOVERY_ENABLED"
    )

    receipt_flag = (
        receipt_recovery,
        "ACTUAL_RECEIPT_RECOVERY_ENABLED"
    )

    all_flags = common + [
        acquire_flag,
        evaluate_flag,
        recover_flag,
        receipt_flag,
        (
            reporting,
            "ACTUAL_REPORTING_ENABLED"
        ),
        (
            publication,
            "ACTUAL_PUBLICATION_ENABLED"
        )
    ]

    if phase == "ACQUIRE":
        selected = common + [acquire_flag]

    elif phase == "RECEIPT":
        selected = common + [receipt_flag]

    else:
        selected = common + [
            evaluate_flag,
            recover_flag
        ]

    args = (
        sealed_directory,
        ROOT,
        expected_manifest,
        historical_database,
        historical_anchor,
        state,
        independent_anchors,
        requested_cohort
    )

    with operation_lock(state):
        verify_tree(state)

        prepare_launch(
            policy,
            phase,
            independent_anchors,
            requested_cohort,
            _now(),
            acquisition_commit,
            receipt_pin
        )

        try:
            with scoped_flags(
                all_flags,
                selected
            ):
                if phase == "ACQUIRE":
                    result = (
                        acquisition.acquire_next_cohort(
                            *args
                        )
                    )
                elif phase == "RECEIPT":
                    result = (
                        receipt_recovery.recover_next_receipt(
                            *args,
                            acquisition_commit
                        )
                    )
                else:
                    result = (
                        evaluation.evaluate_next_cohort(
                            *args,
                            acquisition_commit,
                            receipt_pin
                        )
                    )

        finally:
            for module, name in all_flags:
                require(
                    getattr(module, name) is False,
                    "Operational authorization not restored"
                )

            verify_runtime(expected_manifest)
            verify_tree(state)

    require(
        result["cohort"] == requested_cohort,
        "Operational result cohort mismatch"
    )

    require(
        result["synthetic"] is False,
        "Synthetic operational result prohibited"
    )

    if phase == "ACQUIRE":
        require(
            valid_pin(
                result.get("acquisition_commit_sha256")
            )
            and result.get(
                "receipt_publication_required"
            ) is True
            and result.get(
                "independent_anchor_preservation_required"
            ) is True
            and result.get(
                "execution_authorized"
            ) is False
            and "receipt_sha256" not in result,
            "Invalid independent acquisition handoff"
        )

    elif phase == "RECEIPT":
        require(
            result.get(
                "acquisition_commit_sha256"
            ) == acquisition_commit
            and valid_pin(
                result.get("receipt_sha256")
            )
            and result.get(
                "execution_authorized"
            ) is False
            and result.get(
                "independent_anchor_preservation_required"
            ) is True,
            "Invalid independent receipt handoff"
        )

    return result


def launch_final_report(
    expected_manifest,
    sealed_directory,
    historical_database,
    historical_anchor,
    state_directory,
    independent_anchors,
    requested_cohort=None,
    acquisition_commit=None,
    receipt_pin=None
):
    require(
        FINAL_RELEASE_ENABLED is True,
        "Actual sequential release remains sealed"
    )

    verify_runtime(expected_manifest)

    require(
        requested_cohort is None,
        "REPORT requires no requested cohort"
    )

    require(
        acquisition_commit is None
        and receipt_pin is None,
        "Unexpected REPORT acquisition anchors"
    )

    import aimn_operational_predecessor as predecessor
    import aimn_actual_sequential_evidence as evidence
    import aimn_sequential_checkpoint_receipt as checkpoint
    import aimn_actual_sequential_acquisition as acquisition
    import aimn_actual_sequential_evaluation as evaluation
    import aimn_sequential_recovery as recovery
    import aimn_interrupted_receipt_recovery as receipt_recovery
    import aimn_actual_final_reporting as reporting
    import aimn_final_report_publication as publication

    from aimn_private_operational_state import (
        verify_directory,
        verify_tree
    )

    modules = (
        predecessor,
        evidence,
        checkpoint,
        acquisition,
        evaluation,
        recovery,
        receipt_recovery,
        reporting,
        publication
    )

    for module in modules:
        require(
            Path(module.__file__).resolve().parent == ROOT,
            "REPORT import isolation failure"
        )

    policy = json.loads(
        (ROOT / "policy.json").read_bytes()
    )

    reporting.prepare_final_reporting(
        policy,
        independent_anchors,
        _now()
    )

    state = Path(state_directory)

    verify_directory(state.parent)
    verify_tree(state)

    selected = [
        (
            predecessor,
            "ACTUAL_PARENT_ACCEPTANCE_ENABLED"
        ),
        (
            evidence,
            "ACTUAL_EVIDENCE_ACCEPTANCE_ENABLED"
        ),
        (
            checkpoint,
            "ACTUAL_CHECKPOINT_ACCEPTANCE_ENABLED"
        ),
        (
            recovery,
            "ACTUAL_RECOVERY_ENABLED"
        ),
        (
            reporting,
            "ACTUAL_REPORTING_ENABLED"
        ),
        (
            publication,
            "ACTUAL_PUBLICATION_ENABLED"
        )
    ]

    all_flags = selected + [
        (
            receipt_recovery,
            "ACTUAL_RECEIPT_RECOVERY_ENABLED"
        ),
        (
            acquisition,
            "ACTUAL_ACQUISITION_ENABLED"
        ),
        (
            evaluation,
            "ACTUAL_EVALUATION_ENABLED"
        )
    ]

    with operation_lock(state):
        verify_tree(state)

        reporting.prepare_final_reporting(
            policy,
            independent_anchors,
            _now()
        )

        target = (
            state / "final_reports" / "FINAL"
        )

        require(
            not target.exists()
            and not target.is_symlink(),
            "Final report already published"
        )

        try:
            with scoped_flags(
                all_flags,
                selected
            ):
                result = reporting.report_final(
                    sealed_directory,
                    ROOT,
                    expected_manifest,
                    historical_database,
                    historical_anchor,
                    state,
                    independent_anchors
                )

                require(
                    result["synthetic"] is False
                    and result["orders"] is False
                    and result["final_sequence"] == 54026,
                    "Invalid final reporting result"
                )

                published = (
                    publication.publish_final_report(
                        state,
                        result,
                        expected_manifest,
                        independent_anchors,
                        mode="ACTUAL_FINAL_REPORT"
                    )
                )

                del result

                require(
                    published["synthetic"] is False
                    and published["orders"] is False
                    and published["final_sequence"] == 54026,
                    "Invalid final publication result"
                )

        finally:
            for module, name in all_flags:
                require(
                    getattr(module, name) is False,
                    "REPORT authorization not restored"
                )

            verify_runtime(expected_manifest)
            verify_tree(state)

    return {
        "phase": "REPORT",
        "final_sequence": 54026,
        "publication": published["publication"],
        "report_commit_sha256":
            published["report_commit_sha256"],
        "report_sha256":
            published["report_sha256"],
        "synthetic": False,
        "research_only": True,
        "orders": False
    }
