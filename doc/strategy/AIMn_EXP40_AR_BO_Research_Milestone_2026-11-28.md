# AIMn / KISS research milestone — EXP40AR through EXP40BO

**Checkpoint date:** November 28, 2026 (Pacific time; some PAW logs extend into November 29 UTC).
**Status:** Historical discovery only. No production changes or orders. Results below are from the research execution logs, not independent verification of the server files.

## 1. Objective and frozen boundaries

NVDA 5-minute SHORT remains the primary research target. Recognize genuine LONG-to-SHORT transitions near their beginning, recognize reverse transitions early, preserve protective stops and RSI rescue, and distinguish local Noise V from meaningful trend reversals. One-minute monitoring is experimental, not a replacement for the five-minute strategy. Complete Alpaca research before Gemini. AA1, AA4, AM3, AP, BK2, BN and BO1 remain frozen research references. AM3/AP independent forward validation is separate; do not use its future cohort to tune these experiments.

## 2. Human judgment and structural persistence (AR–AU)

AR audited the corrected UTC NVDA human research session: 916 judgments, 3 excluded, 913 eligible (900 WAIT, 6 REJECT, 4 ENTER, 3 EXIT). All 916 candle matches verified. Eleven AM3 signals: one agreement near human entry 305, five following human WAIT while flat, five while already SHORT. WAIT is not a proven negative label; manual positions spanning sessions are not directly comparable with automated intraday P&L. Private judgment records stay outside GitHub.

AS examined unmatched human entries 445, 1705 and 3205: delayed structural confirmation, descending continuation, and an opening-gap reversal respectively. AT tested extending the AJ1 warning lifetime. Frozen AM3 baseline 17 trades, 11 winners, 6 losers, +0.946169% aggregate net. AT1 two-candle persistence: 23 trades, -0.371214%; AT2 three-candle: 24, -1.020094%; AT3 structural hesitation: 19, +0.729204%. No adoption. AU studied warning geometry and relative V-leg features; no stable discriminator across periods. Do not infer a validated threshold from these observations.

## 3. Opening-session research (AV–BA)

AV investigated positive opening gap plus bearish first five-minute candle, with entry at 09:35 NY and fixed first-30-minute close exit. 30 trades, 18 winners, 12 losers, -0.056574% aggregate net using entry-denominator returns and 0.20% round-trip fee. AW retained these entries with existing AA protective exits: 30 trades, 12 winners, 18 losers, -0.105023% inverse-price aggregate net (-0.255380% entry-denominator). November 23 illustrates the value of stop protection against a rapid adverse reversal. AX examined four profit givebacks and fourteen losers without completed-close commission coverage. AY examined opening magnitude, gap retracement and closing location; no stable rule. Fresh download reproduced November 20/23 data from the same IEX provider; this is not independent cross-provider verification. AZ required second five-minute structural confirmation and entered 09:40: 17 trades, 6 winners, 11 losers, -0.550512% entry-denominator net. Paired entry delay effect -5.367598 percentage points. BA examined prior-session last-30-minute context; no reliable discriminator established.

## 4. Matched one-minute data and opening recognition (BB–BH)

BB collected 300 one-minute candles for 30 original opening candidates. All 11 Sep–Oct/November candidates matched both original five-minute OHLC bars; all 19 June–August candidates failed that comparison. Do not mix those unmatched feeds. BC explored directional counts, acceleration, peak/trough timing and last-minute body concentration across the 11 matched cases; no consistent rule.

BD expanded to all 51 reference sessions (43 Sep–Oct, 8 November), 510 one-minute candles (09:30–09:39 NY), all reconstructed OHLC and volumes matched. Previous close available for 49 sessions; first session of each file excluded from gap classification. BE audit: original candidates 11, subsequent structural confirmation 7, terminal fee coverage 5, favorable excursion fee coverage 9; other sessions 38, corresponding counts 8, 7, 27. Two sessions with unknown prior close classified separately. These are retrospective proxies, not executed trades. BF gap/body classification: positive gap bearish 5/11 terminal fee coverage; positive gap bullish 4/16; negative gap bearish 2/17; negative gap bullish 1/5. October 21 illustrates a hidden intrabar reversal within a slightly bullish five-minute candle, not a validated signal. BG/BH examined chronological profit and reversal development: eight original candidates reached fee coverage at a completed minute close; three lost it by the fifth minute. Excursion magnitude alone cannot establish executable profit.

## 5. Early profit protection (BI–BK)

BI five-minute diagnostic, 11 original matched candidates, entry-denominator returns, 0.20% fee. BI0 minute trailing baseline -0.904704%, BI1 first higher close after prior fee coverage -0.351077%, BI2 resting fee-recovery stop -0.179336%. BI2 converted four losses to theoretical break-even and left seven cases unchanged. Window-end marks are not guaranteed executions; no full AW parity, RSI or later exits in BI. BJ uniform cost sensitivity: all variants negative; equal trade counts preserve ranking mechanically.

