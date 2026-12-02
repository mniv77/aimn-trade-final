#!/usr/bin/env python3
"""
EXP40CK — Frozen prospective DUU-3 evaluation.
Research only. No broker connections or orders.
"""

import argparse
import csv
import hashlib
import tempfile
import json
import math
from datetime import datetime, timezone, timedelta
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent

ENGINE = ROOT / "aimn_exp40ck_duu_trajectory_validation.py"

PROTOCOL = ROOT / (
    "doc/strategy/"
    "AIMn_EXP40CK_FROZEN_DUU_VALIDATION_PROTOCOL.md"
)

ENGINE_SHA = (
    "6e34548e0924483b1b18acfc27bdaee1427ca642988bcf181c920d2490439f68"
)

PROTOCOL_SHA = (
    "679002ad64119c2640f1af15b85254ed818b70c27b243488b773802837a2dd03"
)

NOT_BEFORE = datetime(2027, 2, 2, tzinfo=timezone.utc)

EXPECTED = {
    f"2027-01-{d:02d}"
    for d in [
        4, 5, 6, 7, 8,
        11, 12, 13, 14, 15,
        19, 20, 21, 22,
        25, 26, 27, 28, 29
    ]
} | {"2027-02-01"}

OUT = ROOT / "kiss/results/exp40ck_prospective_validation"

