# AIMn EXP40CL4 — Recognition Timing Checkpoint

Date: 2026-12-04
Research phase: STEP 742
Status: Historical discovery completed
Production authorization: NONE

## 1. Research objective

Recognize genuine major LONG-to-SHORT transitions
as early as possible while distinguishing temporary
Noise V from structural trajectory failure.

Preserve causal market memory and investigate
recognition reliability, timing, remaining economic
opportunity and unsuccessful entry protection.

Primary instrument: NVDA.
Timeframe: 5 minutes.
Direction: SHORT.

## 2. Frozen research dependencies

CL1 continuous market memory:
893b6dc85eda8a7d498cc2b6dc3af5d567d0329c8c26158833a54ca2a2108f81

CL2 structural memory:
5264d0e8b216b2cfb278e6aa47018f5c646c521c0d17aa81d6dcc3aecc84530e

CL3 trajectory memory:
ed14e6a5bf55b335740158ef7676ca1631f10e76293466a9331d4fec5512a952

CL3 trajectory hierarchy:
7dcef87bc054181b119b9f6b26200a36718100f3d0d08cd0cdebce84e4561988

CL3 deterioration memory:
8cfe0aa289e6d2de7bcd1328a65c1cce72f4982b255b14a929130daf48ff9708

Discovery candle source:
kiss/visual_research/aimn_nvda_candles.json

Source SHA256:
020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50

All six fingerprints verified in STEP 742C.1.

## 3. Discovery population

4680 completed five-minute candles.
60 sessions.
2026-06-04 through 2026-08-28.

This population is historically exposed.
It is not an independent validation dataset.

Trajectory hierarchy scales:
Local: 0.25 percent.
Middle: 0.50 percent.
Broad: 1.00 percent.

These scales are descriptive research definitions,
not established market truth or production thresholds.

## 4. Broad transition inventory

35 broad LONG-to-SHORT transitions.
31 unique sessions.

June: 10 transitions.
July: 14 transitions.
August: 11 transitions.

Broad peak to recognition delay:
5 through 290 minutes.

Gradual warnings after the eventual broad peak:
27 of 35 transitions.

Four transitions had warnings only before the peak.
Four had no preceding gradual warning.

## 5. Rapid transition recognition

Seven of the eight missed transitions exhibited
simultaneous local and middle SHORT reversal while
the broad trajectory remained LONG.

One exhibited simultaneous reversal at all three scales.

The seven rapid cases provided:
Median advance recognition: 15 minutes.

Rapid dual reversal definition:
Previous state LONG/LONG/LONG.
Current state SHORT/SHORT/LONG.
Adjacent completed candles within the same session.

All historical rapid dual warnings: 21.

Subsequent broad escalation: 8.
Middle recovery: 9.
Unresolved: 4.

Direct triple reversal events: 2.

## 6. Combined recognition coverage

Gradual only: 26.
Rapid only: 7.
Both: 1.
Neither: 1.

Combined coverage: 34 of 35.
Historical coverage: 97.142857 percent.

Original gradual coverage: 77.142857 percent.

Coverage improvement: 20 percentage points.

This is retrospective event coverage, not predictive
accuracy, precision or executable trading performance.

The unmatched transition occurred on 2026-08-27
during the morning session and reversed at all
three scales on the same completed candle.

## 7. Complete warning population

Gradual warnings: 117.
Rapid warnings: 21.
Combined warnings: 138.

Relative to eventual broad reversal:

Gradual:
After eventual peak: 35.
Before eventual peak: 34.
No observed broad reversal: 48.

Rapid:
After eventual peak: 8.
Before eventual peak: 7.
No observed broad reversal: 6.

Warnings may overlap and may refer to the same
underlying broad trajectory.

## 8. Frozen-peak warning lifecycle

At warning recognition, freeze the broad closing peak
known at that completed candle.

Follow subsequent same-session observations.

Terminal outcomes:
BROAD_REVERSAL: broad direction becomes SHORT.
PEAK_RECLAIMED: close strictly exceeds frozen peak.
UNRESOLVED: neither occurs before session end.

Broad reversal receives priority if both conditions
are encountered on the same observation.

Gradual:
Broad reversal 35.
Peak reclaimed 62.
Unresolved 20.

Rapid:
Broad reversal 8.
Peak reclaimed 9.
Unresolved 4.

Combined:
Broad reversal 43.
Peak reclaimed 71.
Unresolved 24.

Only 43 of 138 warnings reached broad reversal
before frozen-peak invalidation.

## 9. Local recovery memory

Local LONG recovery strictly before terminal outcome:

Recovery observed:
Broad reversal 13.
Peak reclaimed 48.
Unresolved 12.
Total 73.

No recovery observed:
Broad reversal 30.
Peak reclaimed 23.
Unresolved 12.
Total 65.

These retrospective comparisons are affected by
different observation durations.

## 10. Fixed ten-minute landmark

