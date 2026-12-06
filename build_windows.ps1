$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

Write-Host "=== Dong goi AutoBuyCola cho Windows ==="

py -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name AutoBuyCola `
    --hidden-import=pynput.keyboard._win32 `
    --hidden-import=pynput.mouse._win32 `
    auto_buy_cola_gui.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller that bai voi ma loi $LASTEXITCODE"
}

$DistExe = Join-Path $ProjectRoot "dist\AutoBuyCola.exe"
if (-not (Test-Path $DistExe)) {
    throw "Khong tim thay file $DistExe"
}

Write-Host "=== Kiem tra tu chay (--self-test) ==="
$proc = Start-Process -FilePath $DistExe -ArgumentList "--self-test" -Wait -PassThru -NoNewWindow
if ($proc.ExitCode -ne 0) {
    throw "Kiem tra --self-test that bai voi ma loi $($proc.ExitCode)"
}

$ReleasesDir = Join-Path $ProjectRoot "releases"
New-Item -ItemType Directory -Force -Path $ReleasesDir | Out-Null

$OutExe = Join-Path $ReleasesDir "AutoBuyCola-Windows.exe"
Copy-Item -Path $DistExe -Destination $OutExe -Force

$OutZip = Join-Path $ReleasesDir "AutoBuyCola-Windows.zip"
$GuideFile = Join-Path $ReleasesDir "HUONG_DAN_WINDOWS.txt"
$AhkFile = Join-Path $ProjectRoot "auto_buy_cola.ahk"

if (-not (Test-Path $GuideFile)) {
    throw "Khong tim thay file huong dan: $GuideFile"
}
if (-not (Test-Path $AhkFile)) {
    throw "Khong tim thay file AHK: $AhkFile"
}

if (Test-Path $OutZip) {
    Remove-Item $OutZip -Force
}

py -c "import zipfile, pathlib; z = zipfile.ZipFile(r'$OutZip', 'w', zipfile.ZIP_DEFLATED); [z.write(p, pathlib.Path(p).name) for p in [r'$DistExe', r'$AhkFile', r'$GuideFile']]; z.close()"
if ($LASTEXITCODE -ne 0) {
    throw "Dong goi ZIP that bai"
}

Write-Host "Hoan tat:"
Write-Host " - $OutExe"
Write-Host " - $OutZip"
