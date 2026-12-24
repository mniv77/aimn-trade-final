
"""AIMn permanent structural streaming engine.

Version E005E.5.1E.9E.2.

Original accepted structural loop bodies retained.
One completed candle per chronological update.
Research simulation only.
No broker or production connectivity.
"""

import hashlib
import math

from pathlib import Path
from datetime import datetime, timedelta
from copy import deepcopy

from aimn_exp40cl1_continuous_market_memory import (
    STEP, direction
)

from aimn_exp40cl2_structural_memory import (
    magnitude, velocity
)

from aimn_exp40cl3_trajectory_hierarchy import SCALES

import aimn_ai_vision_incremental as incremental
import aimn_ai_vision_market as market


VERSION = "E005E.5.1E.9E.2"

MODE = "STRUCTURAL_STREAMING_RESEARCH_ONLY"

SOURCE_PINS = {'aimn_exp40cl1_continuous_market_memory.py': '893b6dc85eda8a7d498cc2b6dc3af5d567d0329c8c26158833a54ca2a2108f81', 'aimn_exp40cl2_structural_memory.py': '5264d0e8b216b2cfb278e6aa47018f5c646c521c0d17aa81d6dcc3aecc84530e', 'aimn_exp40cl3_trajectory_memory.py': 'ed14e6a5bf55b335740158ef7676ca1631f10e76293466a9331d4fec5512a952', 'aimn_exp40cl3_trajectory_hierarchy.py': '7dcef87bc054181b119b9f6b26200a36718100f3d0d08cd0cdebce84e4561988', 'aimn_exp40cl3_deterioration_memory.py': '8cfe0aa289e6d2de7bcd1328a65c1cce72f4982b255b14a929130daf48ff9708'}

def _continuous():
    observations = []
    previous = None
    session = None
    emitted = 0
    i = -1
    while True:
        assert len(observations) <= 1
        packet = (observations.pop() if observations else None, [], None)
        row = (yield packet)
        i += 1
        stamp = datetime.fromisoformat(row['timestamp'])
        available = stamp + STEP
        day = stamp.date()
        o, h, l, c, v = (float(row[k]) for k in ('open', 'high', 'low', 'close', 'volume'))
        new_session = day != session
        overnight_gap = None
        if new_session:
            if previous is not None:
                overnight_gap = 100 * (o / previous['close'] - 1)
            session = day
            session_bar = 0
            origin_close = c
            running_high = h
            running_low = l
            high_time = low_time = stamp.isoformat()
            high_available = low_available = available.isoformat()
            up_streak = down_streak = flat_streak = 0
            cumulative_path = 0.0
            fingerprint = None
            close_change_pct = None
        else:
            session_bar += 1
            pc = previous['close']
            delta = c - pc
            cumulative_path += abs(delta)
            close_change_pct = 100 * delta / pc
            fingerprint = direction(h, previous['high']) + direction(l, previous['low']) + direction(c, pc)
            up_streak = up_streak + 1 if delta > 0 else 0
            down_streak = down_streak + 1 if delta < 0 else 0
            flat_streak = flat_streak + 1 if delta == 0 else 0
            if h > running_high:
                running_high = h
                high_time = stamp.isoformat()
                high_available = available.isoformat()
            if l < running_low:
                running_low = l
                low_time = stamp.isoformat()
                low_available = available.isoformat()
        efficiency = (c - origin_close) / cumulative_path if cumulative_path > 0 else None
        observations.append(dict(candle_index=i, session=str(session), session_bar=session_bar, candle_time=stamp.isoformat(), available_time=available.isoformat(), new_session=new_session, overnight_gap_pct=overnight_gap, open=o, high=h, low=l, close=c, volume=v, session_origin_close=origin_close, running_high=running_high, running_high_time=high_time, running_high_available=high_available, running_low=running_low, running_low_time=low_time, running_low_available=low_available, drawdown_from_high_pct=100 * (1 - c / running_high), recovery_from_low_pct=100 * (c / running_low - 1), session_close_return_pct=100 * (c / origin_close - 1), close_change_pct=close_change_pct, hlc_fingerprint=fingerprint, up_streak=up_streak, down_streak=down_streak, flat_streak=flat_streak, cumulative_close_path=cumulative_path, session_directional_efficiency=efficiency, major_trajectory='UNKNOWN', trajectory_id=None))
        previous = dict(high=h, low=l, close=c)

