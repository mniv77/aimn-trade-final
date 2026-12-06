#!/usr/bin/env python3
"""EXP40CL5 prospective evaluator — research only."""

import hashlib
import json
import math

from collections import Counter
from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent

NOT_BEFORE = datetime(
    2027, 3, 3, tzinfo=timezone.utc
)

EXPECTED = (
    "2027-02-02",
    "2027-02-03",
    "2027-02-04",
    "2027-02-05",
    "2027-02-08",
    "2027-02-09",
    "2027-02-10",
    "2027-02-11",
    "2027-02-12",
    "2027-02-16",
    "2027-02-17",
    "2027-02-18",
    "2027-02-19",
    "2027-02-22",
    "2027-02-23",
    "2027-02-24",
    "2027-02-25",
    "2027-02-26",
    "2027-03-01",
    "2027-03-02",
)

FROZEN_FILES = {
    "aimn_exp40cl4_warning_replay.py":
        "e2a37fb992e2e8da9169d2d8650d025aff27a81bc94b8079b0caf78aca891ee5",

    "aimn_exp40cl4_landmark_replay.py":
        "2c04e599269129622d787f7893c1e9e45b66eed2e2db05179542558bbe83914d",

    "aimn_exp40cl4_economic_replay.py":
        "56e2514b23763e50441b5d61cb52052021f25d65fe0f06e1c7ad3e966f232326",

    "doc/strategy/AIMn_EXP40CL5_FROZEN_VALIDATION_PROTOCOL.md":
        "6c13bc5f449d459d91ad9d59b20fead170d1fbb9770eb325e07db70bea5732ed",
}


