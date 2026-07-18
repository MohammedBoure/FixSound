param(
    [switch]$Installer
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$pythonCommand = Get-Command py.exe -ErrorAction SilentlyContinue
if ($pythonCommand) {
    $pythonExe = $pythonCommand.Source
    $pythonArgs = @("-3")
} else {
    $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        throw "Python is required on the build machine."
    }
    $pythonExe = $pythonCommand.Source
    $pythonArgs = @()
}

$vendor = Join-Path $root "vendor\ffmpeg"
New-Item -ItemType Directory -Force -Path $vendor | Out-Null
$ffmpeg = Join-Path $vendor "ffmpeg.exe"
$ffprobe = Join-Path $vendor "ffprobe.exe"
$speech = Join-Path $root "vendor\speech"
$deepFilter = Join-Path $speech "deep-filter.exe"
if (-not (Test-Path $ffmpeg)) {
    $found = Get-Command ffmpeg.exe -ErrorAction SilentlyContinue
    if ($found) { Copy-Item -LiteralPath $found.Source -Destination $ffmpeg }
}
if (-not (Test-Path $ffprobe)) {
    $found = Get-Command ffprobe.exe -ErrorAction SilentlyContinue
    if ($found) { Copy-Item -LiteralPath $found.Source -Destination $ffprobe }
}
if (-not (Test-Path $ffmpeg) -or -not (Test-Path $ffprobe)) {
    throw "FFmpeg and FFprobe are required. Install them or place both files in vendor\ffmpeg."
}
if (-not (Test-Path $deepFilter)) {
    throw "DeepFilterNet is required for a professional release. Place deep-filter.exe in vendor\speech."
}

& $pythonExe @pythonArgs -m pip install -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { throw "Could not install build dependencies." }

Remove-Item -Recurse -Force -ErrorAction SilentlyContinue build\pyinstaller, dist\FixSound
& $pythonExe @pythonArgs -m PyInstaller --noconfirm --clean --windowed --name FixSound `
    --paths src `
    --add-data "vendor\ffmpeg;vendor\ffmpeg" `
    --add-data "vendor\speech;vendor\speech" `
    --collect-data PySide6 `
    src\fixsound\__main__.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

if ($Installer) {
    $iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
    if (-not $iscc) { throw "Inno Setup is required for -Installer." }
    & $iscc.Source installer\FixSound.iss
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed." }
}

Write-Host "Build completed: $root\dist\FixSound"