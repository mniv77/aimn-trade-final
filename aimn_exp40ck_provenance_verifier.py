#!/usr/bin/env python3
"""EXP40CK independent archive verification.

Research only. No network, credentials, replay or scoring.
"""

import hashlib
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "instance/exp40ck_prospective_data"

UTC = timezone.utc
NY = ZoneInfo("America/New_York")

NOT_BEFORE = datetime(2027, 2, 2, tzinfo=UTC)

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

DOWNLOADER_SHA = (
    "3dad2b6c01f934df8d54a4691428be478"
    "bb50217a78845ae7fe341c94019e5ae"
)

AUTH_SHA = (
    "86976e819b225496fc2ef0be02ba076cb"
    "270fc9ea431ae58df24dba493a9c005"
)


def require(condition, message):
    if not condition:
        raise SystemExit("BLOCKED: " + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique_object(pairs):
    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value

    return result


def invalid_constant(value):
    raise ValueError("Invalid JSON constant: " + value)


def decode(raw):
    return json.loads(
        raw,
        object_pairs_hook=unique_object,
        parse_constant=invalid_constant
    )


def read_file(path):
    require(
        path.is_file() and not path.is_symlink(),
        "Missing or unsafe file: " + str(path)
    )
    return path.read_bytes()


def utc_timestamp(value):
    require(isinstance(value, str), "Invalid timestamp")

    stamp = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    require(
        stamp.tzinfo is not None,
        "Timestamp lacks timezone"
    )

    return stamp.astimezone(UTC)


def calendar_minutes(day):
    first = datetime.fromisoformat(
        day + " 09:30:00"
    )

    return [
        (first + timedelta(minutes=i)).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        for i in range(390)
    ]


def expected_query(day, token=None):
    first = datetime.fromisoformat(
        day + " 09:30:00"
    ).replace(tzinfo=NY)

    last = first + timedelta(minutes=389)

    query = {
        "symbols": "NVDA",
        "timeframe": "1Min",
        "start": first.astimezone(UTC).isoformat(),
        "end": last.astimezone(UTC).isoformat(),
        "limit": 10000,
        "adjustment": "raw",
        "feed": "iex",
        "sort": "asc"
    }

    if token is not None:
        query["page_token"] = token

    return query


def reconstruct_bar(bar, allowed):
    require(isinstance(bar, dict), "Invalid bar")

    require(
        {"t", "o", "h", "l", "c", "v"} <= set(bar),
        "Missing OHLCV field"
    )

    stamp = utc_timestamp(bar["t"]).astimezone(NY)

    require(
        stamp.second == 0 and stamp.microsecond == 0,
        "Non-minute candle timestamp"
    )

    label = stamp.strftime("%Y-%m-%d %H:%M:%S")

    require(label in allowed, "Outside frozen session")

    o, h, l, c, v = (
        bar[k] for k in ("o", "h", "l", "c", "v")
    )

    for value in (o, h, l, c, v):
        require(
            type(value) in (int, float)
            and math.isfinite(value),
            "Invalid numeric candle value"
        )

    require(
        0 < l <= min(o, c)
        and h >= max(o, c)
        and v >= 0,
        "Invalid OHLCV relationship"
    )

    return {
        "timestamp": label,
        "open": o,
        "high": h,
        "low": l,
        "close": c,
        "volume": v
    }


def reconstruct_session(
    day, records, directory, started, finished
):
    require(
        1 <= len(records) <= 100,
        "Invalid page count: " + day
    )

    minutes = calendar_minutes(day)
    allowed = set(minutes)

    rows = []
    seen = set()
    tokens = set()
    token = None
    previous_received = started

    for index, record in enumerate(records, 1):

        filename = (
            f"responses/{day}_page_{index:03d}.json"
        )

        require(
            record["file"] == filename,
            "Incorrect archive filename or page order"
        )

        require(
            record["endpoint"] == ENDPOINT,
            "Unexpected API endpoint"
        )

        require(
            record["query"] == expected_query(day, token),
            "Incorrect request parameters"
        )

        require(
            record["http_status"] == 200,
            "Unsuccessful archived response"
        )

        require(
            type(record["attempt"]) is int
            and 1 <= record["attempt"] <= 4,
            "Invalid request attempt count"
        )

        received = utc_timestamp(record["received_utc"])

        require(
            previous_received <= received <= finished,
            "Invalid response chronology"
        )

        previous_received = received

        raw = read_file(directory / filename)

        require(
            sha(raw) == record["sha256"],
            "Response fingerprint mismatch"
        )

        payload = decode(raw)

        require(
            isinstance(payload, dict)
            and "bars" in payload,
            "Invalid response structure"
        )

        bars = payload["bars"]

        if bars is None:
            bars = {}

        require(
            isinstance(bars, dict)
            and set(bars) <= {"NVDA"},
            "Unexpected response symbol"
        )

        batch = bars.get("NVDA", [])

        require(
            isinstance(batch, list),
            "Invalid bar collection"
        )

        for bar in batch:
            row = reconstruct_bar(bar, allowed)
            stamp = row["timestamp"]

            require(
                stamp not in seen,
                "Duplicate archived candle"
            )

            seen.add(stamp)
            rows.append(row)

        token = payload.get("next_page_token")

        if index < len(records):
            require(
                isinstance(token, str)
                and bool(token)
                and token not in tokens,
                "Broken pagination chain"
            )

            tokens.add(token)

        else:
            require(
                token is None,
                "Unfinished pagination chain"
            )

    rows.sort(key=lambda row: row["timestamp"])

    missing = [
        stamp for stamp in minutes
        if stamp not in seen
    ]

    missing_opening = [
        stamp for stamp in minutes[:31]
        if stamp not in seen
    ]

    session = {
        "date": day,
        "minutes": rows
    }

    report = {
        "date": day,
        "minutes": len(rows),
        "missing_minutes": missing,
        "missing_opening_minutes": missing_opening,
        "opening_complete": not missing_opening,
        "full_session_complete": not missing
    }

    return session, report


def verify_package(directory):

    directory = Path(directory)

    require(
        directory.is_dir()
        and not directory.is_symlink(),
        "Missing or unsafe acquisition directory"
    )

    archive = directory / "responses"

    require(
        archive.is_dir()
        and not archive.is_symlink(),
        "Missing or unsafe response archive"
    )

    manifest_raw = read_file(
        directory / "manifest.json"
    )

    data_raw = read_file(
        directory / "full_session_minutes.json"
    )

    manifest = decode(manifest_raw)
    saved = decode(data_raw)

    require(
        isinstance(manifest, dict),
        "Invalid manifest structure"
    )

    required = {
        "experiment": "EXP40CK",
        "provider": "Alpaca",
        "symbol": "NVDA",
        "feed": "iex",
        "timeframe": "1Min",
        "adjustment": "raw",
        "timezone": "America/New_York",
        "start": DATES[0],
        "end": DATES[-1],
        "sha256": sha(data_raw),
        "downloader_sha256": DOWNLOADER_SHA,
        "authentication_sha256": AUTH_SHA,
        "expected_sessions": list(DATES),
        "independent_provenance_review": "PENDING",
        "research_only": True
    }

    for key, expected in required.items():
        require(
            manifest.get(key) == expected,
            "Manifest mismatch: " + key
        )

    require(
        manifest["research_only"] is True,
        "Research classification mismatch"
    )

    started = utc_timestamp(
        manifest["acquisition_started_utc"]
    )

    finished = utc_timestamp(
        manifest["acquisition_finished_utc"]
    )

    require(
        NOT_BEFORE <= started <= finished,
        "Invalid acquisition chronology"
    )

    require(
        finished <= datetime.now(UTC),
        "Acquisition timestamp is in the future"
    )

    records = manifest["response_records"]

    require(
        isinstance(records, list)
        and bool(records),
        "Missing response records"
    )

    grouped = {day: [] for day in DATES}
    filenames = []
    previous_received = started

    for record in records:

        require(
            isinstance(record, dict),
            "Invalid response metadata"
        )

        filename = record["file"]

        require(
            isinstance(filename, str)
            and filename.startswith("responses/"),
            "Invalid response path"
        )

        day = filename[len("responses/"):][:10]

        require(
            day in grouped,
            "Unexpected archived session"
        )

        grouped[day].append(record)
        filenames.append(filename)

        received = utc_timestamp(
            record["received_utc"]
        )

        require(
            previous_received <= received <= finished,
            "Invalid global response chronology"
        )

        previous_received = received

    require(
        len(filenames) == len(set(filenames)),
        "Duplicate archive filename"
    )

    ordered = [
        record["file"]
        for day in DATES
        for record in grouped[day]
    ]

    require(
        filenames == ordered,
        "Unexpected session archive order"
    )

    inventory = set()

    for path in archive.iterdir():

        require(
            path.is_file()
            and not path.is_symlink(),
            "Unexpected archive object"
        )

        inventory.add("responses/" + path.name)

    require(
        inventory == set(filenames),
        "Archive inventory mismatch"
    )

    reconstructed = []
    reports = []

    for day in DATES:

        session, report = reconstruct_session(
            day,
            grouped[day],
            directory,
            started,
            finished
        )

        reconstructed.append(session)
        reports.append(report)

    require(
        saved == reconstructed,
        "Normalized data reconstruction mismatch"
    )

    require(
        manifest["session_reports"] == reports,
        "Session completeness report mismatch"
    )

    opening = sum(
        r["opening_complete"] for r in reports
    )

    full = sum(
        r["full_session_complete"] for r in reports
    )

    require(
        manifest["opening_complete_sessions"] == opening,
        "Opening completeness count mismatch"
    )

    require(
        manifest["full_complete_sessions"] == full,
        "Full-session completeness count mismatch"
    )

    require(
        manifest["evaluation_data_ready"]
        is (opening == len(DATES)),
        "Data readiness mismatch"
    )

    require(
        opening == len(DATES),
        "Incomplete frozen opening windows"
    )

    return {
        "experiment": "EXP40CK",
        "verification": "ARCHIVE_CONSISTENCY_PASS",
        "research_only": True,
        "manifest_sha256": sha(manifest_raw),
        "data_sha256": sha(data_raw),
        "expected_sessions": len(DATES),
        "verified_sessions": len(reconstructed),
        "verified_response_files": len(filenames),
        "verified_candles": sum(
            len(s["minutes"])
            for s in reconstructed
        ),
        "complete_opening_sessions": opening,
        "complete_full_sessions": full,
        "session_reports": reports,
        "provider_authenticity_proven": False,
        "automatic_evaluation_authorized": False
    }


FROZEN_FILES = {
    "aimn_exp40ck_prospective_downloader.py":
        DOWNLOADER_SHA,

    "aimn_exp127_alpaca_holdout_downloader.py":
        AUTH_SHA,

    "aimn_exp40ck_prospective_evaluator.py":
        "b35c8d667cbdcf25bafe21263cfda5432"
        "93779c732735cbd030c5a66351eb589",

    "aimn_exp40ck_duu_trajectory_validation.py":
        "6e34548e0924483b1b18acfc27bdaee1"
        "427ca642988bcf181c920d2490439f68",

    "doc/strategy/AIMn_EXP40CK_FROZEN_DUU_VALIDATION_PROTOCOL.md":
        "679002ad64119c2640f1af15b85254ed8"
        "18b70c27b243488b773802837a2dd03"
}

REPORT = ROOT / "instance/exp40ck_provenance_verification.json"


def verify_frozen_files():

    for filename, expected in FROZEN_FILES.items():

        require(
            sha(read_file(ROOT / filename)) == expected,
            "Frozen dependency mismatch: " + filename
        )


def publish_report(report):

    import os
    import tempfile

    raw = (
        json.dumps(
            report,
            indent=2,
            allow_nan=False
        ) + "\n"
    ).encode("utf-8")

    require(
        not REPORT.exists()
        and not REPORT.is_symlink(),
        "Existing verification report must not be overwritten"
    )

    REPORT.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix=".exp40ck_verification_",
        dir=REPORT.parent
    ) as temp:

        staging = Path(temp) / "report.json"
        staging.write_bytes(raw)

        try:
            os.link(staging, REPORT)
        except FileExistsError:
            raise SystemExit(
                "BLOCKED: Verification report already exists"
            )


