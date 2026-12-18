
"""AIMn permanent autonomous trading orchestration.

Version E005E.5.1E.8A.

Historical research replay only.
No broker connection, production deployment or live orders.

Preserves the accepted E005E.5.1E.6C selection and
economic execution behavior.

Retrospective education is separated from causal features.
Professors admit matured earlier-session education only.

Historical regression is required before operational acceptance.
"""

from collections import Counter, defaultdict
from datetime import date, datetime

import aimn_ai_vision_market as market
import aimn_ai_vision_execution as execution
import aimn_ai_vision_entry as entry
import aimn_ai_vision_position as position
import aimn_ai_vision_protection as protection
import aimn_ai_vision_engine as engine
import aimn_ai_vision_education as education


VERSION = "E005E.5.1E.8A"

MODE = "HISTORICAL_RESEARCH_ONLY"

BASELINE_POLICY = "X0_ORIGINAL"

PROTECTED_POLICY = "P1_NEVER_PROFITABLE"

DEVELOPMENT_CUTOFF = "2026-11-30"


def validate_cutoff(cutoff):
    """Reject access to protected development dates."""

    date.fromisoformat(cutoff)

    if cutoff > DEVELOPMENT_CUTOFF:

        raise ValueError(
            "Protected prospective dates are excluded"
        )


def execution_eligible(rows, index, decision):
    """Determine eligibility before position metadata."""

    if not 0 <= index < len(rows):

        raise ValueError("Invalid decision index")

    if rows[index]["available_time"] != decision:

        raise ValueError("Decision time mismatch")

    return (
        index + 1 < len(rows)

        and decision < execution.mandatory_terminal(
            decision
        ).isoformat()
    )


def generate_market_inputs(sources, cutoff):
    """Build independent market, episode and lesson inputs.

    Each source must provide:
        symbol
        cohort
        candles

    Only completed historical development sessions
    may be supplied to this research interface.
    """

    validate_cutoff(cutoff)

    sessions = {}

    episodes = {}

    lessons = {}

    seen_sources = set()

    seen_candles = set()

    stats = Counter()

    for source in sources:

        symbol = source["symbol"]

        cohort = source["cohort"]

        candles = list(source["candles"])

        source_key = symbol, cohort

        if source_key in seen_sources:

            raise ValueError("Duplicate market source")

        seen_sources.add(source_key)

        if not candles:

            raise ValueError("Empty market source")

        for candle in candles:

            timestamp = str(candle["timestamp"])

            datetime.fromisoformat(timestamp)

            if timestamp[:10] >= cutoff:

                raise ValueError(
                    "Candle at or beyond development cutoff"
                )

            candle_key = symbol, timestamp

            if candle_key in seen_candles:

                raise ValueError("Duplicate market candle")

            seen_candles.add(candle_key)

        generated = market.generate(
            candles, symbol, cohort
        )

        source_sessions = defaultdict(list)

        for row in generated["market_observations"]:

            key = symbol, row["session"]

            source_sessions[key].append(row)

            stats["market_observations"] += 1

        for key, rows in source_sessions.items():

            if key in sessions:

                raise ValueError(
                    "Overlapping source sessions"
                )

            execution.validate_session(rows)

            sessions[key] = rows

        for episode in generated["precursor_episodes"]:

            eid = episode["episode_id"]

            if eid in episodes:

                raise ValueError("Duplicate precursor episode")

            episodes[eid] = episode

        for observation in generated["entry_observations"]:

            lesson = engine.canonical_lesson(
                observation
            )

            lid = lesson["metadata"]["lesson_id"]

            if lid in lessons:

                raise ValueError("Duplicate causal lesson")

            lessons[lid] = lesson

    if not sessions:

        raise ValueError("No market sessions supplied")

    stats["symbol_sessions"] = len(sessions)

    stats["precursor_episodes"] = len(episodes)

    stats["entry_observations"] = len(lessons)

    return sessions, episodes, lessons, stats


def episode_order(item):

    episode = item[1]

    return (
        episode["session"],
        episode["symbol"],
        episode["start_time"],
        episode["kind"]
    )


