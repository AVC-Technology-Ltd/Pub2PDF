<#
.SYNOPSIS
    Converts Publisher (.pub) files to PDF without LibreOffice:
    libmspub's pub2xhtml (in WSL) renders the pages to SVG, then headless Microsoft Edge prints them to PDF.

.EXAMPLE
    .\pub2pdf.ps1 newsletter.pub
.EXAMPLE
    .\pub2pdf.ps1 D:\Archive -Recurse -OutputDir D:\Archive-PDF
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory, Position = 0, ValueFromRemainingArguments)]
    [string[]]$Path,
    [string]$OutputDir,
    [switch]$Recurse,
    [switch]$KeepXhtml,
    [string]$Distro   # WSL distribution to use; default: your default WSL distro
)
$ErrorActionPreference = 'Stop'

# --- Locate tools -----------------------------------------------------------
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
          "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") |
        Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { throw 'Microsoft Edge (msedge.exe) not found.' }

# pub2xhtml: unpacked copy in ~/pub2pdf-root (no sudo needed) or a system install.
$wslSel = if ($Distro) { @('-d', $Distro) } else { @() }
$pub2xhtml = (wsl @wslSel -- bash -c 'command -v pub2xhtml || ls $HOME/pub2pdf-root/usr/bin/pub2xhtml' 2>$null) | Select-Object -First 1
if (-not $pub2xhtml) {
    throw "pub2xhtml not found in WSL. In WSL run:  sudo apt install libmspub-tools"
}
$pub2xhtml = $pub2xhtml.Trim()

Add-Type -AssemblyName System.Drawing
$transparentPng = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='