def _legs():
    history = []
    active = None
    last = None
    output = []
    emitted = 0
    while True:
        assert len(output) <= 1
        packet = (output.pop() if output else None, [], None)
        r = (yield packet)
        close = r['close']
        change = r['close_change_pct']
        result = dict(r)
        result.update({'local_pattern': None, 'memory_status': 'INSUFFICIENT_HISTORY', 'major_trajectory': 'UNKNOWN', 'trajectory_id': None, 'local_erasure': None, 'recovery_of_b_pct': None, 'c_to_a_magnitude_ratio': None, 'c_to_b_velocity_ratio': None, 'a_extreme_reclaimed': None, 'a_extreme_breached': None})
        for label in ('a', 'b', 'c'):
            for field in ('direction', 'start', 'end', 'bars', 'magnitude', 'magnitude_pct', 'velocity', 'start_time', 'end_time', 'available_time'):
                result[label + '_' + field] = None
        if change is None or change == 0:
            history = []
            active = None
            last = r
            result['memory_status'] = 'SESSION_RESET' if change is None else 'FLAT_INTERRUPTION'
            output.append(result)
            continue
        direction = 'UP' if change > 0 else 'DOWN'
        if active is None or active['direction'] != direction:
            if active is not None:
                history.append(dict(active))
                history = history[-2:]
            active = {'direction': direction, 'start': last['close'], 'end': close, 'bars': 0, 'start_time': last['candle_time'], 'end_time': r['candle_time'], 'available_time': r['available_time']}
        active['end'] = close
        active['bars'] += 1
        active['end_time'] = r['candle_time']
        active['available_time'] = r['available_time']
        last = r
        legs = {'c': active}
        if history:
            legs['b'] = history[-1]
        if len(history) == 2:
            legs['a'] = history[0]
        for label, leg in legs.items():
            for field, value in leg.items():
                result[label + '_' + field] = value
            result[label + '_magnitude'] = magnitude(leg)
            result[label + '_magnitude_pct'] = 100 * magnitude(leg) / leg['start']
            result[label + '_velocity'] = velocity(leg)
        if len(history) == 2:
            a, b = history
            c = active
            result['memory_status'] = 'THREE_LEGS_AVAILABLE'
            result['local_pattern'] = '-'.join((leg['direction'] for leg in (a, b, c)))
            result['recovery_of_b_pct'] = 100 * magnitude(c) / magnitude(b)
            result['c_to_a_magnitude_ratio'] = magnitude(c) / magnitude(a)
            result['c_to_b_velocity_ratio'] = velocity(c) / velocity(b)
            if direction == 'UP':
                reclaimed = close >= a['end']
                breached = close > a['end']
            else:
                reclaimed = close <= a['end']
                breached = close < a['end']
            result['local_erasure'] = reclaimed
            result['a_extreme_reclaimed'] = reclaimed
            result['a_extreme_breached'] = breached
        output.append(result)

