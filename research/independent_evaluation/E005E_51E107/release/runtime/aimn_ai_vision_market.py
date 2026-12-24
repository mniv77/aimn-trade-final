"""AIMn independent causal market intelligence.

VERSION E005E.5.1D.3C.1

Reconstructed and historically examined in:
E005E.5.1D.2
E005E.5.1D.3A
E005E.5.1D.3B

Research only.
No broker connectivity.
No production integration.
No archived predictions or educational features required
for market observation or precursor feature generation.

P1 uses inclusive middle-direction qualification.
Historical evidence did not distinguish this convention
from requiring a known middle direction.

Recognition includes the final completed session candle.
Trade execution eligibility is a separate responsibility.
"""

from datetime import datetime
import math

VERSION = "E005E.5.1D.3C.1"

P1 = "P1_LOCAL_SHORT"
P2 = "P2_LOCAL_MIDDLE_SHORT"

KINDS = (P1,P2)

SCALES = (
    "scale_025",
    "scale_050",
    "scale_100"
)

FEATURES = (
    "structural_state",
    "local_direction",
    "middle_direction",
    "broad_direction",
    "deterioration_state",
    "deterioration_memory_present",
    "local_structure",
    "local_erasure",
    "session_directional_efficiency",
    "episode_age_minutes",
    "session_bar",
    "short_progress_since_precursor_pct",
    "best_short_progress_pct",
    "worst_short_progress_pct",
    "episode_directional_efficiency",
    "favorable_close_steps",
    "adverse_close_steps",
    "scale_025_opposing_pct",
    "scale_025_changed",
    "scale_025_recognition_age_minutes",
    "scale_025_origin_distance_pct",
    "scale_025_extreme_distance_pct",
    "scale_050_opposing_pct",
    "scale_050_changed",
    "scale_050_recognition_age_minutes",
    "scale_050_origin_distance_pct",
    "scale_050_extreme_distance_pct",
    "scale_100_opposing_pct",
    "scale_100_changed",
    "scale_100_recognition_age_minutes",
    "scale_100_origin_distance_pct",
    "scale_100_extreme_distance_pct",
    "memory_initial_middle_drawdown",
    "memory_max_middle_drawdown",
    "memory_observations",
    "candle_range_pct",
    "short_body_pct",
    "recent_close_displacements",
    "short_displacement_1",
    "short_displacement_2",
    "short_displacement_3",
    "short_displacement_6"
)

def iso(value):

    return datetime.fromisoformat(
        str(value)
    ).isoformat()


def minutes(later,earlier):

    if earlier is None:
        return None

    return (
        datetime.fromisoformat(iso(later))
        -datetime.fromisoformat(iso(earlier))
    ).total_seconds()/60


def pct(a,b,denominator):

    if a is None or b is None:
        return None

    if denominator is None or denominator == 0:
        return None

    return 100.0*(a-b)/denominator


def state(row):

    return "/".join(
        row[s+"_direction"]
        for s in SCALES
    )


def qualifies(row,kind):

    if kind not in KINDS:
        raise ValueError("Unsupported precursor kind")

    return (
        row["scale_025_direction"] == "SHORT"
        and row["scale_100_direction"] == "LONG"
        and (
            kind == P1
            or row["scale_050_direction"] == "SHORT"
        )
    )


def observe_market(candles):

    """Generate structural observations from supplied candles."""

    if not candles:
        return []

    previous = None

    for candle in candles:

        stamp = datetime.fromisoformat(
            str(candle["timestamp"])
        )

        if previous is not None:
            assert stamp > previous

        previous = stamp

        for key in ("open","high","low","close"):

            value = float(candle[key])

            assert math.isfinite(value)
            assert value > 0

        assert candle["high"] >= max(
            candle["open"],
            candle["close"],
            candle["low"]
        )

        assert candle["low"] <= min(
            candle["open"],
            candle["close"]
        )

    import aimn_practical006c_autonomous_replay as engine

    rows = engine.observe_candles(candles)

    assert len(rows) == len(candles)

    return rows


