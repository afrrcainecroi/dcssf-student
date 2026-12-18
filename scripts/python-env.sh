#!/usr/bin/env bash
# Source from any dcssf script. Resolve the portable root from this file.
_DCSSF_TEST_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -x "$_DCSSF_TEST_ROOT/.venv/bin/python" ]]; then
  PYTHON="$_DCSSF_TEST_ROOT/.venv/bin/python"
else
  PYTHON="${PYTHON_BOOTSTRAP:-python3}"
fi
export PYTHON
unset _DCSSF_TEST_ROOT
