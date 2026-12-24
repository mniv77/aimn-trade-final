
"""Validate final independent report structure.

No economic calculation or trading decisions.
"""

COHORTS = ["AM3_AP", "DUU", "CL5"]

CHECKS = {
    "minimum_trades",
    "positive_net",
    "profit_factor",
    "drawdown",
    "protection_improvement",
    "extra_cost_005",
    "extra_cost_010"
}


def require(condition, message):

    if not condition:
        raise ValueError(message)


def validate_final_report(report):

    require(
        isinstance(report, dict),
        "Invalid final report"
    )

    require(
        report["completed_cohorts"] == COHORTS,
        "Incomplete final report history"
    )

    require(
        report["historical_executions_excluded"] == 178,
        "Historical economic exclusion mismatch"
    )

    require(
        [r["cohort"] for r in report["cohort_reports"]]
        == COHORTS,
        "Incomplete cohort reporting"
    )

    require(
        len(report["pooled_portfolios"]) == 8,
        "Incomplete pooled portfolios"
    )

    require(
        all(
            len(r["portfolios"]) == 8
            for r in report["cohort_reports"]
        ),
        "Incomplete distinct cohort portfolios"
    )

    require(
        isinstance(report["primary_protected"], dict)
        and isinstance(report["primary_original"], dict),
        "Missing primary portfolio comparison"
    )

    checks = report["economic_acceptance_checks"]

    require(
        set(checks) == CHECKS,
        "Economic acceptance criteria mismatch"
    )

    require(
        all(type(v) is bool for v in checks.values()),
        "Invalid economic acceptance result"
    )

    require(
        report["independent_executions"]
        == len(report["independent_execution_records"]),
        "Independent execution accounting mismatch"
    )

    require(
        report["independent_executions"]
        == 2 * report["matched_independent_opportunities"],
        "Independent policy pairing mismatch"
    )

    require(
        report["economic_status"] in (
            "INSUFFICIENT_EVIDENCE",
            "NOT_QUALIFIED",
            "ECONOMIC_CRITERIA_PASSED"
        ),
        "Invalid final economic classification"
    )

    require(
        report["operational_qualification"]
        == "REQUIRES_SEPARATE_VERIFICATION",
        "Unexpected operational qualification"
    )

    require(
        report["research_only"] is True
        and report["orders"] is False,
        "Invalid research reporting state"
    )

    return True
