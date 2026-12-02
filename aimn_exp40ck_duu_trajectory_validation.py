#!/usr/bin/env python3
"""
AIMn / KISS — EXP40CK
Reconstructed DUU trajectory research.
Historical reproduction only.
No production changes, training or orders.
"""

import json
import hashlib
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent

FEE = 0.20
TOLERANCE = 0.000005

SOURCES = {
    "BQ": (
        "instance/exp40bq_matched_feed_data/full_session_minutes.json",
        "438911b3b304a6d5d600a0539f068d27b78e0ca0d7bd6c7944875ad50b51a915"
    ),
    "BK": (
        "instance/exp40bk_full_session_data/full_session_minutes.json",
        "017c56d84b0901afec0705e4939f59f338dcd09c65630f61e76d293ce27d5666"
    )
}

def hlc(a, b):
    return "".join(
        "U" if a[k] > b[k] else
        "D" if a[k] < b[k] else "="
        for k in ("high", "low", "close")
    )

def replay(session):
    m = session["minutes"]

    expected = [
        f"{session['date']} {9+(30+i)//60:02d}:{(30+i)%60:02d}:00"
        for i in range(31)
    ]

    if [c["timestamp"] for c in m[:31]] != expected:
        raise ValueError("Invalid opening window")

    rows = []

    for i in range(4, 25):

        if not (
            hlc(m[i], m[i-1]) == "DDD"
            and hlc(m[i-1], m[i-2]) != "DDD"
            and m[i-1]["close"] > m[i-4]["close"]
        ):
            continue

        entry = m[i+1]["open"]

        def net(price):
            return 100 * (1 - price / entry) - FEE

        base = net(m[i+6]["open"])
        uuu = opposing = base

        covered = False
        first_uuu = None
        warning = None
        streak = 0

        for j in range(i+1, i+6):

            pattern = hlc(m[j], m[j-1])

            covered = (
                covered or net(m[j]["close"]) > 0
            )

            if covered:

                if first_uuu is None and pattern == "UUU":
                    first_uuu = j
                    uuu = net(m[j+1]["open"])

                if warning is None and "U" in pattern:
                    warning = (j, pattern, streak)
                    opposing = net(m[j+1]["open"])

            streak = streak + 1 if pattern[2] == "D" else 0

        qualified = (
            warning is not None
            and warning[1] == "DUU"
            and warning[2] == 3
        )

        selective = opposing if qualified else uuu

        rows.append({
            "date": session["date"],
            "signal": m[i]["timestamp"],
            "entry": m[i+1]["timestamp"],
            "warning": (
                m[warning[0]]["timestamp"]
                if warning else None
            ),
            "pattern": warning[1] if warning else None,
            "streak": warning[2] if warning else None,
            "uuu_trigger": first_uuu is not None,
            "qualified": qualified,
            "base": base,
            "uuu": uuu,
            "hlc": opposing,
            "selective": selective,
            "delta": selective - uuu
        })

    return rows

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

def near(actual, expected):
    return abs(actual - expected) <= TOLERANCE

def main():

    print("EXP40CK — HISTORICAL REPRODUCTION ONLY")

    all_rows = []
    groups = defaultdict(list)

    expected = {
        "BQ": (60, 130, 55, 21, 41,
               -20.443621, -20.563288, -21.099418),
        "BK": (11, 27, 11, 5, 9,
               -8.215895, -7.264110, -6.511680)
    }

    for cohort, (relative, fingerprint) in SOURCES.items():

        raw = (ROOT / relative).read_bytes()

        require(
            hashlib.sha256(raw).hexdigest() == fingerprint,
            cohort + " source fingerprint mismatch"
        )

        sessions = json.loads(raw)
        rows = []

        for session in sessions:
            rows.extend(replay(session))

        actual = (
            len(sessions),
            len(rows),
            len({r["date"] for r in rows}),
            sum(r["uuu_trigger"] for r in rows),
            sum(r["warning"] is not None for r in rows),
            sum(r["base"] for r in rows),
            sum(r["uuu"] for r in rows),
            sum(r["hlc"] for r in rows)
        )

        require(
            actual[:5] == expected[cohort][:5],
            cohort + " count parity failed"
        )

        require(
            all(near(a, b) for a, b in
                zip(actual[5:], expected[cohort][5:])),
            cohort + " return parity failed"
        )

        print("\n", cohort, "PARITY PASS")

        for r in rows:
            if r["pattern"] == "DUU":
                groups[r["streak"]].append(
                    r["hlc"] - r["uuu"]
                )

            if r["qualified"]:
                print(
                    "DUU-3:",
                    r["signal"],
                    r["warning"],
                    "Delta:", round(r["delta"], 6)
                )

        all_rows.extend(rows)

    for depth, count, target in [
        (1, 5, -0.803538),
        (2, 5, -0.952834),
        (3, 4, 0.906070)
    ]:
        values = groups[depth]

        require(len(values) == count,
                "DUU subgroup count mismatch")

        require(near(sum(values), target),
                "DUU subgroup return mismatch")

        print("DUU streak", depth,
              "N:", len(values),
              "Delta:", round(sum(values), 6))

    qualified = [r for r in all_rows if r["qualified"]]

    require(len(qualified) == 4,
            "DUU-3 count mismatch")

    require(all(r["delta"] > 0 for r in qualified),
            "DUU-3 improvement mismatch")

    require(
        {r["signal"] for r in qualified} == {
            "2026-06-10 09:50:00",
            "2026-08-05 09:42:00",
            "2026-08-24 09:48:00",
            "2026-10-09 09:42:00"
        },
        "Historical case identity mismatch"
    )

    print("\nTOTAL CANDIDATES:", len(all_rows))

    for key in ("base", "uuu", "hlc", "selective", "delta"):
        print(key.upper(),
              round(sum(r[key] for r in all_rows), 6))

    print("\nHISTORICAL PARITY PASS")
    print("PROSPECTIVE VALIDATION NOT RUN")
    print("RESEARCH ONLY — NO ORDERS")

if __name__ == "__main__":
    main()