def candidate_order(row):

    return (
        row["session"],
        row["symbol"],
        row["entry_time"],
        row["terminal_minutes"],
        row["trajectory_id"],
        row["model"]
    )


def qualify_opportunities(
    sessions,
    episodes,
    professor
):
    """Independent chronological entry qualification."""

    cache = {}

    cases = {}

    associations = []

    examinations = []

    stats = Counter()

    r2_counts = Counter()

    model_counts = Counter()

    for eid, episode in sorted(
        episodes.items(),
        key=episode_order
    ):

        day = episode["session"]

        symbol = episode["symbol"]

        kind = episode["kind"]

        now = episode["start_time"]

        index = episode["start_session_index"]

        rows = sessions[symbol, day]

        features = professor.lessons[eid]["features"]

        executable = execution_eligible(
            rows, index, now
        )

        for horizon in execution.HORIZONS:

            cache_key = day, kind, horizon

            if cache_key not in cache:

                learned = professor.educate(
                    day,
                    kind,
                    horizon,
                    "structural"
                )

                for training_eid in learned["episode_ids"]:

                    if episodes[training_eid]["session"] >= day:

                        raise ValueError(
                            "Same-session or future education"
                        )

                cache[cache_key] = learned

            learned = cache[cache_key]

            stats["earlier_session_checks"] += len(
                learned["episode_ids"]
            )

            qualified = engine.qualify_entry(
                professor,
                features,
                learned
            )

            r2 = qualified["R2"]

            r2_counts[r2] += 1

            stats["entry_examinations"] += 1

            for model, decision in qualified["decisions"].items():

                model_counts[model, decision] += 1

            entering = [
                model

                for model, decision
                in qualified["decisions"].items()

                if decision == "ENTER"
                and r2 == "ENTER"
            ]

            stats["raw_associations"] += len(
                entering
            )

            examinations.append({
                "episode_id": eid,
                "symbol": symbol,
                "session": day,
                "kind": kind,
                "decision_time": now,
                "terminal_minutes": horizon,
                "causally_executable": executable,
                "qualification": qualified
            })

            if not executable:

                stats["nonexecutable_trajectories"] += 1

                stats["nonexecutable_associations"] += len(
                    entering
                )

                continue

            metadata = position.make_metadata(
                episode, horizon
            )

            if now >= metadata["effective_terminal"]:

                raise ValueError(
                    "Invalid position terminal"
                )

            tid = metadata["trajectory_id"]

            if tid in cases:

                raise ValueError("Duplicate trajectory")

            cases[tid] = (
                rows,
                episode,
                index,
                metadata
            )

            stats["executable_trajectories"] += 1

            for model in entering:

                associations.append({
                    "trajectory_id": tid,
                    "episode_id": eid,
                    "model": engine.MODEL_NAMES[model],
                    "kind": kind,
                    "symbol": symbol,
                    "session": day,
                    "terminal_minutes": horizon,
                    "entry_time": now,
                    "terminal": metadata["effective_terminal"]
                })

    stats["executable_associations"] = len(
        associations
    )

    return {
        "cases": cases,
        "associations": associations,
        "examinations": examinations,
        "r2_counts": dict(r2_counts),
        "model_counts": [
            {
                "model": model,
                "decision": decision,
                "count": count
            }
            for (model, decision), count
            in sorted(model_counts.items())
        ],
        "stats": dict(stats)
    }


def chronological_select(sessions, groups):
    """Preserve accepted nonoverlap shadow-window policy.

    This is historical replay of next-open execution.
    It is not a live order submission interface.
    """

    accepted = []

    blocked = []

    for group_key, members in sorted(groups.items()):

        symbol, day = group_key[:2]

        rows = sessions[symbol, day]

        schedule = defaultdict(list)

        for member in members:

            schedule[
                member["entry_time"]
            ].append(member)

        window = engine.ShadowWindow()

        seen = 0

        for index, row in enumerate(rows):

            window.completed(row)

            now = row["available_time"]

            candidates = sorted(
                schedule.get(now, []),

                key=lambda r: (
                    r["trajectory_id"],
                    r["model"]
                )
            )

            for candidate in candidates:

                seen += 1

                if not window.eligible(now):

                    blocked.append(candidate)

                    continue

                if not execution_eligible(
                    rows, index, now
                ):

                    raise ValueError(
                        "Nonexecutable selection candidate"
                    )

                window.reserve(
                    now,
                    rows[index + 1]["open"],
                    candidate["terminal"],
                    day
                )

                accepted.append(candidate)

        if seen != len(members):

            raise ValueError(
                "Unprocessed selection candidates"
            )

        if window.active is not None:

            raise ValueError(
                "Unresolved historical shadow position"
            )

    return accepted, blocked


