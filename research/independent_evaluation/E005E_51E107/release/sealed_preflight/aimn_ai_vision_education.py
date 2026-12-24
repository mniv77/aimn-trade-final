
"""AIMn permanent autonomous educational engine.

Reconstructed from accepted E005E.5.1E.5 research.
Retrospective educational generation only.

Historical parity does not establish future profitability.
Educational labels must not enter live causal observations.
Earlier-session education restrictions remain mandatory.
"""

from datetime import datetime, timedelta

import aimn_ai_vision_market as market
import aimn_ai_vision_execution as execution
import aimn_ai_vision_position as position


VERSION = "E005E.5.1E.6A"

STRUCTURAL_HORIZONS = (5, 10, 15, 30, 60)

EXTRA_COST_PP = 0.05


def stamp(value):
    return datetime.fromisoformat(value)


def first(rows, condition):
    return next(
        (row for row in rows if condition(row)),
        None
    )


def validate_index(rows, index, decision):

    if not 0 <= index < len(rows):
        raise ValueError("Invalid observation index")

    if rows[index]["available_time"] != decision:
        raise ValueError("Observation time mismatch")


def event(row, decision):

    if row is None:
        return None

    delay = (
        stamp(row["available_time"])
        - stamp(decision)
    ).total_seconds() / 60

    return {
        "time": row["available_time"],
        "delay_minutes": int(delay),
        "state": market.state(row)
    }


def economic_target(rows, lesson, horizon):
    """Generate one retrospective economic entry target."""

    metadata = lesson["metadata"]

    decision = metadata["decision_time"]

    index = metadata["session_index"]

    validate_index(rows, index, decision)

    if horizon not in execution.HORIZONS:
        raise ValueError("Unsupported economic horizon")

    replay = execution.simulate(
        rows, index, horizon
    )

    trade = replay["trade"]

    terminal = replay["effective_terminal"]

    natural_terminal = (
        stamp(decision)
        + timedelta(minutes=horizon)
    )

    truncated = (
        stamp(terminal) < natural_terminal
    )

    maturity = max(
        terminal,

        trade["exit_time"]
        if trade is not None
        else decision
    )

    if maturity < decision:
        raise ValueError("Premature economic maturity")

    return {
        "lesson_id": metadata["lesson_id"],
        "episode_id": metadata["episode_id"],
        "kind": metadata["kind"],
        "symbol": metadata["symbol"],
        "cohort": metadata["cohort"],
        "session": metadata["session"],
        "decision_time": decision,
        "episode_start": (
            decision == metadata["episode_start_time"]
        ),
        "terminal_minutes": horizon,
        "effective_terminal": terminal,
        "session_truncated": truncated,
        "label_available_time": maturity,
        "trade": trade,
        "retrospective_only": True
    }


def structural_target(rows, lesson):
    """Generate five retrospective recognition windows.

    Recovery is restricted to the original broad segment.
    Signed displacement uses completed candle closes.

    Alternative historical recovery and displacement
    formulations achieved identical historical parity.
    Their equivalence on unseen data is not established.
    """

    metadata = lesson["metadata"]

    decision = metadata["decision_time"]

    index = metadata["session_index"]

    symbol = metadata["symbol"]

    validate_index(rows, index, decision)

    current = rows[index]

    future = rows[index + 1:]

    session_end = rows[-1]["available_time"]

    major = first(
        future,
        lambda r: r["scale_100_direction"] == "SHORT"
    )

    broad_end = first(
        future,
        lambda r: r["scale_100_direction"] != "LONG"
    )

    original_segment = [
        row for row in future

        if broad_end is None

        or row["available_time"]
        < broad_end["available_time"]
    ]

    recovery = first(
        original_segment,
        lambda r: r["scale_025_direction"] == "LONG"
    )

    loss = first(
        future,
        lambda r: not market.qualifies(
            r, metadata["kind"]
        )
    )

    major_event = event(major, decision)

    recovery_event = event(recovery, decision)

    loss_event = event(loss, decision)

    if major_event is not None:

        major_event["event_id"] = (
            f'{symbol}:{major["available_time"]}'
        )

        major_event["short_displacement_pct"] = round(
            100 * (
                current["close"] - major["close"]
            ) / current["close"],
            8
        )

    windows = {}

    for horizon in STRUCTURAL_HORIZONS:

        deadline = (
            stamp(decision)
            + timedelta(minutes=horizon)
        ).isoformat()

        boundary = min(deadline, session_end)

        full = deadline <= session_end

        major_seen = (
            major_event is not None

            and major_event["time"] <= boundary
        )

        recovery_seen = (
            recovery_event is not None

            and recovery_event["time"] <= boundary
        )

        if major_seen:

            status = (
                "RECOVERY_THEN_MAJOR_SHORT"
                if recovery_seen
                else "MAJOR_SHORT_WITHOUT_LOCAL_RECOVERY"
            )

            recognized = True

        elif not full:

            status = "SESSION_CENSORED"

            recognized = None

        elif recovery_seen:

            status = "LOCAL_RECOVERY_NO_MAJOR_SHORT"

            recognized = False

        else:

            status = "UNRESOLVED_NO_MAJOR_SHORT"

            recognized = False

        if boundary < decision:
            raise ValueError("Premature structural maturity")

        windows[str(horizon)] = {
            "status": status,
            "major_short_recognized": recognized,
            "local_recovery_observed": recovery_seen,
            "full_window_available": full,
            "label_available_time": boundary
        }

    return {
        "lesson_id": metadata["lesson_id"],
        "episode_id": metadata["episode_id"],
        "first_major_short": major_event,
        "first_local_recovery": recovery_event,
        "first_precursor_condition_loss": loss_event,
        "original_broad_segment_end": (
            broad_end["available_time"]
            if broad_end is not None
            else None
        ),
        "recognition_windows": windows,
        "retrospective_only": True
    }


