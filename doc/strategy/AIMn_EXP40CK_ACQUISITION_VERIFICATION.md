# AIMn EXP40CK — Prospective Acquisition Verification

Verification date: 2026-12-02
Status: Software verification passed
Classification: RESEARCH ONLY

## 1. Purpose

Preserve the independent acquisition procedure for the
frozen DUU versus UUU prospective validation.

No changes to the frozen research hypothesis, engine,
evaluator or validation protocol are authorized.

## 2. Frozen prospective cohort

Symbol: NVDA
Provider: Alpaca
Feed: IEX
Timeframe: 1 minute
Adjustment: raw
Timezone: America/New_York

Start: 2027-01-04
End: 2027-02-01
Expected sessions: 20

Acquisition and evaluation prohibited before:
2027-02-02 00:00 UTC

No interim scoring, threshold optimization, cohort
extension or replacement.

Keep this cohort separate from AM3/AP.

## 3. Acquisition implementation

File:
aimn_exp40ck_prospective_downloader.py

SHA256:
3dad2b6c01f934df8d54a4691428be478bb50217a78845ae7fe341c94019e5ae

Output directory:
instance/exp40ck_prospective_data/

Expected output:
- full_session_minutes.json
- manifest.json
- responses/ original API response archive

The downloader preserves original response bytes,
request metadata, pagination and SHA256 fingerprints.

Missing minutes are explicitly reported.
Opening-window completeness is distinguished from
full-session completeness.

Existing acquisition packages are protected against
ordinary sequential overwrite.

## 4. Verification results

STEP 738B.3: Frozen compatibility       6/6 PASS
STEP 738B.4: Candle normalization      15/15 PASS
STEP 738B.5: Session acquisition       11/11 PASS
STEP 738B.6: API failure protection    14/14 PASS
STEP 738B.7: Manifest compatibility     8/8 PASS
STEP 738B.8: Acquisition persistence     6/6 PASS

Total downloader checks: 60/60 PASS
Previous evaluator checks: 32/32 PASS
Combined software checks: 92/92 PASS

STEP 738B.9:
All five recorded SHA256 fingerprints matched.

STEP 738B.10:
Premature acquisition rejected successfully.

Observed output:
EXP40CK — PROSPECTIVE DATA ACQUISITION
BLOCKED: Acquisition prohibited before 2027-02-02 00:00 UTC

## 5. Frozen dependencies

Evaluator SHA256:
b35c8d667cbdcf25bafe21263cfda543293779c732735cbd030c5a66351eb589

DUU research engine SHA256:
6e34548e0924483b1b18acfc27bdaee1427ca642988bcf181c920d2490439f68

Frozen protocol SHA256:
679002ad64119c2640f1af15b85254ed818b70c27b243488b773802837a2dd03

Authentication dependency SHA256:
86976e819b225496fc2ef0be02ba076cb270fc9ea431ae58df24dba493a9c005

## 6. Outstanding limitations

All acquisition tests used synthetic data or mocked
API responses.

Live Alpaca connectivity and account entitlement
remain unverified.

Full end-to-end prospective execution remains untested.

Manifest declarations and local hashes alone do not
establish independent provider authenticity.

Independent provenance review is required before
prospective evaluation.

Data readiness means opening-window completeness,
not authorization to evaluate.

Concurrent-write protection has not been established.

Retry handling uses exponential backoff rather than
the provider Retry-After header.

HTTP redirect handling and live API boundary semantics
have not been independently verified.

Failed acquisitions may require a separate manual
failure record because unpublished staging data is
removed.

Software verification does not establish trading
profitability or statistical reliability.

## 7. Required future execution sequence

After the frozen acquisition date:

1. Verify all frozen fingerprints.
2. Acquire the fixed prospective cohort.
3. Verify original response archives and provenance.
4. Reconcile missing or invalid sessions.
5. Verify normalized data against original responses.
6. Run the frozen evaluator only after review.
7. Preserve the complete prospective report.
8. Review evidence without automatic strategy promotion.

Do not substitute missing sessions or optimize the
frozen hypothesis using prospective outcomes.

## 8. Research restrictions

No production changes.
No AI training.
No real orders.
No prospective scoring performed.
No strategy promotion authorized.

END OF VERIFICATION REPORT
