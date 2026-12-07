"""End-to-end check of a build: the bundled Publisher reader runs, the repair step works, and
Edge prints a two-page document to PDF at the right page size.

Run with `Pub2PDF.exe --self-test [report.txt]` (or `python -m pub2pdf --self-test`).
Exit code 0 means every check passed.
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path


def run(report: str | None = None) -> int:
    lines: list[str] = []
    ok = True

    def check(name: str, cond: bool):
        nonlocal ok
        ok = ok and cond
        lines.append(f"{'PASS' if cond else 'FAIL'}  {name}")

    try:
        from pub2pdf import __version__, convert, sample

        lines.append(f"Pub2PDF {__version__} self-test")
        tools = convert.tools_dir()
        check("Publisher reader bundled", all((tools / t).exists() for t in ("pub2xhtml.exe", "pub2raw.exe")))
        r = subprocess.run([str(tools / "pub2xhtml.exe"), "--version"], capture_output=True, timeout=60,
                           creationflags=convert.NO_WINDOW)
        # (its --version text says "pub2raw": an upstream typo)
        check("Publisher reader starts (all DLLs present)", r.returncode == 0 and b"0." in r.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "not-publisher.pub"
            bad.write_bytes(b"this is not a Publisher file")
            try:
                with convert.Converter() as c:
                    c.convert(bad, Path(tmp) / "bad.pdf")
                rejected = False
            except convert.ConversionError:
                rejected = True
            check("non-Publisher file rejected cleanly", rejected and not (Path(tmp) / "bad.pdf").exists())

            doc = convert.repair(sample.XHTML, sample.RAW)
            check("text re-placed and aligned", 'text-anchor="middle"' in doc and 'text-anchor="end"' in doc)
            check("picture fills stretched", 'patternUnits="objectBoundingBox"' in doc)
            check("EMF images replaced", "image/emf" not in doc)
            check("font sizes in points", 'font-size="24"' in doc)

            check("Microsoft Edge found", convert.find_edge().exists())
            page = Path(tmp) / "page.xhtml"
            page.write_text(doc, encoding="utf-8")
            pdf = Path(tmp) / "out.pdf"
            convert.print_to_pdf(page, pdf, Path(tmp) / "edge-profile")
            data = pdf.read_bytes()
            pages = len(re.findall(rb"/Type\s*/Page[^s]", data))
            boxes = {tuple(round(float(v)) for v in m.groups())
                     for m in re.finditer(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)\s*\]", data)}
            check(f"PDF printed by Edge ({pages} pages)", pages == 2)
            check("A4 page size kept", boxes == {(595, 842)})
    except Exception:
        ok = False
        lines.append("FAIL  exception:\n" + traceback.format_exc())
    lines.append("RESULT: " + ("OK" if ok else "FAILED"))
    text = "\n".join(lines) + "\n"
    if report:
        Path(report).write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(run(sys.argv[1] if len(sys.argv) > 1 else None))
