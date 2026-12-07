"""Download libmspub's Windows tools (pub2xhtml.exe, pub2raw.exe) and their DLLs from MSYS2.

Packages come from the official MSYS2 UCRT64 repository. Each one is checked against the SHA-256
in the signed repository database, and dependencies are resolved from that database.

Usage:  python packaging/fetch_libmspub.py [dest]      (default dest: vendor/libmspub)
Result: dest/bin/*.exe + *.dll, and dest/licenses/<package>/... for the bundled components.
"""
from __future__ import annotations

import hashlib
import io
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

import zstandard

REPO = "https://mirror.msys2.org/mingw/ucrt64/"
DB = "ucrt64.db"
ROOT_PACKAGE = "mingw-w64-ucrt-x86_64-libmspub"
TOOLS = {"pub2xhtml.exe", "pub2raw.exe"}
# Pulled in only for building, or by tools we don't ship.
SKIP = {"mingw-w64-ucrt-x86_64-boost", "mingw-w64-ucrt-x86_64-boost-libs", "mingw-w64-ucrt-x86_64-python"}


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "pub2pdf-build"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def untar_zst(data: bytes) -> tarfile.TarFile:
    raw = zstandard.ZstdDecompressor().stream_reader(io.BytesIO(data)).read()
    return tarfile.open(fileobj=io.BytesIO(raw))


def read_db(cache: Path) -> dict[str, dict]:
    path = cache / DB
    if not path.exists():
        path.write_bytes(fetch(REPO + DB))
    data = path.read_bytes()
    if data[:4] == b"\x28\xb5\x2f\xfd":
        tf = untar_zst(data)
    else:
        tf = tarfile.open(fileobj=io.BytesIO(data))
    pkgs: dict[str, dict] = {}
    for m in tf.getmembers():
        if not m.name.endswith("/desc"):
            continue
        fields: dict[str, list[str]] = {}
        key = None
        for line in tf.extractfile(m).read().decode().splitlines():
            if line.startswith("%") and line.endswith("%"):
                key = line.strip("%"); fields[key] = []
            elif line and key:
                fields[key].append(line)
        name = fields["NAME"][0]
        pkgs[name] = {
            "file": fields["FILENAME"][0], "sha256": fields["SHA256SUM"][0],
            "version": fields["VERSION"][0], "license": fields.get("LICENSE", []),
            "depends": [d.split(">")[0].split("<")[0].split("=")[0] for d in fields.get("DEPENDS", [])],
        }
        for prov in fields.get("PROVIDES", []):
            pkgs.setdefault(prov.split("=")[0], pkgs[name])
    return pkgs


def resolve(pkgs: dict[str, dict]) -> list[str]:
    order, seen = [], set()

    def visit(name: str):
        if name in seen or name in SKIP:
            return
        seen.add(name)
        if name not in pkgs:
            raise SystemExit(f"package not in repository: {name}")
        for d in pkgs[name]["depends"]:
            visit(d)
        order.append(name)

    visit(ROOT_PACKAGE)
    return order


def main(dest: str = "vendor/libmspub") -> None:
    dest_p = Path(dest)
    cache = Path("build/msys2-cache")
    cache.mkdir(parents=True, exist_ok=True)
    pkgs = read_db(cache)
    names = resolve(pkgs)
    if dest_p.exists():
        shutil.rmtree(dest_p)
    (dest_p / "bin").mkdir(parents=True)
    manifest = []
    for name in names:
        p = pkgs[name]
        pkg_path = cache / p["file"]
        if not pkg_path.exists():
            pkg_path.write_bytes(fetch(REPO + p["file"]))
        data = pkg_path.read_bytes()
        if hashlib.sha256(data).hexdigest() != p["sha256"]:
            pkg_path.unlink()
            raise SystemExit(f"SHA-256 mismatch for {p['file']}")
        tf = untar_zst(data)
        for m in tf.getmembers():
            if not m.isfile():
                continue
            parts = m.name.split("/")
            base = parts[-1]
            if len(parts) == 3 and parts[1] == "bin" and (base.lower().endswith(".dll") or base in TOOLS):
                (dest_p / "bin" / base).write_bytes(tf.extractfile(m).read())
            elif len(parts) >= 4 and parts[1] == "share" and (
                    parts[2] == "licenses" or base.upper().startswith(("LICENSE", "COPYING", "NOTICE"))):
                # share/licenses/<pkg>/..., or a licence file elsewhere under share/ (ICU keeps its own)
                sub = Path(*parts[3:]) if parts[2] == "licenses" else Path(name.rsplit("-", 1)[-1], base)
                out = dest_p / "licenses" / sub
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(tf.extractfile(m).read())
        manifest.append(f"{name} {p['version']}  ({', '.join(p['license'])})")
        print("ok", name, p["version"])
    (dest_p / "PACKAGES.txt").write_text(
        "Components from the MSYS2 UCRT64 repository (" + REPO + "):\n\n" + "\n".join(manifest) + "\n",
        encoding="utf-8")
    missing = TOOLS - {f.name for f in (dest_p / "bin").iterdir()}
    if missing:
        raise SystemExit(f"tools missing from the package: {missing}")


if __name__ == "__main__":
    main(*sys.argv[1:])
