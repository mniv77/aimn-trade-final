# AIMn EXP40CK — Independent Provenance Verification

## 1. Research status

Prepared: 2026-12-02
Experiment: EXP40CK
Status: Software verification completed.
Prospective validation not performed.

Research only.
No production changes, AI training or real orders.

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

Required opening window:
09:30 through 10:00 inclusive.

Execution prohibited before:
2027-02-02 00:00 UTC.

No interim scoring or optimization.

## 3. Independent verifier

File:
aimn_exp40ck_provenance_verifier.py

Lines: 692

SHA256:
e35510f6316226b758823b34438bbfb577316ac69b738fed0a4c789b8d1ff4a0

The verifier operates independently of the downloader's
normalization implementation.

It does not request market data, access credentials,
perform strategy replay or calculate trading outcomes.

## 4. Verification responsibilities

- Verify all five frozen dependency fingerprints.
- Verify the frozen session calendar.
- Verify archived API endpoint and request parameters.
- Verify response fingerprints and archive inventory.
- Verify pagination continuity.
- Verify response and acquisition chronology.
- Reject duplicate JSON keys and invalid numeric constants.
- Independently reconstruct normalized OHLCV candles.
- Compare reconstructed candles with the saved dataset.
- Reconcile missing minutes and session completeness.
- Reject incomplete required opening windows.
- Distinguish later session gaps from opening gaps.
- Publish a separate verification report.
- Prevent replacement of an existing verification report.

## 5. Recorded verification results

STEP 739A.4:
Independent compatibility: 7/7 PASS.

STEP 739A.6:
Independent candle reconstruction: 19/19 PASS.

STEP 739A.7:
Pagination and archive integrity: 14/14 PASS.

STEP 739A.8:
Complete synthetic package verification: 13/13 PASS.

STEP 739A.10:
Frozen dependencies and report persistence: 7/7 PASS.

Total independent verifier checks: 60/60 PASS.

STEP 739A.11:
Actual date protection: PASS.

Observed output:

EXP40CK — INDEPENDENT PROVENANCE VERIFICATION
BLOCKED: Verification prohibited before 2027-02-02 00:00 UTC

## 6. Combined software verification

Prospective downloader: 60/60 PASS.
Prospective evaluator: 32/32 PASS.
Independent provenance verifier: 60/60 PASS.

Combined recorded checks: 152/152 PASS.

Date protection tested separately for all three components.

These are software verification results, not trading results.

## 7. Evidence preservation

Original acquisition directory:
instance/exp40ck_prospective_data/

Separate verification report:
instance/exp40ck_provenance_verification.json

The original acquisition manifest is not modified.

The verification report records dataset and manifest hashes,
verifier fingerprint, frozen dependency fingerprints,
archive counts and session completeness.

Report publication uses a hard link to prevent replacement
of an existing report.

## 8. Limitations

All behavioral tests used synthetic or isolated test data.

Actual Alpaca connectivity, entitlement and provider
authenticity remain unverified.

Archive consistency does not establish cryptographic
authentication of the original provider responses.

Coordinated alteration of archives and metadata may evade
internal consistency checks.

Python numeric equality does not distinguish every
equivalent numeric representation or boolean substitution.

Full prospective end-to-end execution remains untested.

Report publication was tested in a temporary directory.
Final destination filesystem behavior remains untested.

The verifier does not establish complete protection against
concurrent modification of acquisition files.

The evaluator does not mechanically require the verification
report. Independent review remains a procedural gate.

No automatic evaluation or production promotion is authorized.

## 9. Required post-cohort execution sequence

After 2027-02-02 00:00 UTC:

1. Verify frozen component fingerprints.
2. Execute the prospective downloader.
3. Preserve original responses and acquisition manifest.
4. Execute the independent provenance verifier.
5. Review the verification report and provider provenance.
6. Reconcile any missing or invalid session data.
7. Confirm the reviewed dataset and manifest fingerprints.
8. Only after explicit review, execute the frozen evaluator.
9. Preserve all results without threshold optimization.
10. Assess evidence under the frozen validation protocol.

No replacement sessions.
No cohort extension.
No retrospective threshold selection.
No automatic promotion.

## 10. Conclusion

The EXP40CK acquisition, independent archive verification
and evaluation procedures have completed their recorded
software preparation checks.

The DUU trajectory hypothesis remains unvalidated on the
prospective cohort.

Research integrity is not evidence of trading profitability.
