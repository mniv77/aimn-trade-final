# AIMn EXP40CL
## Continuous Major Trajectory Recognition
Date: 2026-12-03
Status: Research design only

## Objective
Recognize genuine major LONG-to-SHORT transitions
near their origin while distinguishing temporary
V-noise and existing SHORT continuation.

## Discovery population
Source: kiss/visual_research/aimn_nvda_candles.json
SHA256: 020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50
Symbol: NVDA
Timeframe: 5m
Recorded sessions: 60
Candles: 4680
Period: 2026-06-04 through 2026-08-28

## Research stages
CL1: Continuous market memory.
CL2: Deterioration and recovery.
CL3: Major transition recognition.
CL4: Recognition timing and missed transitions.
CL5: Independent prospective validation.

## Causal requirements
Process every candle chronologically.
Use only information available at candle completion.
Record observation and recognition availability times.
Preserve trajectory identity and structural history.
Do not retrospectively relocate recognition events.
Retain unsuccessful warnings and unresolved cases.
Distinguish missing evidence from negative evidence.
Represent insufficient evidence as UNKNOWN.
Keep retrospective outcome labels separate.

## Proposed memory components
Trajectory origin and identity.
Running structural extrema.
Completed swing observations.
Deterioration history.
Recovery attempts and outcomes.
Relative opposing-leg geometry.
State transition history.
Session boundaries and data gaps.

## Unresolved design requirements
Major trajectory establishment criteria.
Local versus major structural distinction.
Session-boundary memory policy.
Independent outcome benchmarks.
Complete observation horizon requirements.
Recognition cancellation and rearming.
Treatment of direct reversals without recovery.

## Restrictions
No numerical thresholds adopted at this stage.
No trading signals or order execution.
No production modifications.
No AI training.
No optimization against prospective cohorts.
AM3/AP and EXP40CK remain protected.
All previously examined historical data remain discovery data.
