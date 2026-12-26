$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$env:TEMP=$PSScriptRoot
$env:TMP=$PSScriptRoot
$env:PYINSTALLER_CONFIG_DIR=Join-Path $PSScriptRoot 'build-cache'
& .\.venv\Scripts\python.exe -m PyInstaller --distpath release GestureDesk.spec
if ($LASTEXITCODE -ne 0) {throw 'PyInstaller failed'}
