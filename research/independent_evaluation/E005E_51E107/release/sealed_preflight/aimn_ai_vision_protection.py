
"""AIMn independent ED2 economic protection professor.

Reconstructed from ACADEMY-E005E.3D.2.
Historical prediction parity established by E005E.5.1C.4.

Research only. No broker or production integration.

Missing numeric comparisons are excluded.
Structural feature families receive equal weight.
These conventions reproduced the historical curriculum,
but alternative missingness behavior was not uniquely
distinguishable on that curriculum.

Normalization fallback behavior remains unverified.
Unsupported degenerate scales fail closed.
"""

import math
import numpy as np

from datetime import datetime

VERSION = "E005E.5.1C.5A"

MODEL = "ED2_STRUCTURAL"

MIN_TRAIN = 30
NEIGHBORS = 15
MAX_DISTANCE = 0.50
EPS = 1e-7

NUMERIC_DIVISOR = 3.0
STRUCTURAL_WEIGHT = 0.80
CONTEXT_WEIGHT = 0.20
TIME_DIVISOR = 30.0

BOUNDS = (5,15,30)

EN = (
    "close_net_pct",
    "latest_favorable_step_pp",
    "last_two_steps_pp",
    "last_three_steps_pp",
    "consecutive_adverse_steps",
    "consecutive_favorable_steps",
    "total_adverse_steps",
    "total_favorable_steps",
    "directional_efficiency",
    "best_completed_close_net",
    "worst_completed_close_net",
    "giveback_from_best_close_pp"
)

SN = (
    "local_damage.opposing_pct",
    "local_damage.origin_relative_to_entry_pct",
    "local_damage.extreme_relative_to_entry_pct",
    "middle_damage.opposing_pct",
    "middle_damage.origin_relative_to_entry_pct",
    "middle_damage.extreme_relative_to_entry_pct",
    "major_damage.opposing_pct",
    "major_damage.origin_relative_to_entry_pct",
    "major_damage.extreme_relative_to_entry_pct"
)

SC = (
    "local_direction",
    "middle_direction",
    "major_direction",
    "entry_structural_state",
    "previous_structural_state",
    "major_short_established",
    "local_damage.changed",
    "middle_damage.changed",
    "major_damage.changed"
)

TARGETS = (
    "next_step_hold_advantage_pp",
    "later_sampled_profit_available",
    "immediate_exit_advantage_pp",
    "worst_later_change_pp"
)


def field(source,key):

    value = source

    for part in key.split("."):

        if not isinstance(value,dict):
            return None

        value = value.get(part)

    return value


def number(value):

    if value is None:
        return float("nan")

    try:

        x = float(value)

        return x if math.isfinite(x) else float("nan")

    except (TypeError,ValueError):

        return float("nan")


def bucket(value):

    return sum(value > b for b in BOUNDS)


def remaining_minutes(metadata,features):

    remaining = (
        datetime.fromisoformat(
            metadata["effective_terminal"]
        )
        -datetime.fromisoformat(
            features["decision_time"]
        )
    ).total_seconds()/60

    return max(0.0,remaining)


def weighted_quantile(values,weights,q):

    if len(values) == 0:
        raise ValueError("Empty weighted population")

    order = np.argsort(values,kind="stable")

    v = values[order]
    w = weights[order]

    cumulative = np.cumsum(w)

    index = np.searchsorted(
        cumulative,
        q*cumulative[-1],
        side="left"
    )

    return float(v[min(index,len(v)-1)])


def safe_mean(total,count):

    return np.divide(
        total,
        count,
        out=np.zeros_like(total,dtype=float),
        where=count>0
    )


