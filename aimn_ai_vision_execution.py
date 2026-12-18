"""AIMn independent chronological execution foundation.

VERSION E005E.5.1D.4B.1B

Historically reconstructed and verified in
ACADEMY-E005E.5.1D.4A.

Research simulation only.
No broker connectivity.
No production integration.
No live orders.

SHORT direction only.

Retrospective economic samples must never
be used as causal trading features.

Intrabar stop timestamps identify candle completion,
not the exact physical execution time.

Synthetic floating-point price assertions use
numerical tolerance without changing stop mathematics.
"""

import math
from datetime import datetime, timedelta

VERSION = "E005E.5.1D.4B.1B"

FEE = 0.25
STOP = 1.50
HORIZONS = (30,60)
MANDATORY_EXIT = "15:55"


def stamp(value):

    return datetime.fromisoformat(
        str(value)
    )


def iso(value):

    return stamp(value).isoformat()


def net(entry,price):

    assert math.isfinite(entry)
    assert math.isfinite(price)

    assert entry > 0
    assert price > 0

    return round(
        100.0*(entry-price)/entry-FEE,
        8
    )


def protective_stop_price(entry):

    assert math.isfinite(entry)
    assert entry > 0

    return entry*(1+STOP/100)


def mandatory_terminal(decision):

    return stamp(decision).replace(
        hour=15,
        minute=55,
        second=0,
        microsecond=0
    )


def effective_terminal(decision,horizon):

    if horizon not in HORIZONS:

        raise ValueError(
            "Unsupported execution horizon"
        )

    decision = stamp(decision)

    return min(
        decision+timedelta(minutes=horizon),
        mandatory_terminal(decision)
    )


def validate_session(rows):

    if not rows:

        return

    day = str(rows[0]["session"])

    for j,row in enumerate(rows):

        assert str(row["session"]) == day
        assert row["session_bar"] == j

        opening = stamp(row["candle_time"])
        available = stamp(row["available_time"])

        assert opening.date().isoformat() == day

        assert (
            available-opening
            == timedelta(minutes=5)
        )

        if j>0:

            assert (
                opening
                -stamp(rows[j-1]["candle_time"])
                == timedelta(minutes=5)
            )

        for field in (
            "open","high","low","close"
        ):

            value = row[field]

            assert math.isfinite(value)
            assert value > 0

        assert row["high"] >= max(
            row["open"],
            row["close"],
            row["low"]
        )

        assert row["low"] <= min(
            row["open"],
            row["close"]
        )


def simulate(rows,decision_index,horizon):

    """Retrospective X0 educational execution.

    Exit priority:
        1. Gap protective stop.
        2. Scheduled terminal liquidation.
        3. Optional educational exit sample.
        4. Intrabar protective stop.
    """

    if horizon not in HORIZONS:

        raise ValueError(
            "Unsupported execution horizon"
        )

    assert 0 <= decision_index < len(rows)

    decision = stamp(
        rows[decision_index]["available_time"]
    )

    mandatory = mandatory_terminal(decision)

    terminal = effective_terminal(
        decision,horizon
    )

    entry_index = decision_index+1

    result = {
        "trade":None,
        "effective_terminal":terminal.isoformat(),
        "economic_samples":[]
    }

    if decision >= mandatory:

        return result

    if entry_index >= len(rows):

        return result

    entry_row = rows[entry_index]

    if entry_row["session"] != (
        rows[decision_index]["session"]
    ):

        return result

    entry_time = stamp(
        entry_row["candle_time"]
    )

    assert entry_time == decision

    entry = entry_row["open"]

    stop_price = protective_stop_price(entry)

    samples = []

    exit_time = None
    exit_price = None
    exit_reason = None
    stop_hit = False

    for j in range(entry_index,len(rows)):

        row = rows[j]

        now = stamp(row["candle_time"])

        assert row["session"] == (
            entry_row["session"]
        )

        opening = row["open"]

        if opening >= stop_price:

            exit_time = now.isoformat()
            exit_price = opening
            exit_reason = "GAP_STOP"
            stop_hit = True

            break

        if now >= terminal:

            exit_time = now.isoformat()
            exit_price = opening
            exit_reason = "SCHEDULED_TERMINAL"

            break

        if j > entry_index:

            samples.append({
                "available_time":now.isoformat(),
                "net_pct":net(entry,opening),
                "sample_type":"DISCRETIONARY"
            })

        if row["high"] >= stop_price:

            exit_time = iso(row["available_time"])
            exit_price = stop_price
            exit_reason = "INTRABAR_STOP"
            stop_hit = True

            break

    assert exit_reason is not None, (
        "Incomplete educational trajectory"
    )

    final_net = net(entry,exit_price)

    samples.append({
        "available_time":exit_time,
        "net_pct":final_net,
        "sample_type":"TERMINAL"
    })

    positive = [
        s for s in samples
        if s["net_pct"] > 0
    ]

    first_positive = (
        {
            "available_time":
                positive[0]["available_time"],
            "net_pct":
                positive[0]["net_pct"]
        }
        if positive else None
    )

    result["trade"] = {
        "entry_time":entry_time.isoformat(),
        "entry_price":entry,
        "exit_time":exit_time,
        "exit_price":exit_price,
        "exit_reason":exit_reason,
        "stop_hit":stop_hit,
        "net_pct":final_net,
        "best_sampled_exit_net_oracle":
            max(s["net_pct"] for s in samples),
        "sampled_profitable_exit_available":
            bool(positive),
        "first_positive_exit_sample":
            first_positive,
        "sampled_exit_count":len(samples)
    }

    result["economic_samples"] = samples

    return result


