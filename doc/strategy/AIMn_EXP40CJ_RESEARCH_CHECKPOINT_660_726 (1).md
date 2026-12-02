# AIMn / KISS — EXP40CJ research checkpoint
**December 2, 2026 | STEPS 660–726 | Research only**

## Objective and boundaries
Recognize genuine LONG→SHORT transitions and subsequent SHORT→LONG reversals, distinguishing temporary Noise V from trend termination. NVDA opening-session one-minute trajectory research supports, but does not replace, the primary five-minute strategy. No production changes, training, threshold optimization or real orders authorized.

## Source provenance
Repository: mniv77/aimn-trade-final; branch kiss-transition-detector-v5-6-6-final.
- BQ: `instance/exp40bq_matched_feed_data/full_session_minutes.json`, 60 June–August IEX sessions, 23,399 minutes; SHA256 `438911b3b304a6d5d600a0539f068d27b78e0ca0d7bd6c7944875ad50b51a915`.
- BK: `instance/exp40bk_full_session_data/full_session_minutes.json`, 11 September–November historical sessions, 4,288 minutes; SHA256 `017c56d84b0901afec0705e4939f59f338dcd09c65630f61e76d293ce27d5666`.
- Opening windows 09:30–10:00 passed targeted integrity checks for all 71 sessions. Full-session gaps and mismatches existed outside this window. BK is a later historical comparison, not untouched validation.
- EXP40CJ output: `kiss/results/exp40cj_protected_reentry_replay/{summary.json,trades.csv,recognition.csv}`. Preserve existing files.
- CG engine recovered and verified SHA256 `843a90672a0a775c0c7ea2a6ab0cda49e8779d9bf6a1a78dec0f0b4f898f68bf`; CD engine `cbaca8b38e3fda5bcc0b947d6090604ad94f1c032c0d0613eed47ed825fce739`. CG2 and STEP660 signal parity reported true.

## STEPS 660–687: protected reentry and selected trade audit
CJ0: 13 trades, 6 winners, 7 losers, summed net −1.808282%. CJ1: 16 trades, 7 winners, 9 losers, −2.165845%. Three reentries contributed −0.357563%. June 29 −0.100187%; August 6 +0.149839%; August 25 −0.407215%. Reentry did not improve this discovery cohort.

CG2 protection: 0.20 percentage-point round-trip fee, 1.5% stop, RSI rescue above 80, fixed structural boundary, latched commission coverage followed by UUU, next-open execution, 10:00 fallback. Reentry had its own structural boundary. No additional slippage modeled.

CJ1 outcome categories: 7 winners; 4 reached positive completed-close net but exited losing; 2 insufficient favorable movement; 3 no favorable completed close. Unconditional break-even protection diagnostic worsened summed net by 0.093236 pp (losers saved 0.629752; winners sacrificed 0.722988). Not a sequential replay.

Structural penetration depth (consecutive preceding lows strictly above signal close): depth 0: 2 cases, −0.490550%; depth 1: 4, −1.112657%; depth 2: 7, +0.851485%; depth 3: 3, −1.414124%. Selected sample only. Retracement, body share, recovery, momentum and depth were descriptive; no approved threshold.

## STEPS 688–711: expanded candidate population
BQ inventory: 508 strict DDD candidates across 60 sessions, 293 onset and 215 continuation. Onset means preceding candle was not DDD, not proof of a major transition.

Frozen descriptive candidate universe for subsequent diagnostics: signal indices 4–24 inclusive (09:34–09:54); strict lower high, low and close relative to preceding candle; previous candle not DDD; close at i−1 greater than close at i−4. Entry at i+1 open. Observe five completed candles i+1 through i+5; fallback execution at i+6 open. HLC letters U/D/= compare high, low and close individually with prior candle. Net SHORT return = 100 × (1 − exit price / entry price) − 0.20. Coverage means completed-close net strictly positive; coverage is latched.

130 BQ candidates across 55 sessions; 27 BK candidates across 11 sessions; total 157. Outcome A: fifth close net positive (46 BQ, 7 BK); B: previously positive completed close but fifth close nonpositive (15, 3); C: never positive completed close (69, 17). These are retrospective outcome labels, not decisions. Depth, peak age, candle body/recovery, retracement, trajectory efficiency and momentum ratios did not establish a reliable pre-entry discriminator across populations.

