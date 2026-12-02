# AIMn / KISS — EXP40CK Evaluator Verification

Date: 2026-12-02
Status: Software preparation verified
Research only — no production authorization

## Frozen fingerprints

Historical engine:
6e34548e0924483b1b18acfc27bdaee1427ca642988bcf181c920d2490439f68

Frozen protocol:
679002ad64119c2640f1af15b85254ed818b70c27b243488b773802837a2dd03

Prospective evaluator:
b35c8d667cbdcf25bafe21263cfda543293779c732735cbd030c5a66351eb589

## Software verification

Initial data integrity: 6/6 PASS
Extended timestamp integrity: 5/5 PASS
Qualifying DUU-3 replay: 1/1 PASS
Additional trajectory tests: 4/4 PASS
Reporting mismatch rejection: 3/3 PASS
Output persistence: 5/5 PASS
Aggregate calculations: 8/8 PASS

Total: 32/32 synthetic checks passed across
successive evaluator revisions.

Final Python compilation: PASS
Final fingerprint verification: PASS
Final premature-execution rejection: PASS

## Prospective cohort

Symbol: NVDA
Source: Alpaca IEX
Resolution: One minute
Start: 2027-01-04
End: 2027-02-01
Expected sessions: 20

Earliest permitted execution:
2027-02-02 00:00 UTC

No interim scoring.
No threshold optimization.
No cohort extension or replacement.
AM3/AP remains a separate experiment.

## Evaluator safeguards

Frozen engine and protocol fingerprint checks.
Exact cohort membership.
Missing and duplicate session rejection.
Opening candle OHLC and volume validation.
Timestamp integrity checks.
Exit reporting parity checks.
Temporary output staging.
Existing result overwrite protection.

## Limitations

Synthetic tests establish software behavior,
not trading profitability.

Full end-to-end execution remains untested.
Market-data acquisition and independent provenance
verification remain outstanding.

Manifest declarations alone do not prove provenance.
Persistence is not a full concurrent locking system.
Execution-cost sensitivity applies equal additional
costs without recalculating commission coverage.

Candidate returns are not portfolio returns.
Overlapping observation windows are not necessarily
simultaneous positions.

## Research authorization

Prospective hypothesis validation: NOT RUN
Trading strategy promotion: NOT AUTHORIZED
Production changes: NONE
AI training: NONE
Real orders: NONE
