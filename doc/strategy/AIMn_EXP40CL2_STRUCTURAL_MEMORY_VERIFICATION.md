# AIMn EXP40CL2 - Structural Memory Verification

## Research objective

Develop causal structural memory as a foundation for
major LONG-to-SHORT trajectory recognition.

Research only. No production changes, trading signals,
AI training, or adopted trading thresholds.

## Dependencies and fingerprints

CL1 engine:
aimn_exp40cl1_continuous_market_memory.py

SHA256:
893b6dc85eda8a7d498cc2b6dc3af5d567d0329c8c26158833a54ca2a2108f81

CL2 engine:
aimn_exp40cl2_structural_memory.py

SHA256:
5264d0e8b216b2cfb278e6aa47018f5c646c521c0d17aa81d6dcc3aecc84530e

Historical source:
NVDA 5-minute candles, June 4 through August 28, 2026.
4680 observations across 60 sessions.

## Preliminary research: STEP 740D.5-D.12

Consecutive directional candles alone do not establish
major trajectory identity.

Local opposing-leg erasure is common in both directions.

After two downward candles, 58.1 percent of developing
legs erased the preceding upward leg in the initial audit.

Exact-price comparison corrected several boundary cases.

Erased preceding legs were substantially smaller than
non-erased preceding legs.

Relative velocity and erasure are mathematically related.
They are not independent predictive evidence.

### First downward erasure persistence

563 first downward erasure events.

Horizon | Eligible | Downward continuation | Median
5 minutes | 553 | 51.0% | +0.0048%
15 minutes | 533 | 48.2% | -0.0073%
30 minutes | 506 | 46.8% | -0.0252%

Returns are descriptive SHORT-direction price changes,
before commissions and execution costs.

### Session-origin context

196 events above session-origin close.
367 events below session-origin close.

At 30 minutes, downward continuation was:
Above origin: 41.6 percent.
Below origin: 49.5 percent.

Session-origin context did not demonstrate convincing
standalone downward persistence.

### First-candle timing-controlled comparison

ERASED: 368 events.
NOT_ERASED: 762 events.

Horizon | ERASED | NOT_ERASED
5 minutes | 49.6% | 47.4%
15 minutes | 47.2% | 46.6%
30 minutes | 45.6% | 48.8%

Local erasure did not demonstrate a convincing standalone
advantage for persistent downward movement.

This comparison controls observation timing but does not
fully match prior magnitude, session time or context.

## CL2 implementation

Preserve two completed local directional legs, A and B,
and the currently developing leg C.

Retain direction, start and end prices, duration,
magnitude, percentage magnitude, velocity and timestamps.

Measure recovery of B, C-to-A magnitude ratio,
C-to-B velocity ratio and reclaim or breach of A extreme.

Use completed candle observations only.

Session boundaries reset active local memory.
Flat candles interrupt local leg sequences.

Major trajectory remains UNKNOWN.
Trajectory identity remains unset.

## Historical observation results

Total observations: 4680.
Three-leg observations: 4205.
Insufficient history: 373.
Session resets: 60.
Flat interruptions: 42.

UP-DOWN-UP observations: 2103.
DOWN-UP-DOWN observations: 2102.

New UP-DOWN-UP sequences: 1077.
New DOWN-UP-DOWN sequences: 1084.

These are local structural observations, not independent
major trend transitions.

## Verification completed

Engine syntax: PASS.
Historical count parity: PASS.
Selected causal prefix checks: 17 PASS.
Independent leg geometry checks: 12615 PASS.
Independent structural relationship checks: 4205 PASS.
Synthetic structural cases: 8 PASS.

Synthetic cases included partial recovery, exact recovery,
extreme breach in both directions, flat interruption
and multi-candle accumulation.

Serialized observations: 4680.
Fields per observation: 69.
Individual serialized values verified: 322920.
Serialized replay parity: PASS.

Additional CL1 serialized parity verification in STEP 740D.4:
145080 individual values verified successfully.

## Saved research results

kiss/results/exp40cl2_structural_memory/observations.csv
kiss/results/exp40cl2_structural_memory/summary.json

Observations CSV SHA256:
1d04666abf8cd62a1d9393a50895617f570d5a8c4228ed9ed04262945a3b52c8

## Limitations

Historical data has already been exposed to research.
No independent predictive validation has been performed.

Source timezone and feed provenance remain unverified.

Local legs use closing prices, not confirmed major swings.
Velocity is measured in price units per candle.

Flat interruption and session reset are provisional
research design choices.

Local erasure and A-extreme reclaim are equivalent
fields in this implementation.

Selected prefix checks are not exhaustive.
Independent numerical reconstruction covered complete
three-leg observations, not all incomplete histories.

The saved results writer is not atomic.
A failed write may leave a partial output directory.

No validated major trajectory identity exists yet.
No predictive reliability or profitability is established.

## Next research stage

EXP40CL3 - Major Trajectory Recognition.

Develop persistent major trajectory identity, distinguish
local Noise V from genuine deterioration, preserve
recovery history and recognize direct reversals.

Do not adopt thresholds from CL2 descriptive results alone.

Protect the AM3/AP and DUU prospective validation cohorts.
No interim scoring, optimization or AI training.
