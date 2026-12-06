# AIMn EXP40CL5 Acquisition Verification

## 1. Status

STEP 743D.1 through 743D.16 completed.
Research infrastructure only.

## 2. Frozen downloader

File: aimn_exp40cl5_prospective_downloader.py

SHA256:
8a09c724895c745d5b1ff3a4206cd6a6907da0146f87c7492f30dc4d848c68f3

Lines: 1262
Bytes: 26510

## 3. Frozen dependencies

Protocol:
doc/strategy/AIMn_EXP40CL5_FROZEN_VALIDATION_PROTOCOL.md

SHA256:
6c13bc5f449d459d91ad9d59b20fead170d1fbb9770eb325e07db70bea5732ed

Authentication:
aimn_exp127_alpaca_holdout_downloader.py

SHA256:
86976e819b225496fc2ef0be02ba076cb270fc9ea431ae58df24dba493a9c005

## 4. Frozen population

NVDA, Alpaca IEX, 5Min, raw adjustment.
America/New_York timezone.
February 2 through March 2, 2027.
20 sessions, 78 candles each, 1560 total.

Frozen dates:
February 2, 3, 4, 5, 8, 9, 10, 11, 12,
16, 17, 18, 19, 22, 23, 24, 25, 26.
March 1, 2.

No interim acquisition or evaluation.
No replacement sessions or extensions.

## 5. Execution safeguards

Earliest acquisition: March 3, 2027 UTC.
Date protection before authentication.
Explicit acquisition confirmation required.
Existing prospective artifacts protected.
Authentication module identity checked.
Frozen dependency fingerprints checked.
Automatic evaluation prohibited.

## 6. Acquisition safeguards

Read-only historical market data requests.
Exact frozen query parameters.
Bounded response size and retries.
Redirect rejection.
Pagination and repeated token validation.
Exact timestamp and session validation.
Finite numeric OHLCV and valid geometry.
Duplicate and disordered timestamps rejected.
Incomplete sessions rejected.

## 7. Protected publication

Destination:
instance/exp40cl5_prospective_data

Required contents:
candles.json
manifest.json
responses/

Raw response bytes preserved.
Response fingerprints and chronology recorded.
Exclusive cooperative lock.
Temporary staging directory.
Overwrite protection.
Archive inventory and fingerprint verification.
Manifest and data readback verification.
File synchronization and directory publication.
Failure cleanup.

## 8. Recorded verification

STEP 743D.3B: 162
STEP 743D.5: 123
STEP 743D.7: 66
STEP 743D.9: 64
STEP 743D.11: 112
STEP 743D.13: 90
STEP 743D.16: 73

Downloader checks: 690
Evaluator checks: 337
Combined successful checks: 1027

All recorded software checks passed.
Complete synthetic acquisition passed.
Evaluator compatibility passed.
Authentication simulation passed.
Actual date protection passed.

## 9. Remaining limitations

Live Alpaca connectivity unverified.
Actual credential compatibility unverified.
Provider entitlement unverified.
Provider timestamp boundaries unverified.
Local hashes do not establish provider authenticity.
Retry-After handling not implemented.
Cooperative locking is not universal race protection.
Abrupt termination can leave locks or staging files.
Full crash durability is not established.
Credential reference deletion is not secure erasure.
Final execution used simulated authentication and publication.
No complete live acquisition has occurred.

## 10. Independent provenance gate

Independent verifier implementation remains pending.
Evaluator verifier fingerprint remains unset.
Acquisition does not authorize evaluation.

Independent reconstruction from raw responses required.
Frozen dependencies, queries, pagination, chronology,
manifest integrity and population completeness must be verified.

## 11. Research restrictions

Software verification is not strategy validation.
No profitability conclusion.
No prospective outcome inspection.
No threshold optimization.
No AI training.
No production changes.
No trading orders.

## 12. Next steps

STEP 743E: Independent provenance verifier.
STEP 743F: Final infrastructure freeze.

END OF EXP40CL5 ACQUISITION VERIFICATION
