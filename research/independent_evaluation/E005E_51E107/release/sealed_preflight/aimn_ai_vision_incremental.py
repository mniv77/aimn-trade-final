
"""AIMn incremental autonomous execution foundation.

Version E005E.5.1E.9A.

Research simulation only.

The opening-price event and completed-candle event are
separate. Pending entry and exit decisions cannot obtain
future execution prices before the opening event.

No broker connectivity, paper orders or live orders.

Entry qualification and autonomous professor integration
will be implemented in subsequent operational stages.
"""

import math

from datetime import datetime, timedelta
from copy import deepcopy

import aimn_ai_vision_execution as execution


VERSION = "E005E.5.1E.9A"

MODE = "INCREMENTAL_RESEARCH_ONLY"

DEVELOPMENT_CUTOFF = "2026-11-30"


def timestamp(value):

    if not isinstance(value,str):

        raise ValueError("Timestamp must be an ISO string")

    result = datetime.fromisoformat(value)

    if result.tzinfo is not None:

        raise ValueError(
            "Expected naive exchange-local timestamp"
        )

    if result.isoformat() != value:

        raise ValueError(
            "Noncanonical timestamp"
        )

    if not evaluation_date_allowed(result.date().isoformat()):

        raise ValueError(
            "Protected prospective data excluded"
        )

    if (
        result.minute % 5
        or result.second
        or result.microsecond
    ):

        raise ValueError(
            "Timestamp is not on five-minute boundary"
        )

    return result


def price(value):

    if isinstance(value,bool):

        raise ValueError("Invalid price")

    value = float(value)

    if not math.isfinite(value) or value <= 0:

        raise ValueError("Invalid price")

    return value


