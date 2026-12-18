#!/usr/bin/env bash
set -euo pipefail
_TEST_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
_TEST_ROOT="$_TEST_SCRIPT_DIR"
while [[ ! -f "$_TEST_ROOT/scripts/python-env.sh" && "$_TEST_ROOT" != / ]]; do _TEST_ROOT="$(dirname "$_TEST_ROOT")"; done
source "$_TEST_ROOT/scripts/python-env.sh"
unset _TEST_SCRIPT_DIR _TEST_ROOT
scenario=${1:?usage: start-lab.sh <scenario>}
root=$(cd "$(dirname "$0")" && pwd)
"$PYTHON" "$root/tools/labctl.py" start "$scenario"
echo "Server attivi. In un terminale separato: DCSSF_VA_BIN=/va bash '$root/run-va.sh' '$scenario'"
echo "Verifica: \"$PYTHON\" '$root/tools/verify.py' '$scenario'"
