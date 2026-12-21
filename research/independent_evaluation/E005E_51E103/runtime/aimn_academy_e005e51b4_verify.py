
"""Permanent independent entry professor regression verification."""

import json
import math
import hashlib

from pathlib import Path
from collections import Counter

import aimn_research_storage as storage
import aimn_ai_vision_entry as entry

MODULE_SHA = (
    "4686d00e5e502327c13ff488b3d9ee05f"
    "1f7861ef9d6dcc52f305cf07af1921e"
)

ROOT = Path("kiss/results")
CUR = ROOT/"academy_e005e2d4b_precursor_discrimination"
REF = ROOT/"academy_e005e2d4c_discrimination_learning"

PINS = {
    CUR/"causal_precursor_observations.json":
        "90396c17eb437e7445114ad07ddef8a1bd59d3de64c74ba9f555a1bc2a5069d7",

    CUR/"retrospective_structural_targets.json":
        "cf6d15c83a5d336e384255012506023a406b55d51f8a68411e26d63fcfa1a0b0",

    CUR/"retrospective_economic_targets.json":
        "ba204bfb39a0ab9b5191e9b832ff0888f063f43048cca1a71c9764707607950a",

    REF/"professor_predictions.json":
        "ccf354c8ae61d6c0d7e79edc14a33c5bd70b057b30a6e6547b6ebb03da6f02a2",

    REF/"education_audit.json":
        "9b64d5cd6d1cee50f696bcf073d1ee8e68d8afd0c8fe38fdf12dca09772caaa0",

    REF/"autonomous_entry_decisions.json":
        "3beb141eee264bffb67d25a249fe9b84902cd42650d99987c6903b375468d1c1"
}

def show(title,data):

    print("\n"+title)
    print(json.dumps(data,indent=2,allow_nan=False))

def load(path):

    return storage.load_json(path,PINS[path])

def verify_sources():

    module = Path(entry.__file__)

    assert hashlib.sha256(
        module.read_bytes()
    ).hexdigest() == MODULE_SHA

    for path,digest in PINS.items():

        assert storage.verify(path,digest),str(path)

def close(a,b):

    return math.isclose(
        a,b,rel_tol=1e-9,abs_tol=1e-7
    )

