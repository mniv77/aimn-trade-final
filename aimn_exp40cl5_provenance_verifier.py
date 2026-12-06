#!/usr/bin/env python3
"""EXP40CL5 independent provenance verification.

Research only.
No network, credentials, replay, scoring or trading.
"""

import hashlib
import json
import math

from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent

DATA = ROOT / "instance/exp40cl5_prospective_data"

REPORT = ROOT / "instance/exp40cl5_provenance_verification.json"

UTC = timezone.utc
NY = ZoneInfo("America/New_York")

NOT_BEFORE = datetime(2027, 3, 3, tzinfo=UTC)

DATES = (
    "2027-02-02",
    "2027-02-03",
    "2027-02-04",
    "2027-02-05",
    "2027-02-08",
    "2027-02-09",
    "2027-02-10",
    "2027-02-11",
    "2027-02-12",
    "2027-02-16",
    "2027-02-17",
    "2027-02-18",
    "2027-02-19",
    "2027-02-22",
    "2027-02-23",
    "2027-02-24",
    "2027-02-25",
    "2027-02-26",
    "2027-03-01",
    "2027-03-02",
)

ENDPOINT = "https://data.alpaca.markets/v2/stocks/bars"

DOWNLOADER_SHA = (
    "8a09c724895c745d5b1ff3a4206cd6a6907da0146f87c7492f30dc4d848c68f3"
)

AUTH_SHA = (
    "86976e819b225496fc2ef0be02ba076cb270fc9ea431ae58df24dba493a9c005"
)

PROTOCOL_SHA = (
    "6c13bc5f449d459d91ad9d59b20fead170d1fbb9770eb325e07db70bea5732ed"
)

FROZEN_FILES = {
    "aimn_exp40cl4_warning_replay.py":
        "e2a37fb992e2e8da9169d2d8650d025aff27a81bc94b8079b0caf78aca891ee5",

    "aimn_exp40cl4_landmark_replay.py":
        "2c04e599269129622d787f7893c1e9e45b66eed2e2db05179542558bbe83914d",

    "aimn_exp40cl4_economic_replay.py":
        "56e2514b23763e50441b5d61cb52052021f25d65fe0f06e1c7ad3e966f232326",

    "doc/strategy/AIMn_EXP40CL5_FROZEN_VALIDATION_PROTOCOL.md":
        PROTOCOL_SHA,
}

ADDITIONAL_FILES = {
    'aimn_exp40cl1_continuous_market_memory.py':
        '893b6dc85eda8a7d498cc2b6dc3af5d567d0329c8c26158833a54ca2a2108f81',

    'aimn_exp40cl2_structural_memory.py':
        '5264d0e8b216b2cfb278e6aa47018f5c646c521c0d17aa81d6dcc3aecc84530e',

    'aimn_exp40cl3_trajectory_memory.py':
        'ed14e6a5bf55b335740158ef7676ca1631f10e76293466a9331d4fec5512a952',

    'aimn_exp40cl3_trajectory_hierarchy.py':
        '7dcef87bc054181b119b9f6b26200a36718100f3d0d08cd0cdebce84e4561988',

    'aimn_exp40cl3_deterioration_memory.py':
        '8cfe0aa289e6d2de7bcd1328a65c1cce72f4982b255b14a929130daf48ff9708',

    'doc/strategy/AIMn_EXP40CL4_RECOGNITION_TIMING_CHECKPOINT.md':
        '89998a587e5049f1a9f80065cc7321736e1831cef625e8c18e1066389280e97d',

    "aimn_exp40cl5_prospective_downloader.py":
        DOWNLOADER_SHA,

    "aimn_exp127_alpaca_holdout_downloader.py":
        AUTH_SHA,
}


def require(condition, message):

    if not condition:
        raise SystemExit("BLOCKED: " + message)


def sha(raw):

    return hashlib.sha256(raw).hexdigest()


