
"""AIMn unified autonomous incremental executor.

Version E005E.5.1E.9J.2.

Historical research only.
Independent X0 and P1 symbol/horizon portfolios.
Earlier-session mature educational inputs only.
No broker connectivity or order submission.
"""

import numpy as np

from collections import defaultdict,Counter
from copy import deepcopy
from datetime import datetime

import aimn_ai_vision_engine as engine
import aimn_ai_vision_position as position
import aimn_ai_vision_protection as protection
import aimn_ai_vision_orchestrator as orchestrator
import aimn_ai_vision_incremental as incremental

from aimn_ai_vision_incremental import (
    IncrementalPosition
)

from aimn_ai_vision_streaming_market import (
    StreamingMarket
)

from aimn_ai_vision_incremental_entry import (
    IncrementalEntry
)

from aimn_ai_vision_incremental_selection import (
    ChronologicalSelector
)

VERSION = "E005E.5.1E.9J.2"

MODE = "INCREMENTAL_RESEARCH_ONLY"

CUTOFF = "2026-11-30"

X0 = "X0_ORIGINAL"

P1 = "P1_NEVER_PROFITABLE"


def initialize_guardian(observations,targets):

    guardian = protection.ProtectionProfessor(
        observations,targets
    )

    if not guardian.observation_ids:

        guardian.day = np.asarray(
            guardian.day,dtype="U10"
        )

        guardian.mature = np.asarray(
            guardian.mature,dtype="U10"
        )

        guardian.phase = np.asarray(
            guardian.phase,dtype=str
        )

        guardian.horizon = np.asarray(
            guardian.horizon,dtype=int
        )

    return guardian