def entry_features(rows,start,j):

    """Use only completed session observations through j."""

    assert 0 <= start <= j < len(rows)

    row = rows[j]

    assert rows[start]["session"] == row["session"]
    assert rows[0]["session"] == row["session"]

    close = row["close"]
    opening = row["open"]

    now = iso(row["available_time"])

    initial = rows[start]["close"]

    closes = [
        r["close"]
        for r in rows[start:j+1]
    ]

    steps = [
        a-b
        for a,b in zip(closes,closes[1:])
    ]

    progress = [
        pct(initial,c,initial)
        for c in closes
    ]

    path = sum(
        abs(x) for x in steps
    )

    efficiency = (
        (initial-close)/path
        if path else 0.0
    )

    memory = row["deterioration_memory"]

    f = {
        "structural_state":state(row),

        "local_direction":
            row["scale_025_direction"],

        "middle_direction":
            row["scale_050_direction"],

        "broad_direction":
            row["scale_100_direction"],

        "deterioration_state":
            row["deterioration_state"],

        "deterioration_memory_present":
            memory is not None,

        "local_structure":
            row["local_structure"],

        "local_erasure":
            row["local_erasure"],

        "session_directional_efficiency":
            row["session_directional_efficiency"],

        "episode_age_minutes":
            minutes(
                now,
                rows[start]["available_time"]
            ),

        "session_bar":
            row["session_bar"],

        "short_progress_since_precursor_pct":
            progress[-1],

        "best_short_progress_pct":
            max(progress),

        "worst_short_progress_pct":
            min(progress),

        "episode_directional_efficiency":
            efficiency,

        "favorable_close_steps":
            sum(x>0 for x in steps),

        "adverse_close_steps":
            sum(x<0 for x in steps)
    }

    for scale in SCALES:

        f[scale+"_opposing_pct"] = (
            row[scale+"_opposing_pct"]
        )

        f[scale+"_changed"] = (
            row[scale+"_changed"]
        )

        f[scale+"_recognition_age_minutes"] = (
            minutes(
                now,
                row[scale+"_recognized_at"]
            )
        )

        for point in ("origin","extreme"):

            reference = row[scale+"_"+point]

            f[scale+"_"+point+"_distance_pct"] = (
                pct(
                    reference,
                    close,
                    reference
                )
            )

    memory = (
        memory
        if isinstance(memory,dict)
        else {}
    )

    f["memory_initial_middle_drawdown"] = (
        memory.get("initial_middle_drawdown")
    )

    f["memory_max_middle_drawdown"] = (
        memory.get("max_middle_drawdown")
    )

    f["memory_observations"] = (
        memory.get("observations")
    )

    f["candle_range_pct"] = pct(
        row["high"],
        row["low"],
        close
    )

    f["short_body_pct"] = pct(
        opening,
        close,
        opening
    )

    f["recent_close_displacements"] = [
        pct(
            rows[k-1]["close"],
            rows[k]["close"],
            rows[k-1]["close"]
        )
        for k in range(max(1,j-3),j+1)
    ]

    for lag in (1,2,3,6):

        previous = (
            rows[j-lag]["close"]
            if j>=lag
            else None
        )

        f[f"short_displacement_{lag}"] = pct(
            previous,
            close,
            previous
        )

    assert set(f) == set(FEATURES)

    return {
        key:f[key]
        for key in FEATURES
    }


def recognize_session(rows,symbol,cohort):

    """Recognize causal precursor episodes in one session."""

    if not rows:
        return [],[]

    day = str(rows[0]["session"])

    assert all(
        str(r["session"]) == day
        for r in rows
    )

    assert [
        r["session_bar"]
        for r in rows
    ] == list(range(len(rows)))

    assert all(
        iso(a["available_time"])
        < iso(b["available_time"])
        for a,b in zip(rows,rows[1:])
    )

    episodes = []
    observations = []

    active = {
        kind:None
        for kind in KINDS
    }

    for j,row in enumerate(rows):

        available = iso(
            row["available_time"]
        )

        previous_state = (
            state(rows[j-1])
            if j>0
            else "UNKNOWN/UNKNOWN/UNKNOWN"
        )

        for kind in KINDS:

            if not qualifies(row,kind):

                active[kind] = None
                continue

            if active[kind] is None:

                active[kind] = j

                eid = (
                    f"{symbol}:{kind}:"
                    f"{available}"
                )

                episodes.append({
                    "episode_id":eid,
                    "kind":kind,
                    "symbol":symbol,
                    "cohort":cohort,
                    "session":day,
                    "start_time":available,
                    "start_session_index":j,
                    "initial_structural_state":
                        state(row),
                    "previous_structural_state":
                        previous_state,
                    "start_completed_close":
                        row["close"]
                })

            start = active[kind]

            start_time = iso(
                rows[start]["available_time"]
            )

            eid = (
                f"{symbol}:{kind}:{start_time}"
            )

            lid = f"{eid}:{j-start}"

            metadata = {
                "lesson_id":lid,
                "episode_id":eid,
                "kind":kind,
                "symbol":symbol,
                "cohort":cohort,
                "session":day,
                "decision_time":available,
                "session_index":j,
                "episode_start_time":start_time
            }

            observations.append({
                "metadata":metadata,
                "causal_features":
                    entry_features(rows,start,j)
            })

    return episodes,observations