def require(condition, message):
    if not condition:
        raise SystemExit("BLOCKED: " + message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def validate_sessions(sessions):

    require(isinstance(sessions, list),
            "Sessions must be a list")

    require(all(isinstance(s, dict) for s in sessions),
            "Invalid session record")

    dates = [s.get("date") for s in sessions]

    require(all(isinstance(d, str) for d in dates),
            "Invalid session date")

    counts = Counter(dates)

    missing = sorted(EXPECTED - set(dates))
    unexpected = sorted(set(dates) - EXPECTED)
    duplicates = sorted(d for d, n in counts.items() if n > 1)

    print("Expected sessions:", len(EXPECTED))
    print("Available sessions:", len(dates))
    print("Missing:", missing)
    print("Unexpected:", unexpected)
    print("Duplicates:", duplicates)

    require(not missing and not unexpected and not duplicates,
            "Cohort session integrity failed")

    invalid = []

    for s in sessions:
        try:
            m = s["minutes"]

            if not isinstance(m, list):
                raise ValueError("Minutes must be a list")

            timestamps = [c["timestamp"] for c in m]

            if len(timestamps) != len(set(timestamps)):
                raise ValueError("Duplicate candle timestamps")

            parsed = [
                datetime.strptime(t, "%Y-%m-%d %H:%M:%S")
                for t in timestamps
            ]

            if any(
                t.date().isoformat() != s["date"]
                for t in parsed
            ):
                raise ValueError("Candle outside session date")

            if any(
                a >= b for a, b in zip(parsed, parsed[1:])
            ):
                raise ValueError("Disordered candle timestamps")

            expected = [
                f"{s['date']} {9+(30+i)//60:02d}:"
                f"{(30+i)%60:02d}:00"
                for i in range(31)
            ]

            if [c["timestamp"] for c in m[:31]] != expected:
                raise ValueError("Opening timestamps")

            for c in m[:31]:
                o, h, l, cl = [
                    c[k] for k in ("open", "high", "low", "close")
                ]

                if not all(
                    type(v) in (int, float)
                    and math.isfinite(v)
                    and v > 0
                    for v in (o, h, l, cl)
                ):
                    raise ValueError("Invalid OHLC")

                if not l <= min(o, cl) <= max(o, cl) <= h:
                    raise ValueError("OHLC geometry")

                v = c["volume"]

                if not (
                    type(v) in (int, float)
                    and math.isfinite(v)
                    and v >= 0
                ):
                    raise ValueError("Invalid volume")

        except (KeyError, TypeError, ValueError, IndexError) as e:
            invalid.append((s["date"], str(e)))

    print("Invalid sessions:", invalid)

    require(not invalid, "Invalid opening data")

def enrich_candidate(row, session, engine):
    m = session["minutes"]
    index = {c["timestamp"]: i for i, c in enumerate(m)}

    i = index[row["signal"]]
    entry_i = index[row["entry"]]
    entry_price = m[entry_i]["open"]

    require(entry_i == i + 1, "Entry timing mismatch")

    fee = engine["FEE"]
    hlc = engine["hlc"]

    def net(price):
        return 100 * (1 - price / entry_price) - fee

    uuu_exit_i = i + 6
    uuu_reason = "FALLBACK"
    covered = False
    coverage_time = None

    for j in range(i + 1, i + 6):
        if not covered and net(m[j]["close"]) > 0:
            covered = True
            coverage_time = m[j]["timestamp"]

        if covered and hlc(m[j], m[j-1]) == "UUU":
            uuu_exit_i = j + 1
            uuu_reason = "UUU"
            break

    selective_exit_i = uuu_exit_i
    selective_reason = uuu_reason

    if row["qualified"]:
        selective_exit_i = index[row["warning"]] + 1
        selective_reason = "DUU_3"

    uuu_price = m[uuu_exit_i]["open"]
    selective_price = m[selective_exit_i]["open"]

    require(
        (uuu_reason == "UUU") == row["uuu_trigger"],
        "UUU trigger reporting mismatch"
    )

    require(
        abs(net(uuu_price) - row["uuu"]) <= 1e-9,
        "UUU exit reporting mismatch"
    )

    require(
        abs(net(selective_price) - row["selective"]) <= 1e-9,
        "Selective exit reporting mismatch"
    )

    require(
        abs(net(selective_price) - net(uuu_price)
            - row["delta"]) <= 1e-9,
        "Paired delta reporting mismatch"
    )

    return {
        **row,
        "entry_price": entry_price,
        "coverage_time": coverage_time,
        "uuu_exit_time": m[uuu_exit_i]["timestamp"],
        "uuu_exit_price": uuu_price,
        "uuu_exit_reason": uuu_reason,
        "selective_exit_time": m[selective_exit_i]["timestamp"],
        "selective_exit_price": selective_price,
        "selective_exit_reason": selective_reason,
        "exit_advance_minutes": uuu_exit_i - selective_exit_i
    }


def main():

    print("EXP40CK — PROSPECTIVE VALIDATION")

    require(
        datetime.now(timezone.utc) >= NOT_BEFORE,
        "Evaluation prohibited before 2027-02-02 00:00 UTC"
    )

    engine_raw = ENGINE.read_bytes()

    require(sha(engine_raw) == ENGINE_SHA,
            "Frozen engine fingerprint mismatch")

    require(sha(PROTOCOL.read_bytes()) == PROTOCOL_SHA,
            "Frozen protocol fingerprint mismatch")

    require(not OUT.exists(),
            "Results already exist; overwrite prohibited")

    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()

    raw = args.data.read_bytes()
    manifest_raw = args.manifest.read_bytes()
    manifest = json.loads(manifest_raw)

    for key, expected in {
        "symbol": "NVDA",
        "feed": "iex",
        "timeframe": "1Min",
        "timezone": "America/New_York",
        "adjustment": "raw",
        "start": "2027-01-04",
        "end": "2027-02-01",
        "sha256": sha(raw)
    }.items():
        require(manifest.get(key) == expected,
                "Manifest mismatch: " + key)

    require(manifest.get("provider") == "Alpaca",
            "Provider provenance mismatch")

    sessions = json.loads(raw)
    validate_sessions(sessions)

    # Execute the exact verified engine bytes.
    # Its historical main() is not invoked.
    namespace = {
        "__name__": "exp40ck_frozen_engine",
        "__file__": str(ENGINE)
    }

    exec(compile(engine_raw, str(ENGINE), "exec"), namespace)
    replay = namespace["replay"]

    rows = []

    for s in sorted(sessions, key=lambda x: x["date"]):
        rows.extend(
            enrich_candidate(r, s, namespace)
            for r in replay(s)
        )

    qualified = [r for r in rows if r["qualified"]]

    delta = sum(r["delta"] for r in rows)

    largest = max(
        qualified,
        key=lambda r: abs(r["delta"]),
        default=None
    )

    session_results = []

    for date in sorted(EXPECTED):
        rr = [r for r in rows if r["date"] == date]

        # Count overlapping candidate observation windows.
        intervals = [
            (
                datetime.fromisoformat(r["entry"]),
                datetime.fromisoformat(r["signal"])
                + timedelta(minutes=6)
            )
            for r in rr
        ]

        overlap = sum(
            a[0] < b[1]
            and b[0] < a[1]
            for i, a in enumerate(intervals)
            for b in intervals[i+1:]
        )

        session_results.append({
            "date": date,
            "candidates": len(rr),
            "qualified": sum(r["qualified"] for r in rr),
            "uuu": sum(r["uuu"] for r in rr),
            "selective": sum(r["selective"] for r in rr),
            "delta": sum(r["delta"] for r in rr),
            "overlapping_window_pairs": overlap
        })

    summary = {
        "experiment": "EXP40CK",
        "research_only": True,
        "engine_sha256": ENGINE_SHA,
        "protocol_sha256": PROTOCOL_SHA,
        "data_sha256": sha(raw),
        "manifest_sha256": sha(manifest_raw),
        "expected_sessions": len(EXPECTED),
        "available_sessions": len(sessions),
        "missing_sessions": [],
        "invalid_sessions": [],
        "candidates": len(rows),
        "qualified": len(qualified),
        "uuu": sum(r["uuu"] for r in rows),
        "selective": sum(r["selective"] for r in rows),
        "delta": delta,
        "improved": sum(r["delta"] > 1e-9 for r in rows),
        "worsened": sum(r["delta"] < -1e-9 for r in rows),
        "unchanged": sum(abs(r["delta"]) <= 1e-9 for r in rows),
        "uuu_positive": sum(r["uuu"] > 0 for r in rows),
        "uuu_nonpositive": sum(r["uuu"] <= 0 for r in rows),
        "selective_positive": sum(r["selective"] > 0 for r in rows),
        "selective_nonpositive": sum(
            r["selective"] <= 0 for r in rows
        ),
        "largest_absolute_contributor": largest,
        "delta_without_largest": (
            delta - largest["delta"] if largest else delta
        ),
        "cost_sensitivity": [
            {
                "additional_round_trip_cost_pp": cost,
                "uuu": sum(r["uuu"] for r in rows) - cost*len(rows),
                "selective": (
                    sum(r["selective"] for r in rows)
                    - cost*len(rows)
                ),
                "delta": delta
            }
            for cost in (0.0, 0.02, 0.05, 0.10)
        ],
        "sessions": session_results,
        "promotion_authorized": False,
        "interpretation": (
            "Insufficient evidence: no qualifying cases"
            if not qualified else
            "Research evidence only; independent review required"
        )
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(
        prefix=".exp40ck_staging_",
        dir=OUT.parent
    ) as temp:

        staging = Path(temp) / "results"
        staging.mkdir()

        for filename, payload in (
            ("summary.json", summary),
            ("candidates.json", rows),
            ("qualified.json", qualified)
        ):
            (staging / filename).write_text(
                json.dumps(payload, indent=2, allow_nan=False),
                encoding="utf-8"
            )

        if rows:
            with (staging / "candidates.csv").open(
                "x", newline="", encoding="utf-8"
            ) as f:
                writer = csv.DictWriter(
                    f, fieldnames=list(rows[0])
                )
                writer.writeheader()
                writer.writerows(rows)

        require(
            not OUT.exists(),
            "Results already exist; overwrite prohibited"
        )

        staging.rename(OUT)

    print(json.dumps(summary, indent=2))
    print("RESEARCH ONLY — NO PROMOTION OR ORDERS")

if __name__ == "__main__":
    main()