class ProtectionProfessor:

    def __init__(self,observations,targets):

        target_map = {
            r["observation_id"]:r
            for r in targets
        }

        if len(target_map) != len(targets):
            raise ValueError("Duplicate economic targets")

        observed_ids = set()

        self.observation_ids = []

        days = []
        maturity = []
        episodes = []
        phases = []
        horizons = []
        ages = []
        remaining = []
        numeric = []
        categorical = []
        outcomes = []

        for row in observations:

            oid = row["observation_id"]

            if oid in observed_ids:
                raise ValueError("Duplicate observation")

            observed_ids.add(oid)

            m = row["metadata"]
            f = row["causal_features"]
            t = target_map[oid]

            if not t.get("retrospective_only"):
                raise ValueError("Invalid educational target")

            available = t["label_available_time"]

            if available is None:
                raise ValueError("Unmatured teaching target")

            if available < f["decision_time"]:
                raise ValueError("Invalid label chronology")

            self.observation_ids.append(oid)

            days.append(m["session"])
            maturity.append(available[:10])
            episodes.append(m["episode_id"])
            phases.append(f["economic_phase"])
            horizons.append(m["terminal_minutes"])
            ages.append(f["minutes_in_trade"])

            remaining.append(
                remaining_minutes(m,f)
            )

            numeric.append([
                number(field(f,key))
                for key in EN+SN
            ])

            categorical.append([
                field(f,key)
                for key in SC
            ])

            outcomes.append([
                float(t[key])
                for key in TARGETS
            ])

        self.day = np.asarray(days)
        self.mature = np.asarray(maturity)

        self.names,self.eid = np.unique(
            episodes,return_inverse=True
        )

        self.phase = np.asarray(phases)
        self.horizon = np.asarray(horizons)
        self.age = np.asarray(ages,dtype=float)
        self.remaining = np.asarray(
            remaining,dtype=float
        )

        self.x = np.asarray(
            numeric,dtype=float
        ).reshape(-1,21)

        self.c = np.asarray(
            categorical,dtype=object
        ).reshape(-1,9)

        self.y = np.asarray(
            outcomes,dtype=float
        ).reshape(-1,4)

        self.age_bucket = np.asarray([
            bucket(x) for x in self.age
        ])

        self.remaining_bucket = np.asarray([
            bucket(x) for x in self.remaining
        ])

    def educate(self,day):

        train = np.flatnonzero(
            (self.day < day)
            &(self.mature < day)
        )

        scales = np.full(21,np.nan)

        if len(train):

            counts = np.bincount(
                self.eid[train],
                minlength=len(self.names)
            )

            weights = (
                1.0/counts[self.eid[train]]
            )

            for j in range(21):

                values = self.x[train,j]

                valid = np.isfinite(values)

                v = values[valid]
                w = weights[valid]

                if len(v) < 2:
                    continue

                scale = (
                    weighted_quantile(v,w,0.75)
                    -weighted_quantile(v,w,0.25)
                )

                if scale > EPS:
                    scales[j] = scale

        return {
            "day":day,
            "indices":train,
            "scales":scales,
            "training_observations":len(train),
            "training_episodes":len(
                np.unique(self.eid[train])
            )
        }

    def context(
        self,
        metadata,
        features,
        education
    ):

        day = metadata["session"]

        if education["day"] != day:
            raise ValueError("Education day mismatch")

        train = education["indices"]

        if len(train):

            assert np.all(self.day[train] < day)
            assert np.all(self.mature[train] < day)

        phase = features["economic_phase"]
        horizon = metadata["terminal_minutes"]

        age = float(features["minutes_in_trade"])

        remaining = remaining_minutes(
            metadata,features
        )

        base = train[
            (self.phase[train] == phase)
            &(self.horizon[train] == horizon)
        ]

        age_rows = base[
            self.age_bucket[base] == bucket(age)
        ]

        exact = age_rows[
            self.remaining_bucket[age_rows]
            == bucket(remaining)
        ]

        for candidate,name in (
            (exact,"PHASE_HORIZON_AGE_REMAINING"),
            (age_rows,"PHASE_HORIZON_AGE"),
            (base,"PHASE_HORIZON")
        ):

            count = len(
                np.unique(self.eid[candidate])
            )

            if count >= MIN_TRAIN:

                return candidate,name,count

        return np.asarray([],dtype=int),None,0

    def distance(
        self,
        metadata,
        features,
        train,
        scales
    ):

        query = np.asarray([
            number(field(features,key))
            for key in SN
        ])

        structural_scales = scales[12:]

        available = np.isfinite(
            structural_scales
        )

        a = query[available]

        b = self.x[train,12:][:,available]

        s = structural_scales[available]

        both = np.isfinite(a)&np.isfinite(b)

        with np.errstate(invalid="ignore"):

            raw = np.abs(b-a)/s

        numeric_terms = np.where(
            both,
            np.minimum(
                1.0,raw/NUMERIC_DIVISOR
            ),
            0.0
        )

        ns = np.sum(numeric_terms,axis=1)
        nc = np.sum(both,axis=1)

        ca = np.asarray([
            field(features,key)
            for key in SC
        ],dtype=object)

        cb = self.c[train]

        na = np.asarray([
            v is None for v in ca
        ])

        nb = np.asarray([
            [v is None for v in row]
            for row in cb
        ])

        valid = ~(na&nb)

        differences = np.asarray(
            cb != ca,dtype=float
        )

        cs = np.sum(
            np.where(valid,differences,0.0),
            axis=1
        )

        cc = np.sum(valid,axis=1)

        nd = safe_mean(ns,nc)
        cd = safe_mean(cs,cc)

        families = (
            (nc>0).astype(float)
            +(cc>0).astype(float)
        )

        structural = safe_mean(
            nd+cd,families
        )

        structural = np.where(
            nc+cc>0,structural,1.0
        )

        age = float(
            features["minutes_in_trade"]
        )

        remaining = remaining_minutes(
            metadata,features
        )

        age_distance = np.abs(
            self.age[train]-age
        )

        remaining_distance = np.abs(
            self.remaining[train]-remaining
        )

        context = 0.5*(
            np.minimum(
                1.0,age_distance/TIME_DIVISOR
            )
            +np.minimum(
                1.0,remaining_distance/TIME_DIVISOR
            )
        )

        return (
            STRUCTURAL_WEIGHT*structural
            +CONTEXT_WEIGHT*context
        )

    def predict(
        self,
        metadata,
        features,
        education
    ):

        train,context,count = self.context(
            metadata,features,education
        )

        result = {
            "training_context":context,
            "eligible_training_episodes":count,
            "status":"UNKNOWN_INSUFFICIENT_HISTORY",
            "neighbors":0,
            "neighbor_episode_ids":[],
            "median_distance":None,
            "prediction":None
        }

        if count < MIN_TRAIN:
            return result

        # Original historical folds used positive
        # weighted IQR scales. Fallbacks are unverified.
        # Do not invent a new normalization policy.

        if not np.all(
            np.isfinite(education["scales"])
        ):

            result["status"] = (
                "UNKNOWN_UNVERIFIED_NORMALIZATION"
            )

            return result

        distance = self.distance(
            metadata,
            features,
            train,
            education["scales"]
        )

        order = np.argsort(
            distance,kind="stable"
        )

        selected = []
        selected_distances = []
        seen = set()

        for pos in order:

            j = int(train[pos])
            eid = int(self.eid[j])

            if eid in seen:
                continue

            seen.add(eid)

            selected.append(j)

            selected_distances.append(
                float(distance[pos])
            )

            if len(selected) == NEIGHBORS:
                break

        assert len(selected) == NEIGHBORS

        assert len(seen) == NEIGHBORS

        for j in selected:

            assert self.day[j] < metadata["session"]

            assert (
                self.mature[j]
                < metadata["session"]
            )

        median_distance = float(
            np.median(selected_distances)
        )

        result["neighbors"] = len(selected)

        result["neighbor_episode_ids"] = [
            str(self.names[self.eid[j]])
            for j in selected
        ]

        result["median_distance"] = round(
            median_distance,8
        )

        if median_distance > MAX_DISTANCE:

            result["status"] = "UNKNOWN_DISTANCE"

            return result

        values = np.mean(
            self.y[selected],axis=0
        )

        result["status"] = "SCORED"

        result["prediction"] = {
            key:round(float(value),8)
            for key,value in zip(TARGETS,values)
        }

        return result


