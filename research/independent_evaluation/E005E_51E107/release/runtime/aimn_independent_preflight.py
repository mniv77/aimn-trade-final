
"""Independent examination preflight.

First-cohort authorization preparation only.
No protected market data access.
No network operations.
"""

import hashlib
import json

from pathlib import Path
from datetime import datetime,timezone

from aimn_cohort_checkpoint import inspect

from aimn_cohort_completion_gate import (
    current_eligibility
)

VERSION="E005E.5.1E.10.3I.3A"

MODE="SEALED_PREFLIGHT_ONLY"

PACKAGE_PIN="0979651a1f977d53ee757b2da1c35d34c4ec3d125cd35332203be3e57781a07a"

BINDING_PIN="5815618ff9b5393509776f61af0cc6f4031f6c512c846cf195126cacaf46b6d5"

HISTORICAL_PIN="e2c43c1c2dcbdec9503e2f38ad53de6d4dcd1ea00817984caac02a21b964ce15"

ANCHOR_PIN="3f246b4ca790e85aea985712d54e696de153f251d1dd4e1ad2fb37db0b09c4a2"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def digest(path):

    return hashlib.sha256(
        Path(path).read_bytes()
    ).hexdigest()


def verify_package(directory):

    directory=Path(directory)

    path=directory/"PACKAGE_MANIFEST.json"

    require(
        digest(path)==PACKAGE_PIN,
        "Package manifest fingerprint mismatch"
    )

    manifest=json.loads(path.read_bytes())

    pins=manifest["package_file_sha256"]

    require(
        len(pins)==43,
        "Package inventory mismatch"
    )

    for name,pin in pins.items():

        require(
            digest(directory/name)==pin,
            "Package fingerprint mismatch: "+name
        )

    require(
        digest(
            directory/"aimn_evidence_journal_binding.py"
        )==BINDING_PIN,
        "Evidence binding fingerprint mismatch"
    )

    require(
        manifest["actual_acquisition_enabled"] is False,
        "Unexpected acquisition authorization"
    )

    require(
        manifest["authorized_protected_dates"]==[],
        "Unexpected protected date authorization"
    )

    policy=json.loads(
        (directory/"policy.json").read_bytes()
    )

    require(
        policy["authorized_protected_dates"]==[],
        "Protected policy dates not sealed"
    )

    require(
        policy["protocol_sha256"]==
        digest(directory/"protocol.json"),
        "Protocol fingerprint mismatch"
    )

    return manifest,policy


def verify_historical(database,anchor):

    require(
        digest(anchor)==ANCHOR_PIN,
        "Historical anchor fingerprint mismatch"
    )

    require(
        digest(database)==HISTORICAL_PIN,
        "Historical database fingerprint mismatch"
    )

    checkpoint=json.loads(
        Path(anchor).read_bytes()
    )

    journal=checkpoint["journal"]

    require(
        journal["sha256"]==HISTORICAL_PIN,
        "Historical checkpoint database mismatch"
    )

    require(
        Path(database).stat().st_size==
        journal["bytes"],
        "Historical database size mismatch"
    )

    state=inspect(database)

    require(
        state["sequence"]==journal["sequence"]==35186,
        "Historical sequence mismatch"
    )

    require(
        state["head"]==journal["head"],
        "Historical journal head mismatch"
    )

    require(
        digest(database)==HISTORICAL_PIN,
        "Historical database changed during inspection"
    )

    return {
        "sequence":state["sequence"],
        "head":state["head"],
        "database_sha256":HISTORICAL_PIN,
        "anchor_sha256":ANCHOR_PIN
    }


def first_cohort_preflight(
    directory,
    historical_database,
    historical_anchor,
    cohort_name
):

    manifest,policy=verify_package(directory)

    require(
        cohort_name==policy["cohorts"][0]["name"],
        "Only first-cohort preflight supported"
    )

    parent=verify_historical(
        historical_database,
        historical_anchor
    )

    eligibility=current_eligibility(
        policy,
        cohort_name,
        []
    )

    require(
        eligibility["calendar_eligible"] is True,
        "Calendar eligibility not established"
    )

    return {
        "version":VERSION,
        "cohort":cohort_name,
        "parent":parent,
        "policy_sha256":manifest["policy_sha256"],
        "calendar_eligible":True,
        "data_access_authorized":False,
        "execution_authorized":False,
        "completed_cohorts":[]
    }