def simulate_episode(rows,episode,horizon):

    validate_session(rows)

    j = episode["start_session_index"]

    assert rows[j]["session"] == episode["session"]

    assert iso(
        rows[j]["available_time"]
    ) == episode["start_time"]

    return simulate(rows,j,horizon)


def self_test():

    def close(a,b):

        return math.isclose(
            a,b,
            rel_tol=1e-12,
            abs_tol=1e-12
        )

    assert net(100.0,100.0) == -0.25
    assert net(100.0,99.0) == 0.75
    assert net(100.0,101.5) == -1.75

    assert close(
        protective_stop_price(100.0),
        101.5
    )

    print("Floating-point price safeguards: PASS")

    def test_rows():

        start = stamp(
            "2026-01-05T09:30:00"
        )

        rows = []

        for j in range(78):

            t = start+timedelta(
                minutes=j*5
            )

            rows.append({
                "session":"2026-01-05",
                "session_bar":j,
                "candle_time":t.isoformat(),
                "available_time":(
                    t+timedelta(minutes=5)
                ).isoformat(),
                "open":100.0,
                "high":100.1,
                "low":99.9,
                "close":100.0
            })

        return rows

    rows = test_rows()

    validate_session(rows)

    x = simulate(rows,0,30)["trade"]

    assert x["entry_time"] == (
        "2026-01-05T09:35:00"
    )

    assert x["exit_time"] == (
        "2026-01-05T10:05:00"
    )

    assert x["exit_reason"] == (
        "SCHEDULED_TERMINAL"
    )

    assert x["net_pct"] == -0.25

    assert x["sampled_exit_count"] == 6

    print("Next-open entry and terminal exit: PASS")

    rows = test_rows()

    rows[1]["high"] = 102.0

    x = simulate(rows,0,30)["trade"]

    assert x["stop_hit"]

    assert x["exit_reason"] == "INTRABAR_STOP"

    assert close(
        x["exit_price"],101.5
    )

    assert x["net_pct"] == -1.75

    assert x["exit_time"] == (
        "2026-01-05T09:40:00"
    )

    print("Intrabar protective stop: PASS")

    rows = test_rows()

    rows[2]["open"] = 102.0
    rows[2]["high"] = 102.1

    x = simulate(rows,0,30)["trade"]

    assert x["exit_reason"] == "GAP_STOP"

    assert close(
        x["exit_price"],102.0
    )

    assert x["net_pct"] == -2.25

    assert x["sampled_exit_count"] == 1

    print("Gap protective stop: PASS")

    rows = test_rows()

    rows[7]["open"] = 102.0
    rows[7]["high"] = 102.1

    x = simulate(rows,0,30)["trade"]

    assert x["exit_reason"] == "GAP_STOP"

    assert x["exit_time"] == (
        "2026-01-05T10:05:00"
    )

    print("Gap stop precedence: PASS")

    rows = test_rows()

    x = simulate(rows,74,60)["trade"]

    assert x["exit_time"] == (
        "2026-01-05T15:55:00"
    )

    assert simulate(
        rows,76,30
    )["trade"] is None

    assert simulate(
        rows,77,60
    )["trade"] is None

    print("Session liquidation and late-entry rejection: PASS")

    rows = test_rows()

    rows[2]["open"] = 99.0
    rows[2]["low"] = 98.9

    result = simulate(
        rows,0,30
    )

    x = result["trade"]

    assert x["sampled_profitable_exit_available"]

    assert x["first_positive_exit_sample"] == {
        "available_time":
            "2026-01-05T09:40:00",
        "net_pct":0.75
    }

    assert x["best_sampled_exit_net_oracle"] == 0.75

    print("Retrospective economic attribution: PASS")

    rows = test_rows()

    episode = {
        "session":"2026-01-05",
        "start_session_index":0,
        "start_time":
            "2026-01-05T09:35:00"
    }

    assert simulate_episode(
        rows,episode,30
    ) == simulate(rows,0,30)

    print("Precursor execution interface: PASS")

    try:

        simulate(rows,0,45)

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Unsupported horizon accepted"
        )

    print("Unsupported horizon rejection: PASS")

    rows = test_rows()

    try:

        simulate(rows[:3],0,30)

    except AssertionError:

        pass

    else:

        raise AssertionError(
            "Incomplete trajectory accepted"
        )

    print("Incomplete trajectory safeguard: PASS")

    print("Execution module self-test: PASS")