def select_opportunities(sessions, associations):
    """Professor selection followed by portfolio selection."""

    professor_groups = defaultdict(list)

    for row in associations:

        key = (
            row["symbol"],
            row["session"],
            row["kind"],
            row["terminal_minutes"],
            row["model"]
        )

        professor_groups[key].append(row)

    accepted, professor_blocked = chronological_select(
        sessions,
        professor_groups
    )

    physical = defaultdict(list)

    for row in accepted:

        key = (
            row["symbol"],
            row["entry_time"],
            row["terminal_minutes"]
        )

        physical[key].append(row)

    representatives = []

    portfolio_groups = defaultdict(list)

    for key, members in sorted(physical.items()):

        representative = dict(
            engine.representative(members)
        )

        representative["opportunity_id"] = (
            f"{key[0]}:{key[1]}:{key[2]}"
        )

        representatives.append(
            representative
        )

        group_key = (
            representative["symbol"],
            representative["session"],
            representative["terminal_minutes"]
        )

        portfolio_groups[group_key].append(
            representative
        )

    selected, portfolio_blocked = chronological_select(
        sessions,
        portfolio_groups
    )

    return {
        "professor_accepted": accepted,
        "professor_blocked": professor_blocked,
        "physical_opportunities": representatives,
        "portfolio_selected": selected,
        "portfolio_blocked": portfolio_blocked
    }


def execute_portfolios(cases, selected, guardian):
    """Historical baseline and independently protected replay."""

    protection_cache = {}

    portfolios = defaultdict(list)

    executions = []

    decision_audit = []

    stats = Counter()

    seen = set()

    for candidate in sorted(
        selected,
        key=candidate_order
    ):

        tid = candidate["trajectory_id"]

        oid = candidate["opportunity_id"]

        if oid in seen:

            raise ValueError(
                "Duplicate physical execution"
            )

        seen.add(oid)

        rows, episode, start, metadata = cases[tid]

        day = episode["session"]

        if day not in protection_cache:

            protection_cache[day] = guardian.educate(day)

        baseline = execution.simulate_episode(
            rows,
            episode,
            metadata["terminal_minutes"]
        )["trade"]

        if baseline is None:

            raise ValueError(
                "Selected baseline is nonexecutable"
            )

        baseline = dict(baseline)

        baseline["early_exit"] = False

        result = engine.protected_replay(
            rows,
            start,
            metadata,
            guardian,
            protection_cache[day]
        )

        if isinstance(result, dict):

            protected = result["trade"]

            decisions = result["decisions"]

        else:

            protected, decisions = result

        if protected is None:

            raise ValueError(
                "Selected protected trade is nonexecutable"
            )

        if (
            baseline["entry_time"] != protected["entry_time"]

            or baseline["entry_price"] != protected["entry_price"]
        ):

            raise ValueError(
                "Baseline/protected entry mismatch"
            )

        stats["protection_decisions"] += len(
            decisions
        )

        decision_audit.append({
            "opportunity_id": oid,
            "trajectory_id": tid,
            "decisions": decisions
        })

        for policy, trade in (
            (BASELINE_POLICY, baseline),
            (PROTECTED_POLICY, protected)
        ):

            portfolio_key = (
                episode["symbol"],
                metadata["terminal_minutes"],
                policy
            )

            portfolios[portfolio_key].append(trade)

            executions.append({
                "opportunity_id": oid,
                "trajectory_id": tid,
                "policy": policy,
                "candidate": dict(candidate),
                "trade": dict(trade)
            })

    summaries = []

    for key, trades in sorted(portfolios.items()):

        symbol, horizon, policy = key

        summaries.append({
            "symbol": symbol,
            "terminal_minutes": horizon,
            "policy": policy,
            "metrics": engine.metrics(trades)
        })

    stats["economic_executions"] = len(executions)

    stats["portfolio_benchmarks"] = len(summaries)

    return {
        "executions": executions,
        "protection_decision_audit": decision_audit,
        "portfolios": summaries,
        "stats": dict(stats)
    }


