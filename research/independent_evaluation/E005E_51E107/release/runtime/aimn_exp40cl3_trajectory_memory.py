"""EXP40CL3 - Persistent structural memory.

Research only. No trading signals or orders.
Local structure is not major trajectory identity.
"""

from hashlib import sha256
from pathlib import Path
from collections import Counter

import aimn_exp40cl1_continuous_market_memory as cl1
import aimn_exp40cl2_structural_memory as cl2

EXPECTED_CL2 = (
    "5264d0e8b216b2cfb278e6aa47018f5c6"
    "46c521c0d17aa81d6dcc3aecc84530e"
)


def verify_dependencies():
    actual = sha256(
        Path(cl2.__file__).read_bytes()
    ).hexdigest()

    if actual != EXPECTED_CL2:
        raise RuntimeError("CL2 fingerprint mismatch")

    cl2.verify_dependency()


def observe(rows):
    observations = []
    references = []

    peaks = []
    troughs = []
    previous = None
    last_state = "UNKNOWN"

    for r in rows:
        out = dict(r)
        event = None

        if r["new_session"]:
            peaks = []
            troughs = []
            previous = None
            last_state = "UNKNOWN"

        direction = r["c_direction"]

        if direction is None:
            previous = None

        else:
            if previous is not None:
                old = previous["c_direction"]

                if old != direction:
                    kind = (
                        "PEAK" if old == "UP"
                        else "TROUGH"
                    )

                    event = {
                        "reference_id": len(references) + 1,
                        "session": r["session"],
                        "kind": kind,
                        "price": previous["c_end"],
                        "extreme_time": previous["c_end_time"],
                        "recognition_time": r["available_time"],
                        "recognition_index": r["candle_index"],
                    }

                    references.append(event)

                    target = (
                        peaks if kind == "PEAK"
                        else troughs
                    )

                    target.append(event)

            previous = r

        state = "UNKNOWN"

        if len(peaks) >= 2 and len(troughs) >= 2:
            h = peaks[-1]["price"] - peaks[-2]["price"]
            l = troughs[-1]["price"] - troughs[-2]["price"]

            if h > 0 and l > 0:
                state = "UP"
            elif h < 0 and l < 0:
                state = "DOWN"
            else:
                state = "MIXED"

        out["local_structure"] = state
        out["previous_local_structure"] = last_state

        out["structure_changed"] = state != last_state

        out["session_peak_count"] = len(peaks)
        out["session_trough_count"] = len(troughs)

        out["reference_event_id"] = (
            event["reference_id"] if event else None
        )

        for name, collection in (
            ("peak", peaks),
            ("trough", troughs),
        ):
            for position, offset in (
                ("latest", 1),
                ("prior", 2),
            ):
                ref = (
                    collection[-offset]
                    if len(collection) >= offset
                    else None
                )

                prefix = position + "_" + name

                for field in (
                    "reference_id",
                    "price",
                    "extreme_time",
                    "recognition_time",
                ):
                    out[prefix + "_" + field] = (
                        ref[field] if ref else None
                    )

        out["below_latest_trough"] = (
            r["close"] < troughs[-1]["price"]
            if troughs else None
        )

        out["above_latest_peak"] = (
            r["close"] > peaks[-1]["price"]
            if peaks else None
        )

        out["major_trajectory"] = "UNKNOWN"
        out["trajectory_id"] = None

        observations.append(out)
        last_state = state

    return observations, references


def main():
    verify_dependencies()

    rows = cl2.observe(
        cl1.observe(cl1.load_source())
    )

    observations, references = observe(rows)

    states = Counter(
        r["local_structure"]
        for r in observations
    )

    kinds = Counter(
        r["kind"] for r in references
    )

    assert len(observations) == 4680
    assert len(references) == 2258

    assert kinds == {
        "PEAK": 1130,
        "TROUGH": 1128,
    }

    assert states == {
        "UNKNOWN": 537,
        "UP": 1406,
        "DOWN": 1330,
        "MIXED": 1407,
    }

    print("EXP40CL3 PERSISTENT STRUCTURAL MEMORY")
    print("Observations:", len(observations))
    print("References:", len(references))
    print("Reference kinds:", dict(kinds))
    print("Local structure:", dict(states))
    print("Historical parity: PASS")
    print("Major trajectory: UNKNOWN")
    print("Trading signals: 0")
    print("Research only. No result files written.")


if __name__ == "__main__":
    main()
