# LAB-07 — Threat Intelligence preparation (NON QUALIFIED)

**State:** IMPLEMENTED preparation only; DCSSF integration BLOCKED / NOT IMPLEMENTED. The fixture contains one synthetic KEV-shaped record and is included locally in this directory. It is not a real threat feed and is not consumed by VA/IPS/IDS/Hyperscan.

From the root of the copied `` distribution, prepare the local Python environment and run the tool:

```sh
./scripts/setup-python.sh
./scripts/check-python.sh
./.venv/bin/python labs/lab-07-threat-intelligence/prepare.py
```

The tool reads `labs/lab-07-threat-intelligence/fixtures/kev-valid.json`, validates its local shape, and writes `fixtures/review.csv` with `MANUAL_REVIEW_ONLY`. It uses only Python's standard library, performs no network access, and creates no policy. The packaged exercise is independent of the development repository.

A future runtime lab needs an explicitly reviewed mapping from asset inventory and indicator data to a supported DCSSF collection/rule, safe synthetic endpoints, and operator qualification of the resulting IPS/IDS decision. No successful integration is simulated here.
