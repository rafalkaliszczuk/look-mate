"""Normalize source archive metadata so identical commits build identical sdists."""

import gzip
import os
import sys
import tarfile
import tempfile
from pathlib import Path


def normalize(path: Path, epoch: int) -> None:
    original_mode = path.stat().st_mode & 0o777
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        normalized_path = Path(temporary.name)
        with gzip.GzipFile(
            filename="", fileobj=temporary, mode="wb", mtime=epoch
        ) as compressed:
            with tarfile.open(path, "r:gz") as source:
                with tarfile.open(
                    fileobj=compressed, mode="w", format=tarfile.PAX_FORMAT
                ) as normalized:
                    for member in sorted(
                        source.getmembers(), key=lambda item: item.name
                    ):
                        info = tarfile.TarInfo(member.name)
                        info.type = member.type
                        info.mode = member.mode
                        info.mtime = epoch
                        info.uid = 0
                        info.gid = 0
                        info.uname = ""
                        info.gname = ""
                        info.linkname = member.linkname
                        info.pax_headers = {}
                        payload = (
                            source.extractfile(member) if member.isfile() else None
                        )
                        info.size = member.size if member.isfile() else 0
                        normalized.addfile(info, payload)

    normalized_path.chmod(original_mode)
    os.replace(normalized_path, path)


if __name__ == "__main__":
    normalize(Path(sys.argv[1]), int(sys.argv[2]))