Two additional completed candles after warning.

Already resolved: 14.
Censored before landmark: 8.
Still developing: 116.

Among still-developing warnings:

No local recovery:
98 cases.
39 broad reversals.
44 peak reclaimed.
15 unresolved.

Local recovery:
18 cases.
1 broad reversal.
16 peak reclaimed.
1 unresolved.

Subsequent broad reversal rates:
No recovery: 39.795918 percent.
Recovery: 5.555556 percent.

The landmark is descriptive, not a mandatory
waiting period or optimized entry condition.

## 11. Recognition delay cost

Compare next open after initial warning with next
open after the ten-minute landmark.

No-recovery broad reversal cases:
39 executable comparisons.
Median intervening decline: 0.069727 percent.

No-recovery peak-reclaimed cases:
44 executable comparisons.
Median intervening decline: -0.034456 percent.

Recovery peak-reclaimed cases:
16 executable comparisons.
Median intervening decline: -0.273187 percent.

Two comparisons execution-censored.

These measurements describe entry-price movement,
not completed trade profits.

## 12. Recovery strength

Recovery measured relative to the original distance
between frozen broad peak and warning close.

Terminal recovery:
100 * (landmark close - warning close)
    / (frozen peak - warning close).

Maximum recovery includes warning close as zero.

Broad reversal:
40 cases.
Median terminal recovery: -19.006849 percent.
Median maximum recovery: 0.0 percent.
Positive terminal recovery: 13.
Continued deterioration: 27.

Peak reclaimed:
60 cases.
Median terminal recovery: 18.845843 percent.
Median maximum recovery: 35.406550 percent.
Positive terminal recovery: 42.
Continued deterioration: 17.

Unresolved:
16 cases.
Median terminal recovery: 17.681297 percent.
Median maximum recovery: 18.594361 percent.

These are normalized recovery measurements,
not stock-price returns.

## 13. Two-candle trajectory fingerprints

D: declining close.
U: rising close.
F: unchanged close.

Pattern  Cases  Broad  Reclaimed  Unresolved
DD       17     14     1          2
DU       43     16     21         6
UD       29     7      19         3
UU       27     3      19         5

Total: 116.

Subsequent broad reversal rates:

DD: 82.352941 percent.
DU: 37.209302 percent.
UD: 24.137931 percent.
UU: 11.111111 percent.

DD demonstrated the strongest historical association.

UD did not demonstrate strong standalone separation.

DD retains only 14 of the 40 subsequent broad
reversal warnings in the landmark population.

Selectivity must not be confused with coverage.

## 14. DD remaining opportunity

Among the 14 subsequent broad reversal cases:

Median decline at original warning: 0.421890 percent.
Median decline at delayed entry: 0.724332 percent.
Median remaining gross movement: 0.427952 percent.
Movement exceeding 0.20 percent: 13 of 14.
Median time to resolution: 20 minutes.

One peak-reclaimed case:
Remaining gross movement: -0.659457 percent.

Two unresolved cases retained.

These terminal-close measurements are descriptive,
not verified executable exit returns.

## 15. Complete DD economic replay

Entry:
Next candle open after two additional declining
completed closes following the warning.

Both additional candles must remain within session
and precede broad reversal or peak reclamation.

Exit:
Next same-session open after terminal recognition.
Final session close when no subsequent open exists
or the warning remains unresolved.

Gross SHORT return:
100 * (1 - exit_price / entry_price).

Net return:
Gross return minus 0.20 percentage points.

Cases: 17.
Winners: 13.
Losers: 4.
Breakeven: 0.

Aggregate gross: 5.010973 percentage points.
Aggregate net: 1.610973 percentage points.
Median net: 0.193168 percent.
Median MFE: 0.512821 percent.
Median MAE: -0.161321 percent.
Worst net: -0.855140 percent.

Next-open exits: 14.
Session-close exits: 3.

Additional cost sensitivity:
0.02 percent: +1.270973.
0.05 percent: +0.760973.
0.10 percent: -0.089027.

Returns are summed independent case returns,
not compounded or portfolio returns.

## 16. Completed-close commission coverage

All 13 winners achieved positive completed-close net.
None of the four losers achieved it.

Intrabar favorable excursion is not equivalent
to observable completed-close commission coverage.

Four losing cases:

Date        Best close net   Final net
2026-06-18  -0.012954        -0.855140
2026-07-27  -0.027194        -0.031236
2026-07-28  -0.131416        -0.255883
2026-08-25  -0.294413        -0.740515

This is retrospective outcome separation.
It is not evidence of perfect early classification.

## 17. Early SHORT integrity

Active cases at each landmark:

5 minutes:
11 winners, 3 losers.
Median net: -0.168218 versus -0.294413.
Local recovery: 0 versus 0.

10 minutes:
10 winners, 3 losers.
Median net: -0.186124 versus -0.365223.
Local recovery: 0 versus 0.

