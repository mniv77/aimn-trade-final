
"""Verify sealed AIMn software before importing research modules."""

import hashlib
import json
import os
import stat
import tempfile
from pathlib import Path

VERSION = "E005E.5.1E.10.7I.2B"

RELEASE_PIN = (
    "9e4cdc68bd06aeb4e1357176c5b135fc698dad1b0a39a7dec35f0ff96b69ebf4"
)

RUNTIME_PIN = (
    "947b8e325f2e14c685507e4a4b90e714489dcb82e02528163b700d2fb5e836e3"
)

ACTUAL_ENTRY_ENABLED = False


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def private_directory(path):
    path = Path(path)
    info = path.lstat()

    require(
        stat.S_ISDIR(info.st_mode)
        and info.st_uid == os.geteuid()
        and stat.S_IMODE(info.st_mode) == 0o700,
        "Unsafe release directory"
    )

    return path


def private_file(info):
    require(
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.geteuid()
        and stat.S_IMODE(info.st_mode) == 0o600
        and info.st_nlink == 1,
        "Unsafe release file"
    )


def read_file(path):
    private_file(path.lstat())

    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW
    )

    with os.fdopen(fd, "rb") as f:
        private_file(os.fstat(f.fileno()))
        return f.read()


def verify_release(root):
    root = Path(root).absolute()

    require(
        root.resolve() == root,
        "Unsafe release path"
    )

    private_directory(root)

    mp = root / "CLEAN_RELEASE_MANIFEST.json"
    raw = read_file(mp)

    require(
        digest(raw) == RELEASE_PIN,
        "Trusted release fingerprint mismatch"
    )

    manifest = json.loads(raw)

    for field in (
        "actual_release_enabled",
        "actual_acquisition_enabled",
        "actual_execution_enabled",
        "actual_reporting_enabled",
        "actual_receipt_recovery_enabled",
        "protected_data_included",
        "simulation_outputs_included",
        "credentials_included",
        "databases_included"
    ):
        require(
            manifest[field] is False,
            "Unexpected release authorization"
        )

    require(
        manifest["research_only"] is True
        and manifest["orders"] is False,
        "Unexpected operational authorization"
    )

    require(
        manifest["runtime_files"] == 72
        and manifest["sealed_preflight_files"] == 47
        and manifest["qualification_record_files"] == 1,
        "Unexpected sequential release inventory"
    )

    require(
        manifest["runtime_manifest_sha256"] == RUNTIME_PIN,
        "Unexpected runtime manifest identity"
    )

    expected = manifest["files"]

    require(
        len(expected) == 120,
        "Unexpected release inventory size"
    )

    actual = set()
    pending = [root]

    while pending:
        directory = pending.pop()

        for path in directory.iterdir():
            info = path.lstat()

            if stat.S_ISDIR(info.st_mode):
                pending.append(private_directory(path))
            else:
                private_file(info)
                actual.add(str(path.relative_to(root)))

    require(
        actual == set(expected) | {mp.name},
        "Unexpected release inventory"
    )

    verified = {mp.name: raw}

    for name, pin in sorted(expected.items()):
        relative = Path(name)

        require(
            not relative.is_absolute()
            and ".." not in relative.parts,
            "Unsafe inventory path"
        )

        data = read_file(root / relative)

        require(
            digest(data) == pin,
            "Software fingerprint mismatch: " + name
        )

        verified[name] = data

    require(
        digest(verified["runtime/LAUNCHER_MANIFEST.json"])
        == RUNTIME_PIN,
        "Trusted runtime fingerprint mismatch"
    )

    return verified


def verified_snapshot(release, private_parent):
    parent = private_directory(private_parent)

    verified = verify_release(release)

    target = Path(tempfile.mkdtemp(
        prefix="VERIFIED_SNAPSHOT-", dir=parent
    ))

    for name, data in sorted(verified.items()):
        destination = target / name

        destination.parent.mkdir(
            mode=0o700,
            parents=True,
            exist_ok=True
        )

        with destination.open("xb") as f:
            f.write(data)

        destination.chmod(0o600)

    require(
        verify_release(target) == verified,
        "Verified snapshot mismatch"
    )

    return target
