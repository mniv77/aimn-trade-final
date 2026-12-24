
"""Actual independent market acquisition candidate.

First cohort only.
No brokerage operations.
No actual acquisition until final authorization.
"""

import json

from pathlib import Path
from datetime import datetime,timezone

from aimn_independent_preflight import (
    first_cohort_preflight,
    verify_package,
    digest
)

from aimn_cohort_completion_gate import (
    completion_boundary
)

from aimn_alpaca_readonly_transport import (
    ReadonlyTransport
)

from aimn_controlled_response_core import (
    collect_responses,
    canonical
)

from aimn_controlled_evidence_replay import (
    reconstruct
)

from aimn_atomic_evidence_store import (
    publish,
    verify_published
)

VERSION="E005E.5.1E.10.3I.4B"

ACTUAL_ACQUISITION_ENABLED=False


def require(condition,message):

    if not condition:
        raise ValueError(message)


def acquire_first_cohort(
    directory,
    historical_database,
    historical_anchor,
    publication_parent
):

    require(
        ACTUAL_ACQUISITION_ENABLED is True,
        "Actual acquisition remains sealed"
    )

    directory=Path(directory)

    preflight=first_cohort_preflight(
        directory,
        historical_database,
        historical_anchor,
        "AM3_AP"
    )

    require(
        preflight["calendar_eligible"] is True,
        "Cohort calendar not eligible"
    )

    manifest,policy=verify_package(directory)

    cohort=policy["cohorts"][0]

    name=cohort["name"]

    parent=Path(publication_parent)

    require(
        parent.is_dir(),
        "Acquisition publication directory required"
    )

    target=parent/name

    require(
        not target.exists()
        and not target.is_symlink(),
        "Acquisition evidence already exists"
    )

    started=datetime.now(timezone.utc)

    boundary=completion_boundary(cohort)

    require(
        started>=boundary,
        "Actual cohort not yet completed"
    )

    transport=ReadonlyTransport(
        cohort["expected_full_sessions"],
        boundary,
        enabled=True
    )

    bundle=collect_responses(
        policy,
        name,
        [],
        started,
        transport,
        synthetic=False
    )

    finished=datetime.now(timezone.utc)

    require(
        finished>=started,
        "Acquisition clock reversal"
    )

    reconstruction=reconstruct(
        bundle,
        policy,
        name,
        [],
        finished,
        synthetic=False
    )

    require(
        reconstruction["exact_reconstruction"],
        "Acquisition reconstruction failed"
    )

    evidence={
        k:v for k,v in bundle.items()
        if k not in (
            "raw_pages","normalized_bytes"
        )
    }

    evidence.update({
        "provider":"ALPACA",
        "feed":"iex",
        "adjustment":"raw",
        "timeframe":"5Min",
        "policy_sha256":
            manifest["policy_sha256"],
        "acquisition_started_utc":
            started.isoformat(),
        "acquisition_finished_utc":
            finished.isoformat(),
        "transport":
            "RESTRICTED_AUTHENTICATED_HTTPS",
        "historical_parent":
            preflight["parent"],
        "provider_authenticity_verified":False
    })

    files={
        "acquisition_evidence.json":
            canonical(evidence),
        "normalized.json":
            bundle["normalized_bytes"]
    }

    for i,body in enumerate(bundle["raw_pages"]):

        files[f"raw_{i:04d}.json"]=body

    published=publish(
        parent,name,files
    )

    verify_published(published)

    return {
        "cohort":name,
        "publication":str(published),
        "commit_sha256":
            digest(published/"COMMIT.json"),
        "normalized_sha256":
            bundle["normalized_sha256"],
        "candles":bundle["normalized_candles"],
        "synthetic":False,
        "execution_authorized":False
    }
