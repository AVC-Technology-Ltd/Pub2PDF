"""Command-line conversion, for scripts and batch jobs:

    Pub2PDF.exe --convert <file.pub | folder> ... [--out DIR] [--overwrite] [--log FILE]

Folders are searched with their subfolders. Exit code 0 when every file converted (or was
skipped because its PDF exists), 1 if any failed, 2 for bad arguments.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from pub2pdf.convert import ConversionError, Converter, output_path


def run(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="Pub2PDF.exe --convert", add_help=True)
    ap.add_argument("paths", nargs="+", help=".pub files or folders")
    ap.add_argument("--out", help="folder for the PDFs (default: next to each .pub file)")
    ap.add_argument("--overwrite", action="store_true", help="replace PDFs that already exist")
    ap.add_argument("--log", help="also write the results to this file")
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0

    lines: list[str] = []

    def say(s: str):
        lines.append(s)
        if sys.stdout:  # None in the windowed .exe unless output is redirected
            print(s, flush=True)

    files: list[Path] = []
    for p in map(Path, args.paths):
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() == ".pub")
        elif p.is_file():
            files.append(p)
        else:
            say(f"[skip] {p} (not found)")
    ok = failed = skipped = 0
    with Converter() as conv:
        for src in files:
            pdf = output_path(src, args.out)
            if pdf.exists() and not args.overwrite:
                say(f"[skip] {src} (PDF exists; use --overwrite)")
                skipped += 1
                continue
            try:
                conv.convert(src, pdf)
            except (ConversionError, OSError) as e:
                say(f"[fail] {src}: {e}")
                failed += 1
            else:
                say(f"[ ok ] {src} -> {pdf}")
                ok += 1
    say(f"Done: {ok} converted, {skipped} skipped, {failed} failed.")
    if args.log:
        Path(args.log).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if failed or not files else 0
