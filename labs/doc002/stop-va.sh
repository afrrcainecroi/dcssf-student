#!/usr/bin/env bash
set -euo pipefail
scenario=${1:?usage: stop-va.sh cybersecurity|health|supplychain|finance}
case "$scenario" in cybersecurity|health|supplychain|finance) ;; *) echo "scenario non valido" >&2; exit 2;; esac
name="dcssf-doc002-$scenario"
docker container inspect "$name" >/dev/null 2>&1 || { echo "$scenario: VA container not running"; exit 0; }
docker stop --time 5 "$name" >/dev/null
echo "$scenario: VA container stopped"