15 minutes:
7 winners, 3 losers.
Median net: -0.128405 versus -0.327095.
Local recovery: 0 versus 2.

Already-resolved cases excluded at each landmark.

Population changes across landmarks.
No optimized time threshold authorized.

## 18. First local LONG recovery

Winning cases:
Recovery observed: 4.
No recovery: 9.
All four previously covered commission.
Median recovery time: 60 minutes.
Median recovery net: -0.255888 percent.

Losing cases:
Recovery observed: 3.
No recovery: 1.
None covered commission by recovery.
Median recovery time: 15 minutes.
Median recovery net: -0.490320 percent.

Unconditional alternative exit effects:

Winners: -2.198347 percentage points.
Losers: +0.453746 percentage points.

Unconditional recovery exit damages performance.

## 19. Coverage-aware protection policies

P0:
Original DD economic baseline.

P1:
Exit at next same-session open following first
local LONG recovery before baseline termination.

P2:
Same as P1, but only if no completed candle
since entry has achieved positive net return,
including the recovery candle.

Coverage is latched once achieved.

Baseline terminal recognition takes priority.

All policies preserve the same 17 entry cases.

## 20. Policy replay results

Policy  Cases  Wins  Losses  Aggregate net
P0      17     13    4       +1.610973
P1      17     10    7       -0.133628
P2      17     13    4       +2.064719

Worst net:
P0: -0.855140.
P1: -0.570860.
P2: -0.570860.

Changed exits:
P0: 0.
P1: 7.
P2: 3.

P1 effect versus P0: -1.744600.
P2 effect versus P0: +0.453746.

Baseline parity: PASS.
Accounting: PASS.

## 21. P2 modified cases

Date        P0          P2          Effect
2026-06-18  -0.855140   -0.331891   +0.523249
2026-07-28  -0.255883   -0.570860   -0.314977
2026-08-25  -0.740515   -0.495041   +0.245474

Two improved.
One worsened.

All original 13 winners retained.

Negative evidence must remain visible.

## 22. P2 additional cost sensitivity

Extra cost   P0          P2
0.02         +1.270973   +1.724719
0.05         +0.760973   +1.214719
0.10         -0.089027   +0.364719

Fixed additional cost deductions only.

Coverage decisions were not recomputed under
alternative commission assumptions.

## 23. P2 robustness audit

Leave-one-modified-case-out comparisons:

Exclude June 18:
P0: +2.466113.
P2: +2.396610.
Difference: -0.069503.
Incremental advantage disappears.

Exclude July 28:
P0: +1.866856.
P2: +2.635579.
Difference: +0.768723.

Exclude August 25:
P0: +2.351488.
P2: +2.559760.
Difference: +0.208272.

Exclude all three modified cases:
P0: +3.462511.
P2: +3.462511.

The entire P2 improvement depends on three cases.
The improvement is fragile.

Audit based on rounded reported historical results.

## 24. Research classification

Gradual recognition:
Retain as research mechanism.

Rapid recognition:
Retain as research mechanism.

DD uninterrupted deterioration:
Promising historical discovery candidate.

UD failed recovery fingerprint:
Weak standalone evidence.

P1 unconditional recovery exit:
Rejected in this discovery population.

P2 coverage-aware protection:
Promising but fragile historical candidate.

No production promotion.

## 25. Limitations

Historically exposed discovery population.

Broad trajectory reversal is a scale-defined proxy,
not independently established major trend truth.

Small DD population of 17 cases.

Potential overlapping warning and entry episodes.

No single-position portfolio simulation.

No enforced stop-loss or RSI rescue.

No verified execution latency, spread, borrow cost
or additional slippage model.

Session-close fallback is an execution assumption.

Retrospective grouping does not establish prediction.

DD and P2 were selected after discovery inspection.

P2 robustness fails when June 18 is removed.

The hierarchy engine has prefix checks but no
separate exhaustive numerical reconstruction
has been completed for its state transitions.

Research audit results were obtained through
read-only console experiments.

This checkpoint is not a frozen executable
CL4 validation engine.

## 26. Protected prospective research

AM3/AP:
2026-11-30 through 2026-12-29.

EXP40CK DUU:
2027-01-04 through 2027-02-01.

Both cohorts remain protected.

No interim scoring.
No threshold adjustment.
No outcome-driven extension.
No replacement of validation sessions.

CL4 must not consume either protected cohort
without a separately approved validation design.

## 27. Next research phase

Complete checkpoint verification and Git preservation.

Do not continue optimizing the exposed DD sample.

Preserve the distinction between:

Entry recognition.
Entry validation.
Profit protection.
Noise V.
Major trajectory termination.

Before independent CL4 validation, establish
a reproducible causal research engine and
an explicitly approved prospective protocol.

No production authorization.
No AI training authorization.
No live order authorization.

END OF EXP40CL4 RESEARCH CHECKPOINT
