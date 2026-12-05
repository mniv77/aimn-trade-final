"""
AIMn EXP40CL4 — Reproducible warning replay.

STEP 743A.2
Historical research only.
No production signals, orders or AI training.
"""

from collections import Counter
from pathlib import Path
import hashlib

import aimn_exp40cl1_continuous_market_memory as cl1
import aimn_exp40cl2_structural_memory as cl2
import aimn_exp40cl3_trajectory_memory as cl3
import aimn_exp40cl3_trajectory_hierarchy as h
import aimn_exp40cl3_deterioration_memory as d


DEPENDENCY_SHA = (
    "8cfe0aa289e6d2de7bcd1328a65c1cce7"
    "2f4982b255b14a929130daf48ff9708"
)

CHECKPOINT_SHA = (
    "89998a587e5049f1a9f80065cc7321736"
    "e1831cef625e8c18e1066389280e97d"
)


def verify_dependencies():
    p = Path(d.__file__)

    assert hashlib.sha256(
        p.read_bytes()
    ).hexdigest() == DEPENDENCY_SHA

    d.verify_dependencies()

    checkpoint = Path(
        "doc/strategy/"
        "AIMn_EXP40CL4_RECOGNITION_TIMING_CHECKPOINT.md"
    )

    assert hashlib.sha256(
        checkpoint.read_bytes()
    ).hexdigest() == CHECKPOINT_SHA


def state(row):
    return tuple(
        row[f"scale_{scale}_direction"]
        for scale in ("025", "050", "100")
    )


def load_discovery_observations():
    verify_dependencies()

    base = cl1.observe(cl1.load_source())
    structural = cl2.observe(base)
    local, references = cl3.observe(structural)
    hierarchy, events = h.observe(local)
    observations, episodes, pending = d.observe(hierarchy)

    assert len(observations) == 4680

    return observations


def recognize_warnings(rows):
    """
    Recognition uses only current and previous
    completed observations.

    No future outcomes are included.
    """
    warnings = []

    for i, row in enumerate(rows):

        gradual = (
            row["deterioration_state"]
            == "WARNING_STARTED"
        )

        rapid = (
            i > 0
            and rows[i-1]["session"] == row["session"]
            and state(rows[i-1]) ==
                ("LONG", "LONG", "LONG")
            and state(row) ==
                ("SHORT", "SHORT", "LONG")
        )

        assert not (gradual and rapid)

        if not (gradual or rapid):
            continue

        assert row["scale_100_direction"] == "LONG"

        warning = {
            "warning_id": len(warnings) + 1,
            "warning_type": (
                "GRADUAL" if gradual else "RAPID"
            ),
            "session": row["session"],
            "warning_index": i,
            "candle_time": row["candle_time"],
            "recognition_time": row["available_time"],
            "warning_close": row["close"],
            "broad_identity": row["scale_100_identity"],
            "frozen_peak": row["scale_100_extreme"],
        }

        assert warning["broad_identity"] is not None
        assert warning["frozen_peak"] >= row["close"]

        warnings.append(warning)

    return warnings


def resolve_warnings(rows, warnings):
    """
    Retrospective outcome evaluation.

    Outcomes must never be used as recognition inputs.
    """
    resolved = []

    for warning in warnings:
        record = dict(warning)

        i = warning["warning_index"]
        peak = warning["frozen_peak"]
        session = warning["session"]

        terminal_index = None
        terminal_time = None
        terminal_close = None

        last_index = i
        outcome = "PENDING"

        for j in range(i + 1, len(rows)):
            row = rows[j]

            if row["session"] != session:
                outcome = "UNRESOLVED"
                break

            last_index = j

            if row["scale_100_direction"] == "SHORT":
                outcome = "BROAD_REVERSAL"

            elif row["close"] > peak:
                outcome = "PEAK_RECLAIMED"

            else:
                continue

            terminal_index = j
            terminal_time = row["available_time"]
            terminal_close = row["close"]
            break

        if (
            outcome == "PENDING"
            and rows[last_index]["session_bar"] == 77
        ):
            outcome = "UNRESOLVED"

        record.update({
            "outcome": outcome,
            "terminal_index": terminal_index,
            "terminal_time": terminal_time,
            "terminal_close": terminal_close,
            "last_observed_index": last_index,
            "last_observed_time": (
                rows[last_index]["available_time"]
            ),
        })

        resolved.append(record)

    return resolved


def main():
    rows = load_discovery_observations()

    warnings = recognize_warnings(rows)
    resolved = resolve_warnings(rows, warnings)

    counts = Counter(
        (r["warning_type"], r["outcome"])
        for r in resolved
    )

    expected = {
        ("GRADUAL", "BROAD_REVERSAL"): 35,
        ("GRADUAL", "PEAK_RECLAIMED"): 62,
        ("GRADUAL", "UNRESOLVED"): 20,
        ("RAPID", "BROAD_REVERSAL"): 8,
        ("RAPID", "PEAK_RECLAIMED"): 9,
        ("RAPID", "UNRESOLVED"): 4,
    }

    print("EXP40CL4 REPRODUCIBLE WARNING REPLAY")
    print("Observations:", len(rows))
    print("Warnings:", len(warnings))

    for key in sorted(counts):
        print(key[0], key[1], counts[key])

    assert len(warnings) == 138
    assert len(resolved) == 138
    assert counts == expected

    assert all(
        "outcome" not in w
        for w in warnings
    )

    print("Historical population parity: PASS")
    print("Recognition/outcome separation: PASS")
    print("Production signals: NONE")
    print("Prospective data accessed: NONE")


if __name__ == "__main__":
    main()
