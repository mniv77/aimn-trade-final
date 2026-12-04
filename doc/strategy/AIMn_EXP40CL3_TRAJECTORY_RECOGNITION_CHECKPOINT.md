# AIMn EXP40CL3 - Trajectory Recognition Checkpoint

Date: 2026-12-03
Research milestone: STEP 741
Status: Historical discovery phase completed.
Production authorization: NONE.

## 1. Objective

Recognize genuine major LONG-to-SHORT transitions
early enough to avoid late SHORT entries while
distinguishing temporary Noise V disturbances.

Maintain continuous causal market memory instead
of relying on isolated candle measurements.

## 2. Research population

Symbol: NVDA
Timeframe: 5 minutes
Period: June 4 through August 28, 2026
Sessions: 60
Candles: 4680

Source:
kiss/visual_research/aimn_nvda_candles.json

Source SHA256:
020dd41d6a023f236d5bd62e38b98dc2e141a3761280c69aec7ec1c58f0d8f50

Previously exposed discovery data.
Not independent validation data.

## 3. Verified research engines

aimn_exp40cl3_trajectory_memory.py
SHA256:
ed14e6a5bf55b335740158ef7676ca1631f10e76293466a9331d4fec5512a952

aimn_exp40cl3_trajectory_hierarchy.py
SHA256:
7dcef87bc054181b119b9f6b26200a36718100f3d0d08cd0cdebce84e4561988

aimn_exp40cl3_deterioration_memory.py
SHA256:
8cfe0aa289e6d2de7bcd1328a65c1cce72f4982b255b14a929130daf48ff9708

## 4. Local structural memory

2258 confirmed local structural references:
1130 peaks and 1128 troughs.

Local structural progression:
UP: 1406 candles
DOWN: 1330 candles
MIXED: 1407 candles
UNKNOWN: 537 candles

18 selected causal prefix checks passed.
Independent reconstruction of all 2258 references passed.
17320 historical reference links verified.

Local structure is not a validated major trajectory.

## 5. Experimental trajectory hierarchy

Fixed descriptive directional-change scales:
0.25 percent
0.50 percent
1.00 percent

These scales were not optimized or validated.

Hierarchy event accounting:
0.25 scale: 707 events
0.50 scale: 343 events
1.00 scale: 131 events

Total: 1181 events
Initial establishments: 178
Directional reversals: 1003

18 selected causal prefix checks passed.
Origin and recognition separation passed.
Major identity isolation passed.

Major trajectory remains UNKNOWN.
No validated major trajectory identity assigned.

## 6. Cross-scale deterioration

322 local LONG-to-SHORT reversals.

117 occurred while both broader scales remained LONG.

Persistent deterioration outcomes:
Local recovery: 62
Middle-scale escalation: 50
Unresolved: 5

Median resolution:
Local recovery: 15 minutes
Middle escalation: 10 minutes

Persistent deterioration engine:
438 causal prefix checks passed.
199 pending episode checks passed.
Observation invariance passed.
Completed episode invariance passed.
Episode accounting passed.

## 7. Initial warning discrimination

Historical pairwise separation:
Middle drawdown: 61.55 percent
Broad drawdown: 61.71 percent
Trajectory age: 56.32 percent
Downward velocity: 51.65 percent

No convincing standalone discriminator established.

Drawdown is mechanically related to the
experimental escalation definition.

## 8. Subsequent price outcomes

Reference: next candle open after initial warning.
Fixed round-trip commission: 0.20 percent.
Descriptive measurements, not executable trades.

Median net SHORT returns:

Horizon    Escalation    Recovery
5 min      -0.123118     -0.287334
15 min     -0.089532     -0.357143
30 min     +0.018028     -0.446834

At 30 minutes:
Escalation: 44 complete, 6 censored.
Recovery: 61 complete, 1 censored.

Downward price continuation:
Escalation: 84.1 percent
Recovery: 11.5 percent

Outcome populations are retrospectively defined.
These differences do not establish prediction.

## 9. Additional candle recognition

After five minutes:
Still developing: 83
Middle escalation: 17
Local recovery: 13
Censored: 4