def enforce_date_guard():

    require(
        datetime.now(UTC) >= NOT_BEFORE,
        "Verification prohibited before 2027-03-03 UTC"
    )


def read_file(path):

    require(
        path.is_file()
        and not path.is_symlink(),
        "Missing or unsafe file: " + str(path)
    )

    return path.read_bytes()


def verify_frozen_files():

    for filename, expected in {
        **FROZEN_FILES,
        **ADDITIONAL_FILES
    }.items():

        require(
            sha(read_file(ROOT / filename)) == expected,
            "Frozen dependency mismatch: " + filename
        )

    require(
        len(DATES) == 20
        and len(set(DATES)) == 20
        and tuple(sorted(DATES)) == DATES,
        "Frozen calendar mismatch"
    )


def unique_object(pairs):

    result = {}

    for key, value in pairs:

        require(
            key not in result,
            "Duplicate JSON object key"
        )

        result[key] = value

    return result


def invalid_constant(value):

    raise SystemExit(
        "BLOCKED: Nonfinite JSON constant"
    )


def finite_float(value):

    result = float(value)

    require(
        math.isfinite(result),
        "Nonfinite JSON number"
    )

    return result


def decode(raw):

    require(
        type(raw) is bytes,
        "Invalid JSON input type"
    )

    try:

        return json.loads(
            raw,
            object_pairs_hook=unique_object,
            parse_constant=invalid_constant,
            parse_float=finite_float
        )

    except (ValueError, UnicodeError, RecursionError):

        raise SystemExit(
            "BLOCKED: Invalid JSON document"
        ) from None


def utc_timestamp(value):

    require(
        type(value) is str,
        "Invalid timestamp type"
    )

    try:

        stamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    except (ValueError, OverflowError):

        raise SystemExit(
            "BLOCKED: Invalid UTC timestamp"
        ) from None

    require(
        stamp.tzinfo is not None
        and stamp.utcoffset() == timedelta(0),
        "Timestamp must be UTC"
    )

    return stamp.astimezone(UTC)


def expected_timestamps(day):

    require(
        day in DATES,
        "Session outside frozen cohort"
    )

    first = datetime.fromisoformat(
        day + "T09:30:00"
    )

    return [
        (first + timedelta(minutes=5 * i)).isoformat(
            timespec="seconds"
        )
        for i in range(78)
    ]



def expected_query(day, token=None):

    stamps = expected_timestamps(day)

    first = datetime.fromisoformat(
        stamps[0]
    ).replace(tzinfo=NY)

    last = datetime.fromisoformat(
        stamps[-1]
    ).replace(tzinfo=NY)

    query = {
        "symbols": "NVDA",
        "timeframe": "5Min",
        "start": first.astimezone(UTC).isoformat(),
        "end": last.astimezone(UTC).isoformat(),
        "limit": 10000,
        "adjustment": "raw",
        "feed": "iex",
        "sort": "asc",
    }

    if token is not None:

        require(
            type(token) is str
            and bool(token),
            "Invalid pagination token"
        )

        query["page_token"] = token

    return query


def reconstruct_bar(bar, day):

    allowed = expected_timestamps(day)

    require(
        type(bar) is dict,
        "Invalid archived candle"
    )

    require(
        {"t", "o", "h", "l", "c", "v"} <= set(bar),
        "Missing archived OHLCV field"
    )

    stamp = utc_timestamp(
        bar["t"]
    ).astimezone(NY)

    require(
        stamp.second == 0
        and stamp.microsecond == 0
        and stamp.minute % 5 == 0,
        "Invalid five-minute boundary"
    )

    label = stamp.replace(
        tzinfo=None
    ).isoformat(timespec="seconds")

    require(
        label in allowed,
        "Candle outside frozen session"
    )

    o, h, l, c, v = (
        bar[k]
        for k in ("o", "h", "l", "c", "v")
    )

    for value in (o, h, l, c, v):

        require(
            type(value) in (int, float),
            "Invalid archived numeric value"
        )

        try:

            finite = math.isfinite(value)

        except OverflowError:

            finite = False

        require(
            finite,
            "Nonfinite archived numeric value"
        )

    require(
        min(o, h, l, c) > 0,
        "Nonpositive archived price"
    )

    require(
        v >= 0,
        "Negative archived volume"
    )

    require(
        l <= min(o, c)
        and h >= max(o, c)
        and l <= h,
        "Invalid archived OHLC geometry"
    )

    return {
        "timestamp": label,
        "open": o,
        "high": h,
        "low": l,
        "close": c,
        "volume": v,
    }



