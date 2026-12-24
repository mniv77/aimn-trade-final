
"""Scoped independent evaluation date authorization.

First cohort only.
Default state sealed.
No acquisition, execution or brokerage authority.
"""

import hashlib,json

from pathlib import Path
from datetime import datetime,timezone
from contextvars import ContextVar
from contextlib import contextmanager

from aimn_cohort_completion_gate import (
    eligible_at,
    completion_boundary
)

VERSION="E005E.5.1E.10.3I.5A"

POLICY_PIN="118e54fed03ac5edd682776f73b9a5d64fb2ed04a08c7ad01a946b9053bf50f5"

_scope=ContextVar(
    "independent_runtime_scope",
    default=None
)


def require(condition,message):

    if not condition:
        raise ValueError(message)


def _now():

    return datetime.now(timezone.utc)


def runtime_allows(day):

    active=_scope.get()

    if active is None:
        return False

    dates,boundary=active

    return (
        day in dates
        and _now()>=boundary
    )


@contextmanager
def first_cohort_scope(
    policy_path,
    cohort_name
):

    require(
        _scope.get() is None,
        "Nested authorization prohibited"
    )

    raw=Path(policy_path).read_bytes()

    require(
        hashlib.sha256(raw).hexdigest()==POLICY_PIN,
        "Frozen policy fingerprint mismatch"
    )

    policy=json.loads(raw)

    cohort=policy["cohorts"][0]

    require(
        cohort_name==cohort["name"]=="AM3_AP",
        "Only first cohort supported"
    )

    eligibility=eligible_at(
        policy,
        cohort_name,
        [],
        _now()
    )

    require(
        eligibility["calendar_eligible"] is True,
        "Calendar eligibility required"
    )

    dates=frozenset(
        cohort["expected_full_sessions"]
    )

    require(
        len(dates)==20,
        "Unexpected session coverage"
    )

    boundary=completion_boundary(cohort)

    token=_scope.set(
        (dates,boundary)
    )

    try:

        yield {
            "cohort":cohort_name,
            "authorized_runtime_dates":len(dates),
            "data_access_authorized":False,
            "execution_authorized":False
        }

    finally:

        _scope.reset(token)


@contextmanager
def sequential_cohort_scope(
    policy_path,
    cohort_name,
    completed_cohorts
):

    require(
        _scope.get() is None,
        "Nested authorization prohibited"
    )

    raw=Path(policy_path).read_bytes()

    require(
        hashlib.sha256(raw).hexdigest()==POLICY_PIN,
        "Frozen policy fingerprint mismatch"
    )

    policy=json.loads(raw)

    names = [
        item["name"] for item in policy["cohorts"]
    ]

    require(
        isinstance(completed_cohorts, (list, tuple)),
        "Invalid completed cohort history"
    )

    completed = list(completed_cohorts)

    require(
        len(completed) < len(names)
        and completed == names[:len(completed)],
        "Invalid completed cohort history"
    )

    require(
        cohort_name == names[len(completed)],
        "Unexpected next cohort"
    )

    cohort = policy["cohorts"][len(completed)]

    eligibility=eligible_at(
        policy,
        cohort_name,
        completed,
        _now()
    )

    require(
        eligibility["calendar_eligible"] is True,
        "Calendar eligibility required"
    )

    dates=frozenset(
        cohort["expected_full_sessions"]
    )

    require(
        len(dates)==20,
        "Unexpected session coverage"
    )

    boundary=completion_boundary(cohort)

    token=_scope.set(
        (dates,boundary)
    )

    try:

        yield {
            "cohort":cohort_name,
            "authorized_runtime_dates":len(dates),
            "data_access_authorized":False,
            "execution_authorized":False
        }

    finally:

        _scope.reset(token)


@contextmanager
def completed_recovery_scope(
    policy_path,
    completed_cohorts
):
    require(
        _scope.get() is None,
        "Nested authorization prohibited"
    )

    raw = Path(policy_path).read_bytes()

    require(
        hashlib.sha256(raw).hexdigest() == POLICY_PIN,
        "Frozen policy fingerprint mismatch"
    )

    policy = json.loads(raw)

    names = [
        item["name"] for item in policy["cohorts"]
    ]

    require(
        isinstance(completed_cohorts, (list, tuple)),
        "Invalid recovery history"
    )

    completed = list(completed_cohorts)

    require(
        0 < len(completed) <= len(names)
        and completed == names[:len(completed)],
        "Invalid recovery history"
    )

    selected = policy["cohorts"][:len(completed)]

    boundary = completion_boundary(selected[-1])

    require(
        _now() >= boundary,
        "Recovery cohort not yet completed"
    )

    dates = frozenset(
        day
        for cohort in selected
        for day in cohort["expected_full_sessions"]
    )

    require(
        len(dates) == 20 * len(completed),
        "Invalid recovery date coverage"
    )

    token = _scope.set((dates, boundary))

    try:
        yield {
            "completed_cohorts": completed,
            "recovery_dates": len(dates),
            "execution_authorized": False
        }

    finally:
        _scope.reset(token)
