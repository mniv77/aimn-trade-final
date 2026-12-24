
"""Sequential checkpoint authorization preparation.

Synthetic checkpoint examination only.
Never grants actual acquisition or execution authority.
"""

import json

from pathlib import Path

from aimn_independent_preflight import (
    verify_package,
    verify_historical,
    digest
)

from aimn_atomic_evidence_store import (
    verify_published
)

from aimn_cohort_checkpoint import (
    verify_extension
)

from aimn_cohort_completion_gate import (
    eligible_at
)

VERSION="E005E.5.1E.10.3I.3B"

MODE="SYNTHETIC_CHECKPOINT_GATE_ONLY"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def derive_history(
    directory,
    historical_database,
    historical_anchor,
    checkpoints,
    expected_commit_hashes,
    synthetic=True
):

    require(
        synthetic is True,
        "Actual checkpoint acceptance remains sealed"
    )

    manifest,policy=verify_package(directory)

    parent_state=verify_historical(
        historical_database,
        historical_anchor
    )

    require(
        len(checkpoints)==len(expected_commit_hashes),
        "Checkpoint anchor count mismatch"
    )

    require(
        len(checkpoints)<=len(policy["cohorts"]),
        "Excessive checkpoint history"
    )

    parent=Path(historical_database)

    completed=[]

    for i,path in enumerate(checkpoints):

        path=Path(path)

        cohort=policy["cohorts"][i]

        require(
            digest(path/"COMMIT.json")==
            expected_commit_hashes[i],
            "Checkpoint commit fingerprint mismatch"
        )

        verify_published(path)

        report=json.loads(
            (path/"checkpoint.json").read_bytes()
        )

        require(
            report.get("synthetic") is True,
            "Checkpoint mode mismatch"
        )

        require(
            report["cohort"]==cohort["name"],
            "Checkpoint cohort order mismatch"
        )

        require(
            report["policy_sha256"]==
            manifest["policy_sha256"],
            "Checkpoint policy fingerprint mismatch"
        )

        child=path/"intelligence.sqlite3"

        verified=verify_extension(
            parent,child,cohort
        )

        for key,value in verified.items():

            require(
                report.get(key)==value,
                "Checkpoint report mismatch: "+key
            )

        require(
            verified["parent_head"]==
            parent_state["head"],
            "Checkpoint parent head mismatch"
        )

        require(
            verified["parent_database_sha256"]==
            parent_state["database_sha256"],
            "Checkpoint parent database mismatch"
        )

        completed.append(cohort["name"])

        parent_state={
            "sequence":verified["sequence"],
            "head":verified["head"],
            "database_sha256":
                verified["database_sha256"]
        }

        parent=child

    next_cohort=None

    if len(completed)<len(policy["cohorts"]):

        next_cohort=policy["cohorts"][
            len(completed)
        ]["name"]

    return {
        "version":VERSION,
        "completed_cohorts":completed,
        "next_cohort":next_cohort,
        "parent":parent_state,
        "parent_database":str(parent),
        "synthetic":True,
        "data_access_authorized":False,
        "execution_authorized":False
    }


def sequential_preflight(
    directory,
    historical_database,
    historical_anchor,
    checkpoints,
    expected_commit_hashes,
    requested_cohort,
    as_of
):

    history=derive_history(
        directory,
        historical_database,
        historical_anchor,
        checkpoints,
        expected_commit_hashes
    )

    require(
        requested_cohort==history["next_cohort"]
        and requested_cohort is not None,
        "Unexpected next cohort"
    )

    _,policy=verify_package(directory)

    eligibility=eligible_at(
        policy,
        requested_cohort,
        history["completed_cohorts"],
        as_of
    )

    require(
        eligibility["calendar_eligible"] is True,
        "Calendar eligibility not established"
    )

    return {
        **history,
        "calendar_eligible":True,
        "requested_cohort":requested_cohort,
        "data_access_authorized":False,
        "execution_authorized":False
    }
