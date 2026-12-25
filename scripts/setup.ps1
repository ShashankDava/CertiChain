$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
if (!(Get-Command node -ErrorAction SilentlyContinue)) { throw 'Install Node.js 22 LTS, then retry.' }
$null = New-Item -ItemType Directory -Path '.runtime' -Force
$launcher = Join-Path $root '.runtime/python-launcher.json'
$venvPython = Join-Path $root '.venv/Scripts/python.exe'
$base = $env:CERTICHAIN_PYTHON
if (!$base -and (Test-Path -LiteralPath $launcher)) {
    $previous = Get-Content -LiteralPath $launcher -Raw | ConvertFrom-Json
    if ($previous.base -and (Test-Path -LiteralPath $previous.base)) { $base = $previous.base }
}
if (!$base) {
    if (!(Get-Command py -ErrorAction SilentlyContinue)) { throw 'Install Python 3.12 with its Windows launcher, then retry.' }
    $base = & py -3.12 -c 'import sys; print(sys.executable)'
    if ($LASTEXITCODE -ne 0 -or !$base) { throw 'Python 3.12 is unavailable. Set CERTICHAIN_PYTHON to its installed python.exe if needed.' }
}
& $base -c 'import sys; assert sys.version_info[:2] == (3, 12)'
if ($LASTEXITCODE -ne 0) { throw 'Select a working Python 3.12 interpreter.' }

$python = $venvPython
$libraries = $null
if (!(Test-Path -LiteralPath $venvPython)) {
    & $base -m venv .venv
}
$venvWorks = $false
if (Test-Path -LiteralPath $venvPython) {
    try {
        & $venvPython -c 'import sys; assert sys.version_info[:2] == (3, 12)' 2>$null
        $venvWorks = $LASTEXITCODE -eq 0
    } catch { }
}
if ($venvWorks) {
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        $env:UV_CACHE_DIR = Join-Path $root '.runtime/uv'
        & uv pip install --python $python -r backend/requirements.txt
    } else {
        & $python -m ensurepip --upgrade
        if ($LASTEXITCODE -ne 0) { throw 'Could not initialize pip.' }
        & $python -m pip install -r backend/requirements.txt
    }
} else {
    Write-Host 'Using the installed Python directly with workspace-local libraries.'
    $python = $base
    $libraries = Join-Path $root '.runtime/python-libs'
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        $env:UV_CACHE_DIR = Join-Path $root '.runtime/uv'
        & uv pip install --python $python --target $libraries -r backend/requirements.txt
    } else {
        & $python -m pip install --target $libraries -r backend/requirements.txt
    }
    $installation = $LASTEXITCODE
    if ($installation -ne 0) { throw 'Python library installation failed.' }
    $env:PYTHONPATH = $libraries
}
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
@{executable=$python;libraries=$libraries;base=$base} | ConvertTo-Json | Set-Content -LiteralPath $launcher

& npm.cmd ci
if ($LASTEXITCODE -ne 0) { throw 'npm installation failed.' }
& $python scripts/init_env.py
if ($LASTEXITCODE -ne 0) { throw 'Environment initialization failed.' }
$env:HARDHAT_DISABLE_TELEMETRY_PROMPT = 'true'
& npm.cmd run compile -w blockchain
if ($LASTEXITCODE -ne 0) { throw 'Contract compilation failed.' }
& $python -m flask --app backend/app.py db upgrade
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
& $python scripts/seed_if_demo.py
if ($LASTEXITCODE -ne 0) { throw 'Demo seeding failed.' }
Write-Host 'Setup complete. Run start.bat.'
