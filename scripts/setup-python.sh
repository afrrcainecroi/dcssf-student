#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BOOTSTRAP="${PYTHON_BOOTSTRAP:-python3}"
command -v "$PYTHON_BOOTSTRAP" >/dev/null 2>&1 || { echo "Python 3 non trovato: serve Python >= 3.9 con modulo venv." >&2; exit 2; }
"$PYTHON_BOOTSTRAP" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 9) else 1)' || { echo "Serve Python 3.9 o superiore." >&2; exit 2; }
"$PYTHON_BOOTSTRAP" -m venv "$ROOT/.venv" || { echo "Creazione venv non riuscita. Installa il supporto venv della distribuzione, poi riprova." >&2; exit 2; }
echo "Ambiente creato in $ROOT/.venv"
echo "Tutte le dipendenze dei laboratori sono nella standard library: non serve pip install."
echo "Esegui ./scripts/check-python.sh per controllare l'ambiente."
