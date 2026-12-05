"""
AIMn EXP40CL4 — Ten-minute landmark replay.

STEP 743A.5
Historical research only.
No production signals or orders.
"""

from collections import Counter
from pathlib import Path
import hashlib

import aimn_exp40cl4_warning_replay as w


WARNING_SHA = (
    "e2a37fb992e2e8da9169d2d8650d025a"
    "ff27a81bc94b8079b0caf78aca891ee5"
)


def verify_dependencies():
    assert hashlib.sha256(
        Path(w.__file__).read_bytes()
    ).hexdigest() == WARNING_SHA

    w.verify_dependencies()


def close_direction(previous, current):
    if current > previous:
        return "U"
    if current < previous:
        return "D"
    return "F"


def observe_landmarks(rows, warnings):
    """
    Observe two additional completed candles.

    No retrospective warning outcomes are consumed.
    """
    records = []

    for warning in warnings:
        record = dict(warning)

        i = warning["warning_index"]
        session = warning["session"]
        peak = warning["frozen_peak"]

        status = "PENDING"
        fingerprint = None
        landmark_index = None
        landmark_time = None
        landmark_close = None
        local_recovery = False
        observed = 0

        for j in (i+1, i+2):

            if j >= len(rows):
                if rows[-1]["session_bar"] == 77:
                    status = "CENSORED"
                break

            row = rows[j]

            if row["session"] != session:
                status = "CENSORED"
                break

            observed += 1

            if (
                row["scale_100_direction"] == "SHORT"
                or row["close"] > peak
            ):
                status = "ALREADY_RESOLVED"
                break

            if row["scale_025_direction"] == "LONG":
                local_recovery = True

            if j == i+2:
                status = "DEVELOPING"

                fingerprint = (
                    close_direction(
                        rows[i]["close"],
                        rows[i+1]["close"]
                    )
                    + close_direction(
                        rows[i+1]["close"],
                        rows[i+2]["close"]
                    )
                )

                landmark_index = j
                landmark_time = row["available_time"]
                landmark_close = row["close"]

        record.update({
            "landmark_status": status,
            "additional_candles": observed,
            "fingerprint": fingerprint,
            "landmark_index": landmark_index,
            "landmark_time": landmark_time,
            "landmark_close": landmark_close,
            "local_recovery": local_recovery,
        })

        records.append(record)

    return records


def evaluate_landmarks(landmarks, resolved):
    """
    Attach retrospective outcomes for research.

    Recognition must remain independent of this step.
    """
    outcomes = {
        r["warning_id"]: r
        for r in resolved
    }

    evaluated = []

    for landmark in landmarks:
        record = dict(landmark)

        outcome = outcomes[
            landmark["warning_id"]
        ]

        record.update({
            "outcome": outcome["outcome"],
            "terminal_index": outcome["terminal_index"],
            "terminal_time": outcome["terminal_time"],
            "terminal_close": outcome["terminal_close"],
        })

        evaluated.append(record)

    return evaluated


def main():
    verify_dependencies()

    rows = w.load_discovery_observations()
    warnings = w.recognize_warnings(rows)

    landmarks = observe_landmarks(rows, warnings)

    resolved = w.resolve_warnings(rows, warnings)

    evaluated = evaluate_landmarks(
        landmarks, resolved
    )

    status = Counter(
        r["landmark_status"]
        for r in landmarks
    )

    expected_status = {
        "DEVELOPING": 116,
        "ALREADY_RESOLVED": 14,
        "CENSORED": 8,
    }

    assert status == expected_status

    counts = Counter(
        (r["fingerprint"], r["outcome"])
        for r in evaluated
        if r["landmark_status"] == "DEVELOPING"
    )

    expected = {
        ("DD", "BROAD_REVERSAL"): 14,
        ("DD", "PEAK_RECLAIMED"): 1,
        ("DD", "UNRESOLVED"): 2,
        ("DU", "BROAD_REVERSAL"): 16,
        ("DU", "PEAK_RECLAIMED"): 21,
        ("DU", "UNRESOLVED"): 6,
        ("UD", "BROAD_REVERSAL"): 7,
        ("UD", "PEAK_RECLAIMED"): 19,
        ("UD", "UNRESOLVED"): 3,
        ("UU", "BROAD_REVERSAL"): 3,
        ("UU", "PEAK_RECLAIMED"): 19,
        ("UU", "UNRESOLVED"): 5,
    }

    assert counts == expected

    recovery = Counter(
        (r["local_recovery"], r["outcome"])
        for r in evaluated
        if r["landmark_status"] == "DEVELOPING"
    )

    assert recovery == {
        (False, "BROAD_REVERSAL"): 39,
        (False, "PEAK_RECLAIMED"): 44,
        (False, "UNRESOLVED"): 15,
        (True, "BROAD_REVERSAL"): 1,
        (True, "PEAK_RECLAIMED"): 16,
        (True, "UNRESOLVED"): 1,
    }

    assert len(landmarks) == 138
    assert len(evaluated) == 138

    assert all(
        "outcome" not in r
        for r in landmarks
    )

    print("EXP40CL4 TEN-MINUTE LANDMARK REPLAY")

    print("\nLANDMARK STATUS:")
    for key in sorted(status):
        print(key, status[key])

    print("\nFINGERPRINT OUTCOMES:")
    for key in sorted(counts):
        print(key[0], key[1], counts[key])

    print("\nLOCAL RECOVERY OUTCOMES:")
    for key in sorted(recovery):
        print(key[0], key[1], recovery[key])

    print("\nHistorical landmark parity: PASS")
    print("Fingerprint parity: PASS")
    print("Recovery memory parity: PASS")
    print("Recognition/outcome separation: PASS")
    print("Population accounting: PASS")
    print("Prospective data accessed: NONE")


if __name__ == "__main__":
    main()
