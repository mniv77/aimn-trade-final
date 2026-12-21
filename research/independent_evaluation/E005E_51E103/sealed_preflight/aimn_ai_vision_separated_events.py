
"""Separated market event research candidate.

Opening events receive opening price only.
Completed candle events reveal OHLCV afterward.
Accepted economic and educational logic retained.
Historical research only.
"""

import math
from datetime import datetime, timedelta
from copy import deepcopy

import aimn_ai_vision_autonomous_executor as accepted
import aimn_ai_vision_autonomous_learning as learning

from aimn_ai_vision_autonomous_executor import (
    incremental,
    position,
    protection,
    IncrementalPosition,
    StreamingMarket,
    X0,
    P1,
)

VERSION = "E005E.5.1E.9M.2A"
MODE = "SEPARATED_EVENT_RESEARCH_ONLY"


def expected_sources(sources):

    if not isinstance(sources, (list, tuple)):
        raise ValueError("Expected source list required")

    if not sources:
        raise ValueError("No expected symbol-sessions")

    result = []

    for pair in sources:

        if not isinstance(pair, (tuple, list)):
            raise ValueError("Invalid source identity")

        if len(pair) != 2:
            raise ValueError("Invalid source identity")

        if any(
            not isinstance(x, str) or not x.strip()
            for x in pair
        ):
            raise ValueError("Invalid source identity")

        result.append(tuple(pair))

    if len({x[0] for x in result}) != len(result):
        raise ValueError("Duplicate expected symbol")

    return tuple(sorted(result))