def run_historical(
    sources,
    cutoff=DEVELOPMENT_CUTOFF
):
    """Unified autonomous historical research interface.

    No archived labels or historical trading decisions
    are accepted as inputs.

    This interface does not authorize prospective validation,
    real-time execution, paper orders or live orders.
    """

    sessions, episodes, lessons, market_stats = (
        generate_market_inputs(
            sources,
            cutoff
        )
    )

    curriculum = education.generate_education(
        sessions,
        episodes.values(),
        lessons.values()
    )

    professor = entry.EntryProfessor(
        list(lessons.values()),
        curriculum["structural_targets"],
        curriculum["economic_targets"]
    )

    guardian = protection.ProtectionProfessor(
        curriculum["position_curriculum"],
        curriculum["deterioration_targets"]
    )

    qualification = qualify_opportunities(
        sessions,
        episodes,
        professor
    )

    selection = select_opportunities(
        sessions,
        qualification["associations"]
    )

    economics = execute_portfolios(
        qualification["cases"],
        selection["portfolio_selected"],
        guardian
    )

    summary = dict(market_stats)

    summary.update(
        qualification["stats"]
    )

    summary.update(
        economics["stats"]
    )

    summary.update({
        "structural_targets":
            len(curriculum["structural_targets"]),

        "economic_targets":
            len(curriculum["economic_targets"]),

        "deterioration_targets":
            len(curriculum["deterioration_targets"]),

        "position_curriculum":
            len(curriculum["position_curriculum"]),

        "professor_accepted":
            len(selection["professor_accepted"]),

        "professor_blocked":
            len(selection["professor_blocked"]),

        "physical_opportunities":
            len(selection["physical_opportunities"]),

        "portfolio_selected":
            len(selection["portfolio_selected"]),

        "portfolio_blocked":
            len(selection["portfolio_blocked"])
    })

    summary["educational_targets"] = (
        summary["structural_targets"]
        + summary["economic_targets"]
        + summary["deterioration_targets"]
    )

    return {
        "version": VERSION,
        "mode": MODE,
        "development_cutoff": cutoff,
        "summary": summary,
        "r2_counts": qualification["r2_counts"],
        "model_counts": qualification["model_counts"],
        "entry_examinations": qualification["examinations"],
        "education": curriculum,
        "selection": selection,
        "executions": economics["executions"],
        "portfolios": economics["portfolios"],
        "protection_decision_audit":
            economics["protection_decision_audit"],
        "live_orders": False,
        "paper_orders": False
    }


def self_test():

    validate_cutoff("2026-11-30")

    try:

        validate_cutoff("2026-12-01")

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Protected cutoff accepted"
        )

    rows = [
        {
            "available_time":
                "2026-06-08T15:50:00"
        },
        {
            "available_time":
                "2026-06-08T15:55:00"
        },
        {
            "available_time":
                "2026-06-08T16:00:00"
        }
    ]

    assert execution_eligible(
        rows, 0,
        "2026-06-08T15:50:00"
    )

    assert not execution_eligible(
        rows, 1,
        "2026-06-08T15:55:00"
    )

    assert not execution_eligible(
        rows, 2,
        "2026-06-08T16:00:00"
    )

    try:

        execution_eligible(
            rows, 0,
            "2026-06-08T15:45:00"
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Invalid decision time accepted"
        )

    accepted, blocked = chronological_select(
        {}, {}
    )

    assert accepted == []
    assert blocked == []

    selected = select_opportunities(
        {}, []
    )

    assert all(
        not value
        for value in selected.values()
    )

    assert education.self_test()

    assert MODE == "HISTORICAL_RESEARCH_ONLY"

    return True
