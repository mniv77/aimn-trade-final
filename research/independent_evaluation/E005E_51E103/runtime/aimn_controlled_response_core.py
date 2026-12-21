
"""Controlled independent market acquisition core.

Explicitly separated response-processing modes.
No credentials, network or broker connectivity.
"""

import json
import hashlib

from datetime import datetime,timezone
from zoneinfo import ZoneInfo

from aimn_cohort_completion_gate import eligible_at
from aimn_independent_data_intake import validate_cohort

VERSION="E005E.5.1E.10.3G.3A"

MODE="CONTROLLED_RESPONSE_PROCESSING"

ENDPOINT="https://data.alpaca.markets/v2/stocks/bars"

EASTERN=ZoneInfo("America/New_York")


def require(condition,message):

    if not condition:
        raise ValueError(message)


def digest(data):

    return hashlib.sha256(data).hexdigest()


def canonical(value):

    return json.dumps(
        value,
        sort_keys=True,
        separators=(",",":"),
        allow_nan=False
    ).encode()


def session_request(day,symbols):

    start=datetime.fromisoformat(
        day+"T09:30:00"
    ).replace(tzinfo=EASTERN)

    end=datetime.fromisoformat(
        day+"T15:55:00"
    ).replace(tzinfo=EASTERN)

    return {
        "symbols":",".join(sorted(symbols)),
        "timeframe":"5Min",
        "feed":"iex",
        "adjustment":"raw",
        "start":start.astimezone(
            timezone.utc
        ).isoformat(),
        "end":end.astimezone(
            timezone.utc
        ).isoformat(),
        "limit":10000,
        "sort":"asc"
    }


def collect_responses(
    policy,
    cohort_name,
    completed_cohorts,
    as_of,
    transport,
    synthetic
):

    require(type(synthetic) is bool,"Explicit acquisition mode required")

    eligible_at(
        policy,
        cohort_name,
        completed_cohorts,
        as_of
    )

    cohort=next(
        c for c in policy["cohorts"]
        if c["name"]==cohort_name
    )

    symbols=sorted(cohort["expected_symbols"])

    data={symbol:[] for symbol in symbols}

    raw_pages=[]
    session_evidence=[]

    for day in cohort["expected_full_sessions"]:

        params=session_request(day,symbols)

        token=None
        seen=set()
        pages=[]

        for number in range(1,101):

            request=dict(params)

            if token is not None:
                request["page_token"]=token

            status,body=transport(
                ENDPOINT,request
            )

            require(
                status==200,
                "Unsuccessful HTTP response"
            )

            require(
                isinstance(body,bytes),
                "Raw response bytes required"
            )

            payload=json.loads(body)

            require(
                "bars" in payload
                and "next_page_token" in payload,
                "Incomplete API response"
            )

            bars=payload["bars"]

            require(
                isinstance(bars,dict),
                "Invalid bars container"
            )

            require(
                set(bars).issubset(symbols),
                "Unexpected response symbol"
            )

            for symbol,rows in bars.items():

                require(
                    isinstance(rows,list),
                    "Invalid response bars"
                )

                for row in rows:

                    dt=datetime.fromisoformat(
                        row["t"].replace("Z","+00:00")
                    )

                    require(
                        dt.utcoffset() is not None,
                        "Missing response timezone"
                    )

                    local=dt.astimezone(EASTERN)

                    require(
                        local.date().isoformat()==day,
                        "Response outside requested session"
                    )

                    stamp=local.replace(
                        tzinfo=None
                    ).isoformat()

                    data[symbol].append({
                        "timestamp":stamp,
                        "open":row["o"],
                        "high":row["h"],
                        "low":row["l"],
                        "close":row["c"],
                        "volume":row["v"]
                    })

            next_token=payload["next_page_token"]

            if next_token is not None:

                require(
                    isinstance(next_token,str)
                    and bool(next_token),
                    "Invalid pagination token"
                )

                require(
                    next_token not in seen,
                    "Repeated pagination token"
                )

                seen.add(next_token)

            raw_pages.append(body)

            pages.append({
                "number":number,
                "request_token":token,
                "next_token":next_token,
                "http_status":status,
                "raw_page_index":len(raw_pages)-1,
                "raw_sha256":digest(body),
                "request":request
            })

            if next_token is None:
                break

            token=next_token

        else:

            raise ValueError(
                "Pagination safety limit exceeded"
            )

        session_evidence.append({
            "session":day,
            "pages":pages,
            "pagination_complete":True
        })

    validated=validate_cohort(
        data,policy,cohort_name
    )

    normalized=canonical(data)

    return {
        "cohort":cohort_name,
        "synthetic":synthetic,
        "raw_pages":raw_pages,
        "session_evidence":session_evidence,
        "normalized_bytes":normalized,
        "normalized_sha256":digest(normalized),
        "normalized_candles":validated["candles"],
        "provider_authenticity_verified":False,
        "data_access_authorized":False
    }
