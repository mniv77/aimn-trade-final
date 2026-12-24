
"""Independent economic reporting.

Evaluation only. No market acquisition or trading decisions.
Historical executions are excluded from independent metrics.
"""

import math

from collections import defaultdict
from copy import deepcopy
from datetime import datetime

from aimn_ai_vision_engine import metrics
from aimn_ai_vision_orchestrator import candidate_order

VERSION = "E005E.5.1E.10.3D"
MODE = "INDEPENDENT_REPORTING_ONLY"

X0 = "X0_ORIGINAL"
P1 = "P1_NEVER_PROFITABLE"

CUTOFF = "2026-11-30"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def valid_time(value):

    dt=datetime.fromisoformat(value)

    require(
        dt.tzinfo is None and dt.isoformat()==value,
        "Noncanonical execution timestamp"
    )

    return dt


def independent_report(
    executions,
    policy,
    protocol,
    completed_cohorts
):

    cohorts=policy["cohorts"]

    names=[c["name"] for c in cohorts]

    completed=list(completed_cohorts)

    require(
        completed==names[:len(completed)]
        and len(completed)<=len(names),
        "Nonchronological cohort declaration"
    )

    day_map={}

    for cohort in cohorts:

        for day in cohort["expected_full_sessions"]:

            require(
                day not in day_map,
                "Overlapping cohort dates"
            )

            day_map[day]=cohort["name"]

    historical=0
    independent=[]
    seen=set()
    pairs=defaultdict(dict)

    for record in executions:

        r=deepcopy(record)

        candidate=r["candidate"]
        trade=r["trade"]

        day=candidate["session"]

        entry=valid_time(trade["entry_time"])
        exit=valid_time(trade["exit_time"])

        require(
            entry.date().isoformat()==day
            and exit.date().isoformat()==day,
            "Execution session mismatch"
        )

        require(
            exit>=entry,
            "Exit precedes entry"
        )

        if day<CUTOFF:
            historical+=1
            continue

        require(
            day in day_map,
            "Execution outside authorized sessions"
        )

        cohort=day_map[day]

        require(
            cohort in completed,
            "Execution from incomplete cohort"
        )

        require(
            r["policy"] in (X0,P1),
            "Unknown execution policy"
        )

        require(
            candidate["symbol"] in (
                "NVDA","AAPL"
            ),
            "Unknown portfolio symbol"
        )

        require(
            candidate["terminal_minutes"] in (30,60),
            "Unknown portfolio horizon"
        )

        require(
            math.isfinite(trade["net_pct"]),
            "Invalid net result"
        )

        for field in ("entry_price","exit_price"):

            require(
                math.isfinite(trade[field])
                and trade[field]>0,
                "Invalid execution price"
            )

        oid=r["opportunity_id"]

        require(
            oid==candidate["opportunity_id"],
            "Opportunity identity mismatch"
        )

        require(
            r["trajectory_id"]==candidate["trajectory_id"],
            "Trajectory identity mismatch"
        )

        identity=(oid,r["policy"])

        require(
            identity not in seen,
            "Duplicate independent execution"
        )

        seen.add(identity)

        r["evaluation_cohort"]=cohort

        pairs[oid][r["policy"]]=r

        independent.append(r)

    for oid,pair in pairs.items():

        require(
            set(pair)=={X0,P1},
            "Unmatched independent execution"
        )

        a,b=pair[X0],pair[P1]

        require(
            a["candidate"]==b["candidate"],
            "Paired candidate mismatch"
        )

        require(
            a["trade"]["entry_time"]==
            b["trade"]["entry_time"]
            and a["trade"]["entry_price"]==
            b["trade"]["entry_price"],
            "Paired entry mismatch"
        )

    independent.sort(
        key=lambda r:(
            candidate_order(r["candidate"]),
            r["policy"]
        )
    )

    def summarize(records):

        groups=defaultdict(list)

        for r in records:

            c=r["candidate"]

            key=(
                c["symbol"],
                c["terminal_minutes"],
                r["policy"]
            )

            groups[key].append(r["trade"])

        result=[]

        for symbol in ("AAPL","NVDA"):

            for horizon in (30,60):

                for execution_policy in (X0,P1):

                    key=(
                        symbol,horizon,execution_policy
                    )

                    result.append({
                        "symbol":symbol,
                        "terminal_minutes":horizon,
                        "policy":execution_policy,
                        "metrics":metrics(groups[key])
                    })

        return result

    pooled=summarize(independent)

    primary=protocol["primary_portfolio"]

    def primary_metrics(execution_policy):

        for row in pooled:

            if (
                row["symbol"]==primary["symbol"]
                and row["terminal_minutes"]==
                    primary["terminal_minutes"]
                and row["policy"]==execution_policy
            ):
                return row["metrics"]

        raise RuntimeError("Primary portfolio missing")

    protected=primary_metrics(P1)
    original=primary_metrics(X0)

    criteria=protocol["economic_acceptance"]

    pf=protected["profit_factor"]

    checks={
        "minimum_trades":
            protected["trades"]>=
            criteria["minimum_pooled_primary_trades"],

        "positive_net":
            protected["net_pp"]>0,

        "profit_factor":
            (
                pf is not None
                and pf>=criteria["minimum_profit_factor"]
            ) or (
                pf is None
                and protected["winners"]>0
                and protected["losers"]==0
            ),

        "drawdown":
            protected["drawdown_pp"]<=
            criteria["maximum_drawdown_pp"],

        "protection_improvement":
            protected["net_pp"]>original["net_pp"],

        "extra_cost_005":
            protected["extra_cost_005_net_pp"]>0,

        "extra_cost_010":
            protected["extra_cost_010_net_pp"]>0
    }

    if completed!=names:

        status="EXAMINATION_INCOMPLETE"

    elif not checks["minimum_trades"]:

        status="INSUFFICIENT_EVIDENCE"

    elif not all(checks.values()):

        status="NOT_QUALIFIED"

    else:

        status="ECONOMIC_CRITERIA_PASSED"

    primary_nets=[
        r["trade"]["net_pct"]
        for r in independent
        if r["candidate"]["symbol"]==primary["symbol"]
        and r["candidate"]["terminal_minutes"]==
            primary["terminal_minutes"]
        and r["policy"]==P1
    ]

    wins=[x for x in primary_nets if x>0]

    concentration=(
        max(wins)/sum(wins)
        if wins else None
    )

    return {
        "version":VERSION,
        "mode":MODE,
        "historical_executions_excluded":historical,
        "independent_executions":len(independent),
        "matched_independent_opportunities":len(pairs),
        "completed_cohorts":completed,
        "cohort_reports":[
            {
                "cohort":name,
                "portfolios":summarize([
                    r for r in independent
                    if r["evaluation_cohort"]==name
                ])
            }
            for name in completed
        ],
        "pooled_portfolios":pooled,
        "primary_protected":protected,
        "primary_original":original,
        "primary_protection_improvement_pp":round(
            protected["net_pp"]-original["net_pp"],8
        ),
        "largest_winner_share_of_gross_profit":
            concentration,
        "economic_acceptance_checks":checks,
        "economic_status":status,
        "operational_qualification":
            "REQUIRES_SEPARATE_VERIFICATION",
        "independent_execution_records":independent,
        "research_only":True,
        "orders":False
    }
