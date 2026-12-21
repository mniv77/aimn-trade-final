
"""Strict independent evaluation input validation.

No market acquisition.
No trading decisions.
No protected data access.
"""

import math

from datetime import datetime,timedelta

VERSION="E005E.5.1E.10.3E"

MODE="INDEPENDENT_INTAKE_ONLY"

FIELDS={
    "timestamp","open","high","low","close","volume"
}


def require(condition,message):

    if not condition:
        raise ValueError(message)


def validate_cohort(data,policy,cohort_name):

    matches=[
        c for c in policy["cohorts"]
        if c["name"]==cohort_name
    ]

    require(len(matches)==1,"Unknown cohort")

    cohort=matches[0]

    days=cohort["expected_full_sessions"]

    symbols=cohort["expected_symbols"]

    require(
        isinstance(data,dict),
        "Invalid input container"
    )

    require(
        set(data)==set(symbols),
        "Unexpected or missing symbols"
    )

    grid={}

    for day in days:

        start=datetime.fromisoformat(
            day+"T09:30:00"
        )

        for i in range(78):

            stamp=(
                start+timedelta(minutes=5*i)
            ).isoformat()

            grid[stamp]=day

    sessions={day:{} for day in days}

    count=0

    for symbol in symbols:

        rows=data[symbol]

        require(
            isinstance(rows,list),
            "Invalid candle collection"
        )

        require(
            len(rows)==len(grid),
            "Incorrect candle count"
        )

        seen=set()
        previous=None

        for row in rows:

            require(
                isinstance(row,dict)
                and set(row)==FIELDS,
                "Invalid candle fields"
            )

            stamp=row["timestamp"]

            require(
                isinstance(stamp,str)
                and stamp in grid,
                "Unexpected candle timestamp"
            )

            require(
                stamp not in seen,
                "Duplicate candle"
            )

            require(
                previous is None or stamp>previous,
                "Nonchronological candles"
            )

            seen.add(stamp)
            previous=stamp

            for field in (
                "open","high","low","close","volume"
            ):

                value=row[field]

                require(
                    isinstance(value,(int,float))
                    and not isinstance(value,bool)
                    and math.isfinite(value),
                    "Invalid numeric candle value"
                )

            o=row["open"]
            h=row["high"]
            l=row["low"]
            c=row["close"]
            v=row["volume"]

            require(
                min(o,h,l,c)>0,
                "Nonpositive price"
            )

            require(
                l<=min(o,c)
                and h>=max(o,c)
                and h>=l,
                "Invalid OHLC geometry"
            )

            require(
                v>=0 and int(v)==v,
                "Invalid volume"
            )

            day=grid[stamp]

            sessions[day].setdefault(
                symbol,[]
            ).append(dict(row))

            count+=1

        require(
            seen==set(grid),
            "Incomplete timestamp grid"
        )

    for day in days:

        require(
            set(sessions[day])==set(symbols),
            "Incomplete symbol session"
        )

        for symbol in symbols:

            require(
                len(sessions[day][symbol])==78,
                "Incomplete regular session"
            )

    require(
        count==cohort["expected_candles"],
        "Cohort candle count mismatch"
    )

    return {
        "cohort":cohort_name,
        "calendar_sessions":len(days),
        "symbol_sessions":len(days)*len(symbols),
        "candles":count,
        "sessions":sessions
    }
