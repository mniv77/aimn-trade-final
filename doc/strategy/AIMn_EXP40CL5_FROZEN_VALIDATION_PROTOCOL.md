# AIMn EXP40CL5 — Frozen Independent Validation Protocol

## 1. Research purpose

Independently evaluate the EXP40CL4 major trajectory
recognition and coverage-aware protection hypotheses.

This is research only.

No production deployment, orders, AI training,
or automatic strategy promotion is authorized.

## 2. Historical discovery evidence

Instrument: NVDA.
Timeframe: five minutes.
Discovery period: June 4 through August 28, 2026.
Discovery population: 4680 candles, 60 sessions.

Warning population: 138.
Developing ten-minute landmarks: 116.
Already resolved: 14.
Censored: 8.

DD: 17 cases, 14 broad reversals,
1 peak reclamation, 2 unresolved.

DU: 43 cases, 16 broad reversals,
21 peak reclamations, 6 unresolved.

UD: 29 cases, 7 broad reversals,
19 peak reclamations, 3 unresolved.

UU: 27 cases, 3 broad reversals,
19 peak reclamations, 5 unresolved.

Historical results are discovery evidence,
not independent validation.

## 3. Historical economic reference

P0: 17 cases, 13 winners, 4 losers.
Aggregate net: +1.610973 percentage points.

P1: 17 cases, 10 winners, 7 losers.
Aggregate net: -0.133628 percentage points.

P2: 17 cases, 13 winners, 4 losers.
Aggregate net: +2.064719 percentage points.

P2 minus P0: +0.453746 percentage points.

P2 changed three exits.
Two improved and one worsened.

Removing the June 18 intervention reverses
the historical incremental P2 advantage.

These are summed case returns, not compounded
portfolio returns.

## 4. Prospective cohort

Symbol: NVDA.
Provider: Alpaca.
Feed: IEX.
Adjustment: raw.
Timeframe: 5Min.
Timezone: America/New_York.

Regular session only: 09:30 through 15:55
using candle opening timestamps.

First session: 2027-02-02.
Last session: 2027-03-02.

Exact scheduled session dates:

2027-02-02
2027-02-03
2027-02-04
2027-02-05
2027-02-08
2027-02-09
2027-02-10
2027-02-11
2027-02-12
2027-02-16
2027-02-17
2027-02-18
2027-02-19
2027-02-22
2027-02-23
2027-02-24
2027-02-25
2027-02-26
2027-03-01
2027-03-02

Expected sessions: 20.
Expected candles per session: 78.
Expected total candles: 1560.

February 15 is excluded as a scheduled holiday.

Earliest acquisition and evaluation:
2027-03-03T00:00:00Z.

No replacement dates or automatic cohort extension.

## 5. Protected cohort separation

AM3/AP:
2026-11-30 through 2026-12-29.

EXP40CK:
2027-01-04 through 2027-02-01.

Neither protected cohort may be used for EXP40CL5
threshold selection, calibration or interim scoring.

## 6. Frozen recognition architecture

Preserve the complete existing CL1 through CL4
observation and recognition chain.

Trajectory hierarchy scales:

Local: 0.25 percent.
Middle: 0.50 percent.
Broad: 1.00 percent.

Preserve existing daily session resets,
trajectory identities, close-based geometry,
and directional-change denominators.

Preserve gradual warning recognition.

Preserve rapid warning recognition.

Freeze the broad closing peak at warning recognition.

Preserve the ten-minute landmark consisting
of two additional completed five-minute candles.

Retain all warning statuses:

PENDING
ALREADY_RESOLVED
CENSORED
DEVELOPING

Retain every observed close-direction fingerprint,
including flat-close fingerprints.

DD alone qualifies for the frozen economic replay.

No future outcome may authorize recognition.

## 7. Frozen execution assumptions

Entry recognition requires a completed DD landmark.

Entry execution uses the following same-session
candle opening price.

Missing same-session execution is censored.

Round-trip commission: 0.20 percent.

Short net return:

100 * (1 - exit_price / entry_price) - 0.20

Preserve existing session-close fallback.

No additional stop-loss, RSI rescue,
portfolio filter or entry optimization.

## 8. Frozen P0 policy

P0 is the original DD economic baseline.

Terminate on the first broad SHORT recognition
or strict reclamation of the frozen broad peak.

Broad SHORT has priority if both conditions
occur on the same completed candle.

Execute at the following same-session open,
or use the existing session-close fallback.

Unresolved cases terminate at session close.

## 9. Frozen P1 policy

Use the identical P0 entry.

Preserve the first observed local LONG state
after entry and before baseline termination.

Exit at the following same-session open
when that execution is available.

Otherwise retain the P0 result.

No commission-coverage condition is imposed.

## 10. Frozen P2 policy

Use the identical P0 entry.

