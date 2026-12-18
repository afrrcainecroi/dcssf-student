#!/usr/bin/env bash
set -euo pipefail
curl --noproxy '*' -fsS -H 'X-Lab-Admin: local-lab-only' http://127.0.0.1:32880/__lab/state
