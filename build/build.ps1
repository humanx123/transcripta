<#
  Compila Transcripta para Windows:
    1. Python 3.11 embebido + dependencias  -> build\stage\Transcripta\runtime
    2. Código de la app                     -> build\stage\Transcripta\app
    3. Instalador Inno Setup                -> build\dist\Transcripta-Setup-<versión>.exe

  Uso:  powershell -ExecutionPolicy Bypass -File build\build.ps1 [-SinInstalador] [-Limpio]
#>
param([switch]$SinInstalador, [switch]$Limpio)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Raiz    = Split-Path -Parent $PSScriptRoot
$Build   = $PSScriptRoot
$Cache   = Join-Path $Build "cache"
$Stage   = Join-Path $Build "stage\Transcripta"
$Runtime = Join-Path $Stage "runtime"
$App     = Join-Path $Stage "app"
$PyVer   = "3.11.9"
$Version = (Select-String -Path "$Raiz\backend\transcripta\__init__.py" -Pattern '__version__ = "(.+)"').Matches[0].Groups[1].Value

function Paso($t) { Write-Host "`n=== $t ===" -ForegroundColor Yellow }
function Ejecutar($exe, [string[]]$argumentos) {
    & $exe @argumentos
    if ($LASTEXITCODE -ne 0) { throw "Falló: $exe $($argumentos -join ' ')" }
}

New-Item -ItemType Directory -Force $Cache | Out-Null
if ($Limpio -and (Test-Path $Stage)) { Remove-Item -Recurse -Force $Stage }

Paso "1/4 Python $PyVer embebido"
$zip = Join-Path $Cache "python-$PyVer-embed-amd64.zip"
if (-not (Test-Path $zip)) {
    curl.exe -L --fail -o $zip "https://www.python.org/ftp/python/$PyVer/python-$PyVer-embed-amd64.zip"
    if ($LASTEXITCODE) { throw "No se pudo descargar Python embebido" }
}
if (-not (Test-Path "$Runtime\python.exe")) {
    New-Item -ItemType Directory -Force $Runtime | Out-Null
    Expand-Archive -Force $zip $Runtime
    Set-Content -Encoding ascii "$Runtime\python311._pth" "python311.zip`r`n.`r`n..\app`r`nLib\site-packages`r`nimport site`r`n"
    $getpip = Join-Path $Cache "get-pip.py"
    if (-not (Test-Path $getpip)) { curl.exe -L --fail -o $getpip "https://bootstrap.pypa.io/get-pip.py" }
    Ejecutar "$Runtime\python.exe" @("-s", $getpip, "--no-warn-script-location")
}

Paso "2/4 Dependencias en el runtime (aisladas del Python del sistema)"
Ejecutar "$Runtime\python.exe" @("-s", "-m", "pip", "install", "--no-warn-script-location", "--disable-pip-version-check", "-r", "$Raiz\backend\requirements.txt")
Ejecutar "$Runtime\python.exe" @("-s", "-c", "import fastapi, uvicorn, multipart, webview, requests, faster_whisper, ctranslate2, av, yt_dlp, imageio_ffmpeg; print('dependencias OK', imageio_ffmpeg.get_ffmpeg_exe())")

Paso "3/4 Código de la app"
if (Test-Path $App) { Remove-Item -Recurse -Force $App }
New-Item -ItemType Directory -Force $App | Out-Null
foreach ($item in @("transcripta", "static", "assets", "server.py", "run.py", "requirements.txt")) {
    Copy-Item -Recurse -Force "$Raiz\backend\$item" $App
}
Copy-Item -Force "$Raiz\LICENSE", "$Raiz\CREDITOS.md" $App
Get-ChildItem -Recurse -Force -Directory $Stage -Include "__pycache__", "tests", "test" -ErrorAction SilentlyContinue |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Force "$Runtime\Scripts\*.exe" -ErrorAction SilentlyContinue

# Prueba de arranque del servidor con el runtime embebido (sin ventana, datos aislados)
$env:TRANSCRIPTA_DATA_DIR = Join-Path $Cache "datos-prueba"
Remove-Item -Recurse -Force $env:TRANSCRIPTA_DATA_DIR -ErrorAction SilentlyContinue
Ejecutar "$Runtime\python.exe" @("-s", "-c", "import sys, os; sys.path.insert(0, r'$App'); os.chdir(r'$App'); from fastapi.testclient import TestClient; import server; c = TestClient(server.app); assert c.get('/api/ajustes').status_code == 200; assert c.get('/v1/models').status_code == 401; print('servidor OK')")
Remove-Item Env:\TRANSCRIPTA_DATA_DIR

$tam = "{0:N0} MB" -f ((Get-ChildItem -Recurse $Stage | Measure-Object Length -Sum).Sum / 1MB)
Write-Host "Paquete preparado: $Stage ($tam)"

if ($SinInstalador) { exit 0 }
Paso "4/4 Instalador Inno Setup"
$iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "C:\Program Files (x86)\Inno Setup 6\ISCC.exe", "C:\Program Files\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "No encuentro Inno Setup 6 (ISCC.exe). Instálalo desde https://jrsoftware.org/isdl.php" }
Ejecutar $iscc @("/Q", "/DAppVersion=$Version", "$Build\installer.iss")
$exe = Join-Path $Build "dist\Transcripta-Setup-$Version.exe"
Write-Host ("`nINSTALADOR: {0} ({1:N0} MB)" -f $exe, ((Get-Item $exe).Length / 1MB)) -ForegroundColor Green
