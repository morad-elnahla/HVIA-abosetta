param([ValidateRange(1, 65535)][int]$Port = 8000)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!(Test-Path .venv/Scripts/python.exe)) {
    if (Get-Command uv -ErrorAction SilentlyContinue) {
        uv venv --python 3.12
        uv pip install -r requirements-dev.lock
    } else {
        python -m venv .venv
        .venv/Scripts/python -m pip install -r requirements-dev.lock
    }
    if ($LASTEXITCODE) {throw 'Dependency setup failed'}
}
if (!(Test-Path web/node_modules)) {
    npm.cmd --prefix web ci
    if ($LASTEXITCODE) {throw 'npm ci failed'}
}
npm.cmd --prefix web run build
if ($LASTEXITCODE) {throw 'Web build failed'}
.venv/Scripts/python -m alembic upgrade head
if ($LASTEXITCODE) {throw 'Migration failed'}
$mode = .venv/Scripts/python -c "from server.db import MODE;print(MODE)"
if ($mode -eq 'showcase') {
    .venv/Scripts/python -m server.cli showcase
} elseif ($mode -eq 'private') {
    .venv/Scripts/python -m server.cli bootstrap
}
if ($LASTEXITCODE) {throw 'Local bootstrap failed'}
.venv/Scripts/python -m uvicorn server.main:app --host 127.0.0.1 --port $Port --no-access-log
