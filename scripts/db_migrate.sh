#!/usr/bin/env bash
# Database migrations. Usage: db_migrate.sh [upgrade|downgrade|check|status]
#   upgrade   : alembic upgrade head      against $DATABASE_URL (default: local SQLite file backend/dev.db)
#   downgrade : alembic downgrade -1
#   check     : upgrade to head then downgrade to base on a throw-away SQLite DB and compare with the models (pytest)
#   status    : alembic current / history
source "$(dirname "$0")/common.sh"; PY=$(pybin); cd "$BACKEND"
[ -d .venv ] || { "$PY" -m venv .venv; }
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
python -c "import alembic, sqlalchemy" 2>/dev/null || pip install -q -r requirements.txt || die "cannot install dependencies"
export DATABASE_URL="${DATABASE_URL:-sqlite+aiosqlite:///./dev.db}"
case "${1:-upgrade}" in
  upgrade)   run db_upgrade alembic upgrade head ;;
  downgrade) run db_downgrade alembic downgrade -1 ;;
  check)     run db_migration_check python -m pytest -q tests/test_migration.py ;;
  status)    alembic current; alembic history --verbose | head -40 ;;
  *) die "unknown action" ;;
esac
