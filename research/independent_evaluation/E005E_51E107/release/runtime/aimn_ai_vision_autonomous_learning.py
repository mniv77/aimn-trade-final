
"""AIMn autonomous educational lifecycle.

Completed-session educational generation.
Strict earlier-session professor admission.
Historical research only.
No broker connectivity or order submission.
"""

from collections import Counter
from copy import deepcopy
from datetime import date

import aimn_ai_vision_education as education
import aimn_ai_vision_autonomous_executor as executor

VERSION = "E005E.5.1E.9L.4"
MODE = "INCREMENTAL_RESEARCH_ONLY"
CUTOFF = executor.CUTOFF


class AutonomousLearning:

    def __init__(self):

        self.executor = executor.AutonomousExecutor()

        self._structural = []
        self._economic = []
        self._positions = []
        self._deterioration = []

        self.educated_lessons = set()
        self.educated_episodes = set()
        self.educated_observations = set()

        self.completed_days = set()

        self.executable = 0
        self.nonexecutable = 0

        self.stats = Counter()

        self.day = None
        self.day_finished = True
        self.failed = False

        self._prior_lessons = set()
        self._prior_episodes = set()

        self._population_before = None


    def require_healthy(self):

        if self.failed or self.executor.failed:

            raise RuntimeError(
                "Autonomous learning requires recovery"
            )


    def population_counts(self):

        return (
            len(self._structural),
            len(self._economic),
            len(self._positions),
            len(self._deterioration)
        )


    def ordered_curriculum(self):

        structural = sorted(
            self._structural,
            key=lambda r:r["lesson_id"]
        )

        economic = sorted(
            self._economic,
            key=lambda r:(
                r["lesson_id"],
                r["terminal_minutes"]
            )
        )

        pairs = sorted(
            zip(
                self._positions,
                self._deterioration
            ),
            key=lambda p:
                education.curriculum_key(p[0])
        )

        if len(pairs) != len(self._positions):

            raise RuntimeError(
                "Incomplete position curriculum"
            )

        if len(pairs) != len(self._deterioration):

            raise RuntimeError(
                "Incomplete deterioration curriculum"
            )

        return {
            "structural_targets":structural,
            "economic_targets":economic,
            "position_curriculum":[p[0] for p in pairs],
            "deterioration_targets":[p[1] for p in pairs],
            "executable_trajectories":self.executable,
            "nonexecutable_trajectories":self.nonexecutable
        }


    def begin_day(self,day):

        self.require_healthy()

        if not self.day_finished:

            raise ValueError(
                "Previous learning session incomplete"
            )

        if date.fromisoformat(day).isoformat() != day:

            raise ValueError(
                "Invalid calendar session"
            )

        if not evaluation_date_allowed(day):

            raise ValueError(
                "Protected prospective cutoff"
            )

        if self.day is not None and day <= self.day:

            raise ValueError(
                "Nonchronological learning session"
            )

        if day in self.completed_days:

            raise ValueError(
                "Session already educated"
            )

        try:

            self._prior_lessons = set(
                self.executor.seen_lessons
            )

            self._prior_episodes = set(
                self.executor.seen_episodes
            )

            if self._prior_lessons != self.educated_lessons:

                raise RuntimeError(
                    "Unprocessed entry lessons"
                )

            if self._prior_episodes != self.educated_episodes:

                raise RuntimeError(
                    "Unprocessed precursor episodes"
                )

            curriculum = self.ordered_curriculum()

            for target in curriculum[
                "structural_targets"
            ]:

                source_day = self.executor.seen_lessons[
                    target["lesson_id"]
                ]["metadata"]["session"]

                for window in target[
                    "recognition_windows"
                ].values():

                    if not education.eligible_for_education(
                        source_day,
                        window["label_available_time"],
                        day
                    ):

                        raise ValueError(
                            "Unmatured structural education"
                        )

            for target in curriculum[
                "economic_targets"
            ]:

                if not education.eligible_for_education(
                    target["session"],
                    target["label_available_time"],
                    day
                ):

                    raise ValueError(
                        "Unmatured economic education"
                    )

            for observation,target in zip(
                curriculum["position_curriculum"],
                curriculum["deterioration_targets"]
            ):

                if observation["observation_id"] != (
                    target["observation_id"]
                ):

                    raise ValueError(
                        "Protection identity mismatch"
                    )

                if not education.eligible_for_education(
                    observation["metadata"]["session"],
                    target["label_available_time"],
                    day
                ):

                    raise ValueError(
                        "Unmatured protection education"
                    )

            self.executor.begin_day(
                day,
                curriculum["structural_targets"],
                curriculum["economic_targets"],
                curriculum["position_curriculum"],
                curriculum["deterioration_targets"]
            )

            self.day = day
            self.day_finished = False

            self._population_before = (
                self.population_counts()
            )

        except BaseException:

            self.failed = True
            raise


    def on_candle(self,symbol,cohort,candle):

        self.require_healthy()

        if self.day_finished:

            raise RuntimeError(
                "No active learning session"
            )

        result = self.executor.on_candle(
            symbol,cohort,candle
        )

        if self.population_counts() != (
            self._population_before
        ):

            self.failed = True

            raise RuntimeError(
                "Intraday educational contamination"
            )

        self.stats[
            "intraday_population_checks"
        ] += 1

        return result


    def completed_session_inputs(self):

        sessions = {
            key:rows

            for key,rows in (
                self.executor.completed_rows.items()
            )

            if key[1] == self.day
        }

        if not sessions:

            raise ValueError(
                "No completed market sessions"
            )

        for (symbol,day),rows in sessions.items():

            if len(rows) != 78:

                raise ValueError(
                    "Incomplete regular market session"
                )

            if rows[0]["candle_time"] != (
                day+"T09:30:00"
            ):

                raise ValueError(
                    "Missing session opening"
                )

            if rows[-1]["available_time"] != (
                day+"T16:00:00"
            ):

                raise ValueError(
                    "Missing session completion"
                )

            if any(
                row["available_time"][:10] != day
                for row in rows
            ):

                raise ValueError(
                    "Mixed session data"
                )

        return sessions


    def finish_day(self):

        self.require_healthy()

        if self.day_finished:

            raise ValueError(
                "Learning session already completed"
            )

        # Reject incomplete sessions before
        # mutating the executor lifecycle.

        sessions = self.completed_session_inputs()

        try:

            self.executor.finish_day()

            if not self.executor.day_finished:

                raise RuntimeError(
                    "Executor session incomplete"
                )

            if self.day in self.completed_days:

                raise ValueError(
                    "Duplicate educational generation"
                )

            episode_ids = (
                set(self.executor.seen_episodes)
                -self._prior_episodes
            )

            lesson_ids = (
                set(self.executor.seen_lessons)
                -self._prior_lessons
            )

            episodes = [
                self.executor.seen_episodes[eid]
                for eid in sorted(episode_ids)
            ]

            lessons = [
                self.executor.seen_lessons[lid]
                for lid in sorted(lesson_ids)
            ]

            for episode in episodes:

                if episode["session"] != self.day:

                    raise ValueError(
                        "Episode session mismatch"
                    )

                if episode["episode_id"] in (
                    self.educated_episodes
                ):

                    raise ValueError(
                        "Duplicate educational episode"
                    )

            for lesson in lessons:

                metadata = lesson["metadata"]

                if metadata["session"] != self.day:

                    raise ValueError(
                        "Lesson session mismatch"
                    )

                if metadata["episode_id"] not in (
                    episode_ids
                ):

                    raise ValueError(
                        "Unrevealed precursor episode"
                    )

                if metadata["lesson_id"] in (
                    self.educated_lessons
                ):

                    raise ValueError(
                        "Duplicate educational lesson"
                    )

            generated = education.generate_education(
                sessions,
                episodes,
                lessons
            )

            new_observation_ids = set()

            maturity_checks = 0

            def verify_maturity(maturity):

                nonlocal maturity_checks

                if (
                    maturity is None
                    or maturity[:10] != self.day
                    or maturity > self.day+"T16:00:00"
                ):

                    raise ValueError(
                        "Invalid educational maturity"
                    )

                if education.eligible_for_education(
                    self.day,maturity,self.day
                ):

                    raise ValueError(
                        "Same-session education admitted"
                    )

                maturity_checks += 1

            for target in generated[
                "structural_targets"
            ]:

                if target["lesson_id"] not in lesson_ids:

                    raise ValueError(
                        "Unknown structural lesson"
                    )

                if not target["retrospective_only"]:

                    raise ValueError(
                        "Missing retrospective safeguard"
                    )

                for window in target[
                    "recognition_windows"
                ].values():

                    verify_maturity(
                        window["label_available_time"]
                    )

            for target in generated[
                "economic_targets"
            ]:

                if target["lesson_id"] not in lesson_ids:

                    raise ValueError(
                        "Unknown economic lesson"
                    )

                if target["session"] != self.day:

                    raise ValueError(
                        "Economic session mismatch"
                    )

                if not target["retrospective_only"]:

                    raise ValueError(
                        "Missing retrospective safeguard"
                    )

                verify_maturity(
                    target["label_available_time"]
                )

            positions = generated[
                "position_curriculum"
            ]

            targets = generated[
                "deterioration_targets"
            ]

            if len(positions) != len(targets):

                raise ValueError(
                    "Incomplete protection population"
                )

            for observation,target in zip(
                positions,targets
            ):

                oid = observation["observation_id"]

                if oid != target["observation_id"]:

                    raise ValueError(
                        "Position target identity mismatch"
                    )

                if (
                    oid in self.educated_observations
                    or oid in new_observation_ids
                ):

                    raise ValueError(
                        "Duplicate position observation"
                    )

                metadata = observation["metadata"]

                if metadata["session"] != self.day:

                    raise ValueError(
                        "Position session mismatch"
                    )

                if metadata["episode_id"] not in episode_ids:

                    raise ValueError(
                        "Unknown position episode"
                    )

                if not target["retrospective_only"]:

                    raise ValueError(
                        "Missing retrospective safeguard"
                    )

                maturity = target["label_available_time"]

                verify_maturity(maturity)

                if observation["causal_features"][
                    "decision_time"
                ] >= maturity:

                    raise ValueError(
                        "Premature position maturity"
                    )

                new_observation_ids.add(oid)

            if len(generated["structural_targets"]) != (
                len(lesson_ids)
            ):

                raise RuntimeError(
                    "Incomplete structural education"
                )

            if len(generated["economic_targets"]) != (
                2*len(lesson_ids)
            ):

                raise RuntimeError(
                    "Incomplete economic education"
                )

            # Commit the validated daily curriculum
            # only after successful generation.

            self._structural.extend(
                generated["structural_targets"]
            )

            self._economic.extend(
                generated["economic_targets"]
            )

            self._positions.extend(positions)

            self._deterioration.extend(targets)

            self.educated_lessons.update(lesson_ids)

            self.educated_episodes.update(episode_ids)

            self.educated_observations.update(
                new_observation_ids
            )

            self.executable += generated[
                "executable_trajectories"
            ]

            self.nonexecutable += generated[
                "nonexecutable_trajectories"
            ]

            self.completed_days.add(self.day)

            self.stats["educational_days"] += 1

            self.stats["completed_symbol_sessions"] += (
                len(sessions)
            )

            self.stats["maturity_checks"] += (
                maturity_checks
            )

            self.day_finished = True

            return deepcopy({
                "day":self.day,
                "new_lessons":len(lesson_ids),
                "new_episodes":len(episode_ids),
                "new_position_observations":len(positions),
                "population_counts":self.population_counts()
            })

        except BaseException:

            self.failed = True
            raise


    def curriculum(self):

        self.require_healthy()

        if not self.day_finished:

            raise RuntimeError(
                "Active learning session incomplete"
            )

        return deepcopy(
            self.ordered_curriculum()
        )


    def result(self):

        self.require_healthy()

        if not self.day_finished:

            raise RuntimeError(
                "Active learning session incomplete"
            )

        return {
            "version":VERSION,
            "mode":MODE,
            "education":self.curriculum(),
            "learning_stats":dict(self.stats),
            "execution":self.executor.result()
        }