def require(condition, message):
    if not condition:
        raise SystemExit("BLOCKED: " + message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def enforce_date_guard():
    require(
        datetime.now(timezone.utc) >= NOT_BEFORE,
        "Prospective evaluation prohibited before "
        "2027-03-03T00:00:00Z"
    )


ADDITIONAL_FILES = {'aimn_exp127_alpaca_holdout_downloader.py': '86976e819b225496fc2ef0be02ba076cb270fc9ea431ae58df24dba493a9c005',
 'aimn_exp40cl1_continuous_market_memory.py': '893b6dc85eda8a7d498cc2b6dc3af5d567d0329c8c26158833a54ca2a2108f81',
 'aimn_exp40cl2_structural_memory.py': '5264d0e8b216b2cfb278e6aa47018f5c646c521c0d17aa81d6dcc3aecc84530e',
 'aimn_exp40cl3_deterioration_memory.py': '8cfe0aa289e6d2de7bcd1328a65c1cce72f4982b255b14a929130daf48ff9708',
 'aimn_exp40cl3_trajectory_hierarchy.py': '7dcef87bc054181b119b9f6b26200a36718100f3d0d08cd0cdebce84e4561988',
 'aimn_exp40cl3_trajectory_memory.py': 'ed14e6a5bf55b335740158ef7676ca1631f10e76293466a9331d4fec5512a952',
 'aimn_exp40cl5_prospective_downloader.py': '8a09c724895c745d5b1ff3a4206cd6a6907da0146f87c7492f30dc4d848c68f3',
 'doc/strategy/AIMn_EXP40CL4_RECOGNITION_TIMING_CHECKPOINT.md': '89998a587e5049f1a9f80065cc7321736e1831cef625e8c18e1066389280e97d'}


def verify_frozen_files():

    for name, expected in {**FROZEN_FILES, **ADDITIONAL_FILES}.items():

        path = ROOT / name

        require(path.is_file(),
                "Missing frozen file: " + name)

        require(
            sha(path.read_bytes()) == expected,
            "Frozen fingerprint mismatch: " + name
        )

    import aimn_exp40cl4_economic_replay as e

    e.verify_dependencies()


def expected_timestamps(session):

    start = datetime.combine(
        date.fromisoformat(session),
        time(9, 30)
    )

    return [
        (start + timedelta(minutes=5*i)).isoformat()
        for i in range(78)
    ]


def validate_rows(rows):

    require(type(rows) is list,
            "Candle population must be a list")

    grouped = {}
    invalid = []
    stamps = []

    for index, row in enumerate(rows):

        try:

            if type(row) is not dict:
                raise ValueError("Invalid candle record")

            stamp = row["timestamp"]

            if type(stamp) is not str:
                raise ValueError("Invalid timestamp type")

            parsed = datetime.fromisoformat(stamp)

            if parsed.tzinfo is not None:
                raise ValueError("Expected normalized NY timestamp")

            if parsed.isoformat() != stamp:
                raise ValueError("Noncanonical timestamp")

            session = parsed.date().isoformat()

            stamps.append(stamp)
            grouped.setdefault(session, []).append(stamp)

            o, h, l, c, v = [
                row[k] for k in (
                    "open", "high", "low",
                    "close", "volume"
                )
            ]

            if not all(
                type(x) in (int, float)
                and math.isfinite(x)
                for x in (o, h, l, c, v)
            ):
                raise ValueError("Invalid numeric OHLCV")

            if min(o, h, l, c) <= 0 or v < 0:
                raise ValueError("Invalid OHLCV range")

            if not l <= min(o, c) <= max(o, c) <= h:
                raise ValueError("Invalid OHLC geometry")

        except (
            KeyError, TypeError, ValueError, OverflowError
        ) as exc:

            invalid.append({
                "index": index,
                "reason": str(exc)
            })

    missing = sorted(set(EXPECTED) - set(grouped))
    unexpected = sorted(set(grouped) - set(EXPECTED))

    duplicates = sorted(
        s for s, n in Counter(stamps).items()
        if n > 1
    )

    disordered = any(
        a >= b for a, b in zip(stamps, stamps[1:])
    )

    incomplete = [
        session for session in EXPECTED
        if session in grouped
        and grouped[session] != expected_timestamps(session)
    ]

    report = {
        "expected_sessions": len(EXPECTED),
        "available_sessions": len(grouped),
        "expected_candles": 1560,
        "available_candles": len(rows),
        "session_counts": {
            session: len(grouped.get(session, []))
            for session in EXPECTED
        },
        "missing_sessions": missing,
        "unexpected_sessions": unexpected,
        "incomplete_sessions": incomplete,
        "duplicate_timestamps": duplicates,
        "disordered_timestamps": disordered,
        "invalid_candles": invalid,
    }

    report["complete"] = (
        len(rows) == 1560
        and not missing
        and not unexpected
        and not incomplete
        and not duplicates
        and not disordered
        and not invalid
    )

    return report



# Prospective acquisition and verification locations.

DATA = ROOT / "instance/exp40cl5_prospective_data"

REPORT = (
    ROOT / "instance/exp40cl5_provenance_verification.json"
)

VERIFIER = (
    ROOT / "aimn_exp40cl5_provenance_verifier.py"
)

# Deliberately unset until independent verifier freeze.
VERIFIER_SHA = "a352e0f3b4e87195aa49f06626790be2d4f7884a662c0001021a6dba3537cda1"


def unique_object(pairs):

    result = {}

    for key, value in pairs:

        if key in result:
            raise ValueError("Duplicate JSON key: " + key)

        result[key] = value

    return result


def invalid_constant(value):

    raise ValueError("Invalid JSON constant: " + value)


def decode(raw):

    return json.loads(
        raw,
        object_pairs_hook=unique_object,
        parse_constant=invalid_constant
    )


def read_file(path):

    require(
        path.is_file() and not path.is_symlink(),
        "Missing or unsafe file: " + str(path)
    )

    return path.read_bytes()


def utc_timestamp(value):

    require(
        type(value) is str,
        "Invalid UTC timestamp type"
    )

    parsed = datetime.fromisoformat(value)

    require(
        parsed.utcoffset() == timedelta(0),
        "Timestamp must be UTC"
    )

    return parsed


def validate_provenance(
    report,
    manifest_raw,
    data_raw,
    verifier_sha,
    now
):

    require(type(report) is dict,
            "Invalid provenance report")

    require(
        type(verifier_sha) is str
        and len(verifier_sha) == 64
        and all(c in "0123456789abcdef"
                for c in verifier_sha),
        "Verifier fingerprint not frozen"
    )

    required = {
        "experiment": "EXP40CL5",
        "verification": "ARCHIVE_CONSISTENCY_PASS",
        "manifest_sha256": sha(manifest_raw),
        "data_sha256": sha(data_raw),
        "verifier_sha256": verifier_sha,
        "expected_sessions": 20,
        "verified_sessions": 20,
        "verified_candles": 1560,
        "complete_full_sessions": 20,
        "frozen_dependencies": FROZEN_FILES,
        "additional_dependencies": ADDITIONAL_FILES,
    }

    for key, expected in required.items():

        actual = report.get(key)

        require(
            type(actual) is type(expected)
            and actual == expected,
            "Provenance mismatch: " + key
        )

    require(
        report.get("research_only") is True,
        "Research classification mismatch"
    )

    require(
        report.get("provider_authenticity_proven") is False,
        "Unsupported provider authenticity claim"
    )

    require(
        report.get("automatic_evaluation_authorized") is False,
        "Automatic authorization prohibited"
    )

    count = report.get("verified_response_files")

    require(
        type(count) is int and count >= 20,
        "Invalid verified response count"
    )

    manifest = decode(manifest_raw)

    require(type(manifest) is dict,
            "Invalid acquisition manifest")

    started = utc_timestamp(
        manifest["acquisition_started_utc"]
    )

    finished = utc_timestamp(
        manifest["acquisition_finished_utc"]
    )

    verified = utc_timestamp(
        report["verified_utc"]
    )

    require(
        NOT_BEFORE <= started <= finished <= verified <= now,
        "Invalid acquisition or verification chronology"
    )

    return True


def load_verified_package():

    enforce_date_guard()

    verify_frozen_files()

    require(
        VERIFIER_SHA is not None,
        "Independent provenance verifier not frozen"
    )

    require(
        sha(read_file(VERIFIER)) == VERIFIER_SHA,
        "Independent verifier fingerprint mismatch"
    )

    require(
        DATA.is_dir() and not DATA.is_symlink(),
        "Missing or unsafe acquisition directory"
    )

    manifest_raw = read_file(DATA / "manifest.json")
    data_raw = read_file(DATA / "candles.json")
    report_raw = read_file(REPORT)

    report = decode(report_raw)

    validate_provenance(
        report,
        manifest_raw,
        data_raw,
        VERIFIER_SHA,
        datetime.now(timezone.utc)
    )

    rows = decode(data_raw)

    integrity = validate_rows(rows)

    print(json.dumps(integrity, indent=2))

    require(
        integrity["complete"],
        "Incomplete prospective cohort"
    )

    return rows, report, integrity



def replay_population(rows):
    """Replay frozen recognition and economic policies."""

    verify_frozen_files()

    integrity = validate_rows(rows)

    require(
        integrity["complete"],
        "Incomplete replay population"
    )

    import aimn_exp40cl1_continuous_market_memory as cl1
    import aimn_exp40cl2_structural_memory as cl2
    import aimn_exp40cl3_trajectory_memory as cl3
    import aimn_exp40cl3_trajectory_hierarchy as h
    import aimn_exp40cl3_deterioration_memory as d

    import aimn_exp40cl4_warning_replay as w
    import aimn_exp40cl4_landmark_replay as l
    import aimn_exp40cl4_economic_replay as e

    base = cl1.observe(rows)

    structural = cl2.observe(base)

    local, references = cl3.observe(structural)

    hierarchy, events = h.observe(local)

    observations, episodes, pending = d.observe(hierarchy)

    require(
        len(observations) == len(rows) == 1560,
        "Observation population mismatch"
    )

    # Recognition stage: no retrospective outcomes.

    warnings = w.recognize_warnings(observations)

    landmarks = l.observe_landmarks(
        observations,
        warnings
    )

    require(
        all("outcome" not in r for r in landmarks),
        "Retrospective outcome contamination"
    )

    entries = e.recognize_entries(
        observations,
        landmarks
    )

    # Retrospective evaluation begins only after
    # recognition has been completed.

    resolved = w.resolve_warnings(
        observations,
        warnings
    )

    evaluated = l.evaluate_landmarks(
        landmarks,
        resolved
    )

    results = e.replay_entries(
        observations,
        entries
    )

    require(
        len(warnings) == len(resolved)
        == len(landmarks) == len(evaluated),
        "Warning population mismatch"
    )

    require(
        len(entries) == len(results),
        "Economic population mismatch"
    )

    require(
        all(r["outcome"] in (
            "BROAD_REVERSAL",
            "PEAK_RECLAIMED",
            "UNRESOLVED"
        ) for r in resolved),
        "Unexpected pending warning"
    )

    require(
        all(r["landmark_status"] in (
            "DEVELOPING",
            "ALREADY_RESOLVED",
            "CENSORED"
        ) for r in landmarks),
        "Unexpected pending landmark"
    )

    require(
        all(r["execution_status"] in (
            "COMPLETED",
            "CENSORED"
        ) for r in results),
        "Unexpected pending economic case"
    )

    return {
        "observations": observations,
        "references": references,
        "hierarchy_events": events,
        "deterioration_episodes": episodes,
        "pending_deterioration": pending,
        "warnings": warnings,
        "resolved_warnings": resolved,
        "landmarks": landmarks,
        "evaluated_landmarks": evaluated,
        "entries": entries,
        "economic_results": results,
    }



def summarize_returns(values):

    from statistics import median

    require(
        all(
            type(x) in (int, float)
            and math.isfinite(x)
            for x in values
        ),
        "Invalid economic return"
    )

    n = len(values)
    total = math.fsum(values)

    return {
        "cases": n,
        "positive": sum(x > 0 for x in values),
        "negative": sum(x < 0 for x in values),
        "breakeven": sum(x == 0 for x in values),
        "aggregate_net_pct": total,
        "mean_net_pct": total / n if n else None,
        "median_net_pct": median(values) if n else None,
        "worst_net_pct": min(values) if n else None,
        "best_net_pct": max(values) if n else None,
        "positive_rate_pct": (
            100 * sum(x > 0 for x in values) / n
            if n else None
        ),
    }


def summarize_economics(results):

    completed = [
        r for r in results
        if r["execution_status"] == "COMPLETED"
    ]

    censored = [
        r for r in results
        if r["execution_status"] == "CENSORED"
    ]

    require(
        len(completed) + len(censored) == len(results),
        "Unexpected economic execution status"
    )

    policies = {}

    for policy in ("p0", "p1", "p2"):

        values = [
            r[policy + "_net"]
            for r in completed
        ]

        summary = summarize_returns(values)

        summary["extra_cost_sensitivity"] = {
            str(cost): math.fsum(
                x - cost for x in values
            )
            for cost in (0.02, 0.05, 0.10)
        }

        policies[policy.upper()] = summary

    paired = []

    for r in completed:

        delta = r["p2_net"] - r["p0_net"]

        paired.append({
            "entry_id": r["entry_id"],
            "session": r["session"],
            "broad_identity": r["broad_identity"],
            "p0_net_pct": r["p0_net"],
            "p2_net_pct": r["p2_net"],
            "delta_pp": delta,
            "p2_changed": r["p2_changed"],
        })

    deltas = [r["delta_pp"] for r in paired]

    primary = {
        "comparison": "P2_MINUS_P0",
        "paired_cases": len(paired),
        "aggregate_delta_pp": math.fsum(deltas),
        "improved": sum(x > 0 for x in deltas),
        "worsened": sum(x < 0 for x in deltas),
        "unchanged": sum(x == 0 for x in deltas),
        "changed_exits": sum(
            r["p2_changed"] for r in completed
        ),
    }

    recovery = {
        "no_local_recovery": sum(
            r["recovery_index"] is None
            for r in completed
        ),
        "covered_at_recovery": sum(
            r["recovery_index"] is not None
            and r["covered_at_recovery"] is True
            for r in completed
        ),
        "not_covered_at_recovery": sum(
            r["recovery_index"] is not None
            and r["covered_at_recovery"] is False
            for r in completed
        ),
    }

    require(
        sum(recovery.values()) == len(completed),
        "Recovery classification mismatch"
    )

    return {
        "recognized_entries": len(results),
        "completed_cases": len(completed),
        "censored_cases": len(censored),
        "policies": policies,
        "primary_comparison": primary,
        "recovery_classification": recovery,
        "paired_results": paired,
        "research_only": True,
        "portfolio_simulation": False,
        "automatic_promotion_authorized": False,
        "cost_sensitivity_method": (
            "FIXED_EXTRA_COST_PER_COMPLETED_CASE"
        ),
        "coverage_recomputed_for_extra_cost": False,
    }



def summarize_concentration(results):

    from itertools import combinations

    completed = [
        r for r in results
        if r["execution_status"] == "COMPLETED"
    ]

    ids = [r["entry_id"] for r in completed]

    require(
        len(ids) == len(set(ids)),
        "Duplicate completed entry identity"
    )

    sessions = Counter(
        r["session"] for r in completed
    )

    identities = Counter(
        r["broad_identity"] for r in completed
    )

    def delta(r):
        return r["p2_net"] - r["p0_net"]

    def totals(records):

        return {
            "cases": len(records),
            "p0_net_pct": math.fsum(
                r["p0_net"] for r in records
            ),
            "p1_net_pct": math.fsum(
                r["p1_net"] for r in records
            ),
            "p2_net_pct": math.fsum(
                r["p2_net"] for r in records
            ),
            "p2_minus_p0_pp": math.fsum(
                delta(r) for r in records
            ),
        }

    session_results = []

    for session in EXPECTED:

        records = [
            r for r in completed
            if r["session"] == session
        ]

        session_results.append({
            "session": session,
            **totals(records)
        })

    leave_one_case_out = []

    for removed in completed:

        remaining = [
            r for r in completed
            if r["entry_id"] != removed["entry_id"]
        ]

        leave_one_case_out.append({
            "removed_entry_id": removed["entry_id"],
            "removed_session": removed["session"],
            "removed_delta_pp": delta(removed),
            **totals(remaining)
        })

    leave_one_session_out = []

    for session in EXPECTED:

        remaining = [
            r for r in completed
            if r["session"] != session
        ]

        leave_one_session_out.append({
            "removed_session": session,
            "removed_cases": sessions.get(session, 0),
            **totals(remaining)
        })

    largest_positive = max(
        (r for r in completed if delta(r) > 0),
        key=delta,
        default=None
    )

    largest_negative = min(
        (r for r in completed if delta(r) < 0),
        key=delta,
        default=None
    )

    largest_absolute = max(
        completed,
        key=lambda r: abs(delta(r)),
        default=None
    )

    def contribution(record):

        if record is None:
            return None

        remaining = [
            r for r in completed
            if r["entry_id"] != record["entry_id"]
        ]

        return {
            "entry_id": record["entry_id"],
            "session": record["session"],
            "delta_pp": delta(record),
            "remaining_population": totals(remaining)
        }

    overlap = {}

    for policy in ("p0", "p1", "p2"):

        pairs = []
        shared_boundaries = []

        for a, b in combinations(completed, 2):

            if a["session"] != b["session"]:
                continue

            start = max(
                a["entry_index"],
                b["entry_index"]
            )

            end = min(
                a[policy + "_exit_index"],
                b[policy + "_exit_index"]
            )

            pair = {
                "session": a["session"],
                "entry_ids": [
                    a["entry_id"],
                    b["entry_id"]
                ],
                "start_index": start,
                "end_index": end,
            }

            if start < end:
                pairs.append(pair)

            elif start == end:
                shared_boundaries.append(pair)

        overlap[policy.upper()] = {
            "overlapping_pairs": len(pairs),
            "shared_boundary_pairs": len(
                shared_boundaries
            ),
            "overlap_details": pairs,
            "shared_boundary_details": (
                shared_boundaries
            ),
        }

    return {
        "completed_cases": len(completed),
        "sessions_with_cases": len(sessions),
        "cases_per_session": dict(sessions),
        "maximum_cases_in_one_session": max(
            sessions.values(), default=0
        ),
        "distinct_broad_identities": len(identities),
        "repeated_broad_identities": {
            key: count
            for key, count in identities.items()
            if count > 1
        },
        "session_results": session_results,
        "leave_one_case_out": leave_one_case_out,
        "leave_one_session_out": leave_one_session_out,
        "largest_positive_contribution": (
            contribution(largest_positive)
        ),
        "largest_negative_contribution": (
            contribution(largest_negative)
        ),
        "largest_absolute_contribution": (
            contribution(largest_absolute)
        ),
        "policy_overlap": overlap,
        "overlap_method": "CANDLE_INDEX_INTERVALS",
        "shared_boundaries_reported_separately": True,
        "portfolio_simulation": False,
    }



def summarize_recognition(replay):

    warnings = replay["warnings"]
    resolved = replay["resolved_warnings"]
    landmarks = replay["landmarks"]
    evaluated = replay["evaluated_landmarks"]
    entries = replay["entries"]
    results = replay["economic_results"]

    require(
        len(warnings) == len(resolved)
        == len(landmarks) == len(evaluated),
        "Recognition population mismatch"
    )

    require(
        len(entries) == len(results),
        "Entry population mismatch"
    )

    warning_ids = [
        r["warning_id"] for r in warnings
    ]

    require(
        len(warning_ids) == len(set(warning_ids)),
        "Duplicate warning identity"
    )

    for records in (resolved, landmarks, evaluated):

        require(
            [r["warning_id"] for r in records]
            == warning_ids,
            "Warning identity alignment mismatch"
        )

    require(
        all(
            "outcome" not in r
            for r in warnings + landmarks + entries
        ),
        "Recognition outcome contamination"
    )

    warning_types = ("GRADUAL", "RAPID")

    outcomes = (
        "BROAD_REVERSAL",
        "PEAK_RECLAIMED",
        "UNRESOLVED"
    )

    statuses = (
        "DEVELOPING",
        "ALREADY_RESOLVED",
        "CENSORED"
    )

    require(
        all(r["warning_type"] in warning_types
            for r in warnings),
        "Unexpected warning type"
    )

    require(
        all(r["outcome"] in outcomes
            for r in resolved),
        "Unexpected warning outcome"
    )

    require(
        all(r["landmark_status"] in statuses
            for r in landmarks),
        "Unexpected landmark status"
    )

    by_type = {}

    for kind in warning_types:

        population = [
            r for r in resolved
            if r["warning_type"] == kind
        ]

        by_type[kind] = {
            "warnings": len(population),
            "outcomes": {
                outcome: sum(
                    r["outcome"] == outcome
                    for r in population
                )
                for outcome in outcomes
            },
        }

    developing = [
        r for r in evaluated
        if r["landmark_status"] == "DEVELOPING"
    ]

    fingerprints = (
        "DD", "DU", "DF",
        "UD", "UU", "UF",
        "FD", "FU", "FF"
    )

    require(
        all(r["fingerprint"] in fingerprints
            for r in developing),
        "Unexpected landmark fingerprint"
    )

    by_fingerprint = {}

    for fingerprint in fingerprints:

        population = [
            r for r in developing
            if r["fingerprint"] == fingerprint
        ]

        by_fingerprint[fingerprint] = {
            "cases": len(population),
            "local_recovery": sum(
                r["local_recovery"] is True
                for r in population
            ),
            "no_local_recovery": sum(
                r["local_recovery"] is False
                for r in population
            ),
            "outcomes": {
                outcome: sum(
                    r["outcome"] == outcome
                    for r in population
                )
                for outcome in outcomes
            },
        }

    dd_ids = [
        r["warning_id"] for r in developing
        if r["fingerprint"] == "DD"
    ]

    require(
        [r["warning_id"] for r in entries] == dd_ids,
        "DD recognition population mismatch"
    )

    require(
        [r["entry_id"] for r in entries]
        == [r["entry_id"] for r in results],
        "Economic entry alignment mismatch"
    )

    session_results = []

    for session in EXPECTED:

        session_results.append({
            "session": session,
            "warnings": sum(
                r["session"] == session
                for r in warnings
            ),
            "dd_entries": sum(
                r["session"] == session
                for r in entries
            ),
            "completed_cases": sum(
                r["session"] == session
                and r["execution_status"] == "COMPLETED"
                for r in results
            ),
            "censored_cases": sum(
                r["session"] == session
                and r["execution_status"] == "CENSORED"
                for r in results
            ),
        })

    return {
        "observations": len(replay["observations"]),
        "warnings": len(warnings),
        "warning_types": by_type,
        "warning_outcomes": {
            outcome: sum(
                r["outcome"] == outcome
                for r in resolved
            )
            for outcome in outcomes
        },
        "landmark_statuses": {
            status: sum(
                r["landmark_status"] == status
                for r in landmarks
            )
            for status in statuses
        },
        "developing_landmarks": len(developing),
        "fingerprint_results": by_fingerprint,
        "dd_entries": len(entries),
        "execution_statuses": {
            status: sum(
                r["execution_status"] == status
                for r in results
            )
            for status in ("COMPLETED", "CENSORED")
        },
        "session_results": session_results,
        "retrospective_outcomes_used_for_recognition": False,
        "research_only": True,
    }



OUT = (
    ROOT / "kiss/results/exp40cl5_prospective_validation"
)


def build_result_package(rows, provenance, integrity):

    require(
        integrity["complete"] is True,
        "Incomplete cohort"
    )

    replay = replay_population(rows)

    recognition = summarize_recognition(replay)

    economics = summarize_economics(
        replay["economic_results"]
    )

    concentration = summarize_concentration(
        replay["economic_results"]
    )

    require(
        recognition["dd_entries"]
        == economics["recognized_entries"],
        "Recognition/economic count mismatch"
    )

    require(
        economics["completed_cases"]
        == concentration["completed_cases"],
        "Economic/concentration count mismatch"
    )

    summary = {
        "experiment": "EXP40CL5",
        "research_only": True,
        "evaluation_type": "PROSPECTIVE_FROZEN",
        "symbol": "NVDA",
        "timeframe": "5Min",
        "feed": "iex",
        "adjustment": "raw",
        "expected_sessions": list(EXPECTED),
        "commission_roundtrip_pct": 0.20,
        "data_integrity": integrity,
        "provenance": provenance,
        "frozen_dependencies": dict(FROZEN_FILES),
        "recognition": recognition,
        "economics": economics,
        "concentration": concentration,
        "limitations": {
            "portfolio_simulation": False,
            "provider_authenticity_proven": False,
            "additional_slippage_modeled": False,
            "stop_loss_enforced": False,
            "rsi_rescue_enforced": False,
            "coverage_recomputed_for_extra_cost": False,
            "automatic_promotion_authorized": False,
        },
    }

    return {
        "summary.json": summary,
        "observations.json": replay["observations"],
        "references.json": replay["references"],
        "hierarchy_events.json": replay["hierarchy_events"],
        "deterioration_episodes.json":
            replay["deterioration_episodes"],
        "pending_deterioration.json":
            replay["pending_deterioration"],
        "warnings.json": replay["warnings"],
        "resolved_warnings.json":
            replay["resolved_warnings"],
        "landmarks.json": replay["landmarks"],
        "evaluated_landmarks.json":
            replay["evaluated_landmarks"],
        "entries.json": replay["entries"],
        "economic_results.json":
            replay["economic_results"],
    }


def encode_result(value):

    return (
        json.dumps(
            value,
            indent=2,
            sort_keys=True,
            allow_nan=False,
            ensure_ascii=False
        ) + "\n"
    ).encode("utf-8")


def publish_results(package, destination):

    import os
    import tempfile
    import shutil

    destination = Path(destination)

    require(
        not destination.exists()
        and not destination.is_symlink(),
        "Existing result directory must not be overwritten"
    )

    require(
        type(package) is dict and bool(package),
        "Invalid result package"
    )

    encoded = {}

    for name, value in package.items():

        require(
            type(name) is str
            and Path(name).name == name
            and name.endswith(".json")
            and name != "publication_manifest.json",
            "Invalid result filename"
        )

        encoded[name] = encode_result(value)

    manifest = {
        "experiment": "EXP40CL5",
        "research_only": True,
        "files": {
            name: {
                "sha256": sha(raw),
                "bytes": len(raw),
            }
            for name, raw in encoded.items()
        },
        "automatic_promotion_authorized": False,
    }

    encoded["publication_manifest.json"] = (
        encode_result(manifest)
    )

    destination.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    lock = destination.parent / (
        "." + destination.name + ".publication.lock"
    )

    stage = None

    try:

        fd = os.open(
            lock,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600
        )

    except FileExistsError:

        raise SystemExit(
            "BLOCKED: Publication lock already exists"
        )

    try:

        os.close(fd)

        require(
            not destination.exists()
            and not destination.is_symlink(),
            "Result destination already exists"
        )

        stage = Path(tempfile.mkdtemp(
            prefix=".exp40cl5-stage-",
            dir=destination.parent
        ))

        for name, raw in encoded.items():

            with (stage / name).open("xb") as handle:

                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())

        for name, raw in encoded.items():

            require(
                (stage / name).read_bytes() == raw,
                "Staged result verification failed"
            )

        require(
            not destination.exists()
            and not destination.is_symlink(),
            "Result destination appeared during publication"
        )

        stage.rename(destination)

        stage = None

    finally:

        if stage is not None and stage.exists():
            shutil.rmtree(stage)

        lock.unlink(missing_ok=True)

    return manifest


