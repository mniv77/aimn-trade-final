
"""AIMn EXP40CL4 economic replay. Research only."""

from collections import Counter
from statistics import median
from pathlib import Path
import hashlib

import aimn_exp40cl4_warning_replay as w
import aimn_exp40cl4_landmark_replay as lm

LANDMARK_SHA = (
    "2c04e599269129622d787f7893c1e9e45"
    "b66eed2e2db05179542558bbe83914d"
)

FEE_PCT = 0.20


def verify_dependencies():
    assert hashlib.sha256(
        Path(lm.__file__).read_bytes()
    ).hexdigest() == LANDMARK_SHA
    lm.verify_dependencies()


def short_net(entry, exit_price):
    return 100 * (1 - exit_price / entry) - FEE_PCT


def recognize_entries(rows, landmarks):
    entries = []

    for landmark in landmarks:
        if landmark["landmark_status"] != "DEVELOPING":
            continue
        if landmark["fingerprint"] != "DD":
            continue

        assert "outcome" not in landmark
        j = landmark["landmark_index"]

        entries.append({
            "entry_id": len(entries) + 1,
            "warning_id": landmark["warning_id"],
            "warning_type": landmark["warning_type"],
            "session": landmark["session"],
            "broad_identity": landmark["broad_identity"],
            "frozen_peak": landmark["frozen_peak"],
            "recognition_index": j,
            "recognition_time": rows[j]["available_time"],
            "scheduled_entry_index": j + 1,
        })

    return entries


def replay_entries(rows, entries):
    results = []

    for signal in entries:
        record = dict(signal)
        k = signal["scheduled_entry_index"]
        session = signal["session"]
        peak = signal["frozen_peak"]

        record["execution_status"] = "PENDING"

        if k >= len(rows):
            if rows[k-1]["session_bar"] == 77:
                record["execution_status"] = "CENSORED"
            results.append(record)
            continue

        if rows[k]["session"] != session:
            record["execution_status"] = "CENSORED"
            results.append(record)
            continue

        entry = rows[k]["open"]
        covered = False
        first_coverage_index = None
        recovery_index = None
        covered_at_recovery = None
        terminal_index = None
        terminal_reason = None
        best_close_net = float("-inf")
        last = k

        for j in range(k, len(rows)):
            row = rows[j]

            if row["session"] != session:
                break

            last = j
            net = short_net(entry, row["close"])
            best_close_net = max(best_close_net, net)

            if net > 0 and not covered:
                covered = True
                first_coverage_index = j

            if row["scale_100_direction"] == "SHORT":
                terminal_index = j
                terminal_reason = "BROAD_REVERSAL"
                break

            if row["close"] > peak:
                terminal_index = j
                terminal_reason = "PEAK_RECLAIMED"
                break

            if (
                recovery_index is None
                and row["scale_025_direction"] == "LONG"
            ):
                recovery_index = j
                covered_at_recovery = covered

        record.update({
            "entry_index": k,
            "entry_time": rows[k]["candle_time"],
            "entry_price": entry,
            "first_coverage_index": first_coverage_index,
            "recovery_index": recovery_index,
            "covered_at_recovery": covered_at_recovery,
            "best_close_net": best_close_net,
            "terminal_index": terminal_index,
            "terminal_reason": terminal_reason,
        })

        session_complete = rows[last]["session_bar"] == 77

        if terminal_index is not None:
            q = terminal_index + 1

            if q < len(rows) and rows[q]["session"] == session:
                exit_index = q
                exit_price = rows[q]["open"]
                exit_mode = "NEXT_OPEN"

            elif session_complete:
                exit_index = last
                exit_price = rows[last]["close"]
                exit_mode = "SESSION_CLOSE"

            else:
                results.append(record)
                continue

        elif session_complete:
            exit_index = last
            exit_price = rows[last]["close"]
            exit_mode = "SESSION_CLOSE"
            terminal_reason = "UNRESOLVED"

        else:
            results.append(record)
            continue

        p0 = short_net(entry, exit_price)
        p1 = p0
        p2 = p0

        p1_exit_index = exit_index
        p2_exit_index = exit_index
        p1_changed = False
        p2_changed = False

        if recovery_index is not None:
            q = recovery_index + 1

            if q < len(rows) and rows[q]["session"] == session:
                alternative = short_net(entry, rows[q]["open"])
                p1 = alternative
                p1_exit_index = q
                p1_changed = True

                if not covered_at_recovery:
                    p2 = alternative
                    p2_exit_index = q
                    p2_changed = True

        record.update({
            "execution_status": "COMPLETED",
            "terminal_reason": terminal_reason,
            "p0_exit_index": exit_index,
            "p0_exit_price": exit_price,
            "p0_exit_mode": exit_mode,
            "p1_exit_index": p1_exit_index,
            "p2_exit_index": p2_exit_index,
            "p0_net": p0,
            "p1_net": p1,
            "p2_net": p2,
            "p1_changed": p1_changed,
            "p2_changed": p2_changed,
        })

        results.append(record)

    return results


def main():
    verify_dependencies()

    rows = w.load_discovery_observations()
    warnings = w.recognize_warnings(rows)
    landmarks = lm.observe_landmarks(rows, warnings)
    entries = recognize_entries(rows, landmarks)
    results = replay_entries(rows, entries)

    assert len(entries) == 17
    assert len(results) == 17

    assert all(
        r["execution_status"] == "COMPLETED"
        for r in results
    )

    assert sum(r["p1_changed"] for r in results) == 7
    assert sum(r["p2_changed"] for r in results) == 3

    expected = {
        "p0": (13, 4, 1.610973),
        "p1": (10, 7, -0.133628),
        "p2": (13, 4, 2.064719),
    }

    print("EXP40CL4 REPRODUCIBLE ECONOMIC REPLAY")

    for r in results:
        print(
            r["session"],
            r["entry_time"],
            "P0=", round(r["p0_net"], 6),
            "P1=", round(r["p1_net"], 6),
            "P2=", round(r["p2_net"], 6),
        )

    for policy in ("p0", "p1", "p2"):
        values = [r[policy+"_net"] for r in results]

        wins = sum(v > 0 for v in values)
        losses = sum(v < 0 for v in values)
        total = sum(values)

        ew, el, et = expected[policy]

        assert wins == ew
        assert losses == el
        assert abs(total-et) < 0.00001

        print()
        print("POLICY:", policy.upper())
        print("Cases:", len(values))
        print("Winners:", wins)
        print("Losers:", losses)
        print("Aggregate net:", round(total, 6))
        print("Median net:", round(median(values), 6))
        print("Worst net:", round(min(values), 6))

        for cost in (0.02, 0.05, 0.10):
            print(
                "Extra cost:", cost,
                "Adjusted net:",
                round(total-cost*len(values), 6)
            )

    modes = Counter(r["p0_exit_mode"] for r in results)

    assert modes == {
        "NEXT_OPEN": 14,
        "SESSION_CLOSE": 3,
    }

    print()
    print("Historical economic parity: PASS")
    print("Entry population parity: PASS")
    print("Exit modification parity: PASS")
    print("Execution mode parity: PASS")
    print("Production signals: NONE")
    print("Prospective data accessed: NONE")


if __name__ == "__main__":
    main()
