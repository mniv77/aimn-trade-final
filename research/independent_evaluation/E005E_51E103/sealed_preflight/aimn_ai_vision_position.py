"""AIMn independent active-position intelligence.

VERSION E005E.5.1D.5B.1

Historically reconstructed in:
ACADEMY-E005E.5.1D.5A
ACADEMY-E005E.5.1D.5A.1

Research only.
No broker connectivity.
No production integration.
No live orders.

Features use only completed observations available
at the specified decision time.

No eventual exit time or retrospective economic
target is required.

Directional efficiency is None when the price
path is zero.

Structural damage distances use entry price
as their denominator.

Opposing directions count LONG only.

Major SHORT recognition is remembered from
completed observations after entry.

Historical evidence did not distinguish some
rounding and structural memory alternatives.

The caller is responsible for confirming that
the position is still active and eligible for
a discretionary decision.
"""

import math

import aimn_ai_vision_market as market
import aimn_ai_vision_execution as execution

VERSION = "E005E.5.1D.5B.1"

FEATURES = (
    "decision_time",
    "minutes_in_trade",
    "entry_price",
    "completed_close",
    "economic_phase",
    "close_net_pct",
    "short_progress_pct",
    "latest_favorable_step_pp",
    "last_two_steps_pp",
    "last_three_steps_pp",
    "recent_step_trajectory_pp",
    "consecutive_adverse_steps",
    "consecutive_favorable_steps",
    "total_adverse_steps",
    "total_favorable_steps",
    "directional_efficiency",
    "best_completed_close_net",
    "worst_completed_close_net",
    "previous_best_close_net",
    "giveback_from_best_close_pp",
    "previously_profitable",
    "major_short_established",
    "entry_structural_state",
    "structural_state",
    "previous_structural_state",
    "local_direction",
    "middle_direction",
    "major_direction",
    "opposing_scale_count",
    "local_damage",
    "middle_damage",
    "major_damage"
)

PHASES = (
    "NOT_YET_PROFITABLE",
    "CURRENTLY_PROFITABLE",
    "PREVIOUS_PROFIT_LOST"
)


def directional_efficiency(steps):

    path = sum(
        abs(v) for v in steps
    )

    return (
        sum(steps)/path
        if path else None
    )


def streak(values,favorable):

    count = 0

    for value in reversed(values):

        if favorable:

            matched = value > 0

        else:

            matched = value < 0

        if not matched:

            break

        count += 1

    return count


def economic_phase(current,previous_nets):

    if current > 0:

        return "CURRENTLY_PROFITABLE"

    if any(
        value > 0
        for value in previous_nets
    ):

        return "PREVIOUS_PROFIT_LOST"

    return "NOT_YET_PROFITABLE"


def structural_damage(row,scale,entry):

    assert scale in market.SCALES

    return {
        "direction":
            row[scale+"_direction"],

        "changed":
            row[scale+"_changed"],

        "opposing_pct":
            row[scale+"_opposing_pct"],

        "origin_relative_to_entry_pct":
            market.pct(
                row[scale+"_origin"],
                entry,
                entry
            ),

        "extreme_relative_to_entry_pct":
            market.pct(
                row[scale+"_extreme"],
                entry,
                entry
            )
    }


def make_metadata(episode,horizon):

    """Construct position metadata without future exit data."""

    assert horizon in execution.HORIZONS

    decision = episode["start_time"]

    terminal = execution.effective_terminal(
        decision,horizon
    )

    assert execution.stamp(decision) < terminal

    eid = episode["episode_id"]

    return {
        "trajectory_id":
            f"{eid}:H{horizon}",

        "episode_id":eid,

        "symbol":
            episode["symbol"],

        "cohort":
            episode["cohort"],

        "session":
            episode["session"],

        "kind":
            episode["kind"],

        "terminal_minutes":horizon,

        "entry_time":decision,

        "effective_terminal":
            terminal.isoformat()
    }


