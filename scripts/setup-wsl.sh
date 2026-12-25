#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
certi_python="${CERTICHAIN_PYTHON:-python3.12}"
if ! command -v "$certi_python" >/dev/null; then
  echo "Install Python 3.12 or set CERTICHAIN_PYTHON to its executable." >&2
  exit 1
fi
"$certi_python" -c 'import sys; assert sys.version_info[:2] == (3, 12), "Python 3.12 is required"'
if ! command -v npm >/dev/null; then
  echo "Install Node.js 22 LTS with npm in your Linux environment." >&2
  exit 1
fi

"$certi_python" -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
npm ci
.venv/bin/python scripts/init_env.py
npm run compile -w blockchain
.venv/bin/python -m flask --app backend/app.py db upgrade
.venv/bin/python scripts/seed_if_demo.py
echo "Setup complete. See the WSL quickstart in README.md to start the services."