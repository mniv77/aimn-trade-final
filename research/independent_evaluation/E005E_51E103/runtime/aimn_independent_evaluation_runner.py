
"""Chronological independent evaluation runner.

Research candidate. No market acquisition or broker access.
Synthetic integration testing only.
"""

from datetime import datetime,timedelta
from copy import deepcopy

from aimn_independent_data_intake import validate_cohort
from aimn_independent_economic_report import independent_report

VERSION="E005E.5.1E.10.3F.2"
MODE="SYNTHETIC_INTEGRATION_ONLY"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def process_cohort(
    journal,
    data,
    policy,
    cohort_name,
    completed_cohorts
):

    names=[c["name"] for c in policy["cohorts"]]

    completed=list(completed_cohorts)

    require(
        completed==names[:len(completed)],
        "Invalid completed cohort order"
    )

    require(
        len(completed)<len(names)
        and names[len(completed)]==cohort_name,
        "Unexpected next cohort"
    )

    validated=validate_cohort(
        data,policy,cohort_name
    )

    sessions=validated["sessions"]

    days=sorted(sessions)

    require(
        journal.engine.day_finished,
        "Previous session unfinished"
    )

    require(
        journal.engine.day is None
        or journal.engine.day<days[0],
        "Nonchronological cohort"
    )

    initial_sequence=journal.sequence

    initial_executions=deepcopy(
        journal.engine.executor.executions
    )

    initial_days=set(
        journal.engine.completed_days
    )

    initial_open=(
        journal.engine.executor.open_events_received
    )

    initial_close=(
        journal.engine.executor.close_events_received
    )

    submitted=0

    def submit(body):

        nonlocal submitted

        result=journal.append(body)

        require(
            result["status"]=="COMMITTED",
            "Unexpected journal event status"
        )

        submitted+=1

        require(
            journal.sequence==
            initial_sequence+submitted,
            "Journal sequence mismatch"
        )

    for day in days:

        symbols=sorted(sessions[day])

        submit({
            "kind":"BEGIN",
            "day":day,
            "sources":[
                [symbol,cohort_name]
                for symbol in symbols
            ]
        })

        population=journal.engine.population_counts()

        for i in range(78):

            for symbol in symbols:

                candle=sessions[day][symbol][i]

                submit({
                    "kind":"OPEN",
                    "symbol":symbol,
                    "cohort":cohort_name,
                    "timestamp":candle["timestamp"],
                    "opening":candle["open"]
                })

            for symbol in symbols:

                candle=sessions[day][symbol][i]

                available=(
                    datetime.fromisoformat(
                        candle["timestamp"]
                    )+timedelta(minutes=5)
                ).isoformat()

                submit({
                    "kind":"CLOSE",
                    "symbol":symbol,
                    "cohort":cohort_name,
                    "candle":candle,
                    "available_time":available
                })

            require(
                journal.engine.population_counts()==population,
                "Intraday educational contamination"
            )

        submit({
            "kind":"FINISH",
            "day":day
        })

    engine=journal.engine

    require(
        engine.day_finished,
        "Unfinished cohort"
    )

    require(
        not engine.executor.pending_opens,
        "Unresolved opening events"
    )

    require(
        not any(engine.executor.active.values()),
        "Unresolved simulated positions"
    )

    require(
        set(engine.completed_days)==
        initial_days.union(days),
        "Completed session accounting mismatch"
    )

    require(
        engine.executor.open_events_received-initial_open==
        validated["candles"],
        "Opening event accounting mismatch"
    )

    require(
        engine.executor.close_events_received-initial_close==
        validated["candles"],
        "Completed event accounting mismatch"
    )

    require(
        engine.executor.executions[:len(initial_executions)]
        ==initial_executions,
        "Earlier execution records modified"
    )

    expected_events=(
        2*validated["candles"]+2*len(days)
    )

    require(
        submitted==expected_events,
        "Cohort event accounting mismatch"
    )

    completed.append(cohort_name)

    return {
        "cohort":cohort_name,
        "completed_cohorts":completed,
        "calendar_sessions":len(days),
        "candles":validated["candles"],
        "committed_events":submitted,
        "journal_sequence":journal.sequence,
        "journal_head":journal.head,
        "educational_population":
            engine.population_counts(),
        "new_executions":
            len(engine.executor.executions)
            -len(initial_executions)
    }


def economic_report(
    journal,
    policy,
    protocol,
    completed_cohorts
):

    require(
        journal.engine.day_finished,
        "Incomplete session"
    )

    return independent_report(
        journal.engine.executor.executions,
        policy,
        protocol,
        completed_cohorts
    )