Still-developing population:
Eventual escalation: 33
Eventual recovery: 49
Unresolved: 1

Current middle drawdown pairwise separation:
69.20 percent.

Additional decline separation:
66.79 percent.

Different landmark populations prevent a direct
controlled comparison with initial separation.

## 10. Entry timing cost

83 eligible still-developing episodes.
79 complete common 30-minute endpoints.
4 censored.

Median paired effect of waiting one candle:
Eventual escalation: -0.015152 percent
Eventual recovery: +0.056466 percent

Waiting can sacrifice entry timing.
The comparison excludes rapid resolutions.
No complete trading policy was evaluated.

## 11. Continuation fingerprints

Additional DOWN candle:
19 escalations, 16 recoveries.

Additional UP candle:
14 escalations, 33 recoveries.

Additional FLAT candle:
1 unresolved.

DDD:
16 escalations, 12 recoveries.

One additional candle is insufficient for
reliable Noise V discrimination.

## 12. Two-candle trajectory patterns

After the second additional candle:
Still developing: 63
Local recovery: 10
Middle escalation: 9
Censored: 1

Pattern    Escalation    Recovery
DD         1             0
DU         10            14
UD         7             13
UU         6             12

UD did not establish a meaningful advantage.

Structural recovery failure within 20 UD cases:

Lower closing low: 3 escalation, 6 recovery.
Equal closing low: 0 escalation, 1 recovery.
Higher closing low: 4 escalation, 6 recovery.

Strict lower closing low did not improve
historical recognition.

Do not promote these findings into rules.

## 13. Broad trajectory escalation

Of 50 middle-scale escalations:
25 reached broad SHORT before middle recovery.
19 experienced middle recovery first.
6 remained unresolved.

25 of the original 117 episodes completed
the examined escalation pathway.

This is not a count of every possible broad
reversal in the historical population.

## 14. Recognition delay

Among 25 completed escalation pathways:

Median local-to-middle delay: 10 minutes.
Median middle-to-broad delay: 20 minutes.
Median local-to-broad delay: 40 minutes.

Median decline from broad closing-price peak
already known at initial warning:

Local warning: 0.379475 percent.
Middle confirmation: 0.617062 percent.
Broad confirmation: 1.051058 percent.

Median additional decline from local warning
to broad confirmation: 0.711677 percent.

These are retrospectively selected pathways.
Individual median intervals are not additive.
Price movement is not realized trading profit.

## 15. Research conclusion

Continuous market memory: established.
Local structural memory: established.
Experimental trajectory hierarchy: established.
Persistent deterioration memory: established.

Early major reversal discrimination:
NOT ESTABLISHED.

Broad confirmation can arrive substantially
later than the initial deterioration warning.

Neither local nor middle reversal guarantees
a genuine major transition.

## 16. Limitations

Previously exposed discovery population.
Experimental scales are not validated definitions
of local and major market trends.

Session-local close-based trajectory memory.
No validated overnight trajectory continuity.

No independent major transition benchmark.
No complete false-warning and missed-event audit.
No complete executable portfolio backtest.
No stop-loss or RSI rescue policy evaluation.

Episodes may overlap or share market history.
No independent predictive reliability established.

Prefix verification establishes tested software
invariance, not predictive trading reliability.

Session-end unresolved episodes are finalized
when the next session is observed.
An open input-boundary episode remains pending.

Maximum middle drawdown excludes the candle
on which the middle trajectory changes direction.

## 17. Next phase - EXP40CL4

Investigate recognition timing and missed
major transition opportunities.

Define a separate reference outcome.
Preserve causal feature availability.
Account for every warning and missed event.
Measure false warnings and recognition delays.
Distinguish local disturbances from broader
trajectory failure.

Avoid further threshold optimization on the
same exposed discovery population.

## 18. Protected research boundaries

No production changes.
No trading orders.
No AI training.
No promoted thresholds.
No strategy deployment.

AM3/AP prospective cohort remains protected.
EXP40CK DUU prospective cohort remains protected.

No interim scoring or optimization using
either prospective validation cohort.

END OF EXP40CL3 CHECKPOINT
