#!/usr/bin/env python3
"""EXP40CL5 frozen prospective acquisition.
Research only. No scoring, replay or trading.
"""

import datetime as dt
import hashlib
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent

UTC = dt.timezone.utc
NY = ZoneInfo("America/New_York")

NOT_BEFORE = dt.datetime(
    2027, 3, 3, tzinfo=UTC
)

START = "2027-02-02"
END = "2027-03-02"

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

SYMBOL = "NVDA"
TIMEFRAME = "5Min"
FEED = "iex"
ADJUSTMENT = "raw"

ENDPOINT = (
    "https://data.alpaca.markets/v2/stocks/bars"
)

OUT = (
    ROOT / "instance/exp40cl5_prospective_data"
)

AUTH_FILE = (
    ROOT / "aimn_exp127_alpaca_holdout_downloader.py"
)

AUTH_SHA = (
    "86976e819b225496fc2ef0be02ba076cb"
    "270fc9ea431ae58df24dba493a9c005"
)

PROTOCOL = (
    ROOT / "doc/strategy/"
    "AIMn_EXP40CL5_FROZEN_VALIDATION_PROTOCOL.md"
)

PROTOCOL_SHA = (
    "6c13bc5f449d459d91ad9d59b20fead170"
    "d1fbb9770eb325e07db70bea5732ed"
)

FIELDS = (
    "open", "high", "low", "close", "volume"
)


def require(condition, message):

    if not condition:
        raise SystemExit("BLOCKED: " + message)


def digest(raw):

    return hashlib.sha256(raw).hexdigest()


def encode(value):

    return (
        json.dumps(
            value,
            indent=2,
            sort_keys=True,
            allow_nan=False,
            ensure_ascii=False
        ) + chr(10)
    ).encode("utf-8")


def utc_now():

    return dt.datetime.now(UTC).isoformat()


def enforce_date_guard():

    require(
        dt.datetime.now(UTC) >= NOT_BEFORE,
        "Acquisition prohibited before "
        "2027-03-03T00:00:00Z"
    )


def verify_dependencies():

    for path, expected_sha in (
        (AUTH_FILE, AUTH_SHA),
        (PROTOCOL, PROTOCOL_SHA),
    ):

        require(
            path.is_file()
            and not path.is_symlink(),
            "Missing or unsafe dependency: "
            + str(path)
        )

        require(
            digest(path.read_bytes()) == expected_sha,
            "Dependency fingerprint mismatch: "
            + str(path)
        )

    require(
        len(DATES) == 20
        and len(set(DATES)) == 20
        and tuple(sorted(DATES)) == DATES
        and DATES[0] == START
        and DATES[-1] == END,
        "Frozen calendar mismatch"
    )


def expected(day):

    require(
        day in DATES,
        "Session outside frozen cohort"
    )

    start = dt.datetime.fromisoformat(
        day + "T09:30:00"
    )

    return [
        (
            start + dt.timedelta(minutes=5 * i)
        ).isoformat(timespec="seconds")
        for i in range(78)
    ]


def expected_query(day):

    require(
        day in DATES,
        "Session outside frozen cohort"
    )

    start = dt.datetime.combine(
        dt.date.fromisoformat(day),
        dt.time(9, 30),
        NY
    )

    end = start + dt.timedelta(minutes=385)

    return {
        "symbols": SYMBOL,
        "timeframe": TIMEFRAME,
        "start": start.astimezone(UTC).isoformat(),
        "end": end.astimezone(UTC).isoformat(),
        "limit": 10000,
        "adjustment": ADJUSTMENT,
        "feed": FEED,
        "sort": "asc",
    }


