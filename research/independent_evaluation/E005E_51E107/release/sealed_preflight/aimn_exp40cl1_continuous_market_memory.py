#!/usr/bin/env python3
"""EXP40CL1: causal market observations only."""

import csv
import json
import hashlib
import math
from pathlib import Path
from datetime import datetime, timedelta, time

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "kiss/visual_research/aimn_nvda_candles.json"
OUT = ROOT / "kiss/results/exp40cl1_continuous_market_memory"

EXPECTED_SHA = (
    "020dd41d6a023f236d5bd62e38b98dc2e"
    "141a3761280c69aec7ec1c58f0d8f50"
)

STEP = timedelta(minutes=5)


def direction(current, previous):
    if current > previous:
        return "U"
    if current < previous:
        return "D"
    return "F"


def load_source():
    raw = SOURCE.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()

    if digest != EXPECTED_SHA:
        raise ValueError("Source hash mismatch")

    rows = json.loads(raw)

    if len(rows) != 4680:
        raise ValueError("Unexpected candle count")

    sessions = {}
    previous = None

    for row in rows:
        stamp = datetime.fromisoformat(row["timestamp"])

        if stamp.tzinfo is not None:
            raise ValueError("Unexpected timezone format")

        if previous is not None and stamp <= previous:
            raise ValueError("Invalid timestamp order")

        previous = stamp

        o, h, l, c, v = (
            float(row[k])
            for k in ("open", "high", "low", "close", "volume")
        )

        if not all(math.isfinite(x) for x in (o, h, l, c, v)):
            raise ValueError("Nonfinite OHLCV")

        if min(o, h, l, c) <= 0 or v < 0:
            raise ValueError("Invalid OHLCV")

        if h < max(o, c) or l > min(o, c) or h < l:
            raise ValueError("Invalid candle geometry")

        sessions.setdefault(stamp.date(), []).append(stamp)

    if len(sessions) != 60:
        raise ValueError("Unexpected session count")

    for day, stamps in sessions.items():
        if len(stamps) != 78:
            raise ValueError(f"Incomplete session: {day}")

        if stamps[0].time() != time(9, 30):
            raise ValueError(f"Unexpected session start: {day}")

        if stamps[-1].time() != time(15, 55):
            raise ValueError(f"Unexpected session end: {day}")

        if any(b - a != STEP for a, b in zip(stamps, stamps[1:])):
            raise ValueError(f"Intraday gap: {day}")

    return rows


def observe(rows):
    observations = []
    previous = None
    session = None

    for i, row in enumerate(rows):
        stamp = datetime.fromisoformat(row["timestamp"])
        available = stamp + STEP
        day = stamp.date()

        o, h, l, c, v = (
            float(row[k])
            for k in ("open", "high", "low", "close", "volume")
        )

        new_session = day != session
        overnight_gap = None

        if new_session:
            if previous is not None:
                overnight_gap = 100 * (o / previous["close"] - 1)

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
            pc = previous["close"]
            delta = c - pc
            cumulative_path += abs(delta)
            close_change_pct = 100 * delta / pc

            fingerprint = (
                direction(h, previous["high"])
                + direction(l, previous["low"])
                + direction(c, pc)
            )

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

        efficiency = (
            (c - origin_close) / cumulative_path
            if cumulative_path > 0 else None
        )

        observations.append(dict(
            candle_index=i,
            session=str(session),
            session_bar=session_bar,
            candle_time=stamp.isoformat(),
            available_time=available.isoformat(),
            new_session=new_session,
            overnight_gap_pct=overnight_gap,
            open=o,
            high=h,
            low=l,
            close=c,
            volume=v,
            session_origin_close=origin_close,
            running_high=running_high,
            running_high_time=high_time,
            running_high_available=high_available,
            running_low=running_low,
            running_low_time=low_time,
            running_low_available=low_available,
            drawdown_from_high_pct=100 * (1 - c / running_high),
            recovery_from_low_pct=100 * (c / running_low - 1),
            session_close_return_pct=100 * (c / origin_close - 1),
            close_change_pct=close_change_pct,
            hlc_fingerprint=fingerprint,
            up_streak=up_streak,
            down_streak=down_streak,
            flat_streak=flat_streak,
            cumulative_close_path=cumulative_path,
            session_directional_efficiency=efficiency,
            major_trajectory="UNKNOWN",
            trajectory_id=None
        ))

        previous = dict(high=h, low=l, close=c)

    return observations


def main():
    if OUT.exists():
        raise FileExistsError(OUT)

    rows = load_source()
    observations = observe(rows)

    if len(observations) != 4680:
        raise ValueError("Observation count mismatch")

    OUT.mkdir(parents=True, exist_ok=False)

    with (OUT / "observations.csv").open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(observations[0])
        )
        writer.writeheader()
        writer.writerows(observations)

    summary = dict(
        experiment="EXP40CL1",
        source_sha256=EXPECTED_SHA,
        observations=len(observations),
        sessions=sum(r["new_session"] for r in observations),
        unknown_trajectory=sum(
            r["major_trajectory"] == "UNKNOWN"
            for r in observations
        ),
        overnight_gaps=sum(
            r["overnight_gap_pct"] is not None
            for r in observations
        ),
        timestamp_policy="Source timestamp plus five minutes",
        session_policy="Reset active observations; preserve audit history",
        research_only=True,
        trading_signals=0
    )

    (OUT / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n"
    )

    print(json.dumps(summary, indent=2))
    print("Saved:", OUT)


if __name__ == "__main__":
    main()