Preserve completed-close commission coverage.

Coverage is latched permanently when a completed
close first produces strictly positive net return.

Include the recovery candle in coverage evaluation.

At the first observed local LONG state before
baseline termination, exit early only if coverage
has never occurred.

If covered, preserve the original P0 exit.

Preserve existing terminal-event priority.

Do not search for a later recovery after the
first recovery has been classified.

## 11. Frozen engine fingerprints

aimn_exp40cl4_warning_replay.py

e2a37fb992e2e8da9169d2d8650d025aff27a81bc94b8079b0caf78aca891ee5

aimn_exp40cl4_landmark_replay.py

2c04e599269129622d787f7893c1e9e45b66eed2e2db05179542558bbe83914d

aimn_exp40cl4_economic_replay.py

56e2514b23763e50441b5d61cb52052021f25d65fe0f06e1c7ad3e966f232326

All transitive upstream dependency fingerprints
must also pass verification.

No frozen engine modification is permitted.

Any necessary correction requires explicit
documentation and a separate protocol version.

## 12. Historical software verification

Warning audit:
597 prefix boundaries.
442 pending outcome checks.
40707 completed outcome checks.

Landmark audit:
680 prefix boundaries.
256 pending landmark checks.
46846 completed landmark checks.
4945 DD recognition checks.

Economic audit:
17 execution chronology checks.
17 coverage memory checks.
51 policy return checks.
116 prefix boundaries.
79 pending execution checks.
908 completed execution checks.

End-to-end raw candle reconstruction:
112 prefix boundaries.
271327 observation comparisons.
8386 warning comparisons.
921 entry comparisons.

All reported checks passed.

These checks establish tested software consistency,
not independent predictive performance.

## 13. Historical identity and overlap audit

17 entries.
16 unique sessions.
17 unique broad trajectory identities.
Zero repeated broad identities.
Zero overlapping position pairs under P0/P1/P2.

All seven observed local recovery events
were fresh local SHORT-to-LONG transitions.

Four were already covered.
Three had never covered at recovery.

Historical absence of overlap does not guarantee
future absence of overlap.

## 14. Data integrity requirements

Preserve raw provider responses and metadata.

Verify symbol, feed, timeframe and adjustment.

Verify exact scheduled session membership.

Verify chronological order and unique timestamps.

Verify finite positive OHLC values,
valid OHLC geometry and nonnegative volume.

Verify all expected five-minute timestamps.

Record source and manifest SHA256 fingerprints.

Missing, malformed or incomplete sessions
must be reported without silent substitution.

Incomplete cohort integrity blocks the
designated complete-cohort evaluation.

No replacement or extension is authorized.

## 15. Required final reporting

Report all 20 scheduled sessions.

Report missing or invalid data.

Report all warning types and landmark statuses.

Report all observed fingerprints and outcomes.

Report all DD recognition and execution cases.

Report P0, P1 and P2 case-level returns.

Report winners, losers, breakeven cases,
aggregate net, median net and worst loss.

Report P2 minus P0 paired differences.

Report improved, worsened and unchanged cases.

Report recovery classification and coverage status.

Report repeated trajectory identities,
session concentration and overlapping positions.

Report the largest individual contribution.

Report leave-one-case-out and
leave-one-session-out sensitivity.

Report additional fixed cost deductions of
0.02, 0.05 and 0.10 percentage points per case.

These cost deductions do not recalculate
coverage-dependent exit decisions.

Preserve unsuccessful and unresolved cases.

## 16. Interpretation requirements

Primary economic comparison:
P2 minus P0 on identical executable DD entries.

Also report absolute P0 and P2 aggregate net.

Positive P2 minus P0 alone is insufficient
for strategy promotion.

Positive aggregate net alone is insufficient
for strategy promotion.

Zero qualifying cases is a valid research result.

Small populations, concentrated contributions
and unstable sensitivity results must be disclosed.

No post-hoc threshold selection is authorized.

## 17. Research limitations

Experimental trajectory identities are not
independent ground truth for major market trends.

The broad SHORT terminal event is not a complete
major SHORT-to-LONG exit recognition mechanism.

Historical next-open execution assumes
availability of the recorded opening price.

Session-close execution is a replay assumption.

No independent slippage or liquidity model.

No production stop-loss or RSI rescue.

No portfolio-level capital or exposure model.

Future overlap and repeated identities are possible.

Software causality tests do not establish
market predictability.

## 18. Prospective protection

No interim scoring.
No interim outcome inspection.
No threshold optimization.
No selective session replacement.
No cohort extension.
No AI training.
No production orders.

The protocol must be committed before the
prospective cohort begins.

Downloader, provenance verifier and evaluator
require separate implementation and verification.

No automatic evaluation or promotion authorization
is granted by this document.

END OF EXP40CL5 FROZEN VALIDATION PROTOCOL
