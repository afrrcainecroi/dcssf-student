#!/usr/bin/env bash
set -euo pipefail
docker container inspect dcssf-lab02-auth-abuse >/dev/null 2>&1 || { echo "No LAB-01 container"; exit 0; }
docker stop --time 5 dcssf-lab02-auth-abuse >/dev/null
