
"""AIMn permanent autonomous incremental selection.

Version E005E.5.1E.9I.2.

Preserves the original X0 shadow reservation policy.
Reservations precede next-opening price revelation.
Independent symbol-and-horizon research portfolios.
No broker or production integration.
"""

from collections import defaultdict
from copy import deepcopy
from datetime import timedelta

import aimn_ai_vision_engine as engine
import aimn_ai_vision_execution as execution
import aimn_ai_vision_incremental as incremental

VERSION = "E005E.5.1E.9I.2"

MODE = "INCREMENTAL_RESEARCH_ONLY"


class PendingShadow:

    def __init__(self):

        self.window = engine.ShadowWindow()

        self.pending = None

        self.reservations = 0

        self.fills = 0


    def eligible(self,now):

        return (
            self.pending is None
            and self.window.eligible(now)
        )


    def reserve(self,candidate):

        now = candidate["entry_time"]

        if not self.eligible(now):

            return False

        if now >= candidate["terminal"]:

            raise ValueError(
                "Nonexecutable candidate"
            )

        self.pending = {
            "entry_time":now,

            "terminal":candidate["terminal"],

            "session":candidate["session"]
        }

        self.reservations += 1

        return True


    def on_open(self,stamp,opening,session):

        if self.pending is None:

            return

        p = self.pending

        if stamp != p["entry_time"]:

            raise ValueError(
                "Pending entry timestamp mismatch"
            )

        if session != p["session"]:

            raise ValueError(
                "Pending entry session mismatch"
            )

        opening = incremental.price(opening)

        if not self.window.reserve(
            stamp,
            opening,
            p["terminal"],
            session
        ):

            raise RuntimeError(
                "Pending shadow assignment failed"
            )

        self.pending = None

        self.fills += 1


    def on_completed(self,row):

        if self.pending is not None:

            raise RuntimeError(
                "Pending entry requires opening event"
            )

        self.window.completed(row)


    def assert_resolved(self):

        if (
            self.pending is not None
            or self.window.active is not None
            or self.fills != self.reservations
        ):

            raise RuntimeError(
                "Unresolved shadow reservation"
            )


