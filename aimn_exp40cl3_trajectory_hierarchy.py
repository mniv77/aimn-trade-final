"""EXP40CL3 - Experimental trajectory hierarchy.

Fixed descriptive scales. Research only.
No trading signals, orders or production changes.
"""

from collections import Counter
from hashlib import sha256
from pathlib import Path

import aimn_exp40cl1_continuous_market_memory as cl1
import aimn_exp40cl2_structural_memory as cl2
import aimn_exp40cl3_trajectory_memory as cl3

EXPECTED_CL3 = (
    "ed14e6a5bf55b335740158ef7676ca163"
    "1f10e76293466a9331d4fec5512a952"
)

SCALES = (0.25, 0.50, 1.00)


def verify_dependencies():
    actual = sha256(
        Path(cl3.__file__).read_bytes()
    ).hexdigest()

    if actual != EXPECTED_CL3:
        raise RuntimeError("CL3 fingerprint mismatch")

    cl3.verify_dependencies()


def observe(rows):
    observations = []
    events = []
    memory = {}
    serial = {scale: 0 for scale in SCALES}

    for r in rows:
        out = dict(r)
        price = r["close"]
        now = r["available_time"]

        for scale in SCALES:
            prefix = f"scale_{int(scale*100):03d}_"

            if r["new_session"] or scale not in memory:
                memory[scale] = {
                    "direction": "UNKNOWN",
                    "identity": None,
                    "origin": None,
                    "origin_time": None,
                    "extreme": None,
                    "extreme_time": None,
                    "high": price,
                    "high_time": now,
                    "low": price,
                    "low_time": now,
                    "recognized_at": None,
                }

            m = memory[scale]
            old = m["direction"]
            new = old
            origin = None
            origin_time = None

            if old == "UNKNOWN":

                if price > m["high"]:
                    m["high"] = price
                    m["high_time"] = now

                if price < m["low"]:
                    m["low"] = price
                    m["low_time"] = now

                rise = 100 * (price/m["low"] - 1)
                fall = 100 * (1 - price/m["high"])

                if rise >= scale:
                    new = "LONG"
                    origin = m["low"]
                    origin_time = m["low_time"]

                elif fall >= scale:
                    new = "SHORT"
                    origin = m["high"]
                    origin_time = m["high_time"]

            elif old == "LONG":

                if price > m["extreme"]:
                    m["extreme"] = price
                    m["extreme_time"] = now

                fall = 100 * (1 - price/m["extreme"])

                if fall >= scale:
                    new = "SHORT"
                    origin = m["extreme"]
                    origin_time = m["extreme_time"]

            elif old == "SHORT":

                if price < m["extreme"]:
                    m["extreme"] = price
                    m["extreme_time"] = now

                rise = 100 * (price/m["extreme"] - 1)

                if rise >= scale:
                    new = "LONG"
                    origin = m["extreme"]
                    origin_time = m["extreme_time"]

            changed = new != old

            if changed:
                previous_identity = m["identity"]
                serial[scale] += 1

                identity = (
                    f"{int(scale*100):03d}-"
                    f"{serial[scale]:05d}"
                )

                m.update({
                    "direction": new,
                    "identity": identity,
                    "origin": origin,
                    "origin_time": origin_time,
                    "extreme": price,
                    "extreme_time": now,
                    "recognized_at": now,
                })

                events.append({
                    "scale_pct": scale,
                    "session": r["session"],
                    "previous_direction": old,
                    "direction": new,
                    "previous_identity": previous_identity,
                    "identity": identity,
                    "origin_price": origin,
                    "origin_time": origin_time,
                    "recognition_price": price,
                    "recognition_time": now,
                    "recognition_index": r["candle_index"],
                })

            opposing = None

            if new == "LONG":
                opposing = 100 * (1-price/m["extreme"])

            elif new == "SHORT":
                opposing = 100 * (price/m["extreme"]-1)

            for field in (
                "direction",
                "identity",
                "origin",
                "origin_time",
                "extreme",
                "extreme_time",
                "recognized_at",
            ):
                out[prefix + field] = m[field]

            out[prefix + "changed"] = changed
            out[prefix + "opposing_pct"] = opposing

        out["major_trajectory"] = "UNKNOWN"
        out["trajectory_id"] = None

        observations.append(out)

    return observations, events


def main():
    verify_dependencies()

    base = cl1.observe(cl1.load_source())
    local, references = cl3.observe(cl2.observe(base))
    observations, events = observe(local)

    assert len(observations) == 4680
    assert len(references) == 2258

    print("EXP40CL3 EXPERIMENTAL TRAJECTORY HIERARCHY")
    print("Observations:", len(observations))
    print("Preserved local references:", len(references))

    for scale in SCALES:
        prefix = f"scale_{int(scale*100):03d}_"

        states = Counter(
            r[prefix + "direction"]
            for r in observations
        )

        transitions = Counter(
            e["previous_direction"] + "_TO_" + e["direction"]
            for e in events
            if e["scale_pct"] == scale
        )

        assert sum(states.values()) == 4680

        print("\nScale:", scale, "%")
        print("Observations:", dict(states))
        print("Transitions:", dict(transitions))

    print("\nObservation accounting: PASS")
    print("Major trajectory: UNKNOWN")
    print("Trading signals: 0")
    print("Research only. No result files written.")


if __name__ == "__main__":
    main()
