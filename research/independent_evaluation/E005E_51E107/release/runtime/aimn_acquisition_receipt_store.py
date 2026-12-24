
"""Private acquisition receipt publication and verification."""

from pathlib import Path
from aimn_private_operational_state import (
    verify_directory, verify_tree
)
from aimn_atomic_evidence_store import (
    publish, verify_published
)
from aimn_acquisition_receipt import (
    build_receipt, verify_receipt, digest
)

VERSION = "E005E.5.1E.10.6F.3C"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def publish_receipt(
    parent, context, acquisition, mode
):
    parent = verify_directory(parent)
    verify_tree(parent)

    name = context["cohort"]

    require(
        name == "AM3_AP",
        "Unexpected receipt cohort"
    )

    target = parent / name

    require(
        not target.exists()
        and not target.is_symlink(),
        "Receipt already exists"
    )

    data = build_receipt(
        context, acquisition, mode
    )

    published = publish(
        parent,
        name,
        {"receipt.json": data}
    )

    verify_tree(published)
    verify_published(published)

    require(
        (published / "receipt.json").read_bytes() == data,
        "Published receipt mismatch"
    )

    return {
        "publication": str(published),
        "receipt_sha256": digest(data),
        "mode": mode,
        "execution_authorized": False
    }


def recover_receipt(
    parent, external_pin,
    context, acquisition, mode
):
    parent = verify_directory(parent)
    verify_tree(parent)

    require(
        context["cohort"] == "AM3_AP",
        "Unexpected receipt cohort"
    )

    target = parent / context["cohort"]

    require(
        target.is_dir()
        and not target.is_symlink(),
        "Receipt publication missing"
    )

    verify_tree(target)
    verify_published(target)

    require(
        {p.name for p in target.iterdir()} == {
            "receipt.json", "COMMIT.json"
        },
        "Unexpected receipt publication inventory"
    )

    return verify_receipt(
        (target / "receipt.json").read_bytes(),
        external_pin,
        context,
        acquisition,
        mode
    )
