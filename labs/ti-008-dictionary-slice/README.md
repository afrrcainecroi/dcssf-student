# DCSSF-TI-008-004 — dictionary slice fixture

## Status

- **IMPLEMENTED:** isolated ARS/config/bootstrap, synthetic A/B HTTP backends, user-run scripts and a report verifier.
- **STATICALLY VERIFIED:** dictionary declaration/access syntax, IDS NEXT structure, known route/redirect/report forms, and source-level trust limitations.
- **RUNTIME NOT TESTED:** Codex did not start VA, Docker, the backends or verify.py.
- **BLOCKED:** automatic ENABLE/DISABLE_AR containment. The current Observation path cannot establish an authenticated asset identity or trusted event; paths and HTTP fields are client-controlled. This fixture intentionally emits only synthetic IDS reports.

The fixture sets both software-agent and hardware-agent ports to 0. VA source inserts those listener endpoints only for nonzero ports, so the lab does not expose the unauthenticated agent observation ingress while exercising its internal HTTP sensor.

Asset A is declared as lab-log4j-vulnerable-01, Apache Log4j 2.14.1, with synthetic applicability to CVE-2021-44228. Asset B is lab-log4j-patched-02, Apache Log4j 2.17.1, with false applicability. TI008_KEV and TI008_EPSS_SYNTHETIC are separate from the two inventory dictionaries. The EPSS value is a placeholder for exercising typed dictionary parsing; it is not a FIRST observation or production score.

The backend response labels and test URL paths are synthetic lab values. The backend does not inspect software and makes no claim that either version is installed. http.url selects a test route but is not used as the asset identity. The IDS uses the internal sensor's NET_TCP_IPDST value (the selected upstream IP:port) to look up an administrator-authored endpoint-to-asset mapping. http.query, headers and body are not identity credentials. The IDS positive case demonstrates NEXT and dictionary predicates but cannot authorize a safe mitigation.

## Files

- ti008.ars: TI and inventory dictionaries, two test backend routes, a stateful positive synthetic report IDS, negative IDS predicates and first-match sentinel.
- ti008.conf, ti008.scm: standalone VA/Guile lab configuration.
- backend.py: standard-library HTTP servers for synthetic A/B.
- start-backends.sh, stop-backends.sh: user-operated backend lifecycle scripts.
- run-va.sh, stop-va.sh: user-operated VA container lifecycle scripts; no image pull is attempted.
- verify.py: user-run HTTP/report checks. It is not executed during static validation and marks security cases that this partial slice cannot prove as BLOCKED.
- run/reports/, run/backends/: runtime artifacts, initially empty.

## Run later, under user control

From the LISP repository root, after checking ports 33281–33284, 33287 and 33291–33292:

1. Start the backends in the authorized container's network namespace: `docker exec 38d7ae42cc9b sh -lc 'cd /vapps/labs/ti-008-dictionary-slice && bash start-backends.sh'`. The VA container uses host networking in the Docker daemon namespace, which is separate from the local CLI namespace; host-started loopback backends are not reachable from VA.
2. In terminal 2 run: bash labs/ti-008-dictionary-slice/run-va.sh. It inspects only the authorized container ID, requires this fixture to be present in a bind mount, prints the /va SHA-256, checks directory access and refuses to start if a /va process is already active. It then uses docker exec only. Set DCSSF_CONTAINER_ID if the supplied container ID has changed; do not substitute another container.
3. In terminal 3 run: python3 labs/ti-008-dictionary-slice/verify.py
4. Stop only the foreground VA docker exec with Ctrl-C (stop-va.sh prints this instruction but sends no signal); stop only the fixture backend with `docker exec 38d7ae42cc9b sh -lc 'cd /vapps/labs/ti-008-dictionary-slice && bash stop-backends.sh'`.

The verifier checks a positive synthetic A report, no unexpected reports for B/missing KEV/missing inventory/different CVE, that arbitrary query claims do not create a correlation report, and the first-match sentinel. A printed PASS qualifies only these runtime reporting assertions on the user's actual binary. It never means TI-based mitigation is operational.

## Limits

The route ARs use paths to select test backends. This is only test plumbing. The IDS uses those paths as synthetic event labels, so a client can generate them. No IPS is gated by this correlation and no IDS action changes an IPS. Consequently, rollback, per-asset isolation of a mitigation, and concurrency of IPS toggles are not part of this fixture and remain blocked pending an authenticated source/service binding. NEXT state lifetime is bounded by the configured timeout; the full IDS engine lifecycle and current-request race behavior require user runtime qualification.
