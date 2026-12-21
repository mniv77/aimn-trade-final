
"""AIMn autonomous incremental entry qualification.

Version E005E.5.1E.9H.2.

Earlier-session education only.
First-reveal precursor qualification.
No future opening price required.
No broker or production integration.
"""

from copy import deepcopy
from collections import Counter
from datetime import date

import aimn_ai_vision_entry as entry
import aimn_ai_vision_engine as engine
import aimn_ai_vision_execution as execution
import aimn_ai_vision_position as position


VERSION = "E005E.5.1E.9H.2"

MODE = "INCREMENTAL_RESEARCH_ONLY"

DEVELOPMENT_CUTOFF = "2026-11-30"


class IncrementalEntry:

    def __init__(self):

        self.day = None
        self.professor = None
        self.cache = {}

        self.last_events = {}
        self.last_time = None

        self.examined = set()

        self.stats = Counter()
        self.r2_counts = Counter()
        self.model_counts = Counter()


    def begin_day(
        self,
        day,
        observations,
        structural_targets,
        economic_targets
    ):

        if date.fromisoformat(day).isoformat() != day:

            raise ValueError("Invalid session date")

        if not evaluation_date_allowed(day):

            raise ValueError(
                "Protected prospective date"
            )

        if self.day is not None and day <= self.day:

            raise ValueError(
                "Duplicate or out-of-order session"
            )

        observations = deepcopy(
            list(observations)
        )

        structural_targets = deepcopy(
            list(structural_targets)
        )

        economic_targets = deepcopy(
            list(economic_targets)
        )

        lesson_ids = set()

        for observation in observations:

            metadata = observation["metadata"]

            if metadata["session"] >= day:

                raise ValueError(
                    "Same-session or future education"
                )

            lid = metadata["lesson_id"]

            if lid in lesson_ids:

                raise ValueError(
                    "Duplicate educational lesson"
                )

            lesson_ids.add(lid)

        for target in (
            structural_targets + economic_targets
        ):

            if target["lesson_id"] not in lesson_ids:

                raise ValueError(
                    "Target without admitted lesson"
                )

        professor = entry.EntryProfessor(
            observations,
            structural_targets,
            economic_targets
        )

        self.professor = professor

        self.day = day

        self.cache = {}

        self.last_events = {}

        self.last_time = None

        self.stats["evaluation_days"] += 1


    def education(self,kind,horizon):

        key = kind,horizon

        if key not in self.cache:

            learned = self.professor.educate(
                self.day,
                kind,
                horizon,
                "structural"
            )

            for eid in learned["episode_ids"]:

                metadata = self.professor.lessons[
                    eid
                ]["metadata"]

                label = self.professor.labels[
                    eid,horizon,"structural"
                ]

                if metadata["session"] >= self.day:

                    raise ValueError(
                        "Ineligible education session"
                    )

                if (
                    label is None

                    or label["maturity"] is None

                    or label["maturity"][:10] >= self.day
                ):

                    raise ValueError(
                        "Unmatured educational label"
                    )

            self.cache[key] = learned

        return self.cache[key]


    def on_market_event(self,symbol,event):

        if self.professor is None:

            raise RuntimeError(
                "Education session not initialized"
            )

        row = event["market_observation"]

        day = str(row["session"])

        now = row["available_time"]

        if day != self.day:

            raise ValueError(
                "Market and education session mismatch"
            )

        if self.last_time is not None:

            if now < self.last_time:

                raise ValueError(
                    "Out-of-order market event"
                )

        previous = self.last_events.get(symbol)

        if previous is not None and now <= previous:

            raise ValueError(
                "Duplicate or out-of-order market event"
            )

        episodes = {}

        for episode in event[
            "new_precursor_episodes"
        ]:

            eid = episode["episode_id"]

            if (
                eid in episodes

                or eid in self.examined

                or eid in self.professor.lessons
            ):

                raise ValueError(
                    "Duplicate precursor examination"
                )

            if (
                episode["symbol"] != symbol

                or episode["session"] != day

                or episode["start_time"] != now

                or episode["start_session_index"]
                   != row["session_bar"]
            ):

                raise ValueError(
                    "Invalid precursor timing"
                )

            episodes[eid] = episode

        first_lessons = {}

        for lesson in event[
            "new_entry_observations"
        ]:

            m = lesson["metadata"]

            if (
                m["symbol"] != symbol

                or m["session"] != day

                or m["decision_time"] != now

                or m["session_index"] != row["session_bar"]
            ):

                raise ValueError(
                    "Invalid causal lesson timing"
                )

            if m["decision_time"] != m["episode_start_time"]:

                continue

            eid = m["episode_id"]

            if eid in first_lessons:

                raise ValueError(
                    "Duplicate first lesson"
                )

            if eid not in episodes:

                raise ValueError(
                    "Missing newly recognized precursor"
                )

            if m["kind"] != episodes[eid]["kind"]:

                raise ValueError(
                    "Precursor kind mismatch"
                )

            first_lessons[eid] = lesson

        if set(first_lessons) != set(episodes):

            raise ValueError(
                "Precursor and first lesson mismatch"
            )

        examinations = []

        associations = []

        delta = Counter()

        r2_delta = Counter()

        model_delta = Counter()

        for eid,episode in episodes.items():

            lesson = first_lessons[eid]

            kind = episode["kind"]

            executable = (
                now < execution.mandatory_terminal(
                    now
                ).isoformat()
            )

            for horizon in execution.HORIZONS:

                learned = self.education(
                    kind,horizon
                )

                delta["earlier_session_checks"] += len(
                    learned["episode_ids"]
                )

                qualified = engine.qualify_entry(
                    self.professor,
                    lesson["causal_features"],
                    learned
                )

                r2 = qualified["R2"]

                r2_delta[r2] += 1

                delta["entry_examinations"] += 1

                entering = []

                for model,decision in qualified[
                    "decisions"
                ].items():

                    model_delta[model,decision] += 1

                    if decision == "ENTER" and r2 == "ENTER":

                        entering.append(model)

                delta["raw_associations"] += len(
                    entering
                )

                examinations.append({
                    "episode_id":eid,
                    "symbol":symbol,
                    "session":day,
                    "kind":kind,
                    "decision_time":now,
                    "terminal_minutes":horizon,
                    "causally_executable":executable,
                    "qualification":qualified
                })

                if not executable:

                    delta["nonexecutable_trajectories"] += 1

                    delta["nonexecutable_associations"] += len(
                        entering
                    )

                    continue

                delta["executable_trajectories"] += 1

                metadata = position.make_metadata(
                    episode,horizon
                )

                assert now < metadata[
                    "effective_terminal"
                ]

                for model in entering:

                    associations.append({
                        "trajectory_id":
                            metadata["trajectory_id"],

                        "episode_id":eid,

                        "model":engine.MODEL_NAMES[model],

                        "kind":kind,

                        "symbol":symbol,

                        "session":day,

                        "terminal_minutes":horizon,

                        "entry_time":now,

                        "terminal":
                            metadata["effective_terminal"]
                    })

        delta["executable_associations"] += len(
            associations
        )

        delta["new_precursor_checks"] += len(
            episodes
        )

        delta["revealed_candles"] += 1

        self.examined.update(episodes)

        self.stats.update(delta)

        self.r2_counts.update(r2_delta)

        self.model_counts.update(model_delta)

        self.last_events[symbol] = now

        self.last_time = now

        return deepcopy({
            "examinations":examinations,
            "associations":associations
        })


    def summary(self):

        return {
            "version":VERSION,
            "mode":MODE,
            "session":self.day,
            "examined_episodes":len(self.examined),
            "stats":dict(self.stats),
            "r2_counts":dict(self.r2_counts),
            "model_counts":[
                {
                    "model":model,
                    "decision":decision,
                    "count":count
                }
                for (model,decision),count
                in sorted(self.model_counts.items())
            ]
        }

from aimn_evaluation_authorization import evaluation_date_allowed
