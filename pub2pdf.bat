@echo off
rem Drag .pub files or folders onto this file (or run: pub2pdf.bat file.pub "C:\folder").
rem Uses libmspub (in WSL) + Microsoft Edge. PDFs are saved next to the originals.
if "%~1"=="" (
  echo Usage: pub2pdf.bat file.pub [more.pub ^| folder ...]
  pause
  exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0pub2pdf.ps1" -Recurse %*
echo.
pause
