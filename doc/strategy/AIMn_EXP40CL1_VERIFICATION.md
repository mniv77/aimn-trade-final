# AIMn EXP40CL1 Verification
Date: 2026-12-03
Status: Observational foundation verified

## Engine
aimn_exp40cl1_continuous_market_memory.py
Lines: 244
SHA256:
893b6dc85eda8a7d498cc2b6dc3af5d567d0329c8c26158833a54ca2a2108f81

## Discovery source
kiss/visual_research/aimn_nvda_candles.json
SHA256:
020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50

## Verification results
Source integrity: PASS
Python compilation: PASS
Selected causal prefix tests: 15/15 PASS
Numerical observation audit: 4680 candles PASS
HLC fingerprint audit: PASS
Directional persistence: PASS
Session reset: PASS
Overnight gap accuracy: PASS
Close change accuracy: PASS
Historical observation replay: PASS

## Historical population
Observations: 4680
Recorded sessions: 60
Intraday fingerprints: 4620
Overnight gaps: 59
UNKNOWN major trajectories: 4680
Trading signals: 0

## Principal fingerprint counts
DDD: 1346
UUU: 1336
DDU: 422
UUD: 390
DUD: 295
DUU: 260
UDU: 206
UDD: 204
Other: 161

These frequencies are descriptive only.
No predictive recognition rule is established.

## Saved artifacts
Directory:
kiss/results/exp40cl1_continuous_market_memory/

observations.csv
Lines: 4681 including header
SHA256:
fdbd7bca341b8e108905b0cf88dd93180711f2057887d16cf32c21dfbae1b2f6

summary.json
SHA256:
4611e4b7dc3f84a581040418e045f1a0853e7a8cc0fd7e6a2cd60d3514288512

## Implementation decisions
Completed candles only.
Availability time is source timestamp plus five minutes.
Active observation memory resets at session boundaries.
Historical observations remain preserved.
Overnight gaps are recorded separately.
Equal extrema retain their earliest occurrence.
No major trajectory threshold is adopted.

## Limitations
Source timezone and feed provenance remain unverified.
Prefix invariance was tested at 15 selected checkpoints.
Saved artifact hashes and line counts were verified.
Full serialized content parity remains untested.
Session extrema are not confirmed structural swings.
Major trajectory identity remains UNKNOWN.
Deterioration and recovery classification are deferred.
Independent transition benchmarks remain unresolved.
No predictive or trading reliability is established.

## Next research stage
EXP40CL2: Deterioration and Recovery.
Investigate structural development, opposing movement,
recovery attempts, failed recovery and direct reversals.
Distinguish local V-noise from major trajectory change.

## Restrictions
Research only.
No production changes.
No orders or trading signals.
No AI training.
AM3/AP and EXP40CK remain protected.
