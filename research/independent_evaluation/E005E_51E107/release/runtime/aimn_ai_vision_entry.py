
"""AIMn independent entry professors.

Reconstructed from ACADEMY-E005E.2D.4C.
Mathematical parity established by E005E.5.1B.3.

Research only. No broker or production integration.
"""

import math
from statistics import median
import numpy as np

VERSION = "E005E.5.1B.4"

MIN_TRAIN = 30
NEIGHBORS = 15
MAX_DISTANCE = 0.50
EXTRA_COST = 0.05
EPS = 1e-7

MODELS = (
    "D1_STRUCTURAL",
    "D3_COMBINED"
)

SN = (
    "scale_025_opposing_pct",
    "scale_050_opposing_pct",
    "scale_100_opposing_pct",
    "scale_025_recognition_age_minutes",
    "scale_050_recognition_age_minutes",
    "scale_100_recognition_age_minutes",
    "scale_025_origin_distance_pct",
    "scale_050_origin_distance_pct",
    "scale_100_origin_distance_pct",
    "scale_025_extreme_distance_pct",
    "scale_050_extreme_distance_pct",
    "scale_100_extreme_distance_pct",
    "memory_initial_middle_drawdown",
    "memory_max_middle_drawdown",
    "memory_observations"
)

SC = (
    "middle_direction",
    "deterioration_state",
    "deterioration_memory_present",
    "local_structure",
    "local_erasure",
    "scale_025_changed",
    "scale_050_changed",
    "scale_100_changed"
)

EN = (
    "session_directional_efficiency",
    "session_bar",
    "candle_range_pct",
    "short_body_pct",
    "short_displacement_1",
    "short_displacement_2",
    "short_displacement_3",
    "short_displacement_6",
    "trajectory_lag_1",
    "trajectory_lag_2",
    "trajectory_lag_3",
    "trajectory_lag_4"
)

def number(x):

    if x is None or isinstance(x,bool):
        return None

    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (ValueError,TypeError):
        return None


def avg(values):
    return sum(values)/len(values) if values else None


def features(source):

    f = dict(source)

    lags = list(
        f.get("recent_close_displacements") or []
    )[::-1]

    for i in range(4):
        f["trajectory_lag_"+str(i+1)] = (
            lags[i] if i < len(lags) else None
        )

    return f


def normalize(feature_rows):

    scales = {}

    for key in SN+EN:

        values = [
            number(f.get(key))
            for f in feature_rows
        ]

        values = [
            v for v in values
            if v is not None
        ]

        if len(values) < 2:
            continue

        lo,hi = np.percentile(
            values,[25,75],method="linear"
        )

        width = float(hi-lo)

        if width > EPS:
            scales[key] = width

    return scales


def numeric_distance(a,b,keys,scales):

    terms = []

    for key in keys:

        if key not in scales:
            continue

        x = number(a.get(key))
        y = number(b.get(key))

        if x is None and y is None:
            continue

        if x is None or y is None:
            terms.append(1.0)
        else:
            terms.append(
                min(
                    1.0,
                    abs(x-y)/(3*scales[key])
                )
            )

    return avg(terms)


def categorical_distance(a,b):

    terms = []

    for key in SC:

        x,y = a.get(key),b.get(key)

        if x is None and y is None:
            continue

        terms.append(float(x != y))

    return avg(terms)


def combine(*values):

    return avg([
        v for v in values
        if v is not None
    ])


def distances(a,b,scales):

    structural = combine(
        numeric_distance(a,b,SN,scales),
        categorical_distance(a,b)
    )

    combined = combine(
        structural,
        numeric_distance(a,b,EN,scales)
    )

    return (
        structural if structural is not None else 1.0,
        combined if combined is not None else 1.0
    )


def structural_label(row,horizon):

    label = row["recognition_windows"][str(horizon)]

    if label["status"] == "SESSION_CENSORED":
        return None

    major = bool(
        label["major_short_recognized"]
    )

    return {
        "maturity":label["label_available_time"],
        "evidence":{
            "major_short":float(major),
            "recovery_without_major":float(
                label["local_recovery_observed"]
                and not major
            )
        }
    }


def economic_label(row):

    trade = row["trade"]

    if trade is None:
        return None

    net = trade["net_pct"]

    return {
        "maturity":row["label_available_time"],
        "evidence":{
            "positive_exit":float(
                trade["sampled_profitable_exit_available"]
            ),
            "terminal_net":net,
            "best_sampled_net":
                trade["best_sampled_exit_net_oracle"],
            "positive_terminal":float(net > 0),
            "positive_terminal_extra":
                float(net > EXTRA_COST),
            "stop_hit":float(trade["stop_hit"])
        }
    }