def deterioration_target(observation, replay):
    """Generate one retrospective position outcome.

    The baseline execution samples are educational evidence,
    never inputs to an active trading decision.
    """

    oid = observation["observation_id"]

    metadata = observation["metadata"]

    decision = observation["causal_features"][
        "decision_time"
    ]

    trade = replay["trade"]

    if trade is None:
        raise ValueError("Nonexecutable trajectory")

    if not trade["entry_time"] < decision < trade["exit_time"]:
        raise ValueError("Position is not active")

    samples = replay["economic_samples"]

    immediate = [
        s for s in samples

        if s["available_time"] == decision

        and s["sample_type"] == "DISCRETIONARY"
    ]

    if len(immediate) != 1:
        raise ValueError("Invalid immediate exit sample")

    later = [
        s for s in samples
        if s["available_time"] > decision
    ]

    if not later:
        raise ValueError("Missing later exit samples")

    if any(
        s["available_time"] > trade["exit_time"]
        for s in later
    ):
        raise ValueError("Sample beyond original exit")

    immediate_net = immediate[0]["net_pct"]

    next_sample = later[0]

    next_net = next_sample["net_pct"]

    terminal_net = trade["net_pct"]

    best_later = max(
        s["net_pct"] for s in later
    )

    worst_later = min(
        s["net_pct"] for s in later
    )

    return {
        "observation_id": oid,

        "trajectory_id":
            metadata["trajectory_id"],

        "label_available_time":
            trade["exit_time"],

        "immediate_executable_net":
            immediate_net,

        "next_executable_net":
            next_net,

        "next_executable_time":
            next_sample["available_time"],

        "next_exit_is_protective_stop":
            bool(
                next_sample["sample_type"] == "TERMINAL"
                and trade["stop_hit"]
            ),

        "original_terminal_net":
            terminal_net,

        "best_later_sampled_net":
            best_later,

        "worst_later_sampled_net":
            worst_later,

        "immediate_exit_advantage_pp":
            round(immediate_net - terminal_net, 8),

        "next_step_hold_advantage_pp":
            round(next_net - immediate_net, 8),

        "best_later_advantage_pp":
            round(best_later - immediate_net, 8),

        "worst_later_change_pp":
            round(worst_later - immediate_net, 8),

        "later_sampled_profit_available":
            best_later > 0,

        "later_profit_after_extra_cost":
            best_later > EXTRA_COST_PP,

        "terminal_profitable":
            terminal_net > 0,

        "immediate_exit_better_than_terminal":
            immediate_net > terminal_net,

        "retrospective_only":
            True
    }


def curriculum_key(row):
    """Verified deterministic historical curriculum order."""

    metadata = row["metadata"]

    return (
        metadata["session"],
        metadata["symbol"],
        metadata["entry_time"],
        metadata["kind"],
        metadata["terminal_minutes"],
        row["causal_features"]["decision_time"]
    )


