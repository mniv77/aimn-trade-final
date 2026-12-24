"""AIMn permanent autonomous AI Vision integration.

VERSION E005E.5.1E.2A

Historical research only.

No broker connectivity.
No production integration.
No live orders.

Preserves the accepted E005E.5.1E.1C.1
entry and protection conventions.

Chronological shadow position windows
prevent early protection exits from
releasing additional entry opportunities.
"""

import math

import aimn_ai_vision_market as market
import aimn_ai_vision_entry as entry
import aimn_ai_vision_execution as execution
import aimn_ai_vision_position as position
import aimn_ai_vision_protection as protection

VERSION = "E005E.5.1E.2A"

BASE = "X0_ORIGINAL"

PROTECTED = "P1_NEVER_PROFITABLE"

MODEL_NAMES = {
    "D1_STRUCTURAL":"D1",
    "D3_COMBINED":"D3"
}

FULL_PRECISION = frozenset({
    "session_directional_efficiency",
    "scale_025_opposing_pct",
    "scale_050_opposing_pct",
    "scale_100_opposing_pct",
    "memory_initial_middle_drawdown",
    "memory_max_middle_drawdown"
})


def round_calculated(value):

    if isinstance(value,float):

        if not math.isfinite(value):

            raise ValueError(
                "Nonfinite feature value"
            )

        return round(value,8)

    if isinstance(value,list):

        return [
            round_calculated(v)
            for v in value
        ]

    if isinstance(value,tuple):

        return tuple(
            round_calculated(v)
            for v in value
        )

    if isinstance(value,dict):

        return {
            k:round_calculated(v)
            for k,v in value.items()
        }

    return value


def canonical_features(features):

    if len(features) != 42:

        raise ValueError(
            "Expected 42 entry features"
        )

    return {
        key:(
            value
            if key in FULL_PRECISION
            else round_calculated(value)
        )

        for key,value in features.items()
    }


def canonical_lesson(row):

    return {
        **row,

        "causal_features":
            canonical_features(
                row["causal_features"]
            )
    }


def qualify_entry(
    professor,
    causal_features,
    education
):

    if education["target"] != "structural":

        raise ValueError(
            "R2 requires structural education"
        )

    predictions = {}

    decisions = {}

    for model in entry.MODELS:

        prediction = professor.predict(
            causal_features,
            education,
            model
        )

        predictions[model] = prediction

        decisions[model] = entry.g1(
            prediction
        )

    result = entry.r2(
        predictions["D1_STRUCTURAL"],
        predictions["D3_COMBINED"]
    )

    return {
        "predictions":predictions,
        "decisions":decisions,
        "R2":result
    }


def representative(members):

    if not members:

        raise ValueError(
            "Empty physical opportunity"
        )

    return min(
        members,

        key=lambda r:(
            0 if r["kind"] ==
                "P2_LOCAL_MIDDLE_SHORT"
                else 1,

            0 if r["model"] in (
                "D3_COMBINED","D3"
            ) else 1,

            r["trajectory_id"]
        )
    )


class ShadowWindow:

    """Original X0 position reservation.

    Advances using completed candles.

    Does not receive an eventual exit time.

    One instance per independent execution
    stream and session.

    Entry at the previous exit timestamp
    is prohibited.

    P1 protection cannot release this
    original position reservation.
    """

    def __init__(self):

        self.active = None

        self.last_exit = None

        self.last_event = None

        self.session = None

    def check_time(self,now):

        if self.last_event is not None:

            if now < self.last_event:

                raise ValueError(
                    "Nonchronological window event"
                )

        self.last_event = now

    def close(self,now):

        self.last_exit = now

        self.active = None

    def completed(self,row):

        now = row["available_time"]

        opening_time = row["candle_time"]

        self.check_time(now)

        if self.active is None:

            return

        p = self.active

        if row["session"] != p["session"]:

            raise ValueError(
                "Cross-session active shadow"
            )

        if opening_time < p["entry_time"]:

            return

        if row["open"] >= p["stop_price"]:

            self.close(opening_time)

            return

        if opening_time >= p["terminal"]:

            self.close(opening_time)

            return

        if row["high"] >= p["stop_price"]:

            self.close(now)

    def eligible(self,now):

        self.check_time(now)

        if self.active is not None:

            return False

        if self.last_exit is not None:

            if now <= self.last_exit:

                return False

        return True

    def reserve(
        self,
        now,
        opening,
        terminal,
        session
    ):

        if not self.eligible(now):

            return False

        if now >= terminal:

            return False

        if opening <= 0:

            raise ValueError(
                "Invalid entry price"
            )

        if self.session is not None:

            if session != self.session:

                raise ValueError(
                    "Window is session-specific"
                )

        self.session = session

        self.active = {
            "entry_time":now,

            "entry_price":opening,

            "terminal":terminal,

            "session":session,

            "stop_price":
                execution.protective_stop_price(
                    opening
                )
        }

        return True