def main():

    import sys

    enforce_date_guard()

    verify_frozen_files()

    require(
        VERIFIER_SHA is not None,
        "Independent provenance verifier not frozen"
    )

    require(
        sys.argv[1:] == [
            "--confirm-frozen-evaluation"
        ],
        "Explicit manual evaluation confirmation required"
    )

    require(
        not OUT.exists()
        and not OUT.is_symlink(),
        "Existing evaluation must not be overwritten"
    )

    rows, provenance, integrity = (
        load_verified_package()
    )

    require(
        integrity["complete"] is True,
        "Incomplete prospective cohort"
    )

    package = build_result_package(
        rows, provenance, integrity
    )

    verify_frozen_files()

    require(
        sha(read_file(VERIFIER)) == VERIFIER_SHA,
        "Verifier fingerprint changed during evaluation"
    )

    require(
        sha(read_file(DATA / "manifest.json"))
        == provenance["manifest_sha256"],
        "Acquisition manifest changed during evaluation"
    )

    require(
        sha(read_file(DATA / "candles.json"))
        == provenance["data_sha256"],
        "Prospective data changed during evaluation"
    )

    require(
        decode(read_file(REPORT)) == provenance,
        "Provenance report changed during evaluation"
    )

    manifest = publish_results(package, OUT)

    print("EXP40CL5 FROZEN EVALUATION COMPLETE")
    print("Result directory:", OUT)
    print("Published research files:",
          len(manifest["files"]))
    print("Research only: TRUE")
    print("Automatic promotion: PROHIBITED")
    print("Production changes: NONE")


if __name__ == "__main__":
    main()