def recognize_market(rows,symbol,cohort):

    """Preserve independent session-level precursor state."""

    sessions = {}

    for row in rows:

        day = str(row["session"])

        sessions.setdefault(day,[]).append(row)

    episodes = []
    observations = []

    for day in sorted(sessions):

        e,o = recognize_session(
            sessions[day],
            symbol,
            cohort
        )

        episodes.extend(e)
        observations.extend(o)

    assert len({
        r["episode_id"]
        for r in episodes
    }) == len(episodes)

    assert len({
        r["metadata"]["lesson_id"]
        for r in observations
    }) == len(observations)

    return episodes,observations


def generate(candles,symbol,cohort):

    """Complete independent market-to-entry pipeline."""

    rows = observe_market(candles)

    episodes,observations = recognize_market(
        rows,symbol,cohort
    )

    return {
        "market_observations":rows,
        "precursor_episodes":episodes,
        "entry_observations":observations
    }


def self_test():

    assert len(FEATURES) == 42

    assert len(set(FEATURES)) == 42

    assert pct(100,99,100) == 1.0

    assert pct(None,99,None) is None

    assert pct(100,99,0) is None

    assert minutes(
        "2026-01-05T10:10:00",
        "2026-01-05T10:00:00"
    ) == 10

    def row(j,price,middle,local="SHORT"):

        t = (
            f"2026-01-05T09:"
            f"{35+j*5:02d}:00"
        )

        r = {
            "session":"2026-01-05",
            "session_bar":j,
            "available_time":t,
            "open":price,
            "high":price+0.1,
            "low":price-0.1,
            "close":price,
            "deterioration_state":"INACTIVE",
            "deterioration_memory":None,
            "local_structure":"MIXED",
            "local_erasure":False,
            "session_directional_efficiency":0.0
        }

        for scale,direction in zip(
            SCALES,(local,middle,"LONG")
        ):

            r[scale+"_direction"] = direction

            r[scale+"_origin"] = 101.0
            r[scale+"_extreme"] = price
            r[scale+"_opposing_pct"] = 0.0
            r[scale+"_recognized_at"] = t
            r[scale+"_changed"] = j == 0

        return r

    rows = [
        row(0,100.0,"LONG"),
        row(1,99.0,"SHORT"),
        row(2,98.0,"SHORT"),
        row(3,99.0,"SHORT","LONG"),
        row(4,98.0,"LONG")
    ]

    assert qualifies(rows[0],P1)
    assert not qualifies(rows[0],P2)

    assert qualifies(rows[1],P1)
    assert qualifies(rows[1],P2)

    assert not qualifies(rows[3],P1)
    assert not qualifies(rows[3],P2)

    episodes,observations = recognize_session(
        rows,"TEST","SYNTHETIC"
    )

    assert len(episodes) == 3
    assert len(observations) == 6

    f = entry_features(rows,0,2)

    assert len(f) == 42

    assert f["short_progress_since_precursor_pct"] == 2.0

    assert f["episode_directional_efficiency"] == 1.0

    assert f["favorable_close_steps"] == 2

    assert f["adverse_close_steps"] == 0

    assert f["memory_observations"] is None

    assert f["short_displacement_6"] is None

    assert len(f["recent_close_displacements"]) == 2

    assert f == entry_features(
        rows[:3],0,2
    )

    for cut in range(1,len(rows)+1):

        pe,po = recognize_session(
            rows[:cut],"TEST","SYNTHETIC"
        )

        assert pe == episodes[:len(pe)]

        assert po == observations[:len(po)]

    assert observe_market([]) == []

    assert recognize_market(
        [],"TEST","SYNTHETIC"
    ) == ([],[])

    print("Market intelligence self-test: PASS")