def position_features(
    rows,
    start,
    decision_index,
    entry_price,
    metadata
):

    """Calculate active-position features causally.

    start:
        Completed precursor recognition candle index.

    decision_index:
        Current completed candle index.

    entry_price:
        Actual simulated position entry price.

    metadata:
        Position identity, entry time and scheduled
        terminal time. No eventual exit information.
    """

    j = decision_index

    k = start+1

    assert 0 <= start < k <= j < len(rows)

    entry = float(entry_price)

    assert math.isfinite(entry)

    assert entry > 0

    row = rows[j]

    now = market.iso(
        row["available_time"]
    )

    day = metadata["session"]

    assert rows[start]["session"] == day

    assert rows[k]["session"] == day

    assert row["session"] == day

    assert market.iso(
        rows[start]["available_time"]
    ) == metadata["entry_time"]

    assert market.iso(
        rows[k]["candle_time"]
    ) == metadata["entry_time"]

    assert metadata["entry_time"] < now

    assert now < metadata["effective_terminal"]

    assert metadata["terminal_minutes"] in (
        execution.HORIZONS
    )

    completed = rows[k:j+1]

    assert all(
        r["session"] == day
        for r in completed
    )

    assert all(
        market.iso(r["available_time"]) <= now
        for r in completed
    )

    closes = [
        r["close"]
        for r in completed
    ]

    assert all(
        math.isfinite(value)
        and value > 0
        for value in closes
    )

    close = closes[-1]

    prices = [entry]+closes

    gross = [
        100.0*(entry-p)/entry
        for p in closes
    ]

    nets = [
        execution.net(entry,p)
        for p in closes
    ]

    steps = [
        100.0*(a-b)/entry

        for a,b in zip(
            prices,prices[1:]
        )
    ]

    previous_nets = nets[:-1]

    current = nets[-1]

    best = max(nets)

    worst = min(nets)

    directions = [
        row[scale+"_direction"]
        for scale in market.SCALES
    ]

    previously_profitable = any(
        value > 0
        for value in previous_nets
    )

    major_short_established = any(
        r["scale_100_direction"] == "SHORT"
        for r in completed
    )

    f = {
        "decision_time":now,

        "minutes_in_trade":
            market.minutes(
                now,
                metadata["entry_time"]
            ),

        "entry_price":entry,

        "completed_close":close,

        "economic_phase":
            economic_phase(
                current,
                previous_nets
            ),

        "close_net_pct":current,

        "short_progress_pct":
            gross[-1],

        "latest_favorable_step_pp":
            steps[-1],

        "last_two_steps_pp":
            sum(steps[-2:]),

        "last_three_steps_pp":
            sum(steps[-3:]),

        "recent_step_trajectory_pp":
            steps[-3:],

        "consecutive_adverse_steps":
            streak(steps,False),

        "consecutive_favorable_steps":
            streak(steps,True),

        "total_adverse_steps":
            sum(v<0 for v in steps),

        "total_favorable_steps":
            sum(v>0 for v in steps),

        "directional_efficiency":
            directional_efficiency(steps),

        "best_completed_close_net":
            best,

        "worst_completed_close_net":
            worst,

        "previous_best_close_net":
            max(previous_nets)
            if previous_nets else None,

        "giveback_from_best_close_pp":
            best-current,

        "previously_profitable":
            previously_profitable,

        "major_short_established":
            major_short_established,

        "entry_structural_state":
            market.state(rows[start]),

        "structural_state":
            market.state(row),

        "previous_structural_state":
            market.state(rows[j-1]),

        "local_direction":
            directions[0],

        "middle_direction":
            directions[1],

        "major_direction":
            directions[2],

        "opposing_scale_count":
            sum(
                value == "LONG"
                for value in directions
            ),

        "local_damage":
            structural_damage(
                row,
                "scale_025",
                entry
            ),

        "middle_damage":
            structural_damage(
                row,
                "scale_050",
                entry
            ),

        "major_damage":
            structural_damage(
                row,
                "scale_100",
                entry
            )
    }

    assert set(f) == set(FEATURES)

    assert f["economic_phase"] in PHASES

    return {
        key:f[key]
        for key in FEATURES
    }


def observe_position(
    rows,
    start,
    decision_index,
    entry_price,
    metadata
):

    features = position_features(
        rows,
        start,
        decision_index,
        entry_price,
        metadata
    )

    oid = (
        metadata["trajectory_id"]
        +":"
        +features["decision_time"]
    )

    return {
        "observation_id":oid,

        "metadata":
            dict(metadata),

        "causal_features":
            features
    }