class IncrementalPosition:

    """One independent research execution trajectory."""

    def __init__(self):

        self.state = "FLAT"

        self.metadata = None

        self.pending_entry_time = None

        self.entry_time = None

        self.entry_price = None

        self.stop_price = None

        self.terminal = None

        self.pending_exit_time = None

        self.pending_exit_phase = None

        self.last_completed = None

        self.current_open = None

        self.current_open_price = None

        self.trade = None

        self.events = []


    def record(self,event,now,**details):

        self.events.append({
            "event":event,
            "time":now,
            **details
        })


    def request_entry(self,metadata,decision_time):

        if self.state != "FLAT":

            raise ValueError(
                "Entry requires flat position"
            )

        if self.current_open is not None:

            raise ValueError(
                "Entry decision requires completed candle"
            )

        decision = timestamp(decision_time)

        if self.last_completed != decision_time:

            raise ValueError(
                "Entry decision must match latest completion"
            )

        if metadata["entry_time"] != decision_time:

            raise ValueError(
                "Metadata decision mismatch"
            )

        if metadata["session"] != decision_time[:10]:

            raise ValueError(
                "Entry session mismatch"
            )

        horizon = metadata["terminal_minutes"]

        if horizon not in execution.HORIZONS:

            raise ValueError(
                "Unsupported execution horizon"
            )

        expected = execution.effective_terminal(
            decision,horizon
        ).isoformat()

        terminal = metadata["effective_terminal"]

        timestamp(terminal)

        if terminal != expected:

            raise ValueError(
                "Incorrect effective terminal"
            )

        if decision_time >= terminal:

            raise ValueError(
                "Entry beyond mandatory terminal"
            )

        if decision >= execution.mandatory_terminal(
            decision
        ):

            raise ValueError(
                "Late entry prohibited"
            )

        self.metadata = deepcopy(metadata)

        self.pending_entry_time = decision_time

        self.terminal = terminal

        self.state = "PENDING_ENTRY"

        self.record(
            "ENTRY_REQUESTED",
            decision_time,
            terminal=terminal
        )


    def finish(
        self,
        now,
        exit_price,
        reason,
        stop_hit,
        early
    ):

        if self.trade is not None:

            raise ValueError(
                "Position already closed"
            )

        if self.entry_price is None:

            raise ValueError(
                "Position has no executed entry"
            )

        self.trade = {
            "entry_time":self.entry_time,

            "entry_price":self.entry_price,

            "exit_time":now,

            "exit_price":exit_price,

            "exit_reason":reason,

            "stop_hit":stop_hit,

            "early_exit":early,

            "economic_phase_at_exit":
                self.pending_exit_phase
                if early else None,

            "net_pct":execution.net(
                self.entry_price,
                exit_price
            )
        }

        self.state = "CLOSED"

        self.pending_exit_time = None

        self.record(
            "POSITION_CLOSED",
            now,
            reason=reason,
            exit_price=exit_price
        )

        return deepcopy(self.trade)


    def on_open(self,candle_time,opening):

        now = timestamp(candle_time)

        opening = price(opening)

        if self.current_open is not None:

            raise ValueError(
                "Previous candle not completed"
            )

        if self.last_completed is not None:

            if candle_time != self.last_completed:

                raise ValueError(
                    "Missing or out-of-order opening event"
                )

        if self.metadata is not None:

            if candle_time[:10] != self.metadata["session"]:

                raise ValueError(
                    "Unexpected session rollover"
                )

        if self.state == "PENDING_ENTRY":

            if candle_time != self.pending_entry_time:

                raise ValueError(
                    "Pending entry opening mismatch"
                )

            if candle_time >= self.terminal:

                raise ValueError(
                    "Pending entry beyond terminal"
                )

        if self.state == "PENDING_EXIT":

            if candle_time != self.pending_exit_time:

                raise ValueError(
                    "Pending exit opening mismatch"
                )

        self.current_open = candle_time

        self.current_open_price = opening

        if self.state == "PENDING_ENTRY":

            self.entry_time = candle_time

            self.entry_price = opening

            self.stop_price = (
                execution.protective_stop_price(
                    opening
                )
            )

            self.pending_entry_time = None

            self.state = "ACTIVE"

            self.record(
                "ENTRY_EXECUTED",
                candle_time,
                entry_price=opening,
                stop_price=self.stop_price
            )

        if self.state not in (
            "ACTIVE",
            "PENDING_EXIT"
        ):

            return None

        if opening >= self.stop_price:

            return self.finish(
                candle_time,
                opening,
                "GAP_STOP",
                True,
                False
            )

        if candle_time >= self.terminal:

            return self.finish(
                candle_time,
                opening,
                "SCHEDULED_TERMINAL",
                False,
                False
            )

        if self.state == "PENDING_EXIT":

            return self.finish(
                candle_time,
                opening,
                "P1_DISCRETIONARY_EXIT",
                False,
                True
            )

        return None


    def on_close(self,row):

        if self.current_open is None:

            raise ValueError(
                "Completed candle without opening event"
            )

        start = timestamp(
            row["candle_time"]
        )

        end = timestamp(
            row["available_time"]
        )

        if row["candle_time"] != self.current_open:

            raise ValueError(
                "Completed candle identity mismatch"
            )

        if end-start != timedelta(minutes=5):

            raise ValueError(
                "Invalid completed candle duration"
            )

        if row["session"] != row["candle_time"][:10]:

            raise ValueError(
                "Completed candle session mismatch"
            )

        opening = price(row["open"])
        high = price(row["high"])
        low = price(row["low"])
        close = price(row["close"])

        if opening != self.current_open_price:

            raise ValueError(
                "Completed candle opening mismatch"
            )

        if (
            high < max(opening,close)
            or low > min(opening,close)
            or low > high
        ):

            raise ValueError(
                "Invalid OHLC values"
            )

        self.last_completed = row["available_time"]

        self.current_open = None

        self.current_open_price = None

        if self.state == "ACTIVE":

            if high >= self.stop_price:

                return self.finish(
                    row["available_time"],
                    self.stop_price,
                    "INTRABAR_STOP",
                    True,
                    False
                )

        return None


    def protection_eligible(self,decision_time):

        timestamp(decision_time)

        return (
            self.state == "ACTIVE"

            and self.current_open is None

            and decision_time == self.last_completed

            and decision_time < self.terminal
        )


    def request_exit(self,decision_time,economic_phase):

        if not self.protection_eligible(
            decision_time
        ):

            raise ValueError(
                "Ineligible discretionary exit"
            )

        if economic_phase != "NOT_YET_PROFITABLE":

            raise ValueError(
                "Unsupported P1 economic phase"
            )

        self.pending_exit_time = decision_time

        self.pending_exit_phase = economic_phase

        self.state = "PENDING_EXIT"

        self.record(
            "EXIT_REQUESTED",
            decision_time,
            economic_phase=economic_phase
        )


    def snapshot(self):

        return deepcopy({
            "state":self.state,
            "metadata":self.metadata,
            "pending_entry_time":
                self.pending_entry_time,
            "entry_time":self.entry_time,
            "entry_price":self.entry_price,
            "stop_price":self.stop_price,
            "terminal":self.terminal,
            "pending_exit_time":
                self.pending_exit_time,
            "pending_exit_phase":
                self.pending_exit_phase,
            "last_completed":
                self.last_completed,
            "current_open":self.current_open,
            "current_open_price":
                self.current_open_price,
            "trade":self.trade,
            "events":self.events
        })