def _references():
    observations = []
    references = []
    peaks = []
    troughs = []
    previous = None
    last_state = 'UNKNOWN'
    emitted = 0
    while True:
        assert len(observations) <= 1
        packet = (observations.pop() if observations else None, references[emitted:], None)
        emitted = len(references)
        r = (yield packet)
        out = dict(r)
        event = None
        if r['new_session']:
            peaks = []
            troughs = []
            previous = None
            last_state = 'UNKNOWN'
        direction = r['c_direction']
        if direction is None:
            previous = None
        else:
            if previous is not None:
                old = previous['c_direction']
                if old != direction:
                    kind = 'PEAK' if old == 'UP' else 'TROUGH'
                    event = {'reference_id': len(references) + 1, 'session': r['session'], 'kind': kind, 'price': previous['c_end'], 'extreme_time': previous['c_end_time'], 'recognition_time': r['available_time'], 'recognition_index': r['candle_index']}
                    references.append(event)
                    target = peaks if kind == 'PEAK' else troughs
                    target.append(event)
            previous = r
        state = 'UNKNOWN'
        if len(peaks) >= 2 and len(troughs) >= 2:
            h = peaks[-1]['price'] - peaks[-2]['price']
            l = troughs[-1]['price'] - troughs[-2]['price']
            if h > 0 and l > 0:
                state = 'UP'
            elif h < 0 and l < 0:
                state = 'DOWN'
            else:
                state = 'MIXED'
        out['local_structure'] = state
        out['previous_local_structure'] = last_state
        out['structure_changed'] = state != last_state
        out['session_peak_count'] = len(peaks)
        out['session_trough_count'] = len(troughs)
        out['reference_event_id'] = event['reference_id'] if event else None
        for name, collection in (('peak', peaks), ('trough', troughs)):
            for position, offset in (('latest', 1), ('prior', 2)):
                ref = collection[-offset] if len(collection) >= offset else None
                prefix = position + '_' + name
                for field in ('reference_id', 'price', 'extreme_time', 'recognition_time'):
                    out[prefix + '_' + field] = ref[field] if ref else None
        out['below_latest_trough'] = r['close'] < troughs[-1]['price'] if troughs else None
        out['above_latest_peak'] = r['close'] > peaks[-1]['price'] if peaks else None
        out['major_trajectory'] = 'UNKNOWN'
        out['trajectory_id'] = None
        observations.append(out)
        last_state = state

def _hierarchy():
    observations = []
    events = []
    memory = {}
    serial = {scale: 0 for scale in SCALES}
    emitted = 0
    while True:
        assert len(observations) <= 1
        packet = (observations.pop() if observations else None, events[emitted:], None)
        emitted = len(events)
        r = (yield packet)
        out = dict(r)
        price = r['close']
        now = r['available_time']
        for scale in SCALES:
            prefix = f'scale_{int(scale * 100):03d}_'
            if r['new_session'] or scale not in memory:
                memory[scale] = {'direction': 'UNKNOWN', 'identity': None, 'origin': None, 'origin_time': None, 'extreme': None, 'extreme_time': None, 'high': price, 'high_time': now, 'low': price, 'low_time': now, 'recognized_at': None}
            m = memory[scale]
            old = m['direction']
            new = old
            origin = None
            origin_time = None
            if old == 'UNKNOWN':
                if price > m['high']:
                    m['high'] = price
                    m['high_time'] = now
                if price < m['low']:
                    m['low'] = price
                    m['low_time'] = now
                rise = 100 * (price / m['low'] - 1)
                fall = 100 * (1 - price / m['high'])
                if rise >= scale:
                    new = 'LONG'
                    origin = m['low']
                    origin_time = m['low_time']
                elif fall >= scale:
                    new = 'SHORT'
                    origin = m['high']
                    origin_time = m['high_time']
            elif old == 'LONG':
                if price > m['extreme']:
                    m['extreme'] = price
                    m['extreme_time'] = now
                fall = 100 * (1 - price / m['extreme'])
                if fall >= scale:
                    new = 'SHORT'
                    origin = m['extreme']
                    origin_time = m['extreme_time']
            elif old == 'SHORT':
                if price < m['extreme']:
                    m['extreme'] = price
                    m['extreme_time'] = now
                rise = 100 * (price / m['extreme'] - 1)
                if rise >= scale:
                    new = 'LONG'
                    origin = m['extreme']
                    origin_time = m['extreme_time']
            changed = new != old
            if changed:
                previous_identity = m['identity']
                serial[scale] += 1
                identity = f'{int(scale * 100):03d}-{serial[scale]:05d}'
                m.update({'direction': new, 'identity': identity, 'origin': origin, 'origin_time': origin_time, 'extreme': price, 'extreme_time': now, 'recognized_at': now})
                events.append({'scale_pct': scale, 'session': r['session'], 'previous_direction': old, 'direction': new, 'previous_identity': previous_identity, 'identity': identity, 'origin_price': origin, 'origin_time': origin_time, 'recognition_price': price, 'recognition_time': now, 'recognition_index': r['candle_index']})
            opposing = None
            if new == 'LONG':
                opposing = 100 * (1 - price / m['extreme'])
            elif new == 'SHORT':
                opposing = 100 * (price / m['extreme'] - 1)
            for field in ('direction', 'identity', 'origin', 'origin_time', 'extreme', 'extreme_time', 'recognized_at'):
                out[prefix + field] = m[field]
            out[prefix + 'changed'] = changed
            out[prefix + 'opposing_pct'] = opposing
        out['major_trajectory'] = 'UNKNOWN'
        out['trajectory_id'] = None
        observations.append(out)

