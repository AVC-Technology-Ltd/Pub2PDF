# Third-party notices

The Windows release of Pub2PDF includes the following components. Their licence texts are in the
`licenses` folder of the download.

| Component | Use | Licence |
|---|---|---|
| [libmspub](https://wiki.documentfoundation.org/DLP/Libraries/libmspub) (The Document Foundation) | Reading Publisher files (`pub2xhtml.exe`, `pub2raw.exe`) | MPL-2.0 |
| [librevenge](https://sourceforge.net/projects/libwpd/files/librevenge/) | Document framework used by libmspub | MPL-2.0 or LGPL-2.1-or-later |
| [ICU](https://icu.unicode.org) | Text encoding for libmspub | Unicode License v3 |
| [zlib](https://zlib.net) | Compression | Zlib |
| GCC runtime (libstdc++, libgcc) and winpthreads | C++ runtime for the libmspub tools | GPL-3.0 with GCC Runtime Library Exception; winpthreads: MIT |
| [Pillow](https://python-pillow.org) | Converting EMF/WMF pictures | MIT-CMU (HPND) |
| [Qt 6](https://www.qt.io) via [PySide6](https://doc.qt.io/qtforpython-6/) | User interface | LGPL-3.0 |

The libmspub tools and their libraries are unmodified Windows builds from the
[MSYS2](https://www.msys2.org) project; `licenses/libmspub-and-dependencies/PACKAGES.txt` lists the
exact package versions. Their source code is available from the MSYS2 package pages
(<https://packages.msys2.org/base/mingw-w64-libmspub>) and from the upstream projects linked above.

Qt is shipped as separate, replaceable DLLs (one-folder build), as the LGPL requires. The Qt
source code is available from <https://download.qt.io/official_releases/qt/>.

Not included: Microsoft Edge, which is part of Windows and is used to print each page to PDF.