def self_test():

    day = "2026-06-08"

    def t(value):

        return day+"T"+value+":00"

    def candle(
        opening_time,
        available,
        opening=100.0,
        high=100.5,
        low=99.5,
        close=100.0
    ):

        return {
            "session":day,
            "candle_time":t(opening_time),
            "available_time":t(available),
            "open":opening,
            "high":high,
            "low":low,
            "close":close
        }

    def rejected(function,*args):

        try:

            function(*args)

        except ValueError:

            return

        raise AssertionError(
            "Invalid operation accepted"
        )

    def initial():

        p = IncrementalPosition()

        p.on_open(t("09:30"),100)

        p.on_close(
            candle("09:30","09:35")
        )

        metadata = {
            "session":day,
            "entry_time":t("09:35"),
            "terminal_minutes":30,
            "effective_terminal":t("10:05")
        }

        p.request_entry(
            metadata,t("09:35")
        )

        assert p.state == "PENDING_ENTRY"

        assert p.entry_price is None

        assert p.stop_price is None

        return p

    p = initial()

    rejected(
        p.request_entry,
        p.metadata,
        t("09:35")
    )

    rejected(
        p.on_open,
        t("09:40"),
        100
    )

    assert p.state == "PENDING_ENTRY"

    p.on_open(
        t("09:35"),
        100
    )

    assert p.state == "ACTIVE"

    assert p.entry_price == 100

    assert math.isclose(
        p.stop_price,101.5
    )

    assert not p.protection_eligible(
        t("09:40")
    )

    p.on_close(
        candle("09:35","09:40")
    )

    assert p.protection_eligible(
        t("09:40")
    )

    p.request_exit(
        t("09:40"),
        "NOT_YET_PROFITABLE"
    )

    assert p.state == "PENDING_EXIT"

    assert p.trade is None

    trade = p.on_open(
        t("09:40"),
        99
    )

    assert trade["exit_price"] == 99

    assert trade["net_pct"] == 0.75

    assert trade["early_exit"]

    assert trade["exit_reason"] == (
        "P1_DISCRETIONARY_EXIT"
    )

    assert p.state == "CLOSED"

    print("Pending entry and pending exit: PASS")

    p = initial()

    p.on_open(t("09:35"),100)

    trade = p.on_close(
        candle(
            "09:35","09:40",
            high=102
        )
    )

    assert trade["exit_reason"] == (
        "INTRABAR_STOP"
    )

    assert trade["stop_hit"]

    assert trade["net_pct"] == -1.75

    print("Entry-candle protective stop: PASS")

    p = initial()

    p.on_open(t("09:35"),100)

    p.on_close(
        candle("09:35","09:40")
    )

    p.request_exit(
        t("09:40"),
        "NOT_YET_PROFITABLE"
    )

    trade = p.on_open(
        t("09:40"),
        102
    )

    assert trade["exit_reason"] == "GAP_STOP"

    assert trade["net_pct"] == -2.25

    assert trade["stop_hit"]

    assert not trade["early_exit"]

    print("Gap stop before pending exit: PASS")

    def at_terminal():

        p = initial()

        start = datetime.fromisoformat(
            t("09:35")
        )

        for j in range(6):

            a = start+timedelta(
                minutes=5*j
            )

            b = a+timedelta(
                minutes=5
            )

            p.on_open(
                a.isoformat(),100
            )

            p.on_close(
                candle(
                    a.strftime("%H:%M"),
                    b.strftime("%H:%M")
                )
            )

        assert not p.protection_eligible(
            t("10:05")
        )

        return p

    p = at_terminal()

    trade = p.on_open(
        t("10:05"),100
    )

    assert trade["exit_reason"] == (
        "SCHEDULED_TERMINAL"
    )

    assert trade["net_pct"] == -0.25

    print("Scheduled terminal liquidation: PASS")

    p = at_terminal()

    trade = p.on_open(
        t("10:05"),102
    )

    assert trade["exit_reason"] == "GAP_STOP"

    assert trade["stop_hit"]

    print("Gap stop before scheduled liquidation: PASS")

    p = initial()

    rejected(
        p.on_open,t("09:35"),float("nan")
    )

    p.on_open(t("09:35"),100)

    rejected(
        p.on_open,t("09:40"),100
    )

    rejected(
        p.on_close,
        candle("09:40","09:45")
    )

    p.on_close(
        candle("09:35","09:40")
    )

    rejected(
        p.request_exit,
        t("09:40"),
        "CURRENTLY_PROFITABLE"
    )

    print("Chronology and invalid event safeguards: PASS")

    p = IncrementalPosition()

    rejected(
        p.on_open,
        "2026-11-30T09:30:00",
        100
    )

    assert p.state == "FLAT"

    assert p.current_open is None

    print("Protected prospective cutoff: PASS")

    snapshot = initial().snapshot()

    assert snapshot["entry_price"] is None

    assert snapshot["stop_price"] is None

    assert snapshot["trade"] is None

    print("Future execution price isolation: PASS")

    return True

from aimn_evaluation_authorization import evaluation_date_allowed
