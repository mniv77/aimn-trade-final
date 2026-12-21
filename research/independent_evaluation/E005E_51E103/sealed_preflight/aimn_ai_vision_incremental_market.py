
"""Permanent incremental AIMn market recognition interface.

Version E005E.5.1E.9D.1.

Completed-candle research inputs only.
Continuous source history retained.
Current-session precursor recognition only.
Previously emitted lessons are not emitted again.

Underlying structural observation remains batch-based.
No broker connectivity or production integration.
"""

from copy import deepcopy
from datetime import timedelta
import math

import aimn_ai_vision_market as market
import aimn_ai_vision_engine as engine
import aimn_ai_vision_incremental as incremental


VERSION = "E005E.5.1E.9D.1"

MODE = "INCREMENTAL_RESEARCH_ONLY"


class IncrementalMarket:

    def __init__(self,symbol,cohort):

        if not isinstance(symbol,str) or not symbol:

            raise ValueError("Invalid symbol")

        if not isinstance(cohort,str) or not cohort:

            raise ValueError("Invalid cohort")

        self.symbol = symbol

        self.cohort = cohort

        self.candles = []

        self.market_observations = []

        self.precursor_episodes = []

        self.entry_observations = []

        self.session_rows = []

        self.session = None

        self.last_candle_time = None

        self.active = {
            kind:None
            for kind in market.KINDS
        }


    def validate_candle(self,candle):

        stamp = incremental.timestamp(
            market.iso(candle["timestamp"])
        )

        if (
            stamp.hour*60+stamp.minute < 570

            or stamp.hour*60+stamp.minute >= 960
        ):

            raise ValueError(
                "Outside accepted regular session"
            )

        if self.last_candle_time is not None:

            previous = incremental.timestamp(
                self.last_candle_time
            )

            if stamp <= previous:

                raise ValueError(
                    "Duplicate or out-of-order candle"
                )

            if stamp.date() == previous.date():

                if stamp-previous != timedelta(minutes=5):

                    raise ValueError(
                        "Missing session candle"
                    )

            else:

                if previous.strftime("%H:%M") != "15:55":

                    raise ValueError(
                        "Previous session incomplete"
                    )

                if stamp.strftime("%H:%M") != "09:30":

                    raise ValueError(
                        "Missing session opening"
                    )

        elif stamp.strftime("%H:%M") != "09:30":

            raise ValueError(
                "Source must begin at session opening"
            )

        values = {}

        for key in ("open","high","low","close"):

            values[key] = incremental.price(
                candle[key]
            )

        if values["high"] < max(
            values["open"],
            values["close"],
            values["low"]
        ):

            raise ValueError("Invalid candle high")

        if values["low"] > min(
            values["open"],
            values["close"]
        ):

            raise ValueError("Invalid candle low")

        return stamp


    def recognize_latest(
        self,
        rows,
        active
    ):

        row = rows[-1]

        j = len(rows)-1

        now = market.iso(
            row["available_time"]
        )

        day = str(row["session"])

        previous_state = (
            market.state(rows[j-1])
            if j else "UNKNOWN/UNKNOWN/UNKNOWN"
        )

        episodes = []

        lessons = []

        for kind in market.KINDS:

            if not market.qualifies(row,kind):

                active[kind] = None

                continue

            if active[kind] is None:

                active[kind] = j

                eid = (
                    f"{self.symbol}:{kind}:{now}"
                )

                episodes.append({
                    "episode_id":eid,

                    "kind":kind,

                    "symbol":self.symbol,

                    "cohort":self.cohort,

                    "session":day,

                    "start_time":now,

                    "start_session_index":j,

                    "initial_structural_state":
                        market.state(row),

                    "previous_structural_state":
                        previous_state,

                    "start_completed_close":
                        row["close"]
                })

            start = active[kind]

            start_time = market.iso(
                rows[start]["available_time"]
            )

            eid = (
                f"{self.symbol}:{kind}:{start_time}"
            )

            raw = {
                "metadata":{
                    "lesson_id":f"{eid}:{j-start}",

                    "episode_id":eid,

                    "kind":kind,

                    "symbol":self.symbol,

                    "cohort":self.cohort,

                    "session":day,

                    "decision_time":now,

                    "session_index":j,

                    "episode_start_time":start_time
                },

                "causal_features":
                    market.entry_features(
                        rows,start,j
                    )
            }

            lessons.append(
                engine.canonical_lesson(raw)
            )

        return episodes,lessons


    def on_completed_candle(self,candle):

        stamp = self.validate_candle(candle)

        candidate = deepcopy(candle)

        candidate["timestamp"] = stamp.isoformat()

        supplied = self.candles+[candidate]

        generated = market.observe_market(
            supplied
        )

        assert len(generated) == len(supplied)

        row = generated[-1]

        assert market.iso(
            row["candle_time"]
        ) == stamp.isoformat()

        assert market.iso(
            row["available_time"]
        ) == (
            stamp+timedelta(minutes=5)
        ).isoformat()

        day = str(row["session"])

        if day == self.session:

            session_rows = self.session_rows+[row]

            active = dict(self.active)

        else:

            session_rows = [row]

            active = {
                kind:None
                for kind in market.KINDS
            }

        assert row["session_bar"] == (
            len(session_rows)-1
        )

        episodes,lessons = self.recognize_latest(
            session_rows,
            active
        )

        self.candles.append(candidate)

        self.market_observations.append(
            deepcopy(row)
        )

        self.precursor_episodes.extend(
            deepcopy(episodes)
        )

        self.entry_observations.extend(
            deepcopy(lessons)
        )

        self.session_rows = session_rows

        self.active = active

        self.session = day

        self.last_candle_time = stamp.isoformat()

        return deepcopy({
            "market_observation":row,

            "new_precursor_episodes":episodes,

            "new_entry_observations":lessons
        })


    def summary(self):

        return {
            "version":VERSION,

            "mode":MODE,

            "symbol":self.symbol,

            "cohort":self.cohort,

            "candles":len(self.candles),

            "market_observations":
                len(self.market_observations),

            "precursor_episodes":
                len(self.precursor_episodes),

            "entry_observations":
                len(self.entry_observations),

            "session":self.session,

            "last_candle_time":
                self.last_candle_time
        }


