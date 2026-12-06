$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$AndroidDir = Join-Path $ProjectRoot "android"
$LocalProps = Join-Path $AndroidDir "local.properties"

if (-not (Test-Path $LocalProps)) {
    $DefaultSdk = Join-Path $env:LOCALAPPDATA "Android\Sdk"
    if (Test-Path $DefaultSdk) {
        $SdkForward = $DefaultSdk -replace "\\", "/"
        "sdk.dir=$SdkForward" | Set-Content -Path $LocalProps -Encoding ASCII
    } else {
        throw "Khong tim thay Android SDK. Hay cai SDK hoac tao file $LocalProps."
    }
}

$GradleBat = Join-Path $env:LOCALAPPDATA "gradle-8.7\gradle-8.7\bin\gradle.bat"
if (-not (Test-Path $GradleBat)) {
    $GradleCmd = Get-Command gradle -ErrorAction SilentlyContinue
    if ($null -eq $GradleCmd) {
        throw "Khong tim thay Gradle 8.7 tai $GradleBat hoac trong PATH."
    }
    $GradleBat = $GradleCmd.Source
}

Write-Host "=== Build Android APK bang Gradle ==="
& $GradleBat -p $AndroidDir assembleDebug --no-daemon
if ($LASTEXITCODE -ne 0) {
    throw "Gradle assembleDebug that bai voi ma loi $LASTEXITCODE"
}

$DebugApk = Join-Path $AndroidDir "app\build\outputs\apk\debug\app-debug.apk"
if (-not (Test-Path $DebugApk)) {
    throw "Khong tim thay file APK tai $DebugApk"
}

$ReleasesDir = Join-Path $ProjectRoot "releases"
New-Item -ItemType Directory -Force -Path $ReleasesDir | Out-Null

$OutApk = Join-Path $ReleasesDir "AutoBuyCola-Android.apk"
Copy-Item -Path $DebugApk -Destination $OutApk -Force

Write-Host "Hoan tat: $OutApk"

