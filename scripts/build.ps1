<#
.SYNOPSIS
    Builds dist\pressroom-VERSION-windows.exe.
.DESCRIPTION
    Uses $env:PYTHON, else the active virtual environment, else python on PATH.
    -Deps installs the Python packages into it first.
#>
[CmdletBinding()]
param([switch]$Clean, [switch]$Deps)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if ($env:PYTHON) { $py = $env:PYTHON }
elseif ($env:VIRTUAL_ENV) { $py = Join-Path $env:VIRTUAL_ENV 'Scripts\python.exe' }
else { $py = (Get-Command python -ErrorAction Stop).Source }
$version = (Get-Content version -Raw).Trim()
$name = "pressroom-$version-windows"
if ($Clean) { Remove-Item -Recurse -Force build, dist -ErrorAction SilentlyContinue }
if ($Deps) { & $py -m pip install pyinstaller textual PyYAML Jinja2 markdown-it-py mdit-py-plugins Pillow rich tzdata paramiko 'PySide6-Essentials>=6.10.1' }
$env:PYTHONPATH = "$root\src"
& $py -m PyInstaller --noconfirm --clean --onefile --log-level ERROR --name $name `
    --distpath dist --workpath build\pyi --specpath build --paths "$root\src" `
    --add-data "$root\version;pressroom" `
    --add-data "$root\src\pressroom\assets;pressroom\assets" `
    --add-data "$root\src\pressroom\themes;pressroom\themes" `
    --add-data "$root\src\pressroom\host;pressroom\host" `
    --add-data "$root\docs;pressroom\docs" `
    --add-data "$root\THIRD-PARTY-NOTICES.md;pressroom" `
    --collect-data pressroom.plugins --collect-data pressroom.gui --collect-submodules pressroom --collect-submodules mdit_py_plugins `
    --collect-all textual --collect-submodules rich --collect-submodules paramiko --collect-data tzdata `
    --hidden-import PySide6.QtSvg --exclude-module tkinter scripts\entry.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed.' }
$said = (& "dist\$name.exe" --version) -join ' '
if ($said -notlike "*$version*") { throw "It reported '$said', expected $version" }
Write-Host "built dist\$name.exe"
