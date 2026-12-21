
"""Independent acquisition evidence reconstruction.

Reconstruct normalized data from preserved responses.
Synthetic verification only.
No network or broker connectivity.
"""

from copy import deepcopy

from aimn_controlled_response_core import (
    collect_responses,
    digest,
    ENDPOINT
)

VERSION="E005E.5.1E.10.3G.3B"

MODE="SYNTHETIC_EVIDENCE_REPLAY_ONLY"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def reconstruct(
    bundle,
    policy,
    cohort_name,
    completed_cohorts,
    as_of,
    synthetic
):

    require(
        type(synthetic) is bool and bundle["synthetic"] is synthetic,
        "Acquisition mode mismatch"
    )

    require(
        bundle["cohort"]==cohort_name,
        "Cohort identity mismatch"
    )

    cohort=next(
        c for c in policy["cohorts"]
        if c["name"]==cohort_name
    )

    evidence=bundle["session_evidence"]
    raw=bundle["raw_pages"]

    require(
        [s["session"] for s in evidence]
        ==cohort["expected_full_sessions"],
        "Session evidence coverage mismatch"
    )

    ordered=[]

    for session in evidence:

        require(
            session["pagination_complete"] is True,
            "Incomplete session pagination"
        )

        pages=session["pages"]

        require(
            isinstance(pages,list) and bool(pages),
            "Missing session response pages"
        )

        for number,page in enumerate(pages,1):

            require(
                page["number"]==number,
                "Page numbering mismatch"
            )

            require(
                page["raw_page_index"]==len(ordered),
                "Raw page index mismatch"
            )

            ordered.append(page)

    require(
        len(ordered)==len(raw),
        "Raw page coverage mismatch"
    )

    cursor=0

    def replay_transport(endpoint,params):

        nonlocal cursor

        require(
            endpoint==ENDPOINT,
            "Endpoint mismatch"
        )

        require(
            cursor<len(ordered),
            "Missing recorded response"
        )

        page=ordered[cursor]

        require(
            page["request"]==params,
            "Recorded request mismatch"
        )

        body=raw[cursor]

        require(
            isinstance(body,bytes),
            "Raw response bytes required"
        )

        require(
            digest(body)==page["raw_sha256"],
            "Raw response fingerprint mismatch"
        )

        require(
            page["http_status"]==200,
            "Recorded HTTP failure"
        )

        cursor+=1

        return page["http_status"],body

    rebuilt=collect_responses(
        policy,
        cohort_name,
        completed_cohorts,
        as_of,
        replay_transport,
        synthetic
    )

    require(
        cursor==len(ordered),
        "Unused recorded responses"
    )

    require(
        rebuilt["session_evidence"]==evidence,
        "Reconstructed evidence mismatch"
    )

    require(
        rebuilt["normalized_bytes"]==
        bundle["normalized_bytes"],
        "Normalized reconstruction mismatch"
    )

    require(
        rebuilt["normalized_sha256"]==
        bundle["normalized_sha256"],
        "Normalized fingerprint mismatch"
    )

    require(
        rebuilt["normalized_candles"]==
        bundle["normalized_candles"],
        "Normalized count mismatch"
    )

    return {
        "cohort":cohort_name,
        "sessions":len(evidence),
        "raw_pages":len(raw),
        "candles":rebuilt["normalized_candles"],
        "exact_reconstruction":True,
        "synthetic":synthetic,
        "provider_authenticity_verified":False
    }