# EMF/WMF can't be shown by a browser: redraw it as PNG with GDI+, or blank it if that fails.
function ConvertFrom-Metafile([string]$b64) {
    try {
        $ms = New-Object IO.MemoryStream (, [Convert]::FromBase64String($b64))
        $mf = New-Object System.Drawing.Imaging.Metafile $ms
        $hdr = $mf.GetMetafileHeader()
        $wPx = [Math]::Max(1, [int]($mf.Width  * 300 / [Math]::Max(1, $hdr.DpiX)))
        $hPx = [Math]::Max(1, [int]($mf.Height * 300 / [Math]::Max(1, $hdr.DpiY)))
        if ($wPx * $hPx -gt 40000000) { $s = [Math]::Sqrt(40000000 / ($wPx * $hPx)); $wPx = [int]($wPx * $s); $hPx = [int]($hPx * $s) }
        $bmp = New-Object System.Drawing.Bitmap $wPx, $hPx
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.Clear([System.Drawing.Color]::Transparent)
        $g.SmoothingMode = 'AntiAlias'; $g.InterpolationMode = 'HighQualityBicubic'
        $g.DrawImage($mf, 0, 0, $wPx, $hPx)
        $g.Dispose(); $mf.Dispose()
        $out = New-Object IO.MemoryStream
        $bmp.Save($out, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
        return 'data:image/png;base64,' + [Convert]::ToBase64String($out.ToArray())
    } catch {
        return "data:image/png;base64,$transparentPng"
    }
}

# Work around bugs in librevenge's SVG output.
function Repair-LibmspubSvg([string]$doc) {
    # Font sizes are written in inches but SVG units here are points: scale them by 72.
    $doc = [regex]::Replace($doc, '(<(?:svg:)?tspan\b[^>]*?\sfont-size=")([\d.]+)(")', {
        param($m)
        $v = [double]::Parse($m.Groups[2].Value, [Globalization.CultureInfo]::InvariantCulture)
        if ($v -lt 4) { $v *= 72 }
        $m.Groups[1].Value + $v.ToString('0.###', [Globalization.CultureInfo]::InvariantCulture) + $m.Groups[3].Value
    })
    # Picture fills are fixed 100x100 tiles: stretch each one to fill its frame instead.
    $doc = [regex]::Replace($doc,
        '<((?:svg:)?)pattern\b([^>]*?)\spatternUnits="userSpaceOnUse"\s+width="[^"]*"\s+height="[^"]*"\s*>(\s*)<((?:svg:)?)image\s+x="[^"]*"\s+y="[^"]*"\s+width="[^"]*"\s+height="[^"]*"',
        '<$1pattern$2 patternUnits="objectBoundingBox" patternContentUnits="objectBoundingBox" width="1" height="1">$3<$4image x="0" y="0" width="1" height="1" preserveAspectRatio="none"')
    # Metafiles -> PNG.
    $doc = [regex]::Replace($doc, 'data:image/(?:x-)?(?:emf|wmf);base64,([A-Za-z0-9+/=\s]+)', {
        param($m) ConvertFrom-Metafile ($m.Groups[1].Value -replace '\s', '')
    })
    return $doc
}

function Get-InchValue([string]$v) {
    $ci = [Globalization.CultureInfo]::InvariantCulture
    if ($v -match '^\s*(-?[\d.]+)\s*(in|pt)?') {
        $n = [double]::Parse($Matches[1], $ci); if ($Matches[2] -eq 'pt') { $n /= 72 }; return $n
    }
    return 0.0
}

# Read text-box geometry from pub2raw's callback dump: box, padding, alignment, paragraphs and span sizes.
function Read-RawTextObjects([string[]]$raw) {
    $objs = New-Object System.Collections.Generic.List[object]
    $cur = $null; $para = $null
    foreach ($line in $raw) {
        if ($line -notmatch '^\s*(\w+)\s*\((.*)\)\s*$') { continue }
        $name = $Matches[1]; $props = @{}
        foreach ($m in [regex]::Matches($Matches[2], '([\w:-]+):\s*([^,]*)')) { $props[$m.Groups[1].Value] = $m.Groups[2].Value.Trim() }
        switch ($name) {
            'startTextObject' {
                $cur = [pscustomobject]@{
                    X = Get-InchValue $props['svg:x']; Y = Get-InchValue $props['svg:y']
                    W = Get-InchValue $props['svg:width']; H = Get-InchValue $props['svg:height']
                    PadT = Get-InchValue $props['fo:padding-top'];  PadB = Get-InchValue $props['fo:padding-bottom']
                    PadL = Get-InchValue $props['fo:padding-left']; PadR = Get-InchValue $props['fo:padding-right']
                    VAlign = "$($props['draw:textarea-vertical-align'])"
                    Paras = New-Object System.Collections.Generic.List[object]
                }
                $objs.Add($cur)
            }
            'openParagraph' {
                if ($cur) { $para = [pscustomobject]@{ Align = "$($props['fo:text-align'])"; Sizes = New-Object System.Collections.Generic.List[double] }; $cur.Paras.Add($para) }
            }
            'openSpan' {
                if ($para) { $sz = if ($props['fo:font-size']) { (Get-InchValue $props['fo:font-size']) * 72 } else { 10 }; $para.Sizes.Add($sz) }
            }
            'endTextObject' { $cur = $null; $para = $null }
        }
    }
    return , $objs
}

# libmspub puts every text baseline at the bottom of its box and drops alignment and paragraph breaks.
# Re-place each <text> using the real geometry: first baseline below the top padding (or centred/bottom-
# anchored), one line per paragraph, horizontal alignment via text-anchor.
function Repair-TextLayout([string]$doc, $objs) {
    $ci = [Globalization.CultureInfo]::InvariantCulture
    $texts = [regex]::Matches($doc, '<((?:svg:)?)text\b[^>]*>.*?</\1text>', 'Singleline')
    if ($texts.Count -ne $objs.Count) { Write-Verbose "Text layout fix skipped ($($texts.Count) vs $($objs.Count) objects)"; return $doc }
    $sb = New-Object Text.StringBuilder; $last = 0
    for ($i = 0; $i -lt $texts.Count; $i++) {
        $t = $texts[$i]; $o = $objs[$i]; $pre = $t.Groups[1].Value
        $tspans = [regex]::Matches($t.Value, "<${pre}tspan\b([^>]*)>(.*?)</${pre}tspan>", 'Singleline')
        $spanCount = ($o.Paras | ForEach-Object { $_.Sizes.Count } | Measure-Object -Sum).Sum
        if ($tspans.Count -ne $spanCount -or $o.Paras.Count -eq 0) { continue }

        $lineH = @($o.Paras | ForEach-Object { $mx = ($_.Sizes | Measure-Object -Maximum).Maximum; if (-not $mx) { $mx = 10 }; $mx })
        $total = (($lineH | ForEach-Object { $_ * 1.2 }) | Measure-Object -Sum).Sum
        $top = switch -Regex ($o.VAlign) {
            'middle|center' { ($o.Y + $o.H / 2) * 72 - $total / 2 }
            'bottom'        { ($o.Y + $o.H - $o.PadB) * 72 - $total }
            default         { ($o.Y + $o.PadT) * 72 }
        }
        $out = New-Object Text.StringBuilder
        $null = $out.Append("<${pre}text>")
        $k = 0; $lineTop = $top
        for ($p = 0; $p -lt $o.Paras.Count; $p++) {
            $para = $o.Paras[$p]; $size = $lineH[$p]
            switch -Regex ($para.Align) {
                'center'    { $x = ($o.X + $o.PadL + ($o.W - $o.PadL - $o.PadR) / 2) * 72; $anchor = 'middle' }
                'right|end' { $x = ($o.X + $o.W - $o.PadR) * 72; $anchor = 'end' }
                default     { $x = ($o.X + $o.PadL) * 72; $anchor = 'start' }
            }
            $baseline = $lineTop + $size * 0.95
            for ($s = 0; $s -lt $para.Sizes.Count; $s++, $k++) {
                $attrs = $tspans[$k].Groups[1].Value
                $body  = $tspans[$k].Groups[2].Value -replace '^\s*\r?\n', '' -replace '\r?\n\s*$', ''
                if ($s -eq 0) {
                    $attrs = " x=`"$($x.ToString('0.###',$ci))`" y=`"$($baseline.ToString('0.###',$ci))`" text-anchor=`"$anchor`"" + $attrs
                }
                $null = $out.Append("<${pre}tspan$attrs>$body</${pre}tspan>")
            }
            $lineTop += $size * 1.2
        }
        $null = $out.Append("</${pre}text>")
        $null = $sb.Append($doc, $last, $t.Index - $last).Append($out.ToString())
        $last = $t.Index + $t.Length
    }
    $null = $sb.Append($doc, $last, $doc.Length - $last)
    return $sb.ToString()
}

function ConvertTo-WslPath([string]$p) {
    $full = [IO.Path]::GetFullPath($p)
    '/mnt/' + $full.Substring(0,1).ToLower() + ($full.Substring(2) -replace '\\','/')
}

# --- Gather input files -----------------------------------------------------
$files = foreach ($p in $Path) {
    if (Test-Path -LiteralPath $p -PathType Container) {
        Get-ChildItem -LiteralPath $p -Filter *.pub -File -Recurse:$Recurse | ForEach-Object FullName
    } elseif (Test-Path -LiteralPath $p) { (Resolve-Path -LiteralPath $p).Path }
    else { Write-Warning "Not found: $p" }
}
if (-not $files) { Write-Warning 'No .pub files to convert.'; return }
if ($OutputDir) { $null = New-Item -ItemType Directory -Force $OutputDir; $OutputDir = (Resolve-Path $OutputDir).Path }

$work = Join-Path ([IO.Path]::GetTempPath()) ('pub2pdf-' + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory $work
$ok = 0; $failed = 0

try {
    foreach ($src in $files) {
        $name   = [IO.Path]::GetFileNameWithoutExtension($src)
        $outDir = if ($OutputDir) { $OutputDir } else { [IO.Path]::GetDirectoryName($src) }
        $pdf    = Join-Path $outDir "$name.pdf"
        $xhtml  = Join-Path $work "$name.xhtml"

        # 1. .pub -> XHTML with one inline SVG per page (libmspub)
        #    (Start-Process redirection keeps the output byte-for-byte; PowerShell pipes would re-encode it.)
        $wp = Start-Process -FilePath wsl.exe -NoNewWindow -Wait -PassThru `
                -ArgumentList ($wslSel + @('--exec', $pub2xhtml, "`"$(ConvertTo-WslPath $src)`"")) `
                -RedirectStandardOutput $xhtml -RedirectStandardError "$work\err.txt"
        if ($wp.ExitCode -ne 0 -or -not (Test-Path $xhtml) -or (Get-Item $xhtml).Length -eq 0) {
            Write-Host "[fail] $src (libmspub could not read it)" -ForegroundColor Red; $failed++; continue
        }

        # 2. Make it print-ready: page size from the first SVG, one page per SVG, no separators.
        $doc = [IO.File]::ReadAllText($xhtml)
        $w = '8.5in'; $h = '11in'
        if ($doc -match '<(?:svg:)?svg\b[^>]*?\swidth="([^"]+)"[^>]*?\sheight="([^"]+)"') { $w = $Matches[1]; $h = $Matches[2] }
        if ($w -match '^[\d.]+$') { $w += 'px' }; if ($h -match '^[\d.]+$') { $h += 'px' }
        $css = "<style type=`"text/css`">@page{size:$w $h;margin:0}html,body{margin:0;padding:0}" +
               "svg{display:block;page-break-after:always;break-after:page}svg:last-of-type{page-break-after:auto}hr,object{display:none}</style>"
        if ($doc -match '<head\b[^>]*>') { $doc = $doc -replace '(<head\b[^>]*>)', "`$1$css" }
        else { $doc = $doc -replace '(<html\b[^>]*>)', "`$1<head>$css</head>" }
        $doc = Repair-LibmspubSvg $doc

        #    Text geometry from pub2raw (same parser, plain-text dump of every shape and text box).
        $rawFile = Join-Path $work "$name.raw.txt"
        $null = Start-Process -FilePath wsl.exe -NoNewWindow -Wait -PassThru `
                -ArgumentList ($wslSel + @('--exec', ($pub2xhtml -replace 'pub2xhtml$', 'pub2raw'), "`"$(ConvertTo-WslPath $src)`"")) `
                -RedirectStandardOutput $rawFile -RedirectStandardError "$work\err.txt"
        if ((Test-Path $rawFile) -and (Get-Item $rawFile).Length -gt 0) {
            $doc = Repair-TextLayout $doc (Read-RawTextObjects (Get-Content -LiteralPath $rawFile))
        }
        [IO.File]::WriteAllText($xhtml, $doc, (New-Object Text.UTF8Encoding $false))

        # 3. XHTML -> PDF with headless Edge (own profile so an open Edge window doesn't interfere)
        if (Test-Path -LiteralPath $pdf) { Remove-Item -LiteralPath $pdf }
        $uri = ([Uri]$xhtml).AbsoluteUri
        $edgeArgs = @('--headless=new', '--disable-gpu', '--no-first-run', '--no-pdf-header-footer',
                      "--user-data-dir=`"$work\edge-profile`"", "--print-to-pdf=`"$pdf`"", $uri)
        $p = Start-Process -FilePath $edge -ArgumentList $edgeArgs -PassThru -WindowStyle Hidden
        if (-not $p.WaitForExit(120000)) { try { $p.Kill() } catch {} }

        if ((Test-Path -LiteralPath $pdf) -and (Get-Item -LiteralPath $pdf).Length -gt 0) {
            Write-Host "[ ok ] $src -> $pdf" -ForegroundColor Green; $ok++
            if ($KeepXhtml) { Copy-Item $xhtml (Join-Path $outDir "$name.xhtml") }
        } else {
            Write-Host "[fail] $src (Edge did not produce a PDF)" -ForegroundColor Red; $failed++
        }
    }
} finally {
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
Write-Host "`nDone: $ok converted, $failed failed."
if ($failed) { exit 1 }