class ChronologicalSelector:

    def __init__(self):

        self.professor_windows = {}

        self.portfolio_windows = {}

        self.professor_accepted = []

        self.professor_blocked = []

        self.physical_opportunities = []

        self.portfolio_selected = []

        self.portfolio_blocked = []

        self.open_events = {}

        self.completed_events = {}

        self.seen_associations = set()

        self.finished_days = set()

        self.failed = False


    def windows_for(self,symbol,day):

        for collection in (
            self.professor_windows,
            self.portfolio_windows
        ):

            for key,window in collection.items():

                if key[:2] == (symbol,day):

                    yield window


    def on_open(
        self,symbol,stamp,opening,day
    ):

        if self.failed:

            raise RuntimeError(
                "Selector requires recovery"
            )

        t = incremental.timestamp(stamp)

        opening = incremental.price(opening)

        if t.date().isoformat() != day:

            raise ValueError(
                "Opening session mismatch"
            )

        if day in self.finished_days:

            raise ValueError(
                "Session already completed"
            )

        key = symbol,day

        previous = self.open_events.get(key)

        if previous is None:

            if t.strftime("%H:%M") != "09:30":

                raise ValueError(
                    "Missing session opening"
                )

        else:

            if self.completed_events.get(key) != stamp:

                raise ValueError(
                    "Opening without prior completion"
                )

            if t-incremental.timestamp(previous) != (
                timedelta(minutes=5)
            ):

                raise ValueError(
                    "Duplicate or missing opening event"
                )

        try:

            for window in self.windows_for(
                symbol,day
            ):

                window.on_open(
                    stamp,opening,day
                )

            self.open_events[key] = stamp

        except BaseException:

            self.failed = True

            raise


    def on_completed(
        self,symbol,row,associations
    ):

        if self.failed:

            raise RuntimeError(
                "Selector requires recovery"
            )

        day = row["session"]

        now = row["available_time"]

        key = symbol,day

        if day in self.finished_days:

            raise ValueError(
                "Session already completed"
            )

        if self.open_events.get(key) != (
            row["candle_time"]
        ):

            raise ValueError(
                "Completion without matching opening"
            )

        if incremental.timestamp(now) != (
            incremental.timestamp(
                row["candle_time"]
            )+timedelta(minutes=5)
        ):

            raise ValueError(
                "Invalid completion timestamp"
            )

        previous = self.completed_events.get(key)

        if previous is not None and now <= previous:

            raise ValueError(
                "Duplicate or out-of-order completion"
            )

        groups = defaultdict(list)

        new_ids = set()

        for candidate in associations:

            if (
                candidate["symbol"] != symbol

                or candidate["session"] != day

                or candidate["entry_time"] != now

                or now >= candidate["terminal"]
            ):

                raise ValueError(
                    "Invalid association timing"
                )

            if now >= execution.mandatory_terminal(
                now
            ).isoformat():

                raise ValueError(
                    "Association beyond entry cutoff"
                )

            horizon = candidate["terminal_minutes"]

            if horizon not in execution.HORIZONS:

                raise ValueError(
                    "Unsupported horizon"
                )

            if candidate["terminal"] != (
                execution.effective_terminal(
                    now,horizon
                ).isoformat()
            ):

                raise ValueError(
                    "Invalid association terminal"
                )

            aid = (
                candidate["trajectory_id"],
                candidate["model"]
            )

            if (
                aid in self.seen_associations
                or aid in new_ids
            ):

                raise ValueError(
                    "Duplicate association"
                )

            new_ids.add(aid)

            group = (
                symbol,day,
                candidate["kind"],
                horizon,
                candidate["model"]
            )

            groups[group].append(candidate)

        try:

            for window in self.windows_for(
                symbol,day
            ):

                window.on_completed(row)

            physical = defaultdict(list)

            for group,members in sorted(
                groups.items()
            ):

                if group not in self.professor_windows:

                    self.professor_windows[group] = (
                        PendingShadow()
                    )

                window = self.professor_windows[group]

                for candidate in sorted(
                    members,
                    key=lambda r:(
                        r["trajectory_id"],
                        r["model"]
                    )
                ):

                    if not window.reserve(candidate):

                        self.professor_blocked.append(
                            deepcopy(candidate)
                        )

                        continue

                    self.professor_accepted.append(
                        deepcopy(candidate)
                    )

                    physical[
                        symbol,now,
                        candidate["terminal_minutes"]
                    ].append(candidate)

            selected_now = []

            for group,members in sorted(
                physical.items()
            ):

                representative = dict(
                    engine.representative(members)
                )

                representative["opportunity_id"] = (
                    f"{group[0]}:{group[1]}:{group[2]}"
                )

                self.physical_opportunities.append(
                    deepcopy(representative)
                )

                portfolio_key = (
                    symbol,day,
                    representative["terminal_minutes"]
                )

                if portfolio_key not in self.portfolio_windows:

                    self.portfolio_windows[portfolio_key] = (
                        PendingShadow()
                    )

                window = self.portfolio_windows[
                    portfolio_key
                ]

                if window.reserve(representative):

                    self.portfolio_selected.append(
                        deepcopy(representative)
                    )

                    selected_now.append(
                        deepcopy(representative)
                    )

                else:

                    self.portfolio_blocked.append(
                        deepcopy(representative)
                    )

            self.seen_associations.update(new_ids)

            self.completed_events[key] = now

            return selected_now

        except BaseException:

            self.failed = True

            raise


    def finish_day(self,day):

        if day in self.finished_days:

            raise ValueError(
                "Duplicate session completion"
            )

        if self.failed:

            raise RuntimeError(
                "Selector requires recovery"
            )

        symbols = [
            key for key in self.open_events
            if key[1] == day
        ]

        if not symbols:

            raise ValueError(
                "Unknown session"
            )

        for key in symbols:

            if self.completed_events.get(key) != (
                day+"T16:00:00"
            ):

                raise ValueError(
                    "Incomplete session"
                )

        for collection in (
            self.professor_windows,
            self.portfolio_windows
        ):

            for key,window in collection.items():

                if key[1] == day:

                    window.assert_resolved()

        self.finished_days.add(day)


    def result(self):

        return deepcopy({
            "professor_accepted":
                self.professor_accepted,

            "professor_blocked":
                self.professor_blocked,

            "physical_opportunities":
                self.physical_opportunities,

            "portfolio_selected":
                self.portfolio_selected,

            "portfolio_blocked":
                self.portfolio_blocked
        })


    def summary(self):

        result = self.result()

        return {
            "version":VERSION,

            "mode":MODE,

            "selection_counts":{
                k:len(v)
                for k,v in result.items()
            },

            "associations":
                len(self.seen_associations),

            "finished_days":
                len(self.finished_days),

            "professor_reservations":
                sum(
                    w.reservations
                    for w in self.professor_windows.values()
                ),

            "professor_fills":
                sum(
                    w.fills
                    for w in self.professor_windows.values()
                ),

            "portfolio_reservations":
                sum(
                    w.reservations
                    for w in self.portfolio_windows.values()
                ),

            "portfolio_fills":
                sum(
                    w.fills
                    for w in self.portfolio_windows.values()
                ),

            "failed":self.failed
        }


def self_test():

    window = PendingShadow()

    candidate = {
        "entry_time":"2026-06-08T10:00:00",
        "terminal":"2026-06-08T10:30:00",
        "session":"2026-06-08"
    }

    assert window.reserve(candidate)

    assert window.window.active is None

    assert set(window.pending) == {
        "entry_time","terminal","session"
    }

    assert not window.reserve(candidate)

    window.on_open(
        candidate["entry_time"],
        100.0,
        candidate["session"]
    )

    assert window.pending is None

    assert window.window.active[
        "entry_price"
    ] == 100.0

    assert window.reservations == window.fills == 1

    assert not window.eligible(
        "2026-06-08T10:05:00"
    )

    selector = ChronologicalSelector()

    selector.on_open(
        "TEST",
        "2026-06-08T09:30:00",
        100.0,
        "2026-06-08"
    )

    try:

        selector.on_open(
            "TEST",
            "2026-06-08T09:30:00",
            100.0,
            "2026-06-08"
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Duplicate opening accepted"
        )

    assert not selector.failed

    print("Pending reservation self-test: PASS")
    print("Price isolation self-test: PASS")
    print("Duplicate opening rejection: PASS")

    return True
