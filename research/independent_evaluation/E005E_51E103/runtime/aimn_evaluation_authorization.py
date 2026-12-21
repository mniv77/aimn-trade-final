
"""Sealed independent evaluation authorization.

No protected session is authorized in this version.
Historical development dates remain permitted.
No market data loading or trading decisions.
"""

from datetime import date

VERSION = "E005E.5.1E.10.2B"

MODE = "SEALED_EVALUATION_ONLY"

DEVELOPMENT_CUTOFF = "2026-11-30"


def evaluation_date_allowed(day):

    if not isinstance(day, str):
        return False

    try:
        parsed = date.fromisoformat(day)
    except ValueError:
        return False

    if parsed.isoformat() != day:
        return False

    return day < DEVELOPMENT_CUTOFF or runtime_allows(day)


from aimn_scoped_runtime_authorization import runtime_allows