def main():

    print("EXP40CK — INDEPENDENT PROVENANCE VERIFICATION")

    require(
        datetime.now(UTC) >= NOT_BEFORE,
        "Verification prohibited before "
        "2027-02-02 00:00 UTC"
    )

    require(
        not REPORT.exists()
        and not REPORT.is_symlink(),
        "Existing verification report must not be overwritten"
    )

    verify_frozen_files()

    print("FROZEN DEPENDENCIES: PASS")

    try:
        report = verify_package(DATA)
    except (ValueError, TypeError, KeyError, OSError,
            OverflowError) as exc:
        raise SystemExit(
            "BLOCKED: Invalid acquisition package: "
            + type(exc).__name__
        ) from None

    report["verified_utc"] = datetime.now(UTC).isoformat()

    report["verifier_sha256"] = sha(
        read_file(Path(__file__))
    )

    report["frozen_dependencies"] = dict(FROZEN_FILES)

    publish_report(report)

    print("ARCHIVE CONSISTENCY: PASS")
    print("VERIFIED SESSIONS:", report["verified_sessions"])
    print("VERIFIED CANDLES:", report["verified_candles"])
    print("VERIFIED RESPONSES:", report["verified_response_files"])
    print("REPORT:", REPORT)
    print("PROVIDER AUTHENTICITY NOT PROVEN")
    print("INDEPENDENT HUMAN REVIEW REQUIRED")
    print("NO AUTOMATIC EVALUATION AUTHORIZED")
    print("NO SCORING OR REPLAY PERFORMED")


if __name__ == "__main__":
    main()