def exact_equal(actual, expected):

    if type(actual) is not type(expected):
        return False

    if type(expected) is dict:

        return (
            actual.keys() == expected.keys()
            and all(
                exact_equal(actual[k], expected[k])
                for k in expected
            )
        )

    if type(expected) is list:

        return (
            len(actual) == len(expected)
            and all(
                exact_equal(a, b)
                for a, b in zip(actual, expected)
            )
        )

    return actual == expected


def reconstruct_session(
    day, records, directory, started, finished
):

    expected = expected_timestamps(day)

    require(
        type(records) is list
        and 1 <= len(records) <= 100,
        "Invalid archived page count"
    )

    directory = Path(directory)

    archive = directory / "responses"

    require(
        directory.is_dir()
        and not directory.is_symlink()
        and archive.is_dir()
        and not archive.is_symlink(),
        "Missing or unsafe archive directory"
    )

    require(
        NOT_BEFORE <= started <= finished,
        "Invalid acquisition chronology"
    )

    rows = []
    seen = set()
    tokens = set()

    token = None
    previous_received = started

    for page, record in enumerate(records, 1):

        require(
            type(record) is dict,
            "Invalid response metadata"
        )

        filename = (
            f"responses/{day}_page_{page:03d}.json"
        )

        required = {
            "file": filename,
            "session": day,
            "page": page,
            "endpoint": ENDPOINT,
            "query": expected_query(day, token),
            "http_status": 200,
        }

        for key, value in required.items():

            require(
                exact_equal(record.get(key), value),
                "Response metadata mismatch: " + key
            )

        attempt = record.get("attempt")

        require(
            type(attempt) is int
            and 1 <= attempt <= 4,
            "Invalid request attempt count"
        )

        for field in ("request_id", "server_date"):

            require(
                field in record
                and (
                    record[field] is None
                    or type(record[field]) is str
                ),
                "Invalid response header metadata"
            )

        received = utc_timestamp(
            record.get("received_utc")
        )

        require(
            previous_received <= received <= finished,
            "Invalid response chronology"
        )

        previous_received = received

        size = record.get("bytes")

        require(
            type(size) is int
            and 0 < size <= 16 * 1024 * 1024,
            "Invalid archived response size"
        )

        path = directory / filename

        require(
            path.is_file()
            and not path.is_symlink(),
            "Missing or unsafe archived response"
        )

        require(
            path.stat().st_size == size,
            "Archived response size mismatch"
        )

        raw = read_file(path)

        require(
            len(raw) == size,
            "Archived response readback size mismatch"
        )

        require(
            record.get("sha256") == sha(raw),
            "Archived response fingerprint mismatch"
        )

        payload = decode(raw)

        require(
            type(payload) is dict
            and "bars" in payload
            and "next_page_token" in payload,
            "Invalid archived response structure"
        )

        bars = payload["bars"]

        if bars is None:

            bars = {}

        require(
            type(bars) is dict
            and set(bars) <= {"NVDA"},
            "Unexpected archived symbol"
        )

        batch = bars.get("NVDA", [])

        require(
            type(batch) is list,
            "Invalid archived candle collection"
        )

        for bar in batch:

            row = reconstruct_bar(bar, day)

            stamp = row["timestamp"]

            require(
                stamp not in seen,
                "Duplicate archived candle"
            )

            require(
                not rows
                or stamp > rows[-1]["timestamp"],
                "Disordered archived candles"
            )

            seen.add(stamp)
            rows.append(row)

            require(
                len(rows) <= 78,
                "Archived session candle count exceeded"
            )

        token = payload["next_page_token"]

        if page < len(records):

            require(
                type(token) is str
                and bool(token)
                and token not in tokens,
                "Broken or repeated pagination token"
            )

            tokens.add(token)

        else:

            require(
                token is None,
                "Unfinished pagination chain"
            )

    actual = [
        row["timestamp"]
        for row in rows
    ]

    require(
        actual == expected,
        "Incomplete or incorrect archived session"
    )

    report = {
        "date": day,
        "candles": len(rows),
        "expected_candles": 78,
        "missing_candles": [],
        "response_files": len(records),
        "full_session_complete": True,
    }

    return rows, report


