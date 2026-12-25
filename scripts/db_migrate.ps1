# Usage: .\scripts\db_migrate.ps1 [-Action upgrade|downgrade|check|status]   (DATABASE_URL defaults to a local SQLite file)
param([ValidateSet('upgrade', 'downgrade', 'check', 'status')][string]$Action = 'upgrade')
. "$PSScriptRoot\common.ps1"; $py = Py; Set-Location $Backend; if (-not (Test-Path .venv)) { & $py -m venv .venv }; & .\.venv\Scripts\Activate.ps1
python -c "import alembic, sqlalchemy" 2>$null; if ($LASTEXITCODE -ne 0) { pip install -q -r requirements.txt }
if (-not $env:DATABASE_URL) { $env:DATABASE_URL = 'sqlite+aiosqlite:///./dev.db' }
switch ($Action) { 'upgrade' { exit (Run-Logged 'db_upgrade' 'alembic' @('upgrade', 'head')) } 'downgrade' { exit (Run-Logged 'db_downgrade' 'alembic' @('downgrade', '-1')) }
  'check' { exit (Run-Logged 'db_migration_check' 'python' @('-m', 'pytest', '-q', 'tests/test_migration.py')) } 'status' { alembic current; alembic history --verbose } }
