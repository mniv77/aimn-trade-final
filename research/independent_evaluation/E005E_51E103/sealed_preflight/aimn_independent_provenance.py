
"""Independent acquisition evidence verification.

No network access.
No market acquisition.
No trading decisions.
"""

import hashlib
from datetime import datetime
from zoneinfo import ZoneInfo

VERSION="E005E.5.1E.10.3G.2"

MODE="PROVENANCE_VERIFICATION_ONLY"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def digest(data):

    return hashlib.sha256(data).hexdigest()


def verify_evidence(
    evidence,
    raw_bytes,
    normalized_bytes,
    policy,
    cohort_name,
    policy_sha256,
    synthetic_only=True
):

    matches=[
        c for c in policy["cohorts"]
        if c["name"]==cohort_name
    ]

    require(
        len(matches)==1,
        "Unknown cohort"
    )

    cohort=matches[0]

    require(
        evidence["cohort"]==cohort_name,
        "Cohort identity mismatch"
    )

    require(
        evidence["policy_sha256"]==policy_sha256,
        "Policy fingerprint mismatch"
    )

    require(
        evidence["synthetic"] is synthetic_only,
        "Acquisition mode mismatch"
    )

    require(
        evidence["provider"]=="ALPACA",
        "Provider mismatch"
    )

    require(
        evidence["endpoint"]==
        "https://data.alpaca.markets/v2/stocks/bars",
        "Endpoint mismatch"
    )

    require(
        evidence["feed"]=="iex",
        "Market feed mismatch"
    )

    require(
        evidence["adjustment"]=="raw",
        "Price adjustment mismatch"
    )

    require(
        evidence["timeframe"]=="5Min",
        "Timeframe mismatch"
    )

    require(
        sorted(evidence["symbols"])==
        sorted(cohort["expected_symbols"]),
        "Symbol coverage mismatch"
    )

    require(
        evidence["sessions"]==
        cohort["expected_full_sessions"],
        "Session coverage mismatch"
    )

    acquired=datetime.fromisoformat(
        evidence["acquired_utc"]
    )

    require(
        acquired.utcoffset() is not None,
        "Acquisition timezone missing"
    )

    local=acquired.astimezone(
        ZoneInfo("America/New_York")
    )

    require(
        local.date().isoformat()>cohort["last_day"],
        "Premature cohort acquisition"
    )

    pages=evidence["pages"]

    require(
        isinstance(pages,list) and bool(pages),
        "Missing pagination evidence"
    )

    previous=None
    seen=set()

    for i,page in enumerate(pages,1):

        require(
            page["number"]==i,
            "Page sequence mismatch"
        )

        require(
            page["request_token"]==previous,
            "Pagination chain mismatch"
        )

        require(
            page["http_status"]==200,
            "Unsuccessful acquisition response"
        )

        token=page["next_token"]

        if token is not None:

            require(
                isinstance(token,str) and bool(token),
                "Invalid pagination token"
            )

            require(
                token not in seen,
                "Repeated pagination token"
            )

            seen.add(token)

        if i<len(pages):

            require(
                token is not None,
                "Unexpected pagination termination"
            )

        previous=token

    require(
        previous is None,
        "Incomplete pagination"
    )

    require(
        evidence["raw_sha256"]==digest(raw_bytes),
        "Raw dataset fingerprint mismatch"
    )

    require(
        evidence["normalized_sha256"]==
        digest(normalized_bytes),
        "Normalized dataset fingerprint mismatch"
    )

    require(
        evidence["normalized_candles"]==
        cohort["expected_candles"],
        "Normalized candle count mismatch"
    )

    return {
        "cohort":cohort_name,
        "evidence_consistent":True,
        "pagination_complete":True,
        "fingerprints_verified":True,
        "synthetic":synthetic_only,
        "provider_authenticity_verified":False,
        "data_access_authorized":False
    }