def validate_manifest(manifest, data_raw, now):
    require(type(manifest) is dict, "Invalid manifest")

    expected = {
        "experiment": "EXP40CL5",
        "provider": "Alpaca",
        "symbol": "NVDA",
        "feed": "iex",
        "timeframe": "5Min",
        "adjustment": "raw",
        "timezone": "America/New_York",
        "start": DATES[0],
        "end": DATES[-1],
        "sha256": sha(data_raw),
        "data_file": "candles.json",
        "downloader_sha256": DOWNLOADER_SHA,
        "authentication_sha256": AUTH_SHA,
        "protocol_sha256": PROTOCOL_SHA,
        "expected_sessions": list(DATES),
        "expected_candles": 1560,
        "available_candles": 1560,
        "full_complete_sessions": 20,
        "evaluation_data_ready": True,
        "independent_provenance_review": "PENDING",
        "automatic_evaluation_authorized": False,
        "research_only": True,
    }

    additional = {
        "acquisition_started_utc",
        "acquisition_finished_utc",
        "session_reports",
        "response_records",
    }

    require(
        set(manifest) == set(expected) | additional,
        "Manifest field inventory mismatch"
    )

    for key, value in expected.items():
        require(
            exact_equal(manifest[key], value),
            "Manifest mismatch: " + key
        )

    started = utc_timestamp(
        manifest["acquisition_started_utc"]
    )
    finished = utc_timestamp(
        manifest["acquisition_finished_utc"]
    )

    require(
        NOT_BEFORE <= started <= finished <= now,
        "Invalid acquisition chronology"
    )

    reports = manifest["session_reports"]
    records = manifest["response_records"]

    require(
        type(reports) is list and len(reports) == 20,
        "Invalid session report population"
    )

    require(
        type(records) is list
        and 20 <= len(records) <= 2000,
        "Invalid response record population"
    )

    return started, finished


def reconstruct_population(
    manifest, directory, started, finished
):
    records = manifest["response_records"]
    rows = []
    reports = []
    position = 0
    previous_received = started
    filenames = set()

    for day in DATES:
        group = []

        while position < len(records):
            record = records[position]

            require(
                type(record) is dict,
                "Invalid response record"
            )

            if record.get("session") != day:
                break

            received = utc_timestamp(
                record.get("received_utc")
            )

            require(
                previous_received <= received <= finished,
                "Invalid global response chronology"
            )

            previous_received = received

            filename = record.get("file")

            require(
                type(filename) is str
                and filename not in filenames,
                "Invalid or repeated response filename"
            )

            filenames.add(filename)
            group.append(record)
            position += 1

        require(
            bool(group),
            "Missing session responses: " + day
        )

        session_rows, report = reconstruct_session(
            day, group, directory, started, finished
        )

        rows.extend(session_rows)
        reports.append(report)

    require(
        position == len(records),
        "Unexpected or disordered session records"
    )

    require(
        len(rows) == 1560 and len(reports) == 20,
        "Incomplete reconstructed population"
    )

    require(
        exact_equal(reports, manifest["session_reports"]),
        "Session report reconstruction mismatch"
    )

    responses = directory / "responses"

    actual = {
        "responses/" + path.name
        for path in responses.iterdir()
    }

    require(
        actual == filenames,
        "Response archive inventory mismatch"
    )

    return rows, reports