def main():

    print("ACADEMY-E005E.5.1B.4B")
    print("PERMANENT ENTRY PROFESSOR VERIFICATION")
    print("="*76)

    print("\n1. FROZEN SOURCE INTEGRITY")

    verify_sources()

    print("Permanent module fingerprint: PASS")
    print("Six research fingerprints: PASS")

    entry.self_test()

    print("\n2. INDEPENDENT PROFESSOR CONSTRUCTION")

    observations = load(
        CUR/"causal_precursor_observations.json"
    )

    structural = load(
        CUR/"retrospective_structural_targets.json"
    )

    economic = load(
        CUR/"retrospective_economic_targets.json"
    )

    assert len(observations) == 4129
    assert len(structural) == 4129
    assert len(economic) == 8258

    assert all(
        r["metadata"]["session"] < "2026-11-30"
        for r in observations
    )

    professor = entry.EntryProfessor(
        observations,structural,economic
    )

    assert len(professor.lessons) == 665

    print("Independent educational episodes: 665")
    print("Professor construction: PASS")

    print("\n3. INDEPENDENT EDUCATION VERIFICATION")

    audits = load(REF/"education_audit.json")

    assert len(audits) == 408

    EDUCATION = {}
    counts = Counter()

    for audit in audits:

        day = audit["evaluation_session"]
        kind = audit["kind"]
        horizon = audit["terminal_minutes"]

        for target in ("structural","economic"):

            education = professor.educate(
                day,kind,horizon,target
            )

            ids = education["episode_ids"]
            scales = education["scales"]

            expected_ids = audit[
                target+"_training_episode_ids"
            ]

            expected_scales = audit[
                target+"_scales"
            ]

            assert set(ids) == set(expected_ids),(
                day,kind,horizon,target
            )

            counts["population_parity"] += 1

            assert set(scales) == set(expected_scales)

            for key,value in scales.items():

                assert math.isclose(
                    value,expected_scales[key],
                    rel_tol=1e-9,abs_tol=1e-10
                ),key

                counts["normalization_scales"] += 1

            counts["normalization_folds"] += 1

            for eid in ids:

                lesson = professor.lessons[eid]

                label = professor.labels[
                    eid,horizon,target
                ]

                assert lesson["metadata"]["session"] < day
                assert label["maturity"][:10] < day

                counts["chronological_isolation_checks"] += 1

            EDUCATION[
                day,kind,horizon,target
            ] = education

    assert counts["population_parity"] == 816
    assert counts["normalization_folds"] == 816
    assert counts["normalization_scales"] == 16444

    show("EDUCATION VERIFICATION",dict(counts))

    print("\n4. INDEPENDENT PREDICTION VERIFICATION")

    references = load(REF/"professor_predictions.json")

    decisions = load(
        REF/"autonomous_entry_decisions.json"
    )

    assert len(references) == 1330

    G1 = {
        (
            r["episode_id"],
            r["terminal_minutes"],
            r["model"]
        ):r["decision"]
        for r in decisions
        if r["policy"] == "G1_STRUCTURAL"
        and r["model"] in entry.MODELS
    }

    assert len(G1) == 2660

    stats = Counter()

    model_reports = {
        model:Counter()
        for model in entry.MODELS
    }

    integrated = Counter()

    for ref in references:

        eid = ref["episode_id"]
        day = ref["session"]
        kind = ref["kind"]
        horizon = ref["terminal_minutes"]

        query = professor.lessons[eid]["features"]

        generated = {}

        for model in entry.MODELS:

            for target in ("structural","economic"):

                education = EDUCATION[
                    day,kind,horizon,target
                ]

                actual = professor.predict(
                    query,education,model
                )

                expected = ref[
                    target+"_predictions"
                ][model]

                assert actual["status"] == expected["status"],(
                    eid,horizon,model,target,"STATUS"
                )

                stats["prediction_status_parity"] += 1

                assert (
                    actual["training_count"]
                    == expected["training_count"]
                )

                stats["training_count_parity"] += 1

                if actual["status"] == "SCORED":

                    assert (
                        actual["neighbor_ids"]
                        == expected["neighbor_ids"]
                    ),(eid,horizon,model,target,"NEIGHBORS")

                    assert close(
                        actual["median_distance"],
                        expected["median_distance"]
                    )

                    assert (
                        set(actual["evidence"])
                        == set(expected["evidence"])
                    )

                    for key,value in actual["evidence"].items():

                        assert close(
                            value,
                            expected["evidence"][key]
                        ),(eid,horizon,model,target,key)

                    stats["scored_prediction_parity"] += 1

                else:

                    assert actual["evidence"] is None
                    assert expected["evidence"] is None

                    stats["unknown_prediction_parity"] += 1

                if target == "structural":

                    decision = entry.g1(actual)

                    assert decision == G1[
                        eid,horizon,model
                    ],(eid,horizon,model,"G1")

                    stats["G1_decision_parity"] += 1

                    model_reports[model][decision] += 1

                    generated[model] = actual

        result = entry.r2(
            generated["D1_STRUCTURAL"],
            generated["D3_COMBINED"]
        )

        d1 = G1[eid,horizon,"D1_STRUCTURAL"]
        d3 = G1[eid,horizon,"D3_COMBINED"]

        if "ENTER" in (d1,d3):
            expected_r2 = "ENTER"
        elif "UNKNOWN" in (d1,d3):
            expected_r2 = "UNKNOWN"
        else:
            expected_r2 = "REJECT"

        assert result == expected_r2

        integrated[result] += 1

        stats["R2_decision_parity"] += 1

    assert stats["prediction_status_parity"] == 5320
    assert stats["training_count_parity"] == 5320
    assert stats["scored_prediction_parity"] == 4738
    assert stats["unknown_prediction_parity"] == 582
    assert stats["G1_decision_parity"] == 2660
    assert stats["R2_decision_parity"] == 1330

    assert dict(model_reports["D1_STRUCTURAL"]) == {
        "ENTER":86,"REJECT":1092,"UNKNOWN":152
    }

    assert dict(model_reports["D3_COMBINED"]) == {
        "ENTER":94,"REJECT":1086,"UNKNOWN":150
    }

    show("PREDICTION VERIFICATION",dict(stats))

    for model,report in model_reports.items():

        show(model,dict(report))

    show("INTEGRATED R2 DECISIONS",dict(integrated))

    print("\n5. FINAL INTEGRITY VERIFICATION")

    verify_sources()

    print("Independent education populations: PASS")
    print("Independent normalization: PASS")
    print("Independent scored predictions: PASS")
    print("Independent G1 decisions: PASS")
    print("Integrated R2 decisions: PASS")
    print("Earlier-session isolation: PASS")

    print("Archived memberships used as inputs: NO")
    print("Archived scales used as inputs: NO")
    print("Archived predictions used as inputs: NO")

    print("Permanent entry professor accepted")
    print("Research-only component: YES")
    print("Protected prospective data accessed: NONE")
    print("Production modifications: NONE")
    print("Live orders: NONE")

    print("\nACADEMY-E005E.5.1B.4B COMPLETE")

if __name__ == "__main__":
    main()