def generate_education(sessions, episodes, lessons):
    """Generate complete retrospective education in memory.

    Inputs:
        sessions: mapping (symbol, session) to market rows.
        episodes: iterable of precursor episode records.
        lessons: iterable of causal entry observations.

    Caller must supply completed historical sessions.
    This function does not load archived educational files.
    """

    structural = []

    economic = []

    observations = []

    deterioration = {}

    seen_lessons = set()

    seen_episodes = set()

    for rows in sessions.values():

        execution.validate_session(rows)

    for lesson in lessons:

        metadata = lesson["metadata"]

        lid = metadata["lesson_id"]

        if lid in seen_lessons:
            raise ValueError("Duplicate educational lesson")

        seen_lessons.add(lid)

        rows = sessions[
            metadata["symbol"],
            metadata["session"]
        ]

        structural.append(
            structural_target(rows, lesson)
        )

        for horizon in execution.HORIZONS:

            economic.append(
                economic_target(
                    rows, lesson, horizon
                )
            )

    executable = 0

    nonexecutable = 0

    for episode in episodes:

        eid = episode["episode_id"]

        if eid in seen_episodes:
            raise ValueError("Duplicate precursor episode")

        seen_episodes.add(eid)

        rows = sessions[
            episode["symbol"],
            episode["session"]
        ]

        start = episode["start_session_index"]

        for horizon in execution.HORIZONS:

            replay = execution.simulate_episode(
                rows, episode, horizon
            )

            trade = replay["trade"]

            if trade is None:

                nonexecutable += 1

                continue

            executable += 1

            metadata = position.make_metadata(
                episode, horizon
            )

            for j in range(start + 1, len(rows)):

                if rows[j]["available_time"] >= (
                    trade["exit_time"]
                ):
                    break

                observation = position.observe_position(
                    rows[:j + 1],
                    start,
                    j,
                    trade["entry_price"],
                    metadata
                )

                oid = observation["observation_id"]

                if oid in deterioration:
                    raise ValueError(
                        "Duplicate position observation"
                    )

                target = deterioration_target(
                    observation, replay
                )

                observations.append(observation)

                deterioration[oid] = target

    observations.sort(key=curriculum_key)

    structural.sort(
        key=lambda r: r["lesson_id"]
    )

    economic.sort(
        key=lambda r: (
            r["lesson_id"],
            r["terminal_minutes"]
        )
    )

    return {
        "structural_targets": structural,

        "economic_targets": economic,

        "position_curriculum": observations,

        "deterioration_targets": [
            deterioration[row["observation_id"]]
            for row in observations
        ],

        "executable_trajectories": executable,

        "nonexecutable_trajectories": nonexecutable
    }


def eligible_for_education(
    source_session,
    label_available_time,
    evaluation_session
):
    """Strict earlier-session educational admission."""

    if label_available_time is None:
        return False

    return (
        source_session < evaluation_session

        and label_available_time[:10] < evaluation_session
    )


def self_test():

    assert EXTRA_COST_PP == 0.05

    assert STRUCTURAL_HORIZONS == (
        5, 10, 15, 30, 60
    )

    assert eligible_for_education(
        "2026-06-08",
        "2026-06-08T15:55:00",
        "2026-06-09"
    )

    assert not eligible_for_education(
        "2026-06-08",
        "2026-06-08T15:55:00",
        "2026-06-08"
    )

    assert not eligible_for_education(
        "2026-06-08",
        "2026-06-09T09:35:00",
        "2026-06-09"
    )

    assert not eligible_for_education(
        "2026-06-08",
        None,
        "2026-06-09"
    )

    observation = {
        "observation_id": "SYNTHETIC:H30:10:05",

        "metadata": {
            "trajectory_id": "SYNTHETIC:H30"
        },

        "causal_features": {
            "decision_time": "2026-06-08T10:05:00"
        }
    }

    replay = {
        "trade": {
            "entry_time": "2026-06-08T10:00:00",
            "exit_time": "2026-06-08T10:15:00",
            "net_pct": -0.40,
            "stop_hit": False
        },

        "economic_samples": [
            {
                "available_time": "2026-06-08T10:05:00",
                "net_pct": -0.20,
                "sample_type": "DISCRETIONARY"
            },
            {
                "available_time": "2026-06-08T10:10:00",
                "net_pct": 0.05,
                "sample_type": "DISCRETIONARY"
            },
            {
                "available_time": "2026-06-08T10:15:00",
                "net_pct": -0.40,
                "sample_type": "TERMINAL"
            }
        ]
    }

    target = deterioration_target(
        observation, replay
    )

    assert len(target) == 19

    assert target["later_sampled_profit_available"]

    assert not target["later_profit_after_extra_cost"]

    assert target["next_step_hold_advantage_pp"] == 0.25

    assert target["immediate_exit_advantage_pp"] == 0.20

    assert target["worst_later_change_pp"] == -0.20

    replay["economic_samples"][1]["net_pct"] = 0.05000001

    assert deterioration_target(
        observation, replay
    )["later_profit_after_extra_cost"]

    replay["economic_samples"][1]["net_pct"] = 0.04999999

    assert not deterioration_target(
        observation, replay
    )["later_profit_after_extra_cost"]

    return True