def protected_replay(
    rows,
    start,
    metadata,
    professor,
    education
):

    k = start+1

    if k >= len(rows):

        raise ValueError(
            "No executable entry candle"
        )

    entry_price = rows[k]["open"]

    entry_time = rows[k]["candle_time"]

    terminal = metadata["effective_terminal"]

    if entry_time != metadata["entry_time"]:

        raise ValueError(
            "Entry timestamp mismatch"
        )

    if entry_time >= terminal:

        raise ValueError(
            "Entry beyond mandatory terminal"
        )

    if education["day"] != metadata["session"]:

        raise ValueError(
            "Education session mismatch"
        )

    stop_price = (
        execution.protective_stop_price(
            entry_price
        )
    )

    pending = False

    phase = None

    decision_time = None

    decisions = []

    def finish(
        now,price,reason,stop_hit,early
    ):

        return {
            "trade":{
                "entry_time":entry_time,

                "entry_price":entry_price,

                "exit_time":now,

                "exit_price":price,

                "exit_reason":reason,

                "stop_hit":stop_hit,

                "early_exit":early,

                "economic_phase_at_exit":
                    phase if early else None,

                "net_pct":
                    execution.net(
                        entry_price,price
                    )
            },

            "decisions":decisions
        }

    for j in range(k,len(rows)):

        row = rows[j]

        now = row["candle_time"]

        opening = row["open"]

        if opening >= stop_price:

            return finish(
                now,opening,
                "GAP_STOP",True,False
            )

        if now >= terminal:

            return finish(
                now,opening,
                "SCHEDULED_TERMINAL",
                False,False
            )

        if pending:

            assert decision_time == now

            return finish(
                now,opening,
                "P1_DISCRETIONARY_EXIT",
                False,True
            )

        if row["high"] >= stop_price:

            return finish(
                row["available_time"],
                stop_price,
                "INTRABAR_STOP",
                True,False
            )

        available = row["available_time"]

        if available >= terminal:

            continue

        observation = position.observe_position(
            rows[:j+1],
            start,
            j,
            entry_price,
            metadata
        )

        features = observation["causal_features"]

        assert features["decision_time"] == available

        assert "exit_time" not in metadata

        prediction = professor.predict(
            metadata,
            features,
            education
        )

        action = protection.p1(
            prediction,
            features["economic_phase"]
        )

        assert action in ("HOLD","EXIT")

        decisions.append({
            "observation_id":
                observation["observation_id"],

            "decision_time":available,

            "economic_phase":
                features["economic_phase"],

            "prediction":prediction,

            "action":action
        })

        if action == "EXIT":

            phase = features["economic_phase"]

            assert phase == "NOT_YET_PROFITABLE"

            pending = True

            decision_time = available

    raise ValueError(
        "Incomplete protected execution"
    )


def metrics(trades):

    nets = [
        r["net_pct"] for r in trades
    ]

    wins = [
        x for x in nets if x > 0
    ]

    losses = [
        x for x in nets if x < 0
    ]

    equity = 0.0

    peak = 0.0

    drawdown = 0.0

    for value in nets:

        equity += value

        peak = max(peak,equity)

        drawdown = max(
            drawdown,peak-equity
        )

    return {
        "trades":len(trades),

        "winners":len(wins),

        "losers":len(losses),

        "breakeven":
            len(nets)-len(wins)-len(losses),

        "net_pp":
            round(sum(nets),8),

        "profit_factor":
            round(
                sum(wins)/abs(sum(losses)),8
            ) if losses else None,

        "drawdown_pp":
            round(drawdown,8),

        "protective_stops":
            sum(r["stop_hit"] for r in trades),

        "early_exits":
            sum(r["early_exit"] for r in trades),

        "extra_cost_005_net_pp":
            round(sum(nets)-0.05*len(nets),8),

        "extra_cost_010_net_pp":
            round(sum(nets)-0.10*len(nets),8)
    }