def self_test():

    from datetime import timedelta

    def close(a,b):

        return math.isclose(
            a,b,
            abs_tol=1e-12,
            rel_tol=1e-12
        )

    assert len(FEATURES) == 32

    assert len(set(FEATURES)) == 32

    assert directional_efficiency(
        [0.0]
    ) is None

    assert directional_efficiency(
        [0.0,0.0]
    ) is None

    assert directional_efficiency(
        [1.0]
    ) == 1.0

    assert directional_efficiency(
        [-1.0]
    ) == -1.0

    assert directional_efficiency(
        [1.0,-1.0]
    ) == 0.0

    print("Directional efficiency safeguards: PASS")

    assert economic_phase(
        -0.25,[]
    ) == "NOT_YET_PROFITABLE"

    assert economic_phase(
        0.75,[-0.25]
    ) == "CURRENTLY_PROFITABLE"

    assert economic_phase(
        -0.25,[0.75]
    ) == "PREVIOUS_PROFIT_LOST"

    assert economic_phase(
        0.0,[0.75]
    ) == "PREVIOUS_PROFIT_LOST"

    assert economic_phase(
        0.0,[]
    ) == "NOT_YET_PROFITABLE"

    print("Economic phase recognition: PASS")

    assert streak(
        [-1.0,1.0,2.0],True
    ) == 2

    assert streak(
        [1.0,-1.0,-2.0],False
    ) == 2

    assert streak(
        [1.0,0.0],True
    ) == 0

    print("Directional streak recognition: PASS")

    start_time = execution.stamp(
        "2026-01-05T09:30:00"
    )

    prices = [
        100.0,
        100.0,
        99.0,
        99.5,
        100.0,
        98.0
    ]

    rows = []

    for j,price in enumerate(prices):

        t = start_time+timedelta(
            minutes=j*5
        )

        row = {
            "session":"2026-01-05",

            "session_bar":j,

            "candle_time":
                t.isoformat(),

            "available_time":(
                t+timedelta(minutes=5)
            ).isoformat(),

            "open":100.0,

            "high":
                max(100.0,price)+0.1,

            "low":
                min(100.0,price)-0.1,

            "close":price
        }

        directions = (
            "SHORT",
            "SHORT" if j>=2 else "LONG",
            "SHORT" if j==3 else "LONG"
        )

        for scale,direction in zip(
            market.SCALES,directions
        ):

            row[scale+"_direction"] = direction

            row[scale+"_changed"] = (
                j == 3
            )

            row[scale+"_opposing_pct"] = 0.1

            row[scale+"_origin"] = 101.0

            row[scale+"_extreme"] = price

        rows.append(row)

    episode = {
        "episode_id":
            "TEST:P1_LOCAL_SHORT:2026-01-05T09:35:00",

        "symbol":"TEST",

        "cohort":"SYNTHETIC",

        "session":"2026-01-05",

        "kind":"P1_LOCAL_SHORT",

        "start_time":
            "2026-01-05T09:35:00",

        "start_session_index":0
    }

    metadata = make_metadata(
        episode,30
    )

    assert metadata["effective_terminal"] == (
        "2026-01-05T10:05:00"
    )

    assert "exit_time" not in metadata

    def features(j):

        return position_features(
            rows,
            0,
            j,
            100.0,
            metadata
        )

    f1 = features(1)

    assert len(f1) == 32

    assert f1["minutes_in_trade"] == 5

    assert f1["close_net_pct"] == -0.25

    assert f1["directional_efficiency"] is None

    assert f1["previous_best_close_net"] is None

    assert f1["economic_phase"] == (
        "NOT_YET_PROFITABLE"
    )

    f2 = features(2)

    assert f2["close_net_pct"] == 0.75

    assert f2["economic_phase"] == (
        "CURRENTLY_PROFITABLE"
    )

    assert not f2["previously_profitable"]

    assert f2["directional_efficiency"] == 1.0

    f3 = features(3)

    assert f3["major_short_established"]

    assert f3["previously_profitable"]

    f4 = features(4)

    assert f4["major_direction"] == "LONG"

    assert f4["major_short_established"]

    assert f4["economic_phase"] == (
        "PREVIOUS_PROFIT_LOST"
    )

    assert f4["previously_profitable"]

    assert f4["best_completed_close_net"] == 0.75

    assert f4["worst_completed_close_net"] == -0.25

    assert f4["previous_best_close_net"] == 0.75

    assert f4["giveback_from_best_close_pp"] == 1.0

    assert f4["consecutive_adverse_steps"] == 2

    assert f4["directional_efficiency"] == 0.0

    assert f4["recent_step_trajectory_pp"] == [
        1.0,-0.5,-0.5
    ]

    assert f4["opposing_scale_count"] == 1

    assert close(
        f4["local_damage"][
            "origin_relative_to_entry_pct"
        ],
        1.0
    )

    print("Economic and structural position memory: PASS")

    missing = dict(rows[4])

    missing["scale_025_origin"] = None

    assert structural_damage(
        missing,
        "scale_025",
        100.0
    )["origin_relative_to_entry_pct"] is None

    print("Missing structural reference handling: PASS")

    for j in range(1,len(rows)):

        full = observe_position(
            rows,
            0,
            j,
            100.0,
            metadata
        )

        prefix = observe_position(
            rows[:j+1],
            0,
            j,
            100.0,
            metadata
        )

        assert full == prefix

        assert "exit_time" not in full["metadata"]

    print("Completed-candle prefix consistency: PASS")

    altered = dict(rows[2])

    altered["close"] = 90.0

    alternate = list(rows)

    alternate[2] = altered

    original = position_features(
        rows,0,1,100.0,metadata
    )

    unchanged = position_features(
        alternate,0,1,100.0,metadata
    )

    assert original == unchanged

    print("Future candle independence: PASS")

    invalid = dict(metadata)

    invalid["effective_terminal"] = (
        rows[1]["available_time"]
    )

    try:

        position_features(
            rows,
            0,
            1,
            100.0,
            invalid
        )

    except AssertionError:

        pass

    else:

        raise AssertionError(
            "Terminal decision incorrectly accepted"
        )

    print("Scheduled terminal boundary safeguard: PASS")

    print("Position intelligence self-test: PASS")

