#!/usr/bin/env python3
"""AIMn PRACTICAL-006C generalized research engine.

Historical research only.
No production changes or live orders.
"""

import aimn_exp40cl4_economic_replay as e

from collections import Counter
from engine.kiss_backtest import rsi_wilder

FEE = 0.20
STOP = 0.015
RSI_RESCUE = 80

POLICIES = ("V1", "V2-P", "V2-PM")


def observe_candles(candles):

    w = e.w

    base = w.cl1.observe(candles)
    structural = w.cl2.observe(base)

    local, references = w.cl3.observe(
        structural
    )

    hierarchy, events = w.h.observe(
        local
    )

    observations, episodes, pending = (
        w.d.observe(hierarchy)
    )

    assert len(observations) == len(candles)

    return observations


def recognize(rows):

    warnings = e.w.recognize_warnings(rows)

    landmarks = e.lm.observe_landmarks(
        rows, warnings
    )

    entries = e.recognize_entries(
        rows, landmarks
    )

    return warnings, landmarks, entries


def run_policy(mode, rows, entries):

    assert mode in POLICIES

    signals = {
        s["scheduled_entry_index"]: s
        for s in entries
    }

    assert len(signals) == len(entries)

    rsi = rsi_wilder([
        r["close"] for r in rows
    ])

    assert len(rsi) == len(rows)

    return replay_core(
        mode, rows, signals, rsi
    )




def net(entry, price):
    return 100 * (1-price/entry) - FEE

def make_position(rows, s, j, role, peak):

    return {
        "id": s["id"],
        "role": role,
        "session": rows[j]["session"],
        "index": j,
        "entry": rows[j]["open"],
        "peak": peak,
        "covered": False,
        "recovery_seen": False,
        "established": role == "REENTRY",
        "best": -FEE,
        "worst": -FEE
    }

