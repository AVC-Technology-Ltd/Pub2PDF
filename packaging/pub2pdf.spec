# PyInstaller spec for the Windows release (one-folder build, so Qt's LGPL DLLs and the libmspub
# tools stay separate and replaceable).
# Build:  python packaging/fetch_libmspub.py  then  pyinstaller packaging/pub2pdf.spec
import os
from pathlib import Path

root = Path(SPECPATH).parent
tools = root / "vendor" / "libmspub" / "bin"
if not (tools / "pub2xhtml.exe").exists():
    raise SystemExit("Run  python packaging/fetch_libmspub.py  first.")

a = Analysis(
    [str(root / "packaging" / "launch.py")],
    pathex=[str(root)],
    binaries=[],
    # libmspub's tools and DLLs go into one folder, as files (not analysed as Python extensions)
    datas=[(str(f), "libmspub") for f in tools.iterdir()],
    hiddenimports=["PIL.WmfImagePlugin"],
    excludes=["tkinter", "matplotlib", "numpy", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtNetwork", "PySide6.QtSvg"],
    noarchive=False,
)
_unused = ("opengl32sw.dll", "qt6qml", "qt6quick", "qt6pdf", "qt6virtualkeyboard", "qt6opengl.dll",
           "qt6network", "qt6svg")
a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).lower().startswith(_unused)]

pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Pub2PDF", console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, name="Pub2PDF", upx=False)