class EntryProfessor:

    def __init__(
        self,
        observations,
        structural_targets,
        economic_targets
    ):

        self.lessons = {}

        for row in observations:

            m = row["metadata"]

            if (
                m["decision_time"]
                != m["episode_start_time"]
            ):
                continue

            eid = m["episode_id"]

            if eid in self.lessons:
                raise ValueError("Duplicate episode: "+eid)

            self.lessons[eid] = {
                "metadata":dict(m),
                "features":features(
                    row["causal_features"]
                )
            }

        structural = {
            r["lesson_id"]:r
            for r in structural_targets
        }

        economic = {
            (r["lesson_id"],r["terminal_minutes"]):r
            for r in economic_targets
        }

        self.labels = {}

        for eid,row in self.lessons.items():

            lid = row["metadata"]["lesson_id"]

            for horizon in (30,60):

                self.labels[eid,horizon,"structural"] = (
                    structural_label(
                        structural[lid],horizon
                    )
                )

                self.labels[eid,horizon,"economic"] = (
                    economic_label(
                        economic[lid,horizon]
                    )
                )

    def population(self,day,kind,horizon,target):

        if horizon not in (30,60):
            raise ValueError("Unsupported horizon")

        if target not in ("structural","economic"):
            raise ValueError("Unsupported education target")

        ids = []

        for eid,row in self.lessons.items():

            m = row["metadata"]

            if m["session"] >= day:
                continue

            if m["kind"] != kind:
                continue

            label = self.labels[eid,horizon,target]

            if label is None:
                continue

            maturity = label["maturity"]

            if maturity is None:
                continue

            if maturity[:10] >= day:
                continue

            ids.append(eid)

        return sorted(ids)

    def educate(self,day,kind,horizon,target):

        ids = self.population(
            day,kind,horizon,target
        )

        scales = {}

        if len(ids) >= MIN_TRAIN:

            scales = normalize([
                self.lessons[eid]["features"]
                for eid in ids
            ])

        return {
            "day":day,
            "kind":kind,
            "horizon":horizon,
            "target":target,
            "episode_ids":ids,
            "scales":scales
        }

    def predict(self,causal_features,education,model):

        if model not in MODELS:
            raise ValueError("Unsupported model")

        query = features(causal_features)

        ids = education["episode_ids"]
        scales = education["scales"]

        horizon = education["horizon"]
        target = education["target"]
        day = education["day"]

        for eid in ids:

            assert (
                self.lessons[eid]["metadata"]["session"]
                < day
            )

            label = self.labels[eid,horizon,target]

            assert label is not None
            assert label["maturity"] is not None
            assert label["maturity"][:10] < day

        result = {
            "status":"INSUFFICIENT_EDUCATION",
            "training_count":len(ids),
            "evidence":None,
            "neighbor_ids":[],
            "median_distance":None
        }

        if len(ids) < MIN_TRAIN:
            return result

        index = MODELS.index(model)

        ranked = sorted(
            (
                distances(
                    query,
                    self.lessons[eid]["features"],
                    scales
                )[index],
                eid
            )
            for eid in ids
        )[:NEIGHBORS]

        neighbors = [
            eid for _,eid in ranked
        ]

        distance = median([
            d for d,_ in ranked
        ])

        result["neighbor_ids"] = neighbors
        result["median_distance"] = round(distance,8)

        if distance > MAX_DISTANCE:

            result["status"] = "INSUFFICIENT_SIMILARITY"

            return result

        labels = [
            self.labels[eid,horizon,target]["evidence"]
            for eid in neighbors
        ]

        result["status"] = "SCORED"

        result["evidence"] = {
            key:round(
                avg([r[key] for r in labels]),8
            )
            for key in labels[0]
        }

        return result


def g1(prediction):

    if prediction["status"] != "SCORED":
        return "UNKNOWN"

    ev = prediction["evidence"]

    return (
        "ENTER"
        if ev["major_short"] > 0.5
        and ev["major_short"]
            > ev["recovery_without_major"]
        else "REJECT"
    )


def r2(d1,d3):

    decisions = (g1(d1),g1(d3))

    if "ENTER" in decisions:
        return "ENTER"

    if "UNKNOWN" in decisions:
        return "UNKNOWN"

    return "REJECT"


def self_test():

    assert len(SN) == 15
    assert len(SC) == 8
    assert len(EN) == 12

    f = features({
        "recent_close_displacements":[1,2,3,4]
    })

    assert f["trajectory_lag_1"] == 4
    assert f["trajectory_lag_4"] == 1

    assert numeric_distance(
        {"x":0},{"x":3},["x"],{"x":1}
    ) == 1.0

    assert numeric_distance(
        {"x":None},{"x":1},["x"],{"x":1}
    ) == 1.0

    assert numeric_distance(
        {"x":None},{"x":None},["x"],{"x":1}
    ) is None

    assert normalize([
        {SN[0]:1},{SN[0]:1}
    ]) == {}

    enter = {
        "status":"SCORED",
        "evidence":{
            "major_short":0.6,
            "recovery_without_major":0.4
        }
    }

    reject = {
        "status":"SCORED",
        "evidence":{
            "major_short":0.5,
            "recovery_without_major":0.2
        }
    }

    unknown = {
        "status":"INSUFFICIENT_EDUCATION"
    }

    assert g1(enter) == "ENTER"
    assert g1(reject) == "REJECT"
    assert g1(unknown) == "UNKNOWN"

    assert r2(enter,reject) == "ENTER"
    assert r2(reject,unknown) == "UNKNOWN"
    assert r2(reject,reject) == "REJECT"

    print("Entry professor self-test: PASS")


if __name__ == "__main__":
    self_test()