BK collected full regular-session IEX minutes for 11 matched candidate dates: 4,288 of 4,290 expected minutes; 856/858 complete OHLC and volume reconstructions; all 11 prior BD opening windows match. Missing September 11 12:57 and October 9 13:10 NY. Full-session parity FALSE. All 11 opening hours complete (660 minutes). All replay positions completed without encountering missing minutes; missing data while held aborts. No fabricated bars. BK0 exact AW parity on 8 Sep–Oct and 3 November trades. BK1 updates resting trailing protection after completed one-minute bars; BK2 adds commission-recovery stop activated only after a completed profitable minute. Five-minute trend/RSI/structural exits retained, fixed stop 1.50%, trailing 0.50%, fee 0.20%, inverse-price returns. No current-minute low ratchet; adverse opening gaps use opening price.

| Variant | Trades | Winners | Losers | Flat | Aggregate net % |
|---|---:|---:|---:|---:|---:|
| BK0 | 11 | 4 | 7 | 0 | -1.543690 |
| BK1 | 11 | 3 | 8 | 0 | -0.946772 |
| BK2 | 11 | 2 | 4 | 5 | -0.581502 |

BK2 vs BK0 improved 5, unchanged 4, deteriorated 2. Three original losses converted to break-even; two original winners sacrificed. October 28 BK0/BK1 +0.534551%, BK2 zero. November 23 improvement came from minute trailing monitoring, not fee recovery. BK2 is unvalidated and negative overall. Break-even is before incremental slippage/spread.

## 6. Noise V and fresh re-entry (BL–BO)

BL/BM examined all five BK2 fee-recovery exits. Prior trough breakdown alone insufficient: only October 28 among four subsequent breakdown cases offered immediate five-minute favorable excursion exceeding another fee. October 19 never broke its prior trough. Treat a new entry independently rather than trying to recover a previous trade.

BN requires two consecutive rising highs and closes following the exit candle, then one (BN1) or two (BN2) consecutive lower highs, lows and closes. Failed sequences reset; one additional entry maximum, next-minute open, entry before 10:30 NY, independent fee and BK2 stops. Partial first five-minute bar excluded from position-specific best-close/structural warnings, while completed market-state, V and RSI exits evaluated. Exact BK2 baseline parity verified. BN1 additional four trades +0.140129%; BN2 additional four -0.440517%. October 28 BN1 entered 10:06, missing earlier 09:41 opportunity.

BO changes only the recognition starting reference: include the protective exit candle once completed, not as evidence of intrabar order or held-position excursion. Exact BN trade and recognition parity passed. BO1 recognized October 28 reversal at 09:40 and entered 09:41 at 219.26, exited 09:55 at 217.82 V_PROFIT, +0.461096% net. BO2 entered 09:42 and exited break-even. All BO1 improvement over BN1 comes from this single case. November 17 BO1 +0.143389%; September 11 zero; October 9 -0.003260%; October 19 no signal. BO1 additional four trades +0.601225%.

| Variant | Trades | Winners | Losers | Flat | Aggregate net % |
|---|---:|---:|---:|---:|---:|
| BN0 | 11 | 2 | 4 | 5 | -0.581502 |
| BN1 | 15 | 3 | 5 | 7 | -0.441373 |
| BN2 | 15 | 2 | 5 | 8 | -1.022019 |
| BO1 | 15 | 4 | 5 | 6 | +0.019723 |
| BO2 | 15 | 2 | 5 | 8 | -1.022019 |

BP incremental round-trip cost sensitivity for BO1: 0.02% => -0.280277%; 0.05% => -0.730277%; 0.10% => -1.480277%. BO1 is not independently validated and marginal historical profit is not robust. All aggregate percentages are sums of individual trade returns, not compounded portfolio performance. Freeze BO1 rather than optimize the same five cases.

## 7. Recorded SHA-256 fingerprints

- BK replay: `f65290ac150860005dcd6e42803d142b1d0cac106a128cec3d61759299993c52`
- BN replay: `ab55ff4c391fd33ebec41419201996bd8a66d6955424bd5dc6f05bd23caa5dca`
- BO replay: `7f5c34ed3e1c728427872e87fda6090a5dafc91bb517effb63d4a8b3a2b45d92`
- BO summary: `46c20f78ffae5e9a2a556eee2347501a5d998c6f4410624c43efd85ef29fd0f2`
- BD minute data: `3eb53dcb4378680bbaa6ac01643520105e7c373c4b202d93f1e2a37c80c62c3b`
- BK full-session minute data: `017c56d84b0901afec0705e4939f59f338dcd09c65630f61e76d293ce27d5666`

## 8. Preservation and next steps

Intended Git checkpoint: 12 new root research Python scripts (AR, AT, AW, AZ, BB, BD, BE, BI, BK downloader, BK replay, BN, BO); eight summaries (AT, AW, AZ, BE, BI, BK, BN, BO); this report. All 12 compiled successfully on PAW. Eight summary files untracked and not ignored. Review staged content for sensitive data before committing; do not stage unrelated changes, credentials, market datasets, detailed private judgment records or private instance files. Private backup should preserve relevant data, CSV results, manifests, scripts and this report. Commit, push and backup remain pending at time of writing.

Next: expand matched-feed research population, retain frozen BK2/BO1 policies, measure both entry and exit effects with realistic execution costs and independent chronological data. Rebuild June–August data separately if needed; do not overwrite original sources. Preserve the AM3/AP forward-validation protocol (20 regular sessions November 30–December 29, no interim tuning). Continue five-minute major transition recognition and eventual cross-symbol validation before any paper/live deployment. No claim of reliable profitability is warranted.