def self_test():

    from datetime import datetime

    stream = IncrementalMarket(
        "TEST",
        "SYNTHETIC"
    )

    start = datetime.fromisoformat(
        "2026-06-08T09:30:00"
    )

    candles = []

    for j in range(20):

        stamp = start+timedelta(
            minutes=5*j
        )

        close = 100+(
            j if j<10 else 20-j
        )*0.3

        candle = {
            "timestamp":stamp.isoformat(),

            "open":close,

            "high":close+0.1,

            "low":close-0.1,

            "close":close,

            "volume":1000
        }

        candles.append(candle)

        result = stream.on_completed_candle(
            candle
        )

        assert result[
            "market_observation"
        ]["available_time"] == (
            stamp+timedelta(minutes=5)
        ).isoformat()

    expected = market.generate(
        candles,
        "TEST",
        "SYNTHETIC"
    )

    assert stream.market_observations == (
        expected["market_observations"]
    )

    assert stream.precursor_episodes == (
        expected["precursor_episodes"]
    )

    assert stream.entry_observations == [
        engine.canonical_lesson(row)
        for row in expected["entry_observations"]
    ]

    print("Synthetic incremental recognition parity: PASS")

    before = stream.summary()

    try:

        stream.on_completed_candle(
            candles[-1]
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Duplicate candle accepted"
        )

    assert stream.summary() == before

    print("Duplicate candle rejection: PASS")

    missing = dict(candles[-1])

    missing["timestamp"] = (
        start+timedelta(minutes=105)
    ).isoformat()

    try:

        stream.on_completed_candle(
            missing
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Missing candle accepted"
        )

    assert stream.summary() == before

    print("Missing candle rejection: PASS")

    protected = dict(candles[0])

    protected["timestamp"] = (
        "2026-11-30T09:30:00"
    )

    try:

        stream.on_completed_candle(
            protected
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Protected prospective candle accepted"
        )

    assert stream.summary() == before

    print("Protected prospective cutoff: PASS")

    print("Incremental market interface self-test: PASS")

    return True