def normalize(bar, day):

    require(
        day in DATES,
        "Session outside frozen cohort"
    )

    require(
        type(bar) is dict,
        "Invalid API candle record"
    )

    require(
        all(
            field in bar
            for field in ("t", "o", "h", "l", "c", "v")
        ),
        "Missing API candle field"
    )

    require(
        type(bar["t"]) is str,
        "Invalid API timestamp type"
    )

    try:

        stamp = dt.datetime.fromisoformat(
            bar["t"].replace("Z", "+00:00")
        )

    except (ValueError, OverflowError):

        raise SystemExit(
            "BLOCKED: Invalid API timestamp"
        ) from None

    require(
        stamp.tzinfo is not None
        and stamp.utcoffset() == dt.timedelta(0),
        "API timestamp must be UTC"
    )

    stamp = stamp.astimezone(NY)

    require(
        stamp.second == 0
        and stamp.microsecond == 0
        and stamp.minute % 5 == 0,
        "Invalid five-minute candle boundary"
    )

    label = stamp.replace(
        tzinfo=None
    ).isoformat(timespec="seconds")

    require(
        label in expected(day),
        "Unexpected session timestamp"
    )

    values = {}

    for field, api_field in zip(
        FIELDS, ("o", "h", "l", "c", "v")
    ):

        value = bar[api_field]

        require(
            type(value) in (int, float),
            "Invalid numeric candle field: " + field
        )

        try:
            finite = math.isfinite(value)

        except OverflowError:
            finite = False

        require(
            finite,
            "Nonfinite candle field: " + field
        )

        values[field] = value

    require(
        all(
            values[field] > 0
            for field in (
                "open", "high", "low", "close"
            )
        ),
        "Nonpositive candle price"
    )

    require(
        values["volume"] >= 0,
        "Negative candle volume"
    )

    require(
        values["low"] <= min(
            values["open"], values["close"]
        )
        and values["high"] >= max(
            values["open"], values["close"]
        )
        and values["low"] <= values["high"],
        "Invalid OHLC geometry"
    )

    return dict(
        timestamp=label,
        **values
    )


