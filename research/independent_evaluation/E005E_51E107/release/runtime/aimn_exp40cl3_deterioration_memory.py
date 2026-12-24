"""EXP40CL3 - Persistent deterioration episodes.

Research only. No predictive classification or orders.
"""

from collections import Counter
from hashlib import sha256
from pathlib import Path

import aimn_exp40cl1_continuous_market_memory as cl1
import aimn_exp40cl2_structural_memory as cl2
import aimn_exp40cl3_trajectory_memory as cl3
import aimn_exp40cl3_trajectory_hierarchy as h

EXPECTED_H = (
    "7dcef87bc054181b119b9f6b26200a367"
    "18100f3d0d08cd0cdebce84e4561988"
)


def verify_dependencies():
    actual = sha256(
        Path(h.__file__).read_bytes()
    ).hexdigest()

    if actual != EXPECTED_H:
        raise RuntimeError("Hierarchy fingerprint mismatch")

    h.verify_dependencies()


def observe(rows):
    observations = []
    episodes = []
    active = None
    serial = 0
    previous = None

    def finish(outcome, now):
        nonlocal active

        record = dict(active)
        record["outcome"] = outcome
        record["resolution_time"] = now

        episodes.append(record)
        active = None

    for r in rows:
        out = dict(r)
        now = r["available_time"]
        price = r["close"]
        state = "INACTIVE"
        snapshot = None

        if r["new_session"]:

            if active is not None:
                finish(
                    "UNRESOLVED",
                    previous["available_time"]
                )

            previous = None

        if active is not None:

            active["observations"] += 1

            active["lowest_close"] = min(
                active["lowest_close"], price
            )

            active["highest_close"] = max(
                active["highest_close"], price
            )

            active["max_middle_drawdown"] = max(
                active["max_middle_drawdown"],
                r["scale_050_opposing_pct"]
            ) if r["scale_050_direction"] == "LONG" else (
                active["max_middle_drawdown"]
            )

            recovered = (
                r["scale_025_direction"] == "LONG"
            )

            escalated = (
                r["scale_050_direction"] == "SHORT"
            )

            if recovered and escalated:
                state = "SIMULTANEOUS"

            elif recovered:
                state = "LOCAL_RECOVERY"

            elif escalated:
                state = "BROADER_ESCALATION"

            else:
                state = "DETERIORATING"

            snapshot = dict(active)

            if state != "DETERIORATING":
                finish(state, now)

        elif (
            previous is not None
            and previous["scale_025_direction"] == "LONG"
            and r["scale_025_direction"] == "SHORT"
            and r["scale_050_direction"] == "LONG"
            and r["scale_100_direction"] == "LONG"
        ):

            serial += 1

            active = {
                "episode_id": serial,
                "session": r["session"],
                "start_time": now,
                "start_price": price,
                "middle_identity":
                    r["scale_050_identity"],
                "broad_identity":
                    r["scale_100_identity"],
                "lowest_close": price,
                "highest_close": price,
                "initial_middle_drawdown":
                    r["scale_050_opposing_pct"],
                "max_middle_drawdown":
                    r["scale_050_opposing_pct"],
                "observations": 1,
            }

            state = "WARNING_STARTED"
            snapshot = dict(active)

        out["deterioration_state"] = state

        out["deterioration_episode_id"] = (
            snapshot["episode_id"]
            if snapshot else None
        )

        out["deterioration_memory"] = snapshot

        observations.append(out)
        previous = r

    # Do not retrospectively modify observations.
    # An open episode remains pending at the input boundary.

    return observations, episodes, active


def main():
    verify_dependencies()

    local, refs = cl3.observe(
        cl2.observe(cl1.observe(cl1.load_source()))
    )

    rows, events = h.observe(local)

    observations, episodes, pending = observe(rows)

    counts = Counter(
        e["outcome"] for e in episodes
    )

    if pending is not None:
        counts["UNRESOLVED"] += 1

    started = sum(
        r["deterioration_state"] == "WARNING_STARTED"
        for r in observations
    )

    assert len(observations) == 4680
    assert started == 117

    assert counts == {
        "LOCAL_RECOVERY": 62,
        "BROADER_ESCALATION": 50,
        "UNRESOLVED": 5,
    }

    print("EXP40CL3 PERSISTENT DETERIORATION MEMORY")
    print("Observations:", len(observations))
    print("Episodes started:", started)
    print("Episode outcomes:", dict(counts))
    print("Pending at input boundary:", pending is not None)
    print("Historical episode parity: PASS")
    print("Trading signals: 0")
    print("Research only. No result files written.")


if __name__ == "__main__":
    main()
