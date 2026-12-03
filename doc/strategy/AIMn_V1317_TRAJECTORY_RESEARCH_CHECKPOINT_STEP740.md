# AIMn V13.17 — Trajectory Research Checkpoint

Date: 2026-12-03 UTC
Research checkpoint: STEP 740A.55
Archive source: d4c1a92
Status: Historical research only — NOT VALIDATED

## 1. Primary objective

Recognize genuine major LONG-to-SHORT transitions
early enough to improve NVDA SHORT entry timing.

Primary timeframe: 5 minutes.
Supplementary timeframe: 1 minute.

Distinguish genuine trend failure from temporary
deterioration, minor reversals and noise.

## 2. Archive recovery

Ten current V13.17 research scripts were found
to be identical to the V13.16 implementation.

Distinct historical implementations and reports
were recovered for inspection from commit d4c1a92.

No archived engine was restored or executed.

## 3. Historical population

Total trajectory cases: 28.

NVDA: 7
AAPL: 2
MSFT: 3
AMZN: 5
TSLA: 3
SPY: 1
QQQ: 2
GOOGL: 5

Persistent failure cases: 12.
Non-persistent failure cases: 16.

Original data provenance remains unverified.
Historical results have not been independently reproduced.

## 4. Negative persistence

First negative return change:
12 PF / 24 cases = 50%.

Second consecutive negative change:
12 PF / 15 cases = 80%.

Third consecutive negative change:
9 PF / 10 cases = 90%.

These are descriptive associations.
Some cases had already reached persistent failure.
These results do not establish early prediction.

## 5. Recovery and persistent failure

Early PF onset by +30m: 7 cases.
Late PF onset after +30m: 5 cases.

Five early PF cases temporarily cleared PF.
Four subsequently returned to PF.

Later onset cases had shorter remaining
observation windows.

PF clearance is not proof of trend recovery.

## 6. Failed-recovery landmark analysis

Landmark: +30 minutes.

Predictor:
Last RECOVERING state followed by a
DETERIORATING state by +30m.

Outcome:
Observed PF after +30m through +60m.

Exclude cases reaching PF by +30m.

Eligible cases: 21.
Later PF: 5.
No observed later PF: 16.

Failed recovery:
3 PF / 6 cases = 50%.

No failed recovery:
2 PF / 15 cases = 13.33%.

Difference: +36.67 percentage points.

## 7. Direction-controlled results

LONG:
Failed recovery: 2/3 = 66.67%.
Clean: 1/7 = 14.29%.

SHORT:
Failed recovery: 1/3 = 33.33%.
Clean: 1/8 = 12.50%.

Direction refers to the old trajectory,
not an executed trade.

## 8. Direction and state control

Only one of six strata was comparable:

LONG / DETERIORATING at +30m.

Failed recovery: 2/3 = 66.67%.
Clean: 1/5 = 20.00%.

Difference: +46.67 percentage points.
Relative rate: 3.33.

SHORT / DETERIORATING had no clean controls.

## 9. Severity audit

Failed recovery versus clean group averages:

Return: -0.210365% versus -0.135473%.
Adverse ratio: 0.733333 versus 0.520000.
Maximum adverse streak: 3.0 versus 1.8.
MAE: -0.289187% versus -0.281685%.
MFE: +0.321396% versus +0.041168%.

MFE ranges did not overlap.

Failed: +0.100594% to +0.444962%.
Clean: 0% to +0.072666%.

Severity confounding remains unresolved.
MFE is related to the recovery definition.
No independent severity-matched validation exists.

## 10. Symbol sensitivity

Full LONG / DETERIORATING difference:
+46.67 percentage points.

Remove AMZN: +75.00 pp.
Remove GOOGL: +66.67 pp.
Remove NVDA: +25.00 pp.
Remove TSLA: +41.67 pp.

All four comparisons remain positive.

This establishes descriptive sign stability only.
Removing AMZN leaves one failed-recovery case.

## 11. Methodological limitations

Historical population selected using future
official transition assignments.

Predictor timing is restricted at the landmark,
but population selection is retrospective.

Original database query lacks explicit
date, broker and feed restrictions.

Direct LONG-to-SHORT and SHORT-to-LONG
transition detection omits intermediate FLAT paths.

Possible checkpoint timestamp alignment issue.

Maximum adverse streak must not be confused
with the current consecutive adverse streak.

Missing future checkpoints can be classified
as NO_PF instead of UNKNOWN.

Unequal checkpoint intervals affect
persistence interpretation.

Small samples and severity confounding prevent
reliable independent predictive conclusions.

## 12. Knowledge retained for future research

Investigate separately:

A. Current trajectory state.
B. Previous recovery attempts.
C. Failed recovery.
D. Deterioration magnitude.
E. Deterioration persistence.
F. Subsequent major trend transition.

Trajectory history may contain information
beyond current state alone.

This remains a research hypothesis.

## 13. Next research phase

Design a causal population using information
available at each completed candle.

Do not require a future official transition
for candidate inclusion.

Include genuine transitions, temporary failures,
recoveries, noise and false positives.

Require complete observation windows.
Separate UNKNOWN outcomes from negative outcomes.

Verify timestamp alignment and session boundaries.

Separate discovery from independent validation.

Do not derive trading thresholds from these
28 historical cases.

## 14. Protected prospective cohorts

AM3/AP:
2026-11-30 through 2026-12-29.

EXP40CK DUU:
2027-01-04 through 2027-02-01.

No interim scoring, optimization, replacement
or contamination of either cohort.

## 15. Research restrictions

No production engine changes.
No real orders.
No AI training.
No trading-rule promotion.
No historical engine restoration.

Archive recovery is not independent validation.

END OF CHECKPOINT