def self_test():

    def rejected(function,exception):

        try:

            function()

        except exception:

            return

        raise AssertionError(
            "Invalid lifecycle operation accepted"
        )

    ai = AutonomousLearning()

    assert ai.population_counts() == (
        0,0,0,0
    )

    rejected(
        lambda:ai.on_candle(
            "NVDA","SYNTHETIC",{}
        ),
        RuntimeError
    )

    rejected(
        lambda:ai.begin_day(CUTOFF),
        ValueError
    )

    rejected(
        lambda:ai.begin_day("2026-6-4"),
        ValueError
    )

    ai.begin_day("2026-06-04")

    rejected(
        lambda:ai.begin_day("2026-06-05"),
        ValueError
    )

    rejected(
        ai.finish_day,
        ValueError
    )

    rejected(
        ai.curriculum,
        RuntimeError
    )

    rejected(
        ai.result,
        RuntimeError
    )

    assert not ai.failed
    assert not ai.executor.failed

    assert ai.population_counts() == (
        0,0,0,0
    )

    print("Educational cold start: PASS")
    print("Inactive-session rejection: PASS")
    print("Protected cutoff rejection: PASS")
    print("Invalid date rejection: PASS")
    print("Overlapping session rejection: PASS")
    print("Empty session completion rejection: PASS")
    print("Incomplete curriculum access rejection: PASS")

    return True

from aimn_evaluation_authorization import evaluation_date_allowed
