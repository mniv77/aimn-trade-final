# AIMn / KISS — EXP40CK Frozen DUU Validation Protocol

Freeze date: December 2, 2026
Status: HISTORICAL PARITY PASS
Prospective validation: NOT RUN
Research only — no production authorization.

## 1. Objective

Investigate earlier recognition of SHORT-to-LONG
reversal after a favorable declining-close trajectory.

Distinguish temporary Noise V from genuine reversal.
Protect accumulated profit without indiscriminate
early termination of a favorable SHORT trajectory.

## 2. Frozen engine

File:
aimn_exp40ck_duu_trajectory_validation.py

SHA256:
6e34548e0924483b1b18acfc27bdaee1427ca642988bcf181c920d2490439f68

This is a reconstructed implementation, not the
original executable used in STEPS 725-726.

Historical source fingerprints and numerical parity
checks are embedded in the engine.

## 3. Candidate population

Symbol: NVDA
Direction: SHORT
Research resolution: one-minute IEX OHLC
Session timezone: America/New_York
Required opening window: 09:30 through 10:00

Signal indices: 4 through 24 inclusive.
Signal candle must be strict DDD.
Previous candle must not be DDD.
Close at i-1 must exceed close at i-4.

Entry: next candle open.
Observe five completed post-entry candles.
Fallback: sixth post-signal candle open.

HLC letters compare high, low and close individually
against the immediately preceding candle.

U means strictly higher.
D means strictly lower.
= means equal.

## 4. Execution and commission

Round-trip commission: 0.20 percentage points.

Net SHORT return:
100 * (1 - exit_price / entry_price) - 0.20

Coverage requires strictly positive completed-close
net return and remains latched thereafter.

Execute recognized exits at the next candle open.
No additional slippage in the primary comparison.

## 5. Frozen comparator

UUU benchmark:

First full UUU after latched commission coverage.
Exit at next candle open.
Otherwise use the frozen fallback.

UUU is a research comparator, not a validated
production trading rule.

## 6. Frozen DUU-3 hypothesis

Identify the first opposing HLC warning after
latched commission coverage.

An opposing warning contains at least one U.

The warning qualifies only when:

- Its HLC pattern is exactly DUU.
- Exactly three consecutive declining closes
  immediately precede the warning.
- The streak is restricted to post-entry candles.
- The first comparison is against the signal candle.

Three declining closes do not require three DDD
candles. UDD can contribute a declining close.

If qualified, exit at the next candle open.
Otherwise retain the UUU benchmark outcome.

Do not search for a later DUU after a nonqualifying
first opposing warning.

No threshold selection or parameter optimization.

## 7. Historical reproduction

71 historical sessions.
157 candidates: BQ 130, BK 27.

Summed candidate net returns:

BASE:       -28.659516
UUU:        -27.827398
HLC:        -27.611098
SELECTIVE:  -26.921328

Selective improvement: +0.906070 pp.

DUU subgroup results:

Streak 1: 5 cases, -0.803538 pp.
Streak 2: 5 cases, -0.952834 pp.
Streak 3: 4 cases, +0.906070 pp.

Historical DUU-3 signal and warning times:

2026-06-10 09:50 -> 09:54
2026-08-05 09:42 -> 09:46
2026-08-24 09:48 -> 09:52
2026-10-09 09:42 -> 09:46

All four improved versus UUU.

Earlier transient reconstruction reported +0.906072.
Permanent engine reproduced +0.906070.
Cause of the transient difference is unverified.
Numerical parity tolerance: 0.000005 pp.

## 8. Prospective validation cohort

Start: January 4, 2027
End: February 1, 2027, inclusive.

Expected sessions:

January 4-8
January 11-15
January 19-22
January 25-29
February 1

Total: 20 expected exchange sessions.
January 18 excluded for MLK Day.

Use raw one-minute NVDA IEX OHLC data.
Verify provenance, timestamps and opening integrity.

No interim scoring.
No interim outcome inspection for this hypothesis.
No extension based on observed results.
No replacement of unfavorable sessions.
No optimization using prospective observations.

Record missing or invalid sessions explicitly.
Do not silently discard or replace them.

Keep AM3/AP prospective validation separate
and unchanged.

## 9. Final evaluation requirements

Report every candidate and every qualifying case.

Report:

- Expected and available session counts.
- Missing or invalid data.
- Total candidate population.
- Qualified DUU-3 population.
- UUU and selective net returns.
- Paired improvement for every candidate.
- Improved, worsened and unchanged cases.
- Positive and nonpositive exit outcomes.
- Session-level results and candidate overlap.
- Largest individual contribution.
- Sensitivity excluding the largest contributor.
- Additional execution-cost sensitivity.

Primary endpoint:
Summed paired selective-minus-UUU net return.

Positive improvement is not sufficient by itself
to establish reliability or authorize promotion.

Zero qualifying cases means insufficient evidence.
A small qualifying population remains inconclusive.

## 10. Research limitations

Historical DUU-3 was retrospectively discovered.
Four historical cases cannot establish reliability.

Candidate positions may overlap.
Summed candidate returns are not portfolio returns.
The historical candidate population remains negative.

This diagnostic does not reproduce full position
management, stop-loss or RSI rescue enforcement.

No live profitability claim is authorized.

## 11. Authorization boundaries

No production strategy changes.
No AI training.
No broker orders.
No threshold optimization.
No promotion based solely on historical results.

The prospective evaluator must verify the frozen
engine fingerprint and enforce the cohort dates
and post-cohort execution restriction.

Evaluator implementation and GitHub preservation
remain pending at the time of this document.

END OF FROZEN PROTOCOL
