
"""Actual independent evaluation candidate.

First cohort only.
Sealed until final operational authorization.
No brokerage operations.
"""

import json
import shutil
import tempfile
import fcntl
import os

from pathlib import Path
from datetime import datetime,timezone

from aimn_independent_preflight import (
    first_cohort_preflight,
    verify_package,
    digest
)

from aimn_atomic_evidence_store import (
    verify_published,
    publish
)

from aimn_controlled_evidence_replay import (
    reconstruct
)

from aimn_controlled_response_core import (
    canonical
)

from aimn_cohort_completion_gate import (
    completion_boundary
)

from aimn_cohort_checkpoint import (
    verify_extension
)

from aimn_evidence_journal_binding import (
    verify_binding
)

from aimn_evaluation_authorization import (
    evaluation_date_allowed
)

from aimn_ai_vision_persistent_journal import (
    PersistentJournal
)

from aimn_independent_evaluation_runner import (
    process_cohort,economic_report
)

VERSION="E005E.5.1E.10.3I.4C"

ACTUAL_EXECUTION_ENABLED=False


def require(condition,message):

    if not condition:
        raise ValueError(message)


def load_actual_evidence(
    path,
    expected_commit,
    policy,
    policy_sha256,
    expected_parent
):

    path=Path(path)

    require(
        digest(path/"COMMIT.json")==expected_commit,
        "Acquisition commit fingerprint mismatch"
    )

    inventory=verify_published(path)

    bundle=json.loads(
        (path/"acquisition_evidence.json").read_bytes()
    )

    require(
        bundle.get("synthetic") is False,
        "Synthetic evidence prohibited"
    )

    cohort=policy["cohorts"][0]

    name=cohort["name"]

    require(
        bundle.get("cohort")==name,
        "Evidence cohort mismatch"
    )

    expected={
        "provider":"ALPACA",
        "feed":"iex",
        "adjustment":"raw",
        "timeframe":"5Min",
        "policy_sha256":policy_sha256,
        "transport":
            "RESTRICTED_AUTHENTICATED_HTTPS",
        "historical_parent":expected_parent
    }

    for key,value in expected.items():

        require(
            bundle.get(key)==value,
            "Acquisition metadata mismatch: "+key
        )

    started=datetime.fromisoformat(
        bundle["acquisition_started_utc"]
    )

    finished=datetime.fromisoformat(
        bundle["acquisition_finished_utc"]
    )

    require(
        started.utcoffset() is not None
        and finished.utcoffset() is not None,
        "Acquisition timezone required"
    )

    boundary=completion_boundary(cohort)

    now=datetime.now(timezone.utc)

    require(
        boundary<=started<=finished<=now,
        "Invalid actual acquisition chronology"
    )

    raw_paths=sorted(
        path.glob("raw_*.json")
    )

    require(
        bool(raw_paths),
        "Missing original response pages"
    )

    require(
        [p.name for p in raw_paths]==[
            f"raw_{i:04d}.json"
            for i in range(len(raw_paths))
        ],
        "Raw response filename mismatch"
    )

    expected_files={
        "acquisition_evidence.json",
        "normalized.json"
    }|{p.name for p in raw_paths}

    require(
        set(inventory["files"])==expected_files,
        "Unexpected acquisition inventory"
    )

    bundle["raw_pages"]=[
        p.read_bytes() for p in raw_paths
    ]

    bundle["normalized_bytes"]=(
        path/"normalized.json"
    ).read_bytes()

    rebuilt=reconstruct(
        bundle,policy,name,[],
        finished,synthetic=False
    )

    require(
        rebuilt["exact_reconstruction"],
        "Evidence reconstruction failed"
    )

    require(
        digest(path/"COMMIT.json")==expected_commit,
        "Acquisition commit changed"
    )

    require(
        verify_published(path)==inventory,
        "Acquisition inventory changed"
    )

    return {
        "data":json.loads(
            bundle["normalized_bytes"]
        ),
        "normalized_sha256":
            bundle["normalized_sha256"],
        "commit_sha256":expected_commit,
        "candles":rebuilt["candles"],
        "synthetic":False
    }


