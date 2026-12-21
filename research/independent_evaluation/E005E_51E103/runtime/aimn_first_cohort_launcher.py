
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


def launch(
    phase,
    expected_manifest,
    sealed_directory,
    historical,
    anchor,
    state_directory,
    acquisition_commit=None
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

    state=Path(state_directory)

    require(
        state.is_dir()
        and not state.is_symlink(),
        "Private state directory required"
    )

    with operation_lock(state):

        acquisitions=state/"acquisitions"

        checkpoints=state/"checkpoints"

        for directory in (
            acquisitions,checkpoints
        ):

            directory.mkdir(
                mode=0o700,exist_ok=True
            )

            require(
                not directory.is_symlink(),
                "Invalid publication directory"
            )

        if phase=="ACQUIRE":

            require(
                acquisition_commit is None,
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

        else:

            require(
                isinstance(acquisition_commit,str)
                and re.fullmatch(
                    r"[0-9a-f]{64}",
                    acquisition_commit
                ) is not None,
                "Externally preserved acquisition fingerprint required"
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

        verify_runtime(expected_manifest)

        return result