def p1(prediction,economic_phase):

    if prediction["status"] != "SCORED":
        return "HOLD"

    if economic_phase != "NOT_YET_PROFITABLE":
        return "HOLD"

    evidence = prediction["prediction"]

    return (
        "EXIT"
        if (
            evidence[
                "next_step_hold_advantage_pp"
            ] < 0

            and evidence[
                "immediate_exit_advantage_pp"
            ] > 0

            and evidence[
                "later_sampled_profit_available"
            ] <= 0.5
        )
        else "HOLD"
    )


def self_test():

    assert len(EN) == 12
    assert len(SN) == 9
    assert len(SC) == 9
    assert len(TARGETS) == 4

    assert [
        bucket(x)
        for x in (5,10,15,20,30,35)
    ] == [0,1,1,2,2,3]

    v = np.asarray(
        [1.0,2.0,3.0,4.0]
    )

    w = np.asarray(
        [1.0,1.0,1.0,1.0]
    )

    assert weighted_quantile(v,w,0.25) == 1.0
    assert weighted_quantile(v,w,0.75) == 3.0

    assert weighted_quantile(
        np.asarray([1.0,2.0,3.0]),
        np.asarray([1.0,8.0,1.0]),
        0.50
    ) == 2.0

    assert remaining_minutes(
        {"effective_terminal":"2026-06-04T15:55:00"},
        {"decision_time":"2026-06-04T15:45:00"}
    ) == 10.0

    candidate = {
        "status":"SCORED",
        "prediction":{
            "next_step_hold_advantage_pp":-0.1,
            "immediate_exit_advantage_pp":0.2,
            "later_sampled_profit_available":0.4
        }
    }

    assert p1(
        candidate,"NOT_YET_PROFITABLE"
    ) == "EXIT"

    assert p1(
        candidate,"CURRENTLY_PROFITABLE"
    ) == "HOLD"

    assert p1(
        candidate,"PREVIOUS_PROFIT_LOST"
    ) == "HOLD"

    assert p1(
        {"status":"UNKNOWN_INSUFFICIENT_HISTORY"},
        "NOT_YET_PROFITABLE"
    ) == "HOLD"

    candidate["prediction"][
        "later_sampled_profit_available"
    ] = 0.6

    assert p1(
        candidate,"NOT_YET_PROFITABLE"
    ) == "HOLD"

    print("ED2 protection professor self-test: PASS")


if __name__ == "__main__":
    self_test()
