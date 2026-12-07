First beta of **Pub2PDF**: free, offline conversion of Microsoft Publisher (.pub) files to PDF,
from the makers of SARBlur and SARRedact.

**Download:** `Pub2PDF-<version>-windows-x64.zip` below. Extract it and run `Pub2PDF.exe`;
nothing is installed. Windows 10 or 11, 64-bit, with Microsoft Edge. The build is not yet
code-signed, so Windows may say "Windows protected your PC": click **More info → Run anyway**.

- No Publisher, LibreOffice or WSL needed: the Publisher reader (libmspub) is included
- Add files or whole folders (subfolders included), or drag them onto the window
- Save each PDF next to its original, or all into one folder
- Command line for batch jobs: `Pub2PDF.exe --convert <files or folders> [--out DIR]`

Layouts such as posters, flyers, leaflets and web mock-ups usually convert well. Long paragraphs
are not wrapped inside their text boxes yet, and some effects are simplified, so check each PDF.

Pub2PDF is free. If it helps you, you can
[support its development](https://github.com/AVC-Technology-Ltd/Pub2PDF#support-pub2pdf).