## STEPS 712–718: early trajectory
First completed close favorable relative to entry before fees: 43/53 A, 13/18 B, 30/86 C. First three closes all adverse (AAA): 50 candidates, 48 never covered, two eventually A. Both exceptions recovered at third close (August 19 and 20). Among AAA, 27 deteriorating cases never covered, but exiting at next open did not improve mean return versus fifth close in either cohort. No automatic exit rule.

First two HLC patterns: DDD-DDD 22/25 covered; DDD-MIX 22/32; DDD-UUU 6/16; MIX-DDD 5/8; MIX-MIX 6/23; MIX-UUU 2/24; UUU-DDD 3/9; UUU-MIX 3/11; UUU-UUU 2/9. MIX means neither DDD nor UUU. These are descriptive associations. November 23 unusually large profit reversal warrants sensitivity checks.

## STEPS 719–724: profit protection
UUU benchmark: first full UUU after latched coverage, next-open exit, otherwise sixth open. 26 triggers; 7 positive exits, 19 nonpositive. Improvement over fallback +0.832118 pp, excluding November 23 −0.344719 pp.

STEP720: 5 already nonpositive at preceding close; 18 nonpositive at UUU close (includes those 5); 19 nonpositive at execution. STEP721: 13 had earlier rising-close warning. STEP722: 13 close warnings (4 positive exits, 9 nonpositive), 3 high/low-only warnings (1 positive, 2 nonpositive), 10 no warnings (2 positive, 8 nonpositive).

STEP723 full population comparison (summed candidate returns, not portfolio returns):

| Population | N | BASE | UUU | First opposing HLC | HLC minus UUU |
|---|---:|---:|---:|---:|---:|
| June–August | 130 | −20.443621 | −20.563288 | −21.099418 | −0.536130 |
| September–November | 27 | −8.215895 | −7.264110 | −6.511680 | +0.752430 |
| Combined | 157 | −28.659516 | −27.827398 | −27.611098 | +0.216300 |

HLC triggered 50 times; 19 improved, 14 worsened, 124 unchanged across all candidates. STEP724: November 23 contributed +0.993151 pp to HLC versus UUU; excluding that date, −0.776851 pp. Unconditional HLC protection rejected for promotion.

## STEPS 725–726: trajectory maturity hypothesis
Down-close streak counts consecutive declining closes immediately before first opposing HLC warning, restricted to post-entry candles (first comparison is against signal candle). It is not confirmed major trend duration. Warning may occur on first coverage candle. All 50 warnings retained, including 17 unchanged.

| Streak | N | Improved | Worsened | Unchanged | HLC minus UUU (pp) | Without Nov23 |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 5 | 2 | 2 | 1 | −0.141785 | −0.141785 |
| 1 | 18 | 7 | 8 | 3 | −0.045139 | −1.038290 |
| 2 | 15 | 5 | 3 | 7 | −0.422639 | −0.422639 |
| 3 | 11 | 5 | 1 | 5 | +0.825863 | +0.825863 |
| 4 | 1 | 0 | 0 | 1 | 0 | 0 |

DUU subgroup: streak 1: 5 cases, 1 improved, 4 worsened, −0.803538 pp; streak 2: 5 cases, 1 improved, 2 worsened, 2 unchanged, −0.952834 pp; streak 3: 4 cases, all improved, +0.906070 pp (BQ 3 cases +0.642827; BK 1 case +0.263243). Individual cases June 10 09:50, August 5 09:42, August 24 09:48, October 9 09:42. This is a retrospectively discovered hypothesis, not a validated rule. Four cases cannot establish reliability.

## Research decisions and next gate
- Preserve negative findings: protected reentry, unconditional break-even and unconditional HLC protection are not approved improvements.
- Preserve full UUU as comparison benchmark, not as proven profitable protection.
- Investigate trajectory context rather than isolated patterns; distinguish gradual reversal from abrupt adverse movement without completed-candle warning.
- Before further testing, freeze the candidate definition, hypothesis, comparator, execution assumptions and evaluation protocol. Use genuinely untouched data; report all cases, cohort results, overlap, outlier sensitivity and costs. Do not tune on validation data.
- Keep the existing prospective AM3/AP validation separate and unchanged; no interim scoring or tuning.

## Limitations and preservation status
This checkpoint was reconstructed from conversation records and user-reported PAW outputs, not a fresh execution or direct inspection of every source file. It is a consolidated report, not a complete per-step transcript or raw candidate export. Candidate positions overlap; the five-candle diagnostics omit full engine position management, stop/RSI enforcement and additional slippage. Historical comparisons cannot establish live profitability. No repository write or PAW deployment has been performed by the assistant. Preserve original logs and scripts separately where available.
