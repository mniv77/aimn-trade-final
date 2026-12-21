"""
AIMn Research Storage Utility
Version 1.0

Lossless JSON and gzip research storage.
Original content SHA256 preservation.
Research only.
"""

import gzip
import hashlib
import json

from pathlib import Path


def resolve(path):

    path = Path(path)

    if path.is_file():
        return path

    if path.suffix != ".gz":

        compressed = Path(str(path) + ".gz")

        if compressed.is_file():
            return compressed

    raise FileNotFoundError(str(path))


def open_content(path):

    actual = resolve(path)

    if actual.suffix == ".gz":
        return gzip.open(actual, "rb")

    return actual.open("rb")


def content_sha256(path):

    h = hashlib.sha256()

    with open_content(path) as f:

        for block in iter(
            lambda: f.read(1024*1024),
            b""
        ):
            h.update(block)

    return h.hexdigest()


def load_json(path, expected_sha256=None):

    with open_content(path) as f:
        data = f.read()

    if expected_sha256 is not None:

        actual = hashlib.sha256(data).hexdigest()

        if actual != expected_sha256:
            raise ValueError(
                "Research fingerprint mismatch: "
                + str(path)
            )

    return json.loads(data)


def verify(path, expected_sha256):

    actual = content_sha256(path)

    if actual != expected_sha256:

        raise ValueError(
            "Research fingerprint mismatch: "
            + str(path)
        )

    return True


def write_json_gzip(path, data, compresslevel=6):
    """
    Write JSON incrementally into a gzip archive.
    Verify exact decompressed content.
    Refuse to overwrite existing research.
    """

    import os

    path = Path(path)

    if path.suffix != ".gz":
        path = Path(str(path) + ".gz")

    logical = Path(str(path)[:-3])

    temporary = Path(str(path) + ".partial")

    if (
        path.exists()
        or logical.exists()
        or temporary.exists()
    ):
        raise FileExistsError(str(path))

    h = hashlib.sha256()

    encoder = json.JSONEncoder(
        ensure_ascii=True,
        allow_nan=False,
        separators=(",", ":")
    )

    created = False

    try:

        with temporary.open("xb") as raw:

            created = True

            with gzip.GzipFile(
                fileobj=raw,
                mode="wb",
                compresslevel=compresslevel,
                mtime=0,
                filename=""
            ) as z:

                for chunk in encoder.iterencode(data):

                    block = chunk.encode("utf-8")

                    h.update(block)

                    z.write(block)

                h.update(b"\n")
                z.write(b"\n")

            raw.flush()
            os.fsync(raw.fileno())

        expected = h.hexdigest()

        restored = hashlib.sha256()

        with gzip.open(temporary, "rb") as z:

            for block in iter(
                lambda: z.read(1024*1024),
                b""
            ):
                restored.update(block)

        if restored.hexdigest() != expected:

            raise ValueError(
                "Compressed output fingerprint mismatch"
            )

        if logical.exists():
            raise FileExistsError(str(logical))

        # Publish without replacing an existing archive.
        os.link(temporary, path)
        temporary.unlink()

    except BaseException:

        if created:
            temporary.unlink(missing_ok=True)

        raise

    return {
        "archive_path": str(path),
        "content_sha256": expected,
        "compressed_bytes": path.stat().st_size
    }
