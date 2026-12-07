"""Publisher (.pub) -> PDF.

1. libmspub's pub2xhtml.exe reads the .pub file and writes XHTML with one SVG drawing per page;
   pub2raw.exe dumps the same document as plain text, which gives the real text-box geometry.
2. repair() fixes the problems in librevenge's SVG output (text placement and alignment,
   tiled picture fills, EMF/WMF images, font sizes in inches in older versions).
3. Microsoft Edge, run headless, prints the page to PDF.
"""
from __future__ import annotations

import base64
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import winreg
from dataclasses import dataclass, field
from pathlib import Path

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# 1x1 fully transparent pixel
TRANSPARENT_PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGNgYGBgAAAABQABpfZFQAAAAABJRU5ErkJggg=="


class ConversionError(Exception):
    pass


class Cancelled(Exception):
    pass


# --------------------------------------------------------------------------- tools
def tools_dir() -> Path:
    """Folder holding pub2xhtml.exe / pub2raw.exe and their DLLs."""
    here = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    for cand in (here / "libmspub", here / "vendor" / "libmspub" / "bin"):
        if (cand / "pub2xhtml.exe").exists():
            return cand
    raise ConversionError("The Publisher reader (libmspub) is missing. Reinstall Pub2PDF, or when running "
                          "from source run:  python packaging/fetch_libmspub.py")


def find_edge() -> Path:
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe") as k:
                p = Path(winreg.QueryValue(k, None))
                if p.exists():
                    return p
        except OSError:
            pass
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            p = Path(base) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if p.exists():
                return p
    raise ConversionError("Microsoft Edge was not found. Pub2PDF uses Edge to create the PDF.")


def _run_tool(name: str, src: Path, timeout: int = 120) -> bytes:
    exe = tools_dir() / name
    try:
        r = subprocess.run([str(exe), str(src)], capture_output=True, timeout=timeout,
                           cwd=str(exe.parent), creationflags=NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise ConversionError("Reading the file took too long.") from None
    if r.returncode != 0 or not r.stdout.strip():
        raise ConversionError("This file could not be read. It may not be a Publisher file, or it may be "
                              "damaged or from a version libmspub doesn't support.")
    return r.stdout


# --------------------------------------------------------------------------- raw geometry
def _inches(v: str | None) -> float:
    if not v:
        return 0.0
    m = re.match(r"\s*(-?[\d.]+)\s*(in|pt|cm|mm)?", v)
    if not m:
        return 0.0
    n = float(m.group(1))
    return {"pt": n / 72, "cm": n / 2.54, "mm": n / 25.4}.get(m.group(2) or "in", n)


@dataclass
class Para:
    align: str = ""
    sizes: list[float] = field(default_factory=list)  # font size of each span, in points


@dataclass
class TextBox:
    x: float; y: float; w: float; h: float
    pad_t: float; pad_b: float; pad_l: float; pad_r: float
    valign: str = ""
    paras: list[Para] = field(default_factory=list)


_CALL = re.compile(r"^\s*(\w+)\s*\((.*)\)\s*$")
_PROP = re.compile(r"([\w:-]+):\s*([^,]*)")


def read_text_boxes(raw: str) -> list[TextBox]:
    boxes: list[TextBox] = []
    cur: TextBox | None = None
    para: Para | None = None
    for line in raw.splitlines():
        m = _CALL.match(line)
        if not m:
            if line.strip().startswith("endTextObject"):
                cur = para = None
            continue
        name, props = m.group(1), {k: v.strip() for k, v in _PROP.findall(m.group(2))}
        if name == "startTextObject":
            cur = TextBox(_inches(props.get("svg:x")), _inches(props.get("svg:y")),
                          _inches(props.get("svg:width")), _inches(props.get("svg:height")),
                          _inches(props.get("fo:padding-top")), _inches(props.get("fo:padding-bottom")),
                          _inches(props.get("fo:padding-left")), _inches(props.get("fo:padding-right")),
                          props.get("draw:textarea-vertical-align", ""))
            boxes.append(cur)
            para = None
        elif name == "openParagraph" and cur:
            para = Para(props.get("fo:text-align", ""))
            cur.paras.append(para)
        elif name == "openSpan" and para:
            fs = props.get("fo:font-size")
            para.sizes.append(_inches(fs) * 72 if fs else 10.0)
    return boxes


# --------------------------------------------------------------------------- SVG repair
def _num(v: float) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".")


