# Pub2PDF

**Free, offline conversion of Microsoft Publisher (.pub) files to PDF on Windows, without
Publisher or LibreOffice.**

Microsoft Publisher reached end of support in October 2026, leaving many people with `.pub` files
they can no longer open. Pub2PDF turns them into PDFs on your own PC. Nothing is uploaded.

> **Status:** 1.0.0 beta 1. Always check each PDF before relying on it.

## Download

Get the latest Windows build from the
[Releases page](https://github.com/AVC-Technology-Ltd/Pub2PDF/releases). Extract the zip and run
`Pub2PDF.exe`; nothing is installed. You need Windows 10 or 11 (64-bit) with Microsoft Edge, which
comes with Windows.

The build is not yet code-signed, so Windows may say "Windows protected your PC". Click
**More info → Run anyway**.

## Using Pub2PDF

1. **Add files:** press **1. Add files**, use **Add a folder...** to add every `.pub` file in a
   folder and its subfolders, or drag files and folders onto the window.
2. **Choose where the PDFs go:** next to each original file (the default), or untick that option
   and choose one folder for all of them.
3. **Convert:** press **3. Convert to PDF**. Each file shows *Done* or *Failed*; double-click a
   converted file to open its PDF, or hover over *Failed* to see why.

Existing PDFs are skipped unless you tick **Replace PDFs that already exist**.

### Command line

For scripts and batch jobs:

```powershell
.\Pub2PDF.exe --convert D:\Archive --out D:\Archive-PDF --log D:\convert-log.txt
```

| Option | Meaning |
| --- | --- |
| `--convert <files or folders>` | Convert these `.pub` files; folders are searched with their subfolders |
| `--out <folder>` | Save the PDFs here instead of next to each `.pub` file |
| `--overwrite` | Replace PDFs that already exist |
| `--log <file>` | Write the results to a text file |

The exit code is 0 when everything converted and 1 if any file failed.

## How it works

1. **[libmspub](https://wiki.documentfoundation.org/DLP/Libraries/libmspub)**, the open-source
   Publisher reader from The Document Foundation (included in the download), reads each page of
   the `.pub` file into a drawing.
2. Pub2PDF fixes known problems in that output: it positions and aligns text from the real
   text-box layout, stretches pictures to their frames, and converts EMF/WMF pictures.
3. **Microsoft Edge** prints the result to PDF in the background, with no window.

## Known limitations

- **Long paragraphs don't wrap** inside their text box, because libmspub doesn't give
  line-break positions; each paragraph is drawn on one line. Posters, flyers, leaflets and web
  mock-ups usually come out well; text-heavy newsletters will show the problem.
- Documents with **mixed page sizes** use the first page's size for every page.
- Fonts come from Windows, so results are best when the publication's fonts are installed.
- Some effects, such as WordArt, shadows and gradients, may be simplified or missing.

## Running from source (Windows)

```powershell
python -m venv .venv
```
```powershell
.\.venv\Scripts\python.exe -m pip install -e .[dev]
```
```powershell
.\.venv\Scripts\python.exe packaging\fetch_libmspub.py
```
```powershell
.\.venv\Scripts\python.exe -m pub2pdf
```

`fetch_libmspub.py` downloads the Windows builds of libmspub and its libraries from the
[MSYS2](https://www.msys2.org) repository, checking each package's SHA-256. To build the `.exe`,
run `pyinstaller packaging/pub2pdf.spec`; releases are built by
[`.github/workflows/release.yml`](.github/workflows/release.yml) when a `v*` tag is pushed.

## Support Pub2PDF

Pub2PDF is free and will stay free. If it saves you or your organisation time or money, you can
support its development. Support pays for better text layout (wrapping), testing on more
publications, and code signing so Windows stops warning about the download.

- **GitHub Sponsors:** opening soon at <https://github.com/sponsors/AVC-Technology-Ltd>
  (one-off or monthly).
- **Organisations:** for an invoice, or for help converting a large archive, contact
  AVC Technology Ltd through [GitHub](https://github.com/AVC-Technology-Ltd).

Support is optional and doesn't change what you get: every feature is in the free download.

## Licence

Pub2PDF is open source under the [Apache License 2.0](LICENSE). Third-party components are listed
in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
Copyright 2026 AVC Technology Ltd.

Microsoft, Publisher and Edge are trademarks of Microsoft Corporation; Pub2PDF is not affiliated
with Microsoft. Pub2PDF is provided "as is", without warranty.

---

Published by **AVC Technology Ltd**.