class AutonomousExecutor:

    def __init__(self):

        self.streams = {}

        self.qualifier = IncrementalEntry()

        self.selector = ChronologicalSelector()

        self.seen_lessons = {}

        self.seen_episodes = {}

        self.completed_rows = defaultdict(list)

        self.active = defaultdict(list)

        self.executions = []

        self.decision_audit = []

        self.stats = Counter()

        self.day = None

        self.day_finished = True

        self.guardian = None

        self.learned = None

        self.last_event = None

        self.failed = False

        self.selected_ids = set()


    def require_healthy(self):

        if self.failed:

            raise RuntimeError(
                "Executor requires recovery"
            )


    def begin_day(
        self,
        day,
        structural_targets,
        economic_targets,
        protection_observations,
        protection_targets
    ):

        self.require_healthy()

        if not self.day_finished:

            raise ValueError(
                "Previous session incomplete"
            )

        if self.day is not None:

            if day <= self.day:

                raise ValueError(
                    "Nonchronological session"
                )

        if not evaluation_date_allowed(day):

            raise ValueError(
                "Protected prospective cutoff"
            )

        prior_ids = set(self.seen_lessons)

        for target in (
            list(structural_targets)
            +list(economic_targets)
        ):

            lid = target["lesson_id"]

            if lid not in prior_ids:

                raise ValueError(
                    "Unrevealed educational lesson"
                )

            metadata = self.seen_lessons[
                lid
            ]["metadata"]

            if metadata["session"] >= day:

                raise ValueError(
                    "Same-session entry education"
                )

        if len(protection_observations) != (
            len(protection_targets)
        ):

            raise ValueError(
                "Protection population mismatch"
            )

        for observation,target in zip(
            protection_observations,
            protection_targets
        ):

            if observation["observation_id"] != (
                target["observation_id"]
            ):

                raise ValueError(
                    "Protection target identity mismatch"
                )

            metadata = observation["metadata"]

            maturity = target[
                "label_available_time"
            ]

            if (
                metadata["session"] >= day

                or maturity is None

                or maturity[:10] >= day

                or metadata["episode_id"]
                not in self.seen_episodes
            ):

                raise ValueError(
                    "Unmatured protection education"
                )

        try:

            self.qualifier.begin_day(
                day,
                list(self.seen_lessons.values()),
                structural_targets,
                economic_targets
            )

            self.guardian = initialize_guardian(
                protection_observations,
                protection_targets
            )

            self.learned = self.guardian.educate(
                day
            )

            if not protection_observations:

                self.stats[
                    "cold_start_days"
                ] += 1

            self.day = day

            self.day_finished = False

            self.last_event = None

        except BaseException:

            self.failed = True

            raise


    def collect_finished(self,symbol):

        key = symbol,self.day

        remaining = []

        for record in self.active[key]:

            pair = record["positions"]

            if not all(
                p.state == "CLOSED"
                for p in pair.values()
            ):

                remaining.append(record)

                continue

            candidate = record["candidate"]

            for policy,p in pair.items():

                if p.trade is None:

                    raise RuntimeError(
                        "Missing completed trade"
                    )

                self.executions.append({
                    "opportunity_id":
                        candidate["opportunity_id"],

                    "trajectory_id":
                        candidate["trajectory_id"],

                    "policy":policy,

                    "candidate":
                        deepcopy(candidate),

                    "trade":
                        deepcopy(p.trade)
                })

            self.decision_audit.append({
                "opportunity_id":
                    candidate["opportunity_id"],

                "trajectory_id":
                    candidate["trajectory_id"],

                "decisions":
                    deepcopy(record["decisions"])
            })

        self.active[key] = remaining


    def on_candle(self,symbol,cohort,candle):

        self.require_healthy()

        if self.day_finished:

            raise RuntimeError(
                "No active evaluation session"
            )

        stamp = datetime.fromisoformat(
            str(candle["timestamp"])
        ).isoformat()

        incremental.timestamp(stamp)

        if stamp[:10] != self.day:

            raise ValueError(
                "Market event session mismatch"
            )

        event_key = stamp,symbol,cohort

        if self.last_event is not None:

            if event_key <= self.last_event:

                raise ValueError(
                    "Duplicate or nonchronological event"
                )

        try:

            return self.process_candle(
                symbol,cohort,candle,
                stamp,event_key
            )

        except BaseException:

            self.failed = True

            raise


    def process_candle(
        self,symbol,cohort,candle,
        stamp,event_key
    ):

        day = self.day

        key = symbol,day

        opening = float(candle["open"])

        # Opening-price execution precedes
        # completed-candle recognition.

        self.selector.on_open(
            symbol,stamp,opening,day
        )

        for record in self.active[key]:

            for p in record[
                "positions"
            ].values():

                if p.state != "CLOSED":

                    p.on_open(stamp,opening)

        self.collect_finished(symbol)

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


    def finish_day(self):

        self.require_healthy()

        if self.day_finished:

            raise ValueError(
                "Session already completed"
            )

        try:

            self.selector.finish_day(
                self.day
            )

            for key,records in self.active.items():

                if key[1] == self.day:

                    if records:

                        raise RuntimeError(
                            "Unresolved positions"
                        )

            self.stats["evaluation_days"] += 1

            self.day_finished = True

        except BaseException:

            self.failed = True

            raise


    def result(self):

        if not self.day_finished:

            raise RuntimeError(
                "Incomplete evaluation session"
            )

        self.require_healthy()

        portfolio_trades = defaultdict(list)

        for record in sorted(
            self.executions,
            key=lambda r:(
                orchestrator.candidate_order(
                    r["candidate"]
                ),
                r["policy"]
            )
        ):

            candidate = record["candidate"]

            key = (
                candidate["symbol"],
                candidate["terminal_minutes"],
                record["policy"]
            )

            portfolio_trades[key].append(
                record["trade"]
            )

        portfolios = []

        for key,trades in sorted(
            portfolio_trades.items()
        ):

            symbol,horizon,policy = key

            portfolios.append({
                "symbol":symbol,

                "terminal_minutes":horizon,

                "policy":policy,

                "metrics":engine.metrics(trades)
            })

        return deepcopy({
            "version":VERSION,

            "mode":MODE,

            "stats":dict(self.stats),

            "selection":
                self.selector.result(),

            "executions":
                self.executions,

            "protection_decision_audit":
                self.decision_audit,

            "portfolios":
                portfolios,

            "paper_orders":False,

            "live_orders":False
        })


def self_test():

    guardian = initialize_guardian([],[])

    learned = guardian.educate(
        "2026-06-04"
    )

    assert learned[
        "training_observations"
    ] == 0

    assert learned[
        "training_episodes"
    ] == 0

    assert np.isnan(
        learned["scales"]
    ).all()

    executor = AutonomousExecutor()

    try:

        executor.begin_day(
            CUTOFF,[],[],[],[]
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Protected cutoff accepted"
        )

    executor.begin_day(
        "2026-06-04",[],[],[],[]
    )

    try:

        executor.begin_day(
            "2026-06-05",[],[],[],[]
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Incomplete session bypassed"
        )

    assert not executor.failed

    print("Protection cold-start: PASS")

    print("Protected cutoff rejection: PASS")

    print("Session lifecycle safeguard: PASS")

    return True

from aimn_evaluation_authorization import evaluation_date_allowed