class SeparatedExecutor(accepted.AutonomousExecutor):

    def __init__(self):

        super().__init__()

        self.expected = ()
        self.configured_day = None
        self.event_cursor = 0
        self.pending_opens = {}

        self.open_events_received = 0
        self.close_events_received = 0

    def configure_day(self, sources):

        self.require_healthy()

        if self.day_finished:
            raise ValueError("No active session")

        if self.configured_day == self.day:
            raise ValueError("Session already configured")

        self.expected = expected_sources(sources)
        self.configured_day = self.day
        self.event_cursor = 0
        self.pending_opens = {}

    def require_event_session(self):

        self.require_healthy()

        if self.day_finished:
            raise ValueError("No active event session")

        if self.configured_day != self.day:
            raise ValueError("Expected sessions missing")

    def next_event(self):

        self.require_event_session()

        n = len(self.expected)

        if self.event_cursor >= 156*n:
            raise ValueError("Session events exhausted")

        bar, offset = divmod(
            self.event_cursor, 2*n
        )

        phase = "OPEN" if offset < n else "CLOSE"

        symbol, cohort = self.expected[offset % n]

        start = datetime.fromisoformat(
            self.day + "T09:30:00"
        ) + timedelta(minutes=5*bar)

        return phase, symbol, cohort, start

    def require_event(
        self, phase, symbol, cohort, start
    ):

        expected = self.next_event()

        actual = phase, symbol, cohort, start

        if actual != expected:
            raise ValueError(
                "Unexpected or nonchronological event: "
                + repr(actual)
                + "; expected "
                + repr(expected)
            )

    def on_candle(self, *args, **kwargs):

        raise ValueError(
            "Combined candle ingestion disabled"
        )

    def process_candle(self, *args, **kwargs):

        raise ValueError(
            "Combined candle processing disabled"
        )

    def on_open(
        self, symbol, cohort, stamp, opening
    ):

        start = incremental.timestamp(stamp)
        opening = incremental.price(opening)

        self.require_event(
            "OPEN", symbol, cohort, start
        )

        identity = symbol, cohort

        if identity in self.pending_opens:
            raise ValueError("Duplicate pending opening")

        key = symbol, self.day

        try:

            self.selector.on_open(
                symbol, stamp, opening, self.day
            )

            for record in self.active[key]:

                for p in record["positions"].values():

                    if p.state != "CLOSED":
                        p.on_open(stamp, opening)

            self.collect_finished(symbol)

            self.pending_opens[identity] = (
                stamp, opening
            )

            self.event_cursor += 1
            self.open_events_received += 1

        except BaseException:

            self.failed = True
            raise

        return {
            "event": "OPEN",
            "symbol": symbol,
            "cohort": cohort,
            "timestamp": stamp,
            "opening": opening,
        }

    def on_completed_candle(
        self, symbol, cohort, candle, available_time
    ):

        if not isinstance(candle, dict):
            raise ValueError("Invalid candle")

        stamp = candle["timestamp"]

        start = incremental.timestamp(stamp)

        end = incremental.timestamp(
            available_time
        )

        self.require_event(
            "CLOSE", symbol, cohort, start
        )

        if end-start != timedelta(minutes=5):
            raise ValueError("Invalid completion time")

        identity = symbol, cohort

        pending = self.pending_opens.get(identity)

        if pending is None:
            raise ValueError("Opening event missing")

        values = {
            k: incremental.price(candle[k])
            for k in ("open", "high", "low", "close")
        }

        if pending != (stamp, values["open"]):
            raise ValueError("Opening price mismatch")

        if (
            values["high"] < max(
                values["open"],
                values["close"],
                values["low"]
            )
            or values["low"] > min(
                values["open"],
                values["close"]
            )
        ):
            raise ValueError("Invalid OHLC geometry")

        if isinstance(candle["volume"], bool):
            raise ValueError("Invalid volume")

        volume = float(candle["volume"])

        if not math.isfinite(volume) or volume < 0:
            raise ValueError("Invalid volume")

        try:

            result = self.complete_accepted(
                symbol,
                cohort,
                candle,
                stamp,
                (stamp, symbol, cohort)
            )

            del self.pending_opens[identity]

            self.event_cursor += 1
            self.close_events_received += 1

        except BaseException:

            self.failed = True
            raise

        return result

    def require_complete_session(self):

        self.require_event_session()

        if self.pending_opens:
            raise ValueError("Uncompleted opening events")

        if self.event_cursor != 156*len(self.expected):
            raise ValueError("Expected session incomplete")

        for symbol, cohort in self.expected:

            rows = self.completed_rows.get(
                (symbol, self.day), []
            )

            if len(rows) != 78:
                raise ValueError(
                    "Missing expected symbol-session"
                )

    def finish_day(self):

        self.require_complete_session()
        return super().finish_day()

    def complete_accepted(
        self, symbol, cohort, candle,
        stamp, event_key
    ):

        day = self.day
        key = symbol, day

        stream_key = symbol,cohort

        if stream_key not in self.streams:

            self.streams[stream_key] = (
                StreamingMarket(symbol,cohort)
            )

        event = self.streams[
            stream_key
        ].on_completed_candle(candle)

        row = event["market_observation"]

        self.completed_rows[key].append(row)

        rows = self.completed_rows[key]

        j = len(rows)-1

        now = row["available_time"]

        for episode in event[
            "new_precursor_episodes"
        ]:

            eid = episode["episode_id"]

            if eid in self.seen_episodes:

                raise ValueError(
                    "Duplicate precursor episode"
                )

            self.seen_episodes[eid] = episode

        # Manage active positions.

        for record in self.active[key]:

            for p in record[
                "positions"
            ].values():

                if p.state != "CLOSED":

                    p.on_close(row)

            protected = record[
                "positions"
            ][P1]

            if not protected.protection_eligible(
                now
            ):

                continue

            metadata = record["metadata"]

            observation = position.observe_position(
                rows,
                record["start"],
                j,
                protected.entry_price,
                metadata
            )

            features = observation[
                "causal_features"
            ]

            assert features[
                "decision_time"
            ] == now

            prediction = self.guardian.predict(
                metadata,
                features,
                self.learned
            )

            action = protection.p1(
                prediction,
                features["economic_phase"]
            )

            if action not in ("HOLD","EXIT"):

                raise RuntimeError(
                    "Unknown protection action"
                )

            record["decisions"].append({
                "observation_id":
                    observation["observation_id"],

                "decision_time":now,

                "economic_phase":
                    features["economic_phase"],

                "prediction":prediction,

                "action":action
            })

            self.stats[
                "protection_decisions"
            ] += 1

            self.stats[
                "protection_"+action
            ] += 1

            if action == "EXIT":

                protected.request_exit(
                    now,
                    features["economic_phase"]
                )

        self.collect_finished(symbol)

        # Qualify and select new opportunities.

        result = self.qualifier.on_market_event(
            symbol,event
        )

        candidates = self.selector.on_completed(
            symbol,row,result["associations"]
        )

        for candidate in candidates:

            oid = candidate["opportunity_id"]

            if oid in self.selected_ids:

                raise ValueError(
                    "Duplicate physical execution"
                )

            episode = self.seen_episodes[
                candidate["episode_id"]
            ]

            metadata = position.make_metadata(
                episode,
                candidate["terminal_minutes"]
            )

            pair = {
                X0:IncrementalPosition(),
                P1:IncrementalPosition()
            }

            for p in pair.values():

                p.on_open(
                    row["candle_time"],
                    row["open"]
                )

                p.on_close(row)

                p.request_entry(metadata,now)

                assert p.entry_price is None

                assert p.state == "PENDING_ENTRY"

                self.stats[
                    "pending_entries"
                ] += 1

            self.active[key].append({
                "candidate":
                    deepcopy(candidate),

                "metadata":metadata,

                "start":
                    episode["start_session_index"],

                "positions":pair,

                "decisions":[]
            })

            self.selected_ids.add(oid)

            self.stats[
                "selected_opportunities"
            ] += 1

        for lesson in event[
            "new_entry_observations"
        ]:

            lid = lesson["metadata"]["lesson_id"]

            if lid in self.seen_lessons:

                raise ValueError(
                    "Duplicate educational observation"
                )

            self.seen_lessons[lid] = lesson

        self.stats["revealed_candles"] += 1

        self.last_event = event_key

        return {
            "market_observation":
                deepcopy(row),

            "selected_opportunities":
                deepcopy(candidates)
        }



