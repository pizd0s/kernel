#!/usr/bin/env python3
"""A tar of files of a tree, each under its path from the tree's root,
with no times and no owners: the same files are the same archive. A file
that is a link to one elsewhere, as what a build made is in its
directory, is that file under the link's path.

    tree.py <output.tar> <root> <file>...
"""
import io
import os
import sys
import tarfile
from pathlib import Path


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)

    output, root = Path(sys.argv[1]), Path(os.path.abspath(sys.argv[2]))
    output.parent.mkdir(parents=True, exist_ok=True)

    with tarfile.open(output, "w", format=tarfile.PAX_FORMAT) as archive:
        for path in sorted(Path(os.path.abspath(name)) for name in sys.argv[3:]):
            info = tarfile.TarInfo(path.relative_to(root).as_posix())
            content = path.read_bytes()
            info.size, info.mode = len(content), 0o755 if os.access(path, os.X_OK) else 0o644
            archive.addfile(info, io.BytesIO(content))


if __name__ == "__main__":
    main()
