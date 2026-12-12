# Builds MOHFrontline.exe, the time-zone shim and the release zip:
#   dist\MOHFrontline-Recomp-v<version>-windows-x64.zip
# Needs an llvm-mingw clang, a ModernGekko build with this repo's patches (moderngekko-run.exe, Sys\,
# dolrecomp.exe), the MSVC v143 redistributable DLLs and an OpenAL Soft 1.25.2 build (see the README:
# Source and license) for the launcher's surround sound option.
# Usage: powershell -File tools\package.ps1 -Clang <llvm-mingw>\bin\clang.exe -Build <ModernGekko>\build -Crt <...\Microsoft.VC143.CRT>
#            -OpenAL <openal-soft-1.25.2 source folder> [-OpenALBuild <its build folder, default <source>\build>]
param(
    [string]$Clang = 'clang.exe',
    [Parameter(Mandatory = $true)][string]$Build,
    [Parameter(Mandatory = $true)][string]$Crt,
    [Parameter(Mandatory = $true)][string]$OpenAL,
    [string]$OpenALBuild
)
if (-not $OpenALBuild) { $OpenALBuild = "$OpenAL\build" }
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
# Python's embeddable package runs the setup (kit\setup.py). Pinned; kept in dist\ between builds.
$pyUrl = 'https://www.python.org/ftp/python/3.14.6/python-3.14.6-embed-amd64.zip'
$pySha = 'df901e84a896ff1ee720ad03377e0c8d8c2244fda79808aeeaff6316df1cb75c'
$version = (Get-Content -LiteralPath "$repo\kit\kit-version.txt" -Raw).Trim()
$stage = "$repo\dist\stage"
$zip = "$repo\dist\MOHFrontline-Recomp-v$version-windows-x64.zip"

if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
New-Item -ItemType Directory -Force -Path "$stage\runtime" | Out-Null
$windres = Join-Path (Split-Path -Parent $Clang) 'llvm-windres.exe'
& $windres "$repo\launcher\mohf_launcher.rc" -O coff -o "$repo\dist\mohf_launcher.res"
if ($LASTEXITCODE -ne 0) { throw 'launcher resource build failed' }
& $Clang -O2 -std=c11 -Wall -Wextra -municode -mwindows -static "-DKIT_VER=$version" `
    "$repo\launcher\mohf_launcher.c" "$repo\dist\mohf_launcher.res" -lole32 -lshell32 -luuid -lcomctl32 -ladvapi32 -o "$stage\MOHFrontline.exe"
if ($LASTEXITCODE -ne 0) { throw 'launcher build failed' }

# runtime\: the game-independent ModernGekko runtime, DolRecomp and the MSVC runtime they need.
Copy-Item -LiteralPath "$Build\moderngekko-run.exe", "$Build\dolrecomp.exe" -Destination "$stage\runtime"
Copy-Item -LiteralPath "$Build\Sys" -Destination "$stage\runtime\Sys" -Recurse
foreach ($dll in 'vcruntime140.dll', 'vcruntime140_1.dll', 'msvcp140.dll') {
    Copy-Item -LiteralPath "$Crt\$dll" -Destination "$stage\runtime"
}
Copy-Item -LiteralPath "$Crt\msvcp140_atomic_wait.dll" -Destination "$stage\runtime\msvcp140_atomic_wait_orig.dll"
# OpenAL Soft (LGPL): Dolphin's OpenAL output loads runtime\OpenAL32.dll; its licence goes beside it.
Copy-Item -LiteralPath "$OpenALBuild\OpenAL32.dll" -Destination "$stage\runtime"
Copy-Item -LiteralPath "$OpenAL\COPYING" -Destination "$stage\runtime\OpenAL32-COPYING.txt"
& $Clang -O2 -shared -s "$repo\tzshim\tzshim.c" "$repo\tzshim\tzshim.def" -o "$stage\runtime\msvcp140_atomic_wait.dll"
if ($LASTEXITCODE -ne 0) { throw 'tzshim build failed' }

Copy-Item -LiteralPath "$repo\kit" -Destination "$stage\kit" -Recurse
foreach ($dir in 'patches', 'tzshim', 'launcher') { Copy-Item -LiteralPath "$repo\$dir" -Destination "$stage\$dir" -Recurse }
Copy-Item -LiteralPath "$repo\README.md", "$repo\LICENSE" -Destination $stage
Get-ChildItem -LiteralPath "$stage\kit" -Recurse -Directory -Filter __pycache__ | Remove-Item -Recurse -Force

$pyZip = "$repo\dist\$($pyUrl.Split('/')[-1])"
if (-not (Test-Path -LiteralPath $pyZip)) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest $pyUrl -OutFile $pyZip -UseBasicParsing
}
if ((Get-FileHash -LiteralPath $pyZip -Algorithm SHA256).Hash -ne $pySha) { throw "$pyZip failed its checksum" }
Expand-Archive -LiteralPath $pyZip -DestinationPath "$stage\kit\python"

if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip }
# Not Compress-Archive: Windows PowerShell's writes "\" in the names, which some Linux tools take literally.
$py = @"
import os, sys, zipfile
stage, out = sys.argv[1:]
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for folder, dirs, files in os.walk(stage):
        dirs.sort()
        for f in sorted(files):
            path = os.path.join(folder, f)
            z.write(path, os.path.relpath(path, stage).replace(os.sep, '/'))
"@
Set-Content -LiteralPath "$repo\dist\makezip.py" -Value $py -Encoding ASCII
& "$stage\kit\python\python.exe" -I "$repo\dist\makezip.py" $stage $zip
if ($LASTEXITCODE -ne 0) { throw 'zip failed' }
Get-Item -LiteralPath $zip | Select-Object Name, Length
