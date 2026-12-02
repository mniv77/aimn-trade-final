#!/usr/bin/env python3
"""EXP40CK prospective data acquisition only.

No replay, scoring, training, production changes or orders.
"""

import datetime as dt
import hashlib
import json
import math
import tempfile
import time
import urllib.request
import urllib.parse
import urllib.error

from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "instance/exp40ck_prospective_data"

AUTH = ROOT / "aimn_exp127_alpaca_holdout_downloader.py"
AUTH_SHA = (
    "86976e819b225496fc2ef0be02ba076cb"
    "270fc9ea431ae58df24dba493a9c005"
)

UTC = dt.timezone.utc
NY = ZoneInfo("America/New_York")

NOT_BEFORE = dt.datetime(2027, 2, 2, tzinfo=UTC)

START = "2027-01-04"
END = "2027-02-01"

DATES = tuple(
    f"2027-01-{day:02d}"
    for day in (
        4, 5, 6, 7, 8,
        11, 12, 13, 14, 15,
        19, 20, 21, 22,
        25, 26, 27, 28, 29
    )
) + ("2027-02-01",)

ENDPOINT = "https://data.alpaca.markets/v2/stocks/bars"
FIELDS = ("open", "high", "low", "close", "volume")


def require(condition, message):
    if not condition:
        raise SystemExit("BLOCKED: " + message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (
        json.dumps(obj, indent=2, allow_nan=False) + "\n"
    ).encode("utf-8")


def utc_now():
    return dt.datetime.now(UTC).isoformat()


def expected(day):
    start = dt.datetime.fromisoformat(day + " 09:30:00")
    return [
        (start + dt.timedelta(minutes=i)).isoformat(sep=" ")
        for i in range(390)
    ]


def credentials():
    raw = AUTH.read_bytes()

    require(
        digest(raw) == AUTH_SHA,
        "Authentication dependency fingerprint mismatch"
    )

    namespace = {
        "__name__": "exp40ck_auth_dependency",
        "__file__": str(AUTH)
    }

    exec(compile(raw, str(AUTH), "exec"), namespace)
    return namespace["credentials"]()


def request_page(query, key, secret):
    url = ENDPOINT + "?" + urllib.parse.urlencode(query)

    request = urllib.request.Request(
        url,
        headers={
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
            "Accept": "application/json",
            "User-Agent": "AIMn-EXP40CK-readonly"
        }
    )

    for attempt in range(4):
        try:
            with urllib.request.urlopen(
                request, timeout=40
            ) as response:

                raw = response.read()

                metadata = {
                    "endpoint": ENDPOINT,
                    "query": dict(query),
                    "http_status": response.status,
                    "request_id": response.headers.get(
                        "X-Request-ID"
                    ),
                    "server_date": response.headers.get(
                        "Date"
                    ),
                    "received_utc": utc_now(),
                    "attempt": attempt + 1,
                    "sha256": digest(raw)
                }

                return raw, metadata

        except urllib.error.HTTPError as exc:
            retryable = exc.code in (
                429, 500, 502, 503, 504
            )

            if not retryable or attempt == 3:
                raise RuntimeError(
                    f"Alpaca HTTP error {exc.code}"
                ) from None

        except (urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise RuntimeError(
                    "Alpaca connection failed"
                ) from None

        time.sleep(2 ** (attempt + 1))

    raise RuntimeError("Request attempts exhausted")


def normalize(bar, day):
    stamp = dt.datetime.fromisoformat(
        bar["t"].replace("Z", "+00:00")
    )

    require(
        stamp.tzinfo is not None,
        "Timezone missing from API timestamp"
    )

    stamp = stamp.astimezone(NY)

    require(
        stamp.second == 0 and stamp.microsecond == 0,
        "Non-minute timestamp"
    )

    label = stamp.strftime("%Y-%m-%d %H:%M:%S")

    require(
        label in expected(day),
        "Unexpected session timestamp"
    )

    values = {}

    for field, source in zip(
        FIELDS, ("o", "h", "l", "c", "v")
    ):
        value = bar[source]

        require(
            type(value) in (int, float)
            and math.isfinite(value),
            "Invalid numeric candle field"
        )

        values[field] = value

    require(
        values["volume"] >= 0
        and values["low"] > 0
        and values["low"] <= min(
            values["open"], values["close"]
        )
        and values["high"] >= max(
            values["open"], values["close"]
        ),
        "Invalid OHLCV"
    )

    return dict(timestamp=label, **values)


def fetch_session(day, key, secret, archive):
    start = dt.datetime.combine(
        dt.date.fromisoformat(day),
        dt.time(9, 30),
        NY
    )

    end = start + dt.timedelta(minutes=389)

    query = {
        "symbols": "NVDA",
        "timeframe": "1Min",
        "start": start.astimezone(UTC).isoformat(),
        "end": end.astimezone(UTC).isoformat(),
        "limit": 10000,
        "adjustment": "raw",
        "feed": "iex",
        "sort": "asc"
    }

    rows = []
    records = []
    tokens = set()

    for page in range(1, 101):
        raw, metadata = request_page(
            query, key, secret
        )

        filename = f"{day}_page_{page:03d}.json"

        with (archive / filename).open("xb") as f:
            f.write(raw)

        metadata["file"] = "responses/" + filename
        records.append(metadata)

        payload = json.loads(raw)

        require(
            isinstance(payload, dict)
            and "bars" in payload,
            "Invalid API response structure"
        )

        bars = payload["bars"]

        if bars is None:
            bars = {}

        require(
            isinstance(bars, dict)
            and set(bars) <= {"NVDA"},
            "Unexpected symbol response"
        )

        batch = bars.get("NVDA", [])

        require(
            isinstance(batch, list),
            "Invalid bar collection"
        )

        rows.extend(
            normalize(bar, day) for bar in batch
        )

        token = payload.get("next_page_token")

        if token is None:
            break

        require(
            isinstance(token, str)
            and bool(token)
            and token not in tokens,
            "Invalid or repeated pagination token"
        )

        tokens.add(token)
        query["page_token"] = token

    else:
        raise RuntimeError("Pagination limit exceeded")

    rows.sort(key=lambda row: row["timestamp"])

    stamps = [row["timestamp"] for row in rows]

    require(
        len(stamps) == len(set(stamps)),
        "Duplicate minute timestamps"
    )

    present = set(stamps)
    missing = [
        stamp for stamp in expected(day)
        if stamp not in present
    ]

    missing_opening = [
        stamp for stamp in expected(day)[:31]
        if stamp not in present
    ]

    report = {
        "date": day,
        "minutes": len(rows),
        "missing_minutes": missing,
        "missing_opening_minutes": missing_opening,
        "opening_complete": not missing_opening,
        "full_session_complete": not missing
    }

    return (
        {"date": day, "minutes": rows},
        report,
        records
    )


def main():
    print("EXP40CK — PROSPECTIVE DATA ACQUISITION")

    require(
        dt.datetime.now(UTC) >= NOT_BEFORE,
        "Acquisition prohibited before "
        "2027-02-02 00:00 UTC"
    )

    require(
        len(DATES) == 20
        and len(set(DATES)) == 20
        and DATES[0] == START
        and DATES[-1] == END,
        "Frozen calendar mismatch"
    )

    require(
        not OUT.exists(),
        "Existing acquisition must not be overwritten"
    )

    key, secret = credentials()

    OUT.parent.mkdir(parents=True, exist_ok=True)

    started = utc_now()

    with tempfile.TemporaryDirectory(
        prefix=".exp40ck_acquisition_",
        dir=OUT.parent
    ) as temp:

        staging = Path(temp) / "data"
        archive = staging / "responses"
        archive.mkdir(parents=True)

        sessions = []
        reports = []
        provenance = []

        for day in DATES:
            session, report, records = fetch_session(
                day, key, secret, archive
            )

            sessions.append(session)
            reports.append(report)
            provenance.extend(records)

            print(
                day,
                "MINUTES:", report["minutes"],
                "OPENING COMPLETE:",
                report["opening_complete"],
                flush=True
            )

            time.sleep(0.15)

        payload = encode(sessions)

        manifest = {
            "experiment": "EXP40CK",
            "provider": "Alpaca",
            "symbol": "NVDA",
            "feed": "iex",
            "timeframe": "1Min",
            "adjustment": "raw",
            "timezone": "America/New_York",
            "start": START,
            "end": END,
            "sha256": digest(payload),
            "downloader_sha256": digest(
                Path(__file__).read_bytes()
            ),
            "authentication_sha256": AUTH_SHA,
            "acquisition_started_utc": started,
            "acquisition_finished_utc": utc_now(),
            "expected_sessions": list(DATES),
            "session_reports": reports,
            "response_records": provenance,
            "opening_complete_sessions": sum(
                r["opening_complete"] for r in reports
            ),
            "full_complete_sessions": sum(
                r["full_session_complete"] for r in reports
            ),
            "evaluation_data_ready": all(
                r["opening_complete"] for r in reports
            ),
            "independent_provenance_review": "PENDING",
            "research_only": True
        }

        (staging / "full_session_minutes.json").write_bytes(
            payload
        )

        (staging / "manifest.json").write_bytes(
            encode(manifest)
        )

        require(
            not OUT.exists(),
            "Existing acquisition must not be overwritten"
        )

        staging.rename(OUT)

    print("SAVED:", OUT)
    print(
        "COMPLETE OPENING WINDOWS:",
        manifest["opening_complete_sessions"],
        "/ 20"
    )
    print("INDEPENDENT PROVENANCE REVIEW REQUIRED")
    print("NO SCORING OR REPLAY PERFORMED")


if __name__ == "__main__":
    main()