def self_test():

    print("\n1. MIXED-PRECISION SAFEGUARDS")

    sample = {
        "session_directional_efficiency":
            0.27154663518299826,

        "scale_025_origin_distance_pct":
            0.31243061502837466,

        "recent_close_displacements":[
            0.123456789123,None
        ],

        "scale_025_changed":True
    }

    sample.update({
        "synthetic_"+str(i):None
        for i in range(38)
    })

    assert len(sample) == 42

    result = canonical_features(sample)

    assert result[
        "session_directional_efficiency"
    ] == sample[
        "session_directional_efficiency"
    ]

    assert result[
        "scale_025_origin_distance_pct"
    ] == 0.31243062

    assert result[
        "recent_close_displacements"
    ] == [0.12345679,None]

    assert result[
        "scale_025_changed"
    ] is True

    assert canonical_features(result) == result

    print("Mixed precision: PASS")

    print("\n2. REPRESENTATIVE SELECTION")

    members = [
        {
            "model":"D3_COMBINED",
            "kind":"P1_LOCAL_SHORT",
            "trajectory_id":"A"
        },
        {
            "model":"D1_STRUCTURAL",
            "kind":"P2_LOCAL_MIDDLE_SHORT",
            "trajectory_id":"B"
        },
        {
            "model":"D3_COMBINED",
            "kind":"P2_LOCAL_MIDDLE_SHORT",
            "trajectory_id":"C"
        }
    ]

    assert representative(
        members
    )["trajectory_id"] == "C"

    assert representative(
        members[:2]
    )["trajectory_id"] == "B"

    print("Deduplication priority: PASS")

    print("\n3. CHRONOLOGICAL SHADOW WINDOWS")

    day = "2026-01-05"

    def t(value):

        return day+"T"+value+":00"

    def candle(a,b,opening,high):

        return {
            "session":day,

            "candle_time":t(a),

            "available_time":t(b),

            "open":opening,

            "high":high
        }

    shadow = ShadowWindow()

    assert shadow.reserve(
        t("10:00"),100,
        t("10:30"),day
    )

    shadow.completed(
        candle("10:00","10:05",100,100.5)
    )

    assert not shadow.eligible(
        t("10:05")
    )

    shadow.completed(
        candle("10:05","10:10",100,101.6)
    )

    assert shadow.active is None

    assert shadow.last_exit == t("10:10")

    assert not shadow.eligible(
        t("10:10")
    )

    assert shadow.eligible(
        t("10:15")
    )

    print("Intrabar stop reservation: PASS")
    print("Same-timestamp restriction: PASS")

    scheduled = ShadowWindow()

    assert scheduled.reserve(
        t("10:00"),100,
        t("10:10"),day
    )

    scheduled.completed(
        candle("10:00","10:05",100,100.5)
    )

    scheduled.completed(
        candle("10:05","10:10",100,100.5)
    )

    assert not scheduled.eligible(
        t("10:10")
    )

    scheduled.completed(
        candle("10:10","10:15",100,100.5)
    )

    assert scheduled.last_exit == t("10:10")

    assert scheduled.eligible(
        t("10:15")
    )

    print("Scheduled reservation: PASS")

    gap = ShadowWindow()

    assert gap.reserve(
        t("10:00"),100,
        t("10:30"),day
    )

    gap.completed(
        candle("10:00","10:05",100,100.5)
    )

    gap.completed(
        candle("10:05","10:10",102,103)
    )

    assert gap.last_exit == t("10:05")

    assert gap.eligible(
        t("10:10")
    )

    print("Gap stop reservation: PASS")

    try:

        gap.eligible(t("10:00"))

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Chronological safeguard failed"
        )

    print("Chronological event safeguard: PASS")

    print("\n4. ECONOMIC MEASUREMENT")

    result = metrics([
        {
            "net_pct":1.0,
            "stop_hit":False,
            "early_exit":False
        },
        {
            "net_pct":-0.5,
            "stop_hit":False,
            "early_exit":True
        }
    ])

    assert result["trades"] == 2

    assert result["net_pp"] == 0.5

    assert result["profit_factor"] == 2.0

    assert result["drawdown_pp"] == 0.5

    assert result["early_exits"] == 1

    assert result["extra_cost_005_net_pp"] == 0.4

    assert result["extra_cost_010_net_pp"] == 0.3

    print("Economic measurement: PASS")

    print("\nINTEGRATED ENGINE SELF-TEST: PASS")
