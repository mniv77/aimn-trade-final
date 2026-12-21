
"""AIMn unified streaming market recognition.

Version E005E.5.1E.9F.1.

Completed-candle structural streaming.
Incremental precursor and entry lesson recognition.
Research only. No broker or production connectivity.
"""

from copy import deepcopy

import aimn_ai_vision_market as market

from aimn_ai_vision_incremental_market import (
    IncrementalMarket
)

from aimn_ai_vision_streaming import (
    StreamingStructuralMemory
)

VERSION = "E005E.5.1E.9F.1"

MODE = "UNIFIED_STREAMING_RESEARCH_ONLY"


class StreamingMarket(IncrementalMarket):

    def __init__(self,symbol,cohort):

        super().__init__(symbol,cohort)

        self.structural = (
            StreamingStructuralMemory()
        )

        self.failed = False


    def on_completed_candle(self,candle):

        if self.failed:

            raise RuntimeError(
                "Streaming market requires recovery"
            )

        stamp = self.validate_candle(candle)

        candidate = deepcopy(candle)

        candidate["timestamp"] = stamp.isoformat()

        try:

            structural_event = (
                self.structural.on_completed_candle(
                    candidate
                )
            )

            row = structural_event[
                "market_observation"
            ]

            assert row["candle_index"] == (
                len(self.candles)
            )

            day = str(row["session"])

            if day == self.session:

                rows = self.session_rows+[row]

                active = dict(self.active)

            else:

                rows = [row]

                active = {
                    kind:None
                    for kind in market.KINDS
                }

            assert row["session_bar"] == (
                len(rows)-1
            )

            episodes,lessons = (
                self.recognize_latest(
                    rows,active
                )
            )

            result = deepcopy({
                **structural_event,

                "new_precursor_episodes":
                    episodes,

                "new_entry_observations":
                    lessons
            })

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

            self.session_rows = rows

            self.active = active

            self.session = day

            self.last_candle_time = (
                stamp.isoformat()
            )

        except BaseException:

            self.failed = True

            raise

        return result


    def summary(self):

        return {
            **super().summary(),

            "version":VERSION,

            "mode":MODE,

            "structural_stage_steps":
                self.structural.stage_steps,

            "failed":self.failed
        }
