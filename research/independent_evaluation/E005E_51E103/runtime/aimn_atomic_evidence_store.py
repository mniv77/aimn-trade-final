
"""Crash-safe independent evidence publication.

Local filesystem evidence storage only.
No market acquisition or trading operations.
"""

import os
import json
import hashlib
import tempfile
import fcntl

from pathlib import Path

VERSION="E005E.5.1E.10.3G.4B"

MODE="ATOMIC_EVIDENCE_STORAGE"


def require(condition,message):

    if not condition:
        raise ValueError(message)


def digest(data):

    return hashlib.sha256(data).hexdigest()


def sync_directory(path):

    fd=os.open(path,os.O_RDONLY|os.O_DIRECTORY)

    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_synced(path,data):

    require(
        isinstance(data,bytes),
        "Evidence bytes required"
    )

    fd=os.open(
        path,
        os.O_WRONLY|os.O_CREAT|os.O_EXCL,
        0o600
    )

    with os.fdopen(fd,"wb") as f:

        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def valid_name(name):

    return (
        isinstance(name,str)
        and bool(name)
        and Path(name).name==name
        and name not in (".","..","COMMIT.json")
        and not name.startswith(".")
    )


def verify_published(path):

    path=Path(path)

    require(
        path.is_dir() and not path.is_symlink(),
        "Evidence directory missing"
    )

    marker=path/"COMMIT.json"

    require(
        marker.is_file() and not marker.is_symlink(),
        "Evidence commit marker missing"
    )

    manifest=json.loads(marker.read_bytes())

    require(
        manifest["version"]==VERSION,
        "Evidence version mismatch"
    )

    require(
        manifest["status"]=="COMPLETE",
        "Evidence publication incomplete"
    )

    files=manifest["files"]

    require(
        isinstance(files,dict) and bool(files),
        "Empty evidence inventory"
    )

    require(
        set(p.name for p in path.iterdir())==
        set(files)|{"COMMIT.json"},
        "Evidence file inventory mismatch"
    )

    for name,record in files.items():

        require(valid_name(name),"Invalid evidence filename")

        file=path/name

        require(
            file.is_file() and not file.is_symlink(),
            "Evidence file missing"
        )

        data=file.read_bytes()

        require(
            len(data)==record["bytes"],
            "Evidence file size mismatch"
        )

        require(
            digest(data)==record["sha256"],
            "Evidence fingerprint mismatch"
        )

    return manifest


def publish(parent,name,files,fail_after=None):

    parent=Path(parent)

    require(
        valid_name(name),
        "Invalid publication name"
    )

    require(
        isinstance(files,dict) and bool(files),
        "Empty evidence publication"
    )

    for filename,data in files.items():

        require(
            valid_name(filename),
            "Invalid evidence filename"
        )

        require(
            isinstance(data,bytes),
            "Evidence bytes required"
        )

    target=parent/name

    lock=parent/".publication.lock"

    fd=os.open(
        lock,os.O_CREAT|os.O_RDWR,0o600
    )

    try:

        fcntl.flock(fd,fcntl.LOCK_EX)

        require(
            not target.exists()
            and not target.is_symlink(),
            "Evidence already published"
        )

        staging=Path(tempfile.mkdtemp(
            prefix=".pending-",
            dir=parent
        ))

        inventory={}

        for i,(filename,data) in enumerate(
            sorted(files.items()),1
        ):

            write_synced(staging/filename,data)

            inventory[filename]={
                "bytes":len(data),
                "sha256":digest(data)
            }

            if fail_after==i:

                raise RuntimeError(
                    "Simulated acquisition interruption"
                )

        manifest={
            "version":VERSION,
            "status":"COMPLETE",
            "files":inventory
        }

        marker=json.dumps(
            manifest,
            sort_keys=True,
            separators=(",",":"),
            allow_nan=False
        ).encode()

        write_synced(
            staging/"COMMIT.json",
            marker
        )

        sync_directory(staging)

        require(
            verify_published(staging)==manifest,
            "Staged evidence verification failed"
        )

        if fail_after==0:

            raise RuntimeError(
                "Simulated pre-publication interruption"
            )

        os.rename(staging,target)

        sync_directory(parent)

        require(
            verify_published(target)==manifest,
            "Published evidence verification failed"
        )

        return target

    finally:

        fcntl.flock(fd,fcntl.LOCK_UN)
        os.close(fd)
