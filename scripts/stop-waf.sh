#!/usr/bin/env bash
set -u
NAME=dcssf-waf-internal-lab
if docker container inspect "$NAME" >/dev/null 2>&1; then docker stop "$NAME" >/dev/null; fi
