#!/usr/bin/env python3
"""EXP40CL2 - Causal three-leg structural memory.

Research only. No trading signals or production changes.
"""

import hashlib
import aimn_exp40cl1_continuous_market_memory as cl1

EXPECTED_CL1_SHA = (
    "893b6dc85eda8a7d498cc2b6dc3af5d567"
    "d0329c8c26158833a54ca2a2108f81"
)


def verify_dependency():
    from pathlib import Path

    actual = hashlib.sha256(
        Path(cl1.__file__).read_bytes()
    ).hexdigest()

    if actual != EXPECTED_CL1_SHA:
        raise RuntimeError("CL1 fingerprint mismatch")


def magnitude(leg):
    return abs(leg["end"] - leg["start"])


def velocity(leg):
    return magnitude(leg) / leg["bars"]


def observe(rows):
    history = []
    active = None
    last = None
    output = []

    for r in rows:
        close = r["close"]
        change = r["close_change_pct"]

        result = dict(r)

        result.update({
            "local_pattern": None,
            "memory_status": "INSUFFICIENT_HISTORY",
            "major_trajectory": "UNKNOWN",
            "trajectory_id": None,
            "local_erasure": None,
            "recovery_of_b_pct": None,
            "c_to_a_magnitude_ratio": None,
            "c_to_b_velocity_ratio": None,
            "a_extreme_reclaimed": None,
            "a_extreme_breached": None,
        })

        for label in ("a", "b", "c"):
            for field in (
                "direction", "start", "end",
                "bars", "magnitude", "magnitude_pct",
                "velocity", "start_time",
                "end_time", "available_time"
            ):
                result[label + "_" + field] = None

        if change is None or change == 0:
            history = []
            active = None
            last = r

            result["memory_status"] = (
                "SESSION_RESET"
                if change is None
                else "FLAT_INTERRUPTION"
            )

            output.append(result)
            continue

        direction = "UP" if change > 0 else "DOWN"

        if active is None or active["direction"] != direction:
            if active is not None:
                history.append(dict(active))
                history = history[-2:]

            active = {
                "direction": direction,
                "start": last["close"],
                "end": close,
                "bars": 0,
                "start_time": last["candle_time"],
                "end_time": r["candle_time"],
                "available_time": r["available_time"],
            }

        active["end"] = close
        active["bars"] += 1
        active["end_time"] = r["candle_time"]
        active["available_time"] = r["available_time"]

        last = r

        legs = {"c": active}

        if history:
            legs["b"] = history[-1]

        if len(history) == 2:
            legs["a"] = history[0]

        for label, leg in legs.items():
            for field, value in leg.items():
                result[label + "_" + field] = value

            result[label + "_magnitude"] = magnitude(leg)

            result[label + "_magnitude_pct"] = (
                100 * magnitude(leg) / leg["start"]
            )

            result[label + "_velocity"] = velocity(leg)

        if len(history) == 2:
            a, b = history
            c = active

            result["memory_status"] = "THREE_LEGS_AVAILABLE"

            result["local_pattern"] = "-".join(
                leg["direction"] for leg in (a, b, c)
            )

            result["recovery_of_b_pct"] = (
                100 * magnitude(c) / magnitude(b)
            )

            result["c_to_a_magnitude_ratio"] = (
                magnitude(c) / magnitude(a)
            )

            result["c_to_b_velocity_ratio"] = (
                velocity(c) / velocity(b)
            )

            if direction == "UP":
                reclaimed = close >= a["end"]
                breached = close > a["end"]
            else:
                reclaimed = close <= a["end"]
                breached = close < a["end"]

            result["local_erasure"] = reclaimed
            result["a_extreme_reclaimed"] = reclaimed
            result["a_extreme_breached"] = breached

        output.append(result)

    return output


if __name__ == "__main__":
    from collections import Counter

    verify_dependency()

    rows = observe(cl1.observe(cl1.load_source()))

    print("EXP40CL2 STRUCTURAL MEMORY")
    print("Observations:", len(rows))

    for key, value in sorted(
        Counter(r["memory_status"] for r in rows).items()
    ):
        print(key, value)

    for key, value in sorted(
        Counter(
            r["local_pattern"] for r in rows
            if r["local_pattern"] is not None
        ).items()
    ):
        print(key, value)

    print("Major trajectory classifications: UNKNOWN")
    print("Trading signals: 0")
    print("Research only.")