def replay_core(mode, rows, signals, rsi):

    position = None
    pending = None
    watch = None
    queued = None

    trades = []
    audit = []
    skipped = Counter()
    reentered = set()

    def finish(p, j, price, reason):

        final_net = net(p["entry"], price)

        trades.append({
            "policy": mode,
            "id": p["id"],
            "role": p["role"],
            "session": p["session"],
            "entry_index": p["index"],
            "exit_index": j,
            "entry_time": rows[p["index"]]["candle_time"],
            "exit_time": rows[j]["candle_time"],
            "entry_price": p["entry"],
            "exit_price": price,
            "net": final_net,
            "reason": reason,
            "best": p["best"],
            "worst": p["worst"],
            "covered": p["covered"],
            "giveback": max(0, p["best"]-final_net)
        })

    def record_watch(w, j, reason):

        audit.append({
            "policy": mode,
            "id": w["id"],
            "session": w["session"],
            "exit_index": w["exit_index"],
            "observation_index": j,
            "observation_time": rows[j]["available_time"],
            "event": reason
        })

    for j, b in enumerate(rows):

        exited_now = False

        # Manage previously open position.

        if position is not None:

            assert position["session"] == b["session"]

            level = position["entry"]*(1+STOP)
            reason = None

            if b["open"] >= level:
                reason = "STOP_GAP"

            elif pending:
                reason = pending

            elif b["session_bar"] == 77:
                reason = "END_OF_DAY"

            if reason:

                old = position

                finish(old, j, b["open"], reason)

                position = None
                pending = None
                exited_now = True

                # Only profit-memory recovery exits
                # are eligible for reentry observation.

                if (
                    mode == "V2-PMR"
                    and old["role"] == "ORIGINAL"
                    and old["id"] not in reentered
                    and reason in (
                        "PROFIT_MEMORY_RECOVERY",
                        "PROFIT_MEMORY_RESCUE"
                    )
                    and b["session_bar"] < 77
                ):

                    watch = {
                        "id": old["id"],
                        "session": old["session"],
                        "exit_index": j,
                        "advances": 0
                    }

                    record_watch(
                        watch, j, "WATCH_STARTED"
                    )

        # Expire a watch at a session boundary.

        if (
            watch is not None
            and watch["session"] != b["session"]
        ):
            watch = None

        # Original entries retain priority.

        if j in signals:

            s = signals[j]

            if watch is not None:
                record_watch(
                    watch, j, "ORIGINAL_SIGNAL_PRIORITY"
                )
                watch = None

            queued = None

            if b["session"] != s["session"]:
                skipped["SESSION_CHANGED"] += 1

            elif b["session_bar"] >= 77:
                skipped["TOO_LATE"] += 1

            elif position is not None or exited_now:
                skipped["POSITION_CONFLICT"] += 1

            else:

                position = make_position(rows, 
                    {"id": s["entry_id"]},
                    j,
                    "ORIGINAL",
                    s["frozen_peak"]
                )

        # Execute scheduled reentry at next open.

        if queued is not None:

            assert queued["index"] == j

            if (
                position is None
                and not exited_now
                and b["session"] == queued["session"]
                and b["session_bar"] < 77
                and queued["id"] not in reentered
            ):

                position = make_position(rows, 
                    queued,
                    j,
                    "REENTRY",
                    queued["peak"]
                )

                reentered.add(queued["id"])

            queued = None

        # Manage active position.

        if position is not None:

            level = position["entry"]*(1+STOP)

            if b["high"] >= level:

                finish(
                    position, j, level, "STOP_LOSS"
                )

                position = None
                pending = None
                continue

            value = net(
                position["entry"], b["close"]
            )

            position["best"] = max(
                position["best"], value
            )

            position["worst"] = min(
                position["worst"], value
            )

            if value > 0:
                position["covered"] = True

            broad = b["scale_100_direction"]
            local = b["scale_025_direction"]

            if (
                rsi[j] is not None
                and rsi[j] > RSI_RESCUE
            ):
                pending = "RSI_EMERGENCY"
                continue

            if mode == "V1" and broad == "SHORT":
                pending = "CL4_BROAD_TERMINATION"
                continue

            was_established = position["established"]

            if mode != "V1" and broad == "SHORT":
                position["established"] = True

            if b["close"] > position["peak"]:
                pending = "STRUCTURAL_INVALIDATION"
                continue

            if (
                mode != "V1"
                and position["established"]
            ):

                if broad == "LONG":
                    pending = "MAJOR_SHORT_TO_LONG"
                    continue

                if was_established and local == "LONG":

                    if mode == "V2-P" and value > 0:
                        pending = "PROFIT_LOCAL_RECOVERY"

                    elif (
                        mode in ("V2-PM", "V2-PMR")
                        and position["covered"]
                    ):
                        pending = (
                            "PROFIT_MEMORY_RECOVERY"
                            if value > 0
                            else "PROFIT_MEMORY_RESCUE"
                        )

                continue

            if (
                not position["recovery_seen"]
                and local == "LONG"
            ):

                position["recovery_seen"] = True

                if not position["covered"]:
                    pending = "P2_RECOVERY_PROTECTION"

            continue

        # Flat-position structural observation.
        # No future candle prices are inspected.

        if watch is None:
            continue

        if b["session_bar"] >= 77:

            record_watch(watch, j, "SESSION_EXPIRED")
            watch = None
            continue

        if b["scale_100_direction"] == "LONG":

            record_watch(watch, j, "BROAD_LONG_CANCEL")
            watch = None
            continue

        # Both candles in each comparison must
        # occur after the exit open. The completed
        # exit candle can serve as the first reference.

        if j <= watch["exit_index"]:
            continue

        prev = rows[j-1]

        declining = (
            b["high"] < prev["high"]
            and b["close"] < prev["close"]
        )

        if declining:
            watch["advances"] += 1
        else:
            watch["advances"] = 0

        if (
            watch["advances"] >= 2
            and b["scale_025_direction"] == "SHORT"
            and b["scale_100_direction"] == "SHORT"
        ):

            # At least one candle remains before
            # the mandatory 15:55 liquidation.

            if b["session_bar"] >= 76:
                record_watch(
                    watch, j, "TOO_LATE_FOR_REENTRY"
                )
                watch = None
                continue

            # Fresh structural reference from
            # completed post-exit observations.

            fresh_peak = max(
                r["high"]
                for r in rows[
                    watch["exit_index"]:j+1
                ]
            )

            queued = {
                "id": watch["id"],
                "session": watch["session"],
                "index": j+1,
                "peak": fresh_peak
            }

            record_watch(
                watch, j, "REENTRY_RECOGNIZED"
            )

            watch = None

    assert position is None
    assert pending is None
    assert queued is None

    assert all(
        a["exit_index"] < b["entry_index"]
        for a, b in zip(trades, trades[1:])
    )

    originals = [
        t for t in trades if t["role"] == "ORIGINAL"
    ]

    reentries = [
        t for t in trades if t["role"] == "REENTRY"
    ]

    for index in signals:
        if index >= len(rows):
            skipped["DATA_ENDED"] += 1

    assert len(originals)+sum(skipped.values()) == len(signals)

    assert len(reentries) == len({
        t["id"] for t in reentries
    })

    original_map = {t["id"]: t for t in originals}

    for t in reentries:

        original = original_map[t["id"]]

        assert t["session"] == original["session"]

        assert (
            t["entry_index"] > original["exit_index"]
        )

    return trades, audit, skipped

def metrics(trades):

    values = [t["net"] for t in trades]

    wins = sum(v for v in values if v > 0)
    losses = -sum(v for v in values if v < 0)

    equity = peak = drawdown = 0.0

    for v in values:
        equity += v
        peak = max(peak, equity)
        drawdown = max(drawdown, peak-equity)

    return {
        "trades": len(values),
        "winners": sum(v > 0 for v in values),
        "losers": sum(v < 0 for v in values),
        "net_sum": round(sum(values), 6),
        "average_net": (
            round(sum(values)/len(values), 6)
            if values else None
        ),
        "profit_factor": (
            round(wins/losses, 6)
            if losses else None
        ),
        "worst_trade": (
            round(min(values), 6)
            if values else None
        ),
        "closed_trade_drawdown_pp":
            round(drawdown, 6),
        "exit_reasons": dict(Counter(
            t["reason"] for t in trades
        )),
        "extra_cost_sensitivity": {
            str(cost): round(
                sum(values)-cost*len(values), 6
            )
            for cost in (0.02, 0.05, 0.10)
        }
    }
