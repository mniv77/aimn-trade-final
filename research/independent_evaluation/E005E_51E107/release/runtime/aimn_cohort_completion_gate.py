
"""Independent cohort completion safeguard.

No market acquisition.
No protected data loading.
No trading decisions.
"""

from datetime import datetime,date,time,timedelta,timezone
from zoneinfo import ZoneInfo

VERSION="E005E.5.1E.10.3G.1"
MODE="COHORT_COMPLETION_GATE"

EASTERN=ZoneInfo("America/New_York")


def require(condition,message):

    if not condition:
        raise ValueError(message)


def completion_boundary(cohort):

    final=date.fromisoformat(cohort["last_day"])

    return datetime.combine(
        final+timedelta(days=1),
        time.min,
        tzinfo=EASTERN
    )


def eligible_at(
    policy,
    cohort_name,
    completed_cohorts,
    as_of
):

    require(
        isinstance(as_of,datetime)
        and as_of.utcoffset() is not None,
        "Timezone-aware clock required"
    )

    cohorts=policy["cohorts"]

    names=[c["name"] for c in cohorts]

    completed=list(completed_cohorts)

    require(
        len(set(names))==len(names),
        "Duplicate cohort definitions"
    )

    require(
        completed==names[:len(completed)]
        and len(completed)<len(names),
        "Invalid completed cohort history"
    )

    index=len(completed)

    cohort=cohorts[index]

    require(
        cohort_name==cohort["name"],
        "Unexpected next cohort"
    )

    boundary=completion_boundary(cohort)

    require(
        as_of>=boundary,
        "Protected cohort not yet completed"
    )

    return {
        "cohort":cohort_name,
        "completed_cohorts":completed,
        "completion_boundary":boundary.isoformat(),
        "expected_sessions":list(
            cohort["expected_full_sessions"]
        ),
        "calendar_eligible":True,
        "data_access_authorized":False
    }


def current_eligibility(
    policy,
    cohort_name,
    completed_cohorts
):

    return eligible_at(
        policy,
        cohort_name,
        completed_cohorts,
        datetime.now(timezone.utc)
    )