def _damage():
    observations = []
    episodes = []
    active = None
    serial = 0
    previous = None

    def finish(outcome, now):
        nonlocal active
        record = dict(active)
        record['outcome'] = outcome
        record['resolution_time'] = now
        episodes.append(record)
        active = None
    emitted = 0
    while True:
        assert len(observations) <= 1
        packet = (observations.pop() if observations else None, episodes[emitted:], dict(active) if active is not None else None)
        emitted = len(episodes)
        r = (yield packet)
        out = dict(r)
        now = r['available_time']
        price = r['close']
        state = 'INACTIVE'
        snapshot = None
        if r['new_session']:
            if active is not None:
                finish('UNRESOLVED', previous['available_time'])
            previous = None
        if active is not None:
            active['observations'] += 1
            active['lowest_close'] = min(active['lowest_close'], price)
            active['highest_close'] = max(active['highest_close'], price)
            active['max_middle_drawdown'] = max(active['max_middle_drawdown'], r['scale_050_opposing_pct']) if r['scale_050_direction'] == 'LONG' else active['max_middle_drawdown']
            recovered = r['scale_025_direction'] == 'LONG'
            escalated = r['scale_050_direction'] == 'SHORT'
            if recovered and escalated:
                state = 'SIMULTANEOUS'
            elif recovered:
                state = 'LOCAL_RECOVERY'
            elif escalated:
                state = 'BROADER_ESCALATION'
            else:
                state = 'DETERIORATING'
            snapshot = dict(active)
            if state != 'DETERIORATING':
                finish(state, now)
        elif previous is not None and previous['scale_025_direction'] == 'LONG' and (r['scale_025_direction'] == 'SHORT') and (r['scale_050_direction'] == 'LONG') and (r['scale_100_direction'] == 'LONG'):
            serial += 1
            active = {'episode_id': serial, 'session': r['session'], 'start_time': now, 'start_price': price, 'middle_identity': r['scale_050_identity'], 'broad_identity': r['scale_100_identity'], 'lowest_close': price, 'highest_close': price, 'initial_middle_drawdown': r['scale_050_opposing_pct'], 'max_middle_drawdown': r['scale_050_opposing_pct'], 'observations': 1}
            state = 'WARNING_STARTED'
            snapshot = dict(active)
        out['deterioration_state'] = state
        out['deterioration_episode_id'] = snapshot['episode_id'] if snapshot else None
        out['deterioration_memory'] = snapshot
        observations.append(out)
        previous = r

def verify_sources():

    root = Path(__file__).resolve().parent

    for name,pin in SOURCE_PINS.items():

        actual = hashlib.sha256(
            (root/name).read_bytes()
        ).hexdigest()

        if actual != pin:

            raise RuntimeError(
                "Structural source mismatch: "+name
            )

    return True


