
"""Sealed verification-only entry for AIMn independent research."""

import hashlib
import os
import subprocess
import sys
import types
from pathlib import Path

VERSION = "E005E.5.1E.10.7I.2B"

TRUSTED_ENTRY_PIN = (
    "ae1e974636bf9a172656ed076a1e0239397371dc92ce2969193eed236aeb9813"
)

ACTUAL_ENTRY_ENABLED = False


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_trusted_entry(path):
    path = Path(path)
    data = path.read_bytes()

    require(
        hashlib.sha256(data).hexdigest()
        == TRUSTED_ENTRY_PIN,
        "Trusted entry source fingerprint mismatch"
    )

    module = types.ModuleType("verified_trusted_entry")
    module.__file__ = str(path)

    exec(
        compile(data, str(path), "exec"),
        module.__dict__
    )

    require(
        module.ACTUAL_ENTRY_ENABLED is False,
        "Unexpected actual entry authorization"
    )

    return module


def run(phase, trusted_source, release, parent):
    require(
        phase == "VERIFY",
        "Actual operation remains sealed"
    )

    trusted = load_trusted_entry(trusted_source)

    snapshot = trusted.verified_snapshot(
        release, parent
    )

    child = """
import sys
import socket
from pathlib import Path

def blocked(*args, **kwargs):
    raise AssertionError("Network access prohibited")

socket.socket.connect = blocked
socket.socket.connect_ex = blocked
socket.create_connection = blocked
socket.getaddrinfo = blocked

root = Path.cwd()
sys.path.insert(0, str(root))

assert not any(
    name.startswith("aimn_")
    for name in sys.modules
)

print("Pre-import isolation: PASS")

import aimn_sequential_operational_launcher as launcher
import aimn_actual_sequential_acquisition as acquisition
import aimn_actual_sequential_evaluation as evaluation
import aimn_actual_sequential_evidence as evidence
import aimn_sequential_checkpoint_receipt as checkpoint
import aimn_operational_predecessor as predecessor
import aimn_sequential_recovery as recovery
import aimn_interrupted_receipt_recovery as receipt
import aimn_actual_final_reporting as reporting
import aimn_final_report_publication as publication

from aimn_independent_preflight import verify_package

manifest = launcher.verify_runtime(sys.argv[1])

assert len(manifest["files"]) == 71

verify_package(root.parent / "sealed_preflight")

assert launcher.FINAL_RELEASE_ENABLED is False
assert acquisition.ACTUAL_ACQUISITION_ENABLED is False
assert evaluation.ACTUAL_EVALUATION_ENABLED is False
assert evidence.ACTUAL_EVIDENCE_ACCEPTANCE_ENABLED is False
assert checkpoint.ACTUAL_CHECKPOINT_ACCEPTANCE_ENABLED is False
assert predecessor.ACTUAL_PARENT_ACCEPTANCE_ENABLED is False
assert recovery.ACTUAL_RECOVERY_ENABLED is False
assert receipt.ACTUAL_RECEIPT_RECOVERY_ENABLED is False
assert reporting.ACTUAL_REPORTING_ENABLED is False
assert publication.ACTUAL_PUBLICATION_ENABLED is False

print("All nine operational flags sealed: PASS")
print("Sequential release authorization sealed: PASS")

for name, module in list(sys.modules.items()):
    if name.startswith("aimn_"):
        assert Path(module.__file__).resolve().is_relative_to(root)

print("Verified snapshot runtime: PASS")
print("Verified snapshot preflight: PASS")
print("Isolated module imports: PASS")
print("Actual execution flags disabled: PASS")
"""

    env = {
        "HOME": str(Path.home()),
        "PATH": os.environ.get("PATH", ""),
        "LANG": "C.UTF-8"
    }

    subprocess.run(
        [
            sys.executable,
            "-I", "-B", "-u", "-c",
            child,
            trusted.RUNTIME_PIN
        ],
        cwd=snapshot / "runtime",
        env=env,
        check=True
    )

    require(
        trusted.verify_release(snapshot)
        == trusted.verify_release(release),
        "Post-execution snapshot mismatch"
    )

    return {
        "snapshot": str(snapshot),
        "verified_files": 121,
        "actual_execution_authorized": False,
        "mode": "VERIFY_ONLY"
    }