def _metafile_to_png(b64: str) -> str:
    """Render an EMF/WMF image to PNG (Pillow can do this on Windows); blank it if that fails."""
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(base64.b64decode(b64)))
        try:
            im.load(dpi=200)
        except TypeError:
            im.load()
        if im.width * im.height > 40_000_000:
            raise ValueError("too large")
        im = im.convert("RGBA")
        if all(lo == hi for lo, hi in im.getextrema()[:3]):
            raise ValueError("blank metafile")  # nothing drawn: Pillow returns a solid fill
        out = io.BytesIO()
        im.save(out, "PNG")
        return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
    except Exception:
        return "data:image/png;base64," + TRANSPARENT_PNG


def fix_svg(doc: str) -> str:
    # Font sizes written in inches (librevenge < 0.0.7) -> points.
    def size(m):
        v = float(m.group(2))
        return m.group(1) + _num(round(v * 72 if v < 4 else v, 2)) + m.group(3)
    doc = re.sub(r'(<(?:svg:)?tspan\b[^>]*?\sfont-size=")([\d.]+)(")', size, doc)
    # Picture fills are fixed 100x100 tiles: stretch each to its frame.
    doc = re.sub(
        r'<((?:svg:)?)pattern\b([^>]*?)\spatternUnits="userSpaceOnUse"\s+width="[^"]*"\s+height="[^"]*"\s*>'
        r'(\s*)<((?:svg:)?)image\s+x="[^"]*"\s+y="[^"]*"\s+width="[^"]*"\s+height="[^"]*"',
        r'<\1pattern\2 patternUnits="objectBoundingBox" patternContentUnits="objectBoundingBox" width="1" '
        r'height="1">\3<\4image x="0" y="0" width="1" height="1" preserveAspectRatio="none"', doc)
    # Browsers can't show EMF/WMF.
    doc = re.sub(r"data:image/(?:x-)?(?:emf|wmf);base64,([A-Za-z0-9+/=\s]+)",
                 lambda m: _metafile_to_png(re.sub(r"\s", "", m.group(1))), doc)
    return doc


def fix_text_layout(doc: str, boxes: list[TextBox]) -> str:
    """librevenge puts each text baseline at the bottom of its box and drops alignment and paragraph
    breaks. Re-place each <text> from the real geometry: one line per paragraph."""
    texts = list(re.finditer(r"<((?:svg:)?)text\b[^>]*>.*?</\1text>", doc, re.S))
    if len(texts) != len(boxes):
        return doc
    out, last = [], 0
    for t, b in zip(texts, boxes):
        pre = t.group(1)
        tspans = list(re.finditer(rf"<{pre}tspan\b([^>]*)>(.*?)</{pre}tspan>", t.group(0), re.S))
        if not b.paras or len(tspans) != sum(len(p.sizes) for p in b.paras):
            continue
        line_h = [max(p.sizes, default=10.0) for p in b.paras]
        total = sum(s * 1.2 for s in line_h)
        va = b.valign.lower()
        if va in ("middle", "center"):
            top = (b.y + b.h / 2) * 72 - total / 2
        elif va == "bottom":
            top = (b.y + b.h - b.pad_b) * 72 - total
        else:
            top = (b.y + b.pad_t) * 72
        parts, k, line_top = [f"<{pre}text>"], 0, top
        for para, size in zip(b.paras, line_h):
            al = para.align.lower()
            if al == "center":
                x, anchor = (b.x + b.pad_l + (b.w - b.pad_l - b.pad_r) / 2) * 72, "middle"
            elif al in ("right", "end"):
                x, anchor = (b.x + b.w - b.pad_r) * 72, "end"
            else:
                x, anchor = (b.x + b.pad_l) * 72, "start"
            baseline = line_top + size * 0.95
            for s in range(len(para.sizes)):
                attrs, body = tspans[k].group(1), tspans[k].group(2).strip("\r\n")
                if s == 0:
                    attrs = f' x="{_num(x)}" y="{_num(baseline)}" text-anchor="{anchor}"' + attrs
                parts.append(f"<{pre}tspan{attrs}>{body}</{pre}tspan>")
                k += 1
            line_top += size * 1.2
        parts.append(f"</{pre}text>")
        out += [doc[last:t.start()], "".join(parts)]
        last = t.end()
    out.append(doc[last:])
    return "".join(out)


