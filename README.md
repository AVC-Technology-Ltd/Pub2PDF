# Pub2PDF

**Convert Microsoft Publisher (.pub) files to PDF on Windows: free, offline, and without
Publisher or LibreOffice.**

Microsoft Publisher reached end of support in October 2026, leaving many people with `.pub`
files they can no longer open. Pub2PDF turns them into PDFs on your own PC. Nothing is uploaded.

## How it works

1. **[libmspub](https://wiki.documentfoundation.org/DLP/Libraries/libmspub)**, the open-source
   Publisher reader, runs in WSL (Windows Subsystem for Linux) and reads the `.pub` file into
   drawings, one per page.
2. Pub2PDF fixes known problems in that output: text size and position, paragraph
   alignment, picture fills, and EMF/WMF images that browsers can't show.
3. **Microsoft Edge**, which is already on Windows, prints the result to PDF in the
   background with no window.

## Requirements

- Windows 10 or 11 with Microsoft Edge
- WSL with a Debian or Ubuntu distribution, plus libmspub's command-line tools:

```powershell
wsl --install -d Ubuntu
```
```powershell
wsl sudo apt install -y libmspub-tools
```

## Usage

**Drag and drop:** drop `.pub` files or folders onto `pub2pdf.bat`. Each PDF is saved next to
its original, and folders are searched with their subfolders.

**Command line:**

```powershell
.\pub2pdf.ps1 newsletter.pub
```
```powershell
.\pub2pdf.ps1 D:\Archive -Recurse -OutputDir D:\Archive-PDF
```

| Option | Meaning |
| --- | --- |
| `-OutputDir <folder>` | Write PDFs here instead of next to each source file |
| `-Recurse` | Include subfolders when a folder is given |
| `-Distro <name>` | WSL distribution to use; default is your default distribution |
| `-KeepXhtml` | Also keep the intermediate page that Edge prints, for troubleshooting |

## Known limitations

- **Long paragraphs don't wrap** inside their text box. libmspub doesn't give line-break
  positions, so each paragraph is drawn on one line. Layouts such as posters, flyers and web
  mock-ups usually come out well; text-heavy newsletters will show the problem.
- Documents with **mixed page sizes** use the first page's size for every page.
- Fonts come from Windows, so results are best when the publication's fonts are installed.
- Some effects, such as WordArt, shadows and gradients, may be simplified or missing.

Always check the PDF before relying on it.

## Support Pub2PDF

Pub2PDF is free and will stay free. If it saves you or your organisation time or money, you can
support its development. Support pays for better text layout (wrapping), testing on more
publications, and a standalone build that doesn't need WSL.

- **GitHub Sponsors:** opening soon at <https://github.com/sponsors/AVC-Technology-Ltd>
  (one-off or monthly).
- **Organisations:** for an invoice, or for help converting a large archive, contact
  AVC Technology Ltd through [GitHub](https://github.com/AVC-Technology-Ltd).

Support is optional and doesn't change what you get: every feature is in the free download.

## Licence

Pub2PDF is open source under the [Apache License 2.0](LICENSE).
Copyright 2026 AVC Technology Ltd.

Pub2PDF doesn't include libmspub. libmspub is licensed under the Mozilla Public License 2.0 and
is installed separately from your Linux distribution. Microsoft, Publisher and Edge are
trademarks of Microsoft Corporation; Pub2PDF is not affiliated with Microsoft.

Pub2PDF is provided "as is", without warranty.

---

Published by **AVC Technology Ltd**.