class StreamingStructuralMemory:

    def __init__(self):

        verify_sources()

        self.processed = 0

        self.stage_steps = 0

        self.last_candle_time = None

        self.failed = False

        self._stages = [
            _continuous(),
            _legs(),
            _references(),
            _hierarchy(),
            _damage()
        ]

        for stage in self._stages:

            assert next(stage) == (
                None,[],None
            )


    def validate(self,candle):

        stamp = incremental.timestamp(
            market.iso(candle["timestamp"])
        )

        minute = stamp.hour*60+stamp.minute

        if not 570 <= minute < 960:

            raise ValueError(
                "Outside regular session"
            )

        if self.last_candle_time is None:

            if minute != 570:

                raise ValueError(
                    "Missing source opening"
                )

        else:

            previous = incremental.timestamp(
                self.last_candle_time
            )

            if stamp <= previous:

                raise ValueError(
                    "Duplicate or out-of-order candle"
                )

            if stamp.date() == previous.date():

                if stamp-previous != STEP:

                    raise ValueError(
                        "Missing session candle"
                    )

            else:

                if previous.strftime("%H:%M") != "15:55":

                    raise ValueError(
                        "Previous session incomplete"
                    )

                if minute != 570:

                    raise ValueError(
                        "Missing session opening"
                    )

        values = {
            key:incremental.price(candle[key])

            for key in (
                "open","high","low","close"
            )
        }

        if (
            values["high"] < max(
                values["open"],values["close"]
            )

            or values["low"] > min(
                values["open"],values["close"]
            )

            or values["low"] > values["high"]
        ):

            raise ValueError("Invalid OHLC geometry")

        if isinstance(candle["volume"],bool):

            raise ValueError("Invalid volume")

        volume = float(candle["volume"])

        if not math.isfinite(volume) or volume < 0:

            raise ValueError("Invalid volume")

        return {
            "timestamp":stamp.isoformat(),
            **values,
            "volume":volume
        }


    def on_completed_candle(self,candle):

        if self.failed:

            raise RuntimeError(
                "Structural stream requires recovery"
            )

        candidate = self.validate(candle)

        try:

            base,_,_ = self._stages[0].send(
                candidate
            )

            legs,_,_ = self._stages[1].send(
                base
            )

            local,references,_ = self._stages[2].send(
                legs
            )

            hierarchy,events,_ = self._stages[3].send(
                local
            )

            row,resolved,pending = self._stages[4].send(
                hierarchy
            )

            assert row["candle_index"] == self.processed

            assert row["candle_time"] == (
                candidate["timestamp"]
            )

            result = deepcopy({
                "market_observation":row,

                "new_references":references,

                "new_hierarchy_events":events,

                "resolved_deteriorations":resolved,

                "pending_deterioration":pending
            })

        except BaseException:

            self.failed = True

            raise

        self.processed += 1

        self.stage_steps += 5

        self.last_candle_time = (
            candidate["timestamp"]
        )

        return result


    def summary(self):

        return {
            "version":VERSION,

            "mode":MODE,

            "processed_candles":self.processed,

            "structural_stage_steps":
                self.stage_steps,

            "last_candle_time":
                self.last_candle_time,

            "failed":self.failed
        }


def self_test():

    candles = []

    for day,origin in (
        ("2026-06-08",100.0),
        ("2026-06-09",97.0)
    ):

        start = datetime.fromisoformat(
            day+"T09:30:00"
        )

        for j in range(78):

            stamp = start+STEP*j

            close = origin+(
                (j%12) if j%24<12
                else 12-(j%12)
            )*0.3

            candles.append({
                "timestamp":stamp.isoformat(),

                "open":close,

                "high":close+0.1,

                "low":close-0.1,

                "close":close,

                "volume":1000
            })

    reference = market.observe_market(
        candles
    )

    stream = StreamingStructuralMemory()

    actual = []

    for candle in candles:

        event = stream.on_completed_candle(
            candle
        )

        actual.append(
            event["market_observation"]
        )

    assert actual == reference

    assert stream.processed == 156

    assert stream.stage_steps == 780

    assert actual[78][
        "overnight_gap_pct"
    ] is not None

    print("Synthetic structural streaming parity: PASS")

    before = stream.summary()

    def rejected(candle):

        try:

            stream.on_completed_candle(
                candle
            )

        except ValueError:

            pass

        else:

            raise AssertionError(
                "Invalid candle accepted"
            )

        assert stream.summary() == before

    rejected(candles[-1])

    invalid = dict(candles[0])

    invalid["timestamp"] = (
        "2026-06-10T09:35:00"
    )

    rejected(invalid)

    invalid["timestamp"] = (
        "2026-06-10T09:30:00"
    )

    invalid["high"] = 1.0

    rejected(invalid)

    protected = dict(candles[0])

    protected["timestamp"] = (
        "2026-11-30T09:30:00"
    )

    rejected(protected)

    print("Invalid event rejection: PASS")

    print("Protected prospective cutoff: PASS")

    print("Streaming self-test: PASS")

    return True