def request_page(query, key, secret):

    import time
    import urllib.request
    import urllib.parse
    import urllib.error

    enforce_date_guard()

    require(
        type(query) is dict,
        "Invalid acquisition query"
    )

    base = {
        k: value
        for k, value in query.items()
        if k != "page_token"
    }

    require(
        any(
            base == expected_query(day)
            for day in DATES
        ),
        "Query outside frozen acquisition protocol"
    )

    if "page_token" in query:

        require(
            type(query["page_token"]) is str
            and bool(query["page_token"]),
            "Invalid pagination token"
        )

    require(
        type(key) is str and bool(key)
        and type(secret) is str and bool(secret),
        "Missing acquisition credentials"
    )

    class RejectRedirect(urllib.request.HTTPRedirectHandler):

        def redirect_request(
            self, req, fp, code, msg, headers, newurl
        ):

            raise urllib.error.HTTPError(
                req.full_url,
                code,
                "Redirect prohibited",
                headers,
                fp
            )

    opener = urllib.request.build_opener(
        RejectRedirect()
    )

    url = (
        ENDPOINT + "?"
        + urllib.parse.urlencode(query)
    )

    request = urllib.request.Request(
        url,
        headers={
            "APCA-API-KEY-ID": key,
            "APCA-API-SECRET-KEY": secret,
            "Accept": "application/json",
            "User-Agent": "AIMn-EXP40CL5-readonly",
        },
        method="GET"
    )

    max_bytes = 16 * 1024 * 1024

    for attempt in range(1, 5):

        enforce_date_guard()

        try:

            with opener.open(
                request, timeout=40
            ) as response:

                require(
                    response.status == 200,
                    "Unexpected HTTP response status"
                )

                raw = response.read(max_bytes + 1)

                require(
                    type(raw) is bytes
                    and 0 < len(raw) <= max_bytes,
                    "Invalid response size"
                )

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
                    "attempt": attempt,
                    "sha256": digest(raw),
                    "bytes": len(raw),
                }

                return raw, metadata

        except urllib.error.HTTPError as exc:

            retryable = exc.code in (
                429, 500, 502, 503, 504
            )

            code = exc.code
            exc.close()

            if not retryable or attempt == 4:

                raise RuntimeError(
                    f"Alpaca HTTP error {code}"
                ) from None

        except (
            urllib.error.URLError,
            TimeoutError
        ):

            if attempt == 4:

                raise RuntimeError(
                    "Alpaca connection failed"
                ) from None

        time.sleep(2 ** attempt)

    raise RuntimeError(
        "Request attempts exhausted"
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


def decode_response(raw):

    require(
        type(raw) is bytes,
        "Invalid raw response type"
    )

    try:

        payload = json.loads(
            raw,
            object_pairs_hook=unique_object,
            parse_constant=invalid_constant
        )

    except (ValueError, UnicodeError, RecursionError):

        raise SystemExit(
            "BLOCKED: Invalid API JSON response"
        ) from None

    require(
        type(payload) is dict,
        "Invalid API response structure"
    )

    require(
        "bars" in payload
        and "next_page_token" in payload,
        "Missing API response fields"
    )

    return payload


def fetch_session(day, key, secret, archive):

    enforce_date_guard()

    query = expected_query(day)

    require(
        archive.is_dir()
        and not archive.is_symlink(),
        "Invalid response archive directory"
    )

    rows = []
    records = []
    tokens = set()
    timestamps = set()

    for page in range(1, 101):

        raw, metadata = request_page(
            query, key, secret
        )

        require(
            type(metadata) is dict
            and metadata.get("sha256") == digest(raw)
            and metadata.get("bytes") == len(raw)
            and metadata.get("query") == query,
            "Response metadata mismatch"
        )

        filename = f"{day}_page_{page:03d}.json"

        destination = archive / filename

        require(
            not destination.exists()
            and not destination.is_symlink(),
            "Existing response must not be overwritten"
        )

        with destination.open("xb") as handle:
            handle.write(raw)

        require(
            destination.read_bytes() == raw,
            "Archived response readback mismatch"
        )

        record = dict(metadata)

        record["file"] = "responses/" + filename
        record["session"] = day
        record["page"] = page

        records.append(record)

        payload = decode_response(raw)

        bars = payload["bars"]

        if bars is None:
            bars = {}

        require(
            type(bars) is dict
            and set(bars) <= {SYMBOL},
            "Unexpected symbol response"
        )

        batch = bars.get(SYMBOL, [])

        require(
            type(batch) is list,
            "Invalid API candle collection"
        )

        for bar in batch:

            row = normalize(bar, day)

            stamp = row["timestamp"]

            require(
                stamp not in timestamps,
                "Duplicate candle timestamp"
            )

            require(
                not rows
                or stamp > rows[-1]["timestamp"],
                "Disordered candle timestamps"
            )

            timestamps.add(stamp)

            rows.append(row)

            require(
                len(rows) <= 78,
                "Session candle count exceeded"
            )

        token = payload["next_page_token"]

        if token is None:
            break

        require(
            type(token) is str
            and bool(token)
            and token not in tokens,
            "Invalid or repeated pagination token"
        )

        tokens.add(token)

        query = {
            **expected_query(day),
            "page_token": token
        }

    else:

        raise SystemExit(
            "BLOCKED: Pagination limit exceeded"
        )

    expected_stamps = expected(day)

    actual_stamps = [
        row["timestamp"] for row in rows
    ]

    missing = [
        stamp for stamp in expected_stamps
        if stamp not in timestamps
    ]

    report = {
        "date": day,
        "candles": len(rows),
        "expected_candles": 78,
        "missing_candles": missing,
        "response_files": len(records),
        "full_session_complete": (
            actual_stamps == expected_stamps
        ),
    }

    require(
        report["full_session_complete"],
        "Incomplete frozen session: " + day
    )

    return rows, report, records


def build_acquisition_package(
    key, secret, staging
):

    enforce_date_guard()

    verify_dependencies()

    require(
        staging.is_dir()
        and not staging.is_symlink(),
        "Invalid acquisition staging directory"
    )

    require(
        not list(staging.iterdir()),
        "Acquisition staging directory not empty"
    )

    started = utc_now()

    archive = staging / "responses"

    archive.mkdir()

    rows = []
    reports = []
    records = []

    for day in DATES:

        enforce_date_guard()

        session_rows, report, session_records = (
            fetch_session(
                day, key, secret, archive
            )
        )

        require(
            report["date"] == day
            and report["full_session_complete"]
            is True
            and len(session_rows) == 78,
            "Incomplete session population"
        )

        require(
            [
                row["timestamp"]
                for row in session_rows
            ] == expected(day),
            "Session timestamp mismatch"
        )

        require(
            report["response_files"]
            == len(session_records)
            and bool(session_records),
            "Session archive count mismatch"
        )

        rows.extend(session_rows)
        reports.append(report)
        records.extend(session_records)

        print(
            day,
            "CANDLES:", len(session_rows),
            "COMPLETE: YES",
            flush=True
        )

    expected_population = [
        stamp
        for day in DATES
        for stamp in expected(day)
    ]

    actual_population = [
        row["timestamp"]
        for row in rows
    ]

    require(
        len(rows) == 1560
        and actual_population
        == expected_population,
        "Frozen candle population mismatch"
    )

    require(
        len(reports) == 20
        and all(
            report["full_session_complete"]
            is True
            for report in reports
        ),
        "Frozen session completeness mismatch"
    )

    filenames = [
        record["file"]
        for record in records
    ]

    require(
        len(filenames) == len(set(filenames)),
        "Duplicate response archive path"
    )

    require(
        set(filenames) == {
            "responses/" + path.name
            for path in archive.iterdir()
        },
        "Response archive inventory mismatch"
    )

    for record in records:

        filename = record["file"]

        require(
            filename.startswith("responses/")
            and filename.count("/") == 1,
            "Unsafe response archive path"
        )

        path = staging / filename

        require(
            path.is_file()
            and not path.is_symlink(),
            "Missing or unsafe response archive"
        )

        archived = path.read_bytes()

        require(
            digest(archived) == record["sha256"]
            and len(archived) == record["bytes"],
            "Response archive integrity mismatch"
        )

    payload = encode(rows)

    finished = utc_now()

    require(
        dt.datetime.fromisoformat(started)
        >= NOT_BEFORE
        and dt.datetime.fromisoformat(finished)
        >= dt.datetime.fromisoformat(started),
        "Invalid acquisition chronology"
    )

    verify_dependencies()

    manifest = {
        "experiment": "EXP40CL5",
        "provider": "Alpaca",
        "symbol": SYMBOL,
        "feed": FEED,
        "timeframe": TIMEFRAME,
        "adjustment": ADJUSTMENT,
        "timezone": "America/New_York",
        "start": START,
        "end": END,
        "sha256": digest(payload),
        "data_file": "candles.json",
        "downloader_sha256": digest(
            Path(__file__).read_bytes()
        ),
        "authentication_sha256": AUTH_SHA,
        "protocol_sha256": PROTOCOL_SHA,
        "acquisition_started_utc": started,
        "acquisition_finished_utc": finished,
        "expected_sessions": list(DATES),
        "expected_candles": 1560,
        "available_candles": len(rows),
        "session_reports": reports,
        "response_records": records,
        "full_complete_sessions": 20,
        "evaluation_data_ready": True,
        "independent_provenance_review": "PENDING",
        "automatic_evaluation_authorized": False,
        "research_only": True,
    }

    files = {
        "candles.json": payload,
        "manifest.json": encode(manifest),
    }

    for filename, content in files.items():

        path = staging / filename

        with path.open("xb") as handle:
            handle.write(content)

        require(
            path.read_bytes() == content,
            "Acquisition package readback mismatch"
        )

    require(
        {
            path.name
            for path in staging.iterdir()
        } == {
            "responses",
            "candles.json",
            "manifest.json",
        },
        "Unexpected acquisition package contents"
    )

    return manifest


def publish_acquisition(
    key, secret, destination
):

    import os
    import tempfile
    import shutil

    enforce_date_guard()

    verify_dependencies()

    destination = Path(destination)

    require(
        not destination.exists()
        and not destination.is_symlink(),
        "Existing acquisition must not be overwritten"
    )

    parent = destination.parent

    parent.mkdir(
        parents=True,
        exist_ok=True
    )

    require(
        parent.is_dir()
        and not parent.is_symlink(),
        "Unsafe acquisition parent directory"
    )

    lock = parent / (
        "." + destination.name
        + ".acquisition.lock"
    )

    try:

        descriptor = os.open(
            lock,
            os.O_CREAT
            | os.O_EXCL
            | os.O_WRONLY,
            0o600
        )

    except FileExistsError:

        raise SystemExit(
            "BLOCKED: Acquisition lock already exists"
        ) from None

    staging = None

    try:

        os.close(descriptor)

        require(
            not destination.exists()
            and not destination.is_symlink(),
            "Existing acquisition must not be overwritten"
        )

        staging = Path(
            tempfile.mkdtemp(
                prefix=".exp40cl5-acquisition-",
                dir=parent
            )
        )

        manifest = build_acquisition_package(
            key, secret, staging
        )

        require(
            manifest["experiment"] == "EXP40CL5"
            and manifest["research_only"] is True
            and manifest["full_complete_sessions"] == 20
            and manifest["available_candles"] == 1560
            and manifest["evaluation_data_ready"] is True
            and manifest["automatic_evaluation_authorized"]
            is False
            and manifest["independent_provenance_review"]
            == "PENDING",
            "Acquisition package not ready"
        )

        require(
            {
                path.name
                for path in staging.iterdir()
            } == {
                "responses",
                "candles.json",
                "manifest.json",
            },
            "Unexpected acquisition package contents"
        )

        data_path = staging / "candles.json"

        manifest_path = staging / "manifest.json"

        archive = staging / "responses"

        require(
            data_path.is_file()
            and not data_path.is_symlink()
            and manifest_path.is_file()
            and not manifest_path.is_symlink()
            and archive.is_dir()
            and not archive.is_symlink(),
            "Unsafe acquisition package contents"
        )

        data_raw = data_path.read_bytes()

        require(
            digest(data_raw) == manifest["sha256"],
            "Final candle fingerprint mismatch"
        )

        require(
            manifest_path.read_bytes()
            == encode(manifest),
            "Final manifest readback mismatch"
        )

        rows = json.loads(data_raw)

        require(
            type(rows) is list
            and len(rows) == 1560
            and [
                row["timestamp"]
                for row in rows
            ] == [
                stamp
                for day in DATES
                for stamp in expected(day)
            ],
            "Final candle population mismatch"
        )

        records = manifest["response_records"]

        filenames = [
            record["file"]
            for record in records
        ]

        require(
            len(filenames) >= 20
            and len(filenames) == len(set(filenames))
            and set(filenames) == {
                "responses/" + path.name
                for path in archive.iterdir()
            },
            "Final archive inventory mismatch"
        )

        for record in records:

            filename = record["file"]

            require(
                filename.startswith("responses/")
                and filename.count("/") == 1,
                "Unsafe final archive path"
            )

            path = staging / filename

            require(
                path.is_file()
                and not path.is_symlink(),
                "Unsafe final response file"
            )

            archived = path.read_bytes()

            require(
                digest(archived) == record["sha256"]
                and len(archived) == record["bytes"],
                "Final archive fingerprint mismatch"
            )

        for path in [
            data_path,
            manifest_path,
            *archive.iterdir()
        ]:

            with path.open("rb") as handle:
                os.fsync(handle.fileno())

        verify_dependencies()

        enforce_date_guard()

        require(
            not destination.exists()
            and not destination.is_symlink(),
            "Existing acquisition must not be overwritten"
        )

        staging.rename(destination)

        staging = None

        return manifest

    finally:

        try:

            if staging is not None:
                shutil.rmtree(staging)

        finally:

            lock.unlink(missing_ok=True)


def credentials():

    enforce_date_guard()

    verify_dependencies()

    import aimn_exp127_alpaca_holdout_downloader as auth

    require(
        Path(auth.__file__).resolve()
        == AUTH_FILE.resolve(),
        "Unexpected authentication module"
    )

    try:

        result = auth.credentials()

    except Exception:

        raise SystemExit(
            "BLOCKED: Authentication unavailable"
        ) from None

    require(
        isinstance(result, (tuple, list))
        and len(result) == 2,
        "Invalid authentication response"
    )

    key, secret = result

    require(
        type(key) is str
        and bool(key.strip())
        and type(secret) is str
        and bool(secret.strip()),
        "Invalid Alpaca credentials"
    )

    return key, secret


def main():

    import sys

    enforce_date_guard()

    verify_dependencies()

    require(
        sys.argv[1:] == [
            "--confirm-frozen-acquisition"
        ],
        "Explicit frozen acquisition confirmation required"
    )

    protected = (
        OUT,
        ROOT / "instance/exp40cl5_provenance_verification.json",
        ROOT / "kiss/results/exp40cl5_prospective_validation",
        OUT.parent / (
            "." + OUT.name + ".acquisition.lock"
        ),
    )

    for path in protected:

        require(
            not path.exists()
            and not path.is_symlink(),
            "Existing prospective artifact: "
            + str(path)
        )

    print("EXP40CL5 FROZEN ACQUISITION")

    print("Symbol:", SYMBOL)
    print("Feed:", FEED)
    print("Timeframe:", TIMEFRAME)
    print("Adjustment:", ADJUSTMENT)
    print("Start:", START)
    print("End:", END)
    print("Expected sessions:", len(DATES))
    print("Expected candles:", 1560)
    print("Research only: YES")

    key, secret = credentials()

    try:

        manifest = publish_acquisition(
            key, secret, OUT
        )

    finally:

        del key
        del secret

    print("ACQUISITION COMPLETE")

    print(
        "Complete sessions:",
        manifest["full_complete_sessions"]
    )

    print(
        "Available candles:",
        manifest["available_candles"]
    )

    print(
        "Data SHA256:",
        manifest["sha256"]
    )

    print("Destination:", OUT)
    print("Independent provenance verification: REQUIRED")
    print("Automatic evaluation authorized: NO")
    print("Trading orders: NONE")
    print("Production changes: NONE")



if __name__ == "__main__":
    main()