def verify_package(directory, now):
    directory = Path(directory)

    require(
        directory.is_dir() and not directory.is_symlink(),
        "Invalid acquisition directory"
    )

    require(
        {path.name for path in directory.iterdir()}
        == {"responses", "candles.json", "manifest.json"},
        "Acquisition package inventory mismatch"
    )

    manifest_raw = read_file(directory / "manifest.json")
    data_raw = read_file(directory / "candles.json")

    manifest = decode(manifest_raw)

    started, finished = validate_manifest(
        manifest, data_raw, now
    )

    rows, reports = reconstruct_population(
        manifest, directory, started, finished
    )

    saved_rows = decode(data_raw)

    require(
        exact_equal(saved_rows, rows),
        "Saved dataset differs from reconstructed archive"
    )

    return {
        "experiment": "EXP40CL5",
        "verification": "ARCHIVE_CONSISTENCY_PASS",
        "manifest_sha256": sha(manifest_raw),
        "data_sha256": sha(data_raw),
        "verifier_sha256": sha(
            Path(__file__).read_bytes()
        ),
        "expected_sessions": 20,
        "verified_sessions": len(reports),
        "verified_candles": len(rows),
        "complete_full_sessions": 20,
        "verified_response_files": len(
            manifest["response_records"]
        ),
        "frozen_dependencies": dict(FROZEN_FILES),
        "additional_dependencies": dict(ADDITIONAL_FILES),
        "verified_utc": now.isoformat(),
        "session_reports": reports,
        "research_only": True,
        "provider_authenticity_proven": False,
        "automatic_evaluation_authorized": False,
    }


def publish_report(report, destination):
    import os
    import tempfile

    destination = Path(destination)

    require(
        not destination.exists()
        and not destination.is_symlink(),
        "Existing report must not be overwritten"
    )

    require(
        destination.parent.is_dir()
        and not destination.parent.is_symlink(),
        "Invalid report directory"
    )

    payload = (
        json.dumps(
            report, indent=2, sort_keys=True,
            allow_nan=False
        ) + "\n"
    ).encode("utf-8")

    fd, name = tempfile.mkstemp(
        prefix=".exp40cl5_report_",
        dir=destination.parent
    )

    temporary = Path(name)

    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())

        require(
            temporary.read_bytes() == payload,
            "Report readback mismatch"
        )

        try:
            os.link(temporary, destination)
        except FileExistsError:
            raise SystemExit(
                "BLOCKED: Existing report preserved"
            )

    finally:
        temporary.unlink(missing_ok=True)


def main():
    import sys

    enforce_date_guard()
    verify_frozen_files()

    require(
        sys.argv[1:] == ["--confirm-frozen-verification"],
        "Explicit verification confirmation required"
    )

    require(
        not REPORT.exists() and not REPORT.is_symlink(),
        "Existing provenance report must be preserved"
    )

    now = datetime.now(UTC)
    report = verify_package(DATA, now)

    verify_frozen_files()

    repeated = verify_package(DATA, now)

    require(
        exact_equal(report, repeated),
        "Acquisition evidence changed during verification"
    )

    publish_report(report, REPORT)

    print("EXP40CL5 ARCHIVE CONSISTENCY: PASS")
    print("Verified sessions:", report["verified_sessions"])
    print("Verified candles:", report["verified_candles"])
    print("Provider authenticity proven: NO")
    print("Automatic evaluation authorized: NO")
    print("Research only: YES")


if __name__ == "__main__":
    main()