def execute_first_cohort(
    directory,
    historical_database,
    historical_anchor,
    acquisition_path,
    acquisition_commit,
    publication_parent
):

    require(
        ACTUAL_EXECUTION_ENABLED is True,
        "Actual evaluation remains sealed"
    )

    directory=Path(directory)

    parent=Path(publication_parent)

    preflight=first_cohort_preflight(
        directory,
        historical_database,
        historical_anchor,
        "AM3_AP"
    )

    require(
        preflight["calendar_eligible"] is True,
        "Calendar eligibility required"
    )

    manifest,policy=verify_package(directory)

    protocol=json.loads(
        (directory/"protocol.json").read_bytes()
    )

    cohort=policy["cohorts"][0]

    name=cohort["name"]

    require(
        all(
            evaluation_date_allowed(day)
            for day in cohort["expected_full_sessions"]
        ),
        "Runtime evaluation authorization missing"
    )

    require(
        parent.is_dir(),
        "Publication directory required"
    )

    fd=os.open(
        parent/".evaluation.lock",
        os.O_CREAT|os.O_RDWR,
        0o600
    )

    try:

        fcntl.flock(fd,fcntl.LOCK_EX)

        require(
            not (parent/name).exists()
            and not (parent/name).is_symlink(),
            "Cohort already published"
        )

        acquired=load_actual_evidence(
            acquisition_path,
            acquisition_commit,
            policy,
            manifest["policy_sha256"],
            preflight["parent"]
        )

        with tempfile.TemporaryDirectory(
            prefix=".evaluation-",
            dir=parent
        ) as temporary:

            working=(
                Path(temporary)/"intelligence.sqlite3"
            )

            shutil.copyfile(
                historical_database,working
            )

            working.chmod(0o600)

            require(
                digest(working)==
                preflight["parent"]["database_sha256"],
                "Working database fingerprint mismatch"
            )

            journal=PersistentJournal(
                working,create=False
            )

            try:

                execution=process_cohort(
                    journal,
                    acquired["data"],
                    policy,name,[]
                )

                report=economic_report(
                    journal,
                    policy,protocol,[name]
                )

                require(
                    report["completed_cohorts"]==[name],
                    "Economic cohort accounting mismatch"
                )

                require(
                    report["historical_executions_excluded"]
                    ==178,
                    "Historical execution accounting mismatch"
                )

            finally:

                journal.close()

            checkpoint=verify_extension(
                historical_database,
                working,cohort
            )

            binding=verify_binding(
                historical_database,
                working,
                acquired["data"],
                policy,name,
                acquired["normalized_sha256"]
            )

            require(
                binding["exact_binding"] is True,
                "Journal evidence binding failed"
            )

            require(
                digest(historical_database)==
                preflight["parent"]["database_sha256"],
                "Historical intelligence changed"
            )

            require(
                digest(
                    Path(acquisition_path)/"COMMIT.json"
                )==acquisition_commit,
                "Acquisition anchor changed"
            )

            checkpoint.update({
                "synthetic":False,
                "policy_sha256":
                    manifest["policy_sha256"],
                "acquisition_commit_sha256":
                    acquisition_commit,
                "normalized_sha256":
                    acquired["normalized_sha256"]
            })

            target=publish(
                parent,name,{
                    "intelligence.sqlite3":
                        working.read_bytes(),
                    "checkpoint.json":
                        canonical(checkpoint),
                    "binding.json":
                        canonical(binding),
                    "economic_report.json":
                        canonical({
                            "synthetic":False,
                            "report":report
                        })
                }
            )

            verify_published(target)

            return {
                "cohort":name,
                "publication":str(target),
                "commit_sha256":
                    digest(target/"COMMIT.json"),
                "sequence":checkpoint["sequence"],
                "head":checkpoint["head"],
                "synthetic":False,
                "live_orders":False
            }

    finally:

        fcntl.flock(fd,fcntl.LOCK_UN)
        os.close(fd)