def make_printable(doc: str) -> str:
    """Page size from the first drawing, one drawing per PDF page, no separators."""
    w, h = "8.5in", "11in"
    m = re.search(r'<(?:svg:)?svg\b[^>]*?\swidth="([^"]+)"[^>]*?\sheight="([^"]+)"', doc)
    if m:
        w, h = (v + "px" if re.fullmatch(r"[\d.]+", v) else v for v in m.groups())
    css = (f'<style type="text/css">@page{{size:{w} {h};margin:0}}html,body{{margin:0;padding:0}}'
           "svg{display:block;page-break-after:always;break-after:page}svg:last-of-type{page-break-after:auto}"
           "hr,object{display:none}</style>")
    if re.search(r"<head\b[^>]*>", doc):
        return re.sub(r"(<head\b[^>]*>)", lambda m: m.group(1) + css, doc, count=1)
    return re.sub(r"(<html\b[^>]*>)", lambda m: m.group(1) + "<head>" + css + "</head>", doc, count=1)


def repair(xhtml: str, raw: str | None) -> str:
    doc = make_printable(fix_svg(xhtml))
    if raw:
        doc = fix_text_layout(doc, read_text_boxes(raw))
    return doc


# --------------------------------------------------------------------------- printing
def headless_blocked() -> bool:
    """True if a group policy turns off Edge's headless mode (HeadlessModeEnabled = 0)."""
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(root, r"SOFTWARE\Policies\Microsoft\Edge") as k:
                if winreg.QueryValueEx(k, "HeadlessModeEnabled")[0] == 0:
                    return True
        except OSError:
            pass
    return False


def _edge_error(stderr: bytes) -> str:
    """The last meaningful line of Edge's error output, without Chromium's log prefix."""
    lines = [re.sub(r"^\[[^\]]*\]\s*", "", ln).strip()
             for ln in stderr.decode("utf-8", errors="replace").splitlines()]
    lines = [ln for ln in lines if ln and "DevTools listening" not in ln]
    return lines[-1][:300] if lines else ""


_attempts = 0  # unique Edge profile folder per attempt


def print_to_pdf(page: Path, pdf: Path, profile: Path, timeout: int = 180) -> None:
    """Print page to pdf with headless Edge. Tries the new headless mode, then the old one; each
    attempt gets its own fresh profile so a lingering Edge process can't take the job over."""
    global _attempts
    edge = find_edge()
    if headless_blocked():
        raise ConversionError("Your organisation's Edge settings block background (headless) mode, which "
                              "Pub2PDF needs to create PDFs. Ask your IT team about the Edge policy "
                              "'HeadlessModeEnabled'.")
    problems = []
    for mode in ("--headless=new", "--headless"):
        if pdf.exists():
            pdf.unlink()
        _attempts += 1
        args = [str(edge), mode, "--disable-gpu", "--no-first-run", "--no-default-browser-check",
                "--disable-extensions", "--disable-background-mode", "--no-pdf-header-footer",
                "--print-to-pdf-no-header", f"--user-data-dir={profile}-{_attempts}",
                f"--print-to-pdf={pdf}", page.as_uri()]
        try:
            r = subprocess.run(args, capture_output=True, timeout=timeout, creationflags=NO_WINDOW)
        except subprocess.TimeoutExpired:
            problems.append("took too long")
            continue
        if pdf.exists() and pdf.stat().st_size > 0:
            return
        detail = _edge_error(r.stderr)
        problems.append(f"exit code {r.returncode}" + (f": {detail}" if detail else ""))
    raise ConversionError("Edge did not create the PDF (" + "; ".join(problems) + ").")


class Converter:
    """Converts files one after another, sharing one temporary Edge profile."""

    def __init__(self):
        self._tmp = Path(tempfile.mkdtemp(prefix="pub2pdf-"))

    def close(self):
        shutil.rmtree(self._tmp, ignore_errors=True)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def convert(self, src: str | Path, pdf: str | Path) -> Path:
        src, pdf = Path(src), Path(pdf)
        if not src.is_file():
            raise ConversionError("File not found.")
        # The libmspub tools only take ANSI paths, so give them a plain copy.
        work = self._tmp / "input.pub"
        shutil.copyfile(src, work)
        xhtml = _run_tool("pub2xhtml.exe", work).decode("utf-8", errors="replace")
        try:
            raw = _run_tool("pub2raw.exe", work).decode("utf-8", errors="replace")
        except ConversionError:
            raw = None
        page = self._tmp / "page.xhtml"
        page.write_text(repair(xhtml, raw), encoding="utf-8")
        pdf.parent.mkdir(parents=True, exist_ok=True)
        # Edge writes to a temp name first, so a failed run never leaves a half-written PDF behind.
        tmp_pdf = self._tmp / "out.pdf"
        print_to_pdf(page, tmp_pdf, self._tmp / "edge-profile")
        shutil.move(str(tmp_pdf), str(pdf))
        return pdf


def output_path(src: str | Path, out_dir: str | Path | None) -> Path:
    src = Path(src)
    return (Path(out_dir) if out_dir else src.parent) / (src.stem + ".pdf")