class SeparatedLearning(learning.AutonomousLearning):

    def __init__(self):

        super().__init__()

        self.executor = SeparatedExecutor()

        self.open_population_checks = 0

    def begin_day(self, day, sources):

        validated = expected_sources(sources)

        super().begin_day(day)

        try:

            self.executor.configure_day(validated)

        except BaseException:

            self.failed = True
            raise

    def check_population(self):

        if self.population_counts() != (
            self._population_before
        ):

            self.failed = True

            raise RuntimeError(
                "Intraday educational contamination"
            )

    def on_candle(self, *args, **kwargs):

        raise ValueError(
            "Combined candle ingestion disabled"
        )

    def on_open(
        self, symbol, cohort, stamp, opening
    ):

        self.require_healthy()

        result = self.executor.on_open(
            symbol, cohort, stamp, opening
        )

        self.check_population()

        self.open_population_checks += 1

        return result

    def on_completed_candle(
        self, symbol, cohort, candle, available_time
    ):

        self.require_healthy()

        result = self.executor.on_completed_candle(
            symbol,
            cohort,
            candle,
            available_time
        )

        self.check_population()

        self.stats[
            "intraday_population_checks"
        ] += 1

        return result

    def finish_day(self):

        self.require_healthy()

        self.executor.require_complete_session()

        return super().finish_day()

    def result(self):

        result = super().result()

        result["version"] = VERSION
        result["mode"] = MODE

        result["separated_event_stats"] = {
            "open_events":
                self.executor.open_events_received,

            "completed_events":
                self.executor.close_events_received,

            "open_population_checks":
                self.open_population_checks,
        }

        return result
