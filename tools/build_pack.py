"""Build the text-only scenario pack zip.

Usage:
    python -m tools.build_pack --version X.Y.Z [--out dist]

The pack holds scenario YAML, seed YAML, the generated index and LICENSE. It never holds
audio (decision D9): any other file under scenarios/ or seeds/ stops the build.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import zipfile
from pathlib import Path

from parakh.scenario import ScenarioError
from tools.pack_index import INDEX_PATH, render_index

_VERSION = re.compile(r"\d+\.\d+\.\d+")
_FIXED_TIME = (1980, 1, 1, 0, 0, 0)


class PackError(Exception):
    """The pack cannot be built."""


def pack_files(root: Path) -> list[Path]:
    """Return the files to ship, relative to root and sorted. Raise PackError on non-text."""
    root = Path(root)
    found: list[Path] = []
    for top in ("scenarios", "seeds"):
        for path in sorted((root / top).rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root)
            if path.suffix != ".yaml" and rel != INDEX_PATH:
                raise PackError(f"{rel.as_posix()}: only .yaml files belong in the pack")
            found.append(rel)
    if (root / "LICENSE").is_file():
        found.append(Path("LICENSE"))
    return sorted(found, key=lambda p: p.as_posix())


def _info(name: str, mode: int) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=_FIXED_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = mode << 16
    return info


def build_pack(root: Path, version: str, out_dir: Path) -> Path:
    """Write out_dir/parakh-scenarios-<version>.zip and return its path."""
    root = Path(root)
    if not _VERSION.fullmatch(version):
        raise PackError(f"version {version!r} must look like 1.2.3")
    try:
        expected = render_index(root)
    except ScenarioError as exc:
        raise PackError(str(exc)) from exc
    try:
        current = (root / INDEX_PATH).read_bytes().decode("utf-8").replace("\r\n", "\n")
    except (OSError, UnicodeDecodeError):
        current = None
    if current != expected:
        raise PackError(f"{INDEX_PATH.as_posix()} is out of date; run python -m tools.pack_index")
    files = pack_files(root)
    top = f"parakh-scenarios-{version}"
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{top}.zip"
    with zipfile.ZipFile(target, "w") as z:
        z.writestr(_info(f"{top}/", 0o755 | 0o40000), b"")
        for rel in files:
            # LF always: a CRLF checkout must give the same sha256 as a clone.
            data = (root / rel).read_bytes().replace(b"\r\n", b"\n")
            z.writestr(_info(f"{top}/{rel.as_posix()}", 0o644), data)
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m tools.build_pack")
    parser.add_argument("--version", required=True)
    parser.add_argument("--out", type=Path, default=Path("dist"))
    parser.add_argument("--root", type=Path, default=Path("."), help="repository root")
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        target = build_pack(args.root, args.version, args.out)
    except PackError as exc:
        print(exc, file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"cannot write the pack: {type(exc).__name__}: {exc.strerror}", file=sys.stderr)
        return 2
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    print(f"wrote {target} sha256 {digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
