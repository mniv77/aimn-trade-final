
"""Recover verified checkpoint copies under a separate scope."""

import hashlib
import shutil
from pathlib import Path

from aimn_cohort_checkpoint import inspect

from aimn_ai_vision_persistent_journal import (
    PersistentJournal
)

from aimn_scoped_runtime_authorization import (
    completed_recovery_scope
)

VERSION = "E005E.5.1E.10.7E.2.1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


ACTUAL_RECOVERY_ENABLED = False

def recover_checkpoint(
    source,
    destination,
    policy_path,
    completed_cohorts,
    expected_parent,
    mode="SIMULATION_ONLY"
):
    require(
        mode == "SIMULATION_ONLY"
        or (
            mode == "ACTUAL_EVALUATION"
            and ACTUAL_RECOVERY_ENABLED is True
        ),
        "Actual sequential recovery remains sealed"
    )

    source = Path(source)
    destination = Path(destination)

    require(
        digest(source)
            == expected_parent["database_sha256"],
        "Parent database fingerprint mismatch"
    )

    state = inspect(source)

    require(
        state["sequence"]
            == expected_parent["sequence"]
        and state["head"]
            == expected_parent["head"],
        "Parent journal identity mismatch"
    )

    require(
        state["sequence"]
            == 35186 + len(completed_cohorts) * 6280,
        "Recovery sequence mismatch"
    )

    with source.open("rb") as incoming:
        with destination.open("xb") as outgoing:
            shutil.copyfileobj(incoming, outgoing)

    destination.chmod(0o600)

    require(
        digest(destination)
            == expected_parent["database_sha256"],
        "Recovery copy fingerprint mismatch"
    )

    journal = None

    try:
        from contextlib import nullcontext

        recovery_scope = (
            completed_recovery_scope(
                policy_path, completed_cohorts
            )
            if completed_cohorts
            else nullcontext()
        )

        with recovery_scope:
            journal = PersistentJournal(
                destination, create=False
            )

        require(
            journal.sequence
                == expected_parent["sequence"]
            and journal.head
                == expected_parent["head"],
            "Recovered journal identity mismatch"
        )

        require(
            digest(source)
                == expected_parent["database_sha256"],
            "Original checkpoint changed"
        )

        require(
            digest(destination)
                == expected_parent["database_sha256"],
            "Recovered database changed"
        )

        return journal

    except BaseException:
        if journal is not None:
            journal.close()
        raise
