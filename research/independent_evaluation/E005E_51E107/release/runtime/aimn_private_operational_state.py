
"""Private research operational state verification."""

import os
import stat
from pathlib import Path

VERSION = "E005E.5.1E.10.6F.2"
MODE = "PRIVATE_RESEARCH_STATE_ONLY"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_directory(path):
    path = Path(path)
    info = path.lstat()

    require(
        stat.S_ISDIR(info.st_mode),
        "Unsafe directory type"
    )
    require(
        info.st_uid == os.geteuid(),
        "Directory owner mismatch"
    )
    require(
        stat.S_IMODE(info.st_mode) == 0o700,
        "Directory permissions must be 0700"
    )

    return path


def verify_file(path):
    path = Path(path)
    info = path.lstat()

    require(
        stat.S_ISREG(info.st_mode),
        "Unsafe file type"
    )
    require(
        info.st_uid == os.geteuid(),
        "File owner mismatch"
    )
    require(
        stat.S_IMODE(info.st_mode) == 0o600,
        "File permissions must be 0600"
    )
    require(
        info.st_nlink == 1,
        "Hard-linked file prohibited"
    )

    return path


def private_directory(parent, name):
    parent = verify_directory(parent)

    require(
        isinstance(name, str)
        and bool(name)
        and name not in (".", "..")
        and Path(name).name == name
        and "/" not in name,
        "Invalid directory name"
    )

    target = parent / name

    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        pass

    return verify_directory(target)


def verify_tree(root):
    root = verify_directory(root)

    count = 0
    pending = [root]

    while pending:
        directory = pending.pop()

        for path in directory.iterdir():
            info = path.lstat()

            if stat.S_ISDIR(info.st_mode):
                pending.append(
                    verify_directory(path)
                )
            else:
                verify_file(path)
                count += 1

    return count
