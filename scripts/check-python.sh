#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -x "$ROOT/.venv/bin/python" ]]; then PY="$ROOT/.venv/bin/python"; else PY="${PYTHON_BOOTSTRAP:-python3}"; fi
command -v "$PY" >/dev/null 2>&1 || { echo "Interprete Python non trovato. Esegui ./scripts/setup-python.sh." >&2; exit 2; }
"$PY" - <<'PY'
import sys
required = ("argparse", "concurrent.futures", "csv", "datetime", "http.client", "http.server", "json", "pathlib", "socket", "subprocess", "threading", "urllib.error", "urllib.parse", "urllib.request", "uuid")
if sys.version_info < (3, 9):
    raise SystemExit("Serve Python 3.9 o superiore; trovato " + sys.version.split()[0])
for name in required:
    __import__(name)
print("Python OK:", sys.version.split()[0], "|", sys.executable)
print("Moduli standard library richiesti: OK")
PY
