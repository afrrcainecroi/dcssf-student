# Guided enterprise WAF + IDS + IPS lab (DOC-011A)

## Security goal and topology

```text
Internet/client -> perimeter firewall -> DCSSF in DMZ -> internal segmentation firewall
                                                          |-> service-a (127.0.0.1:32781)
                                                          `-> service-b (127.0.0.1:32782)
```

The firewall is a deployment boundary, not a simulated component. IPS forwards `/flow/start` and `/flow/commit` to two distinct permissive Python services. The IDS IDS correlates an ordered pair of HTTP send observations for the explicit `tx` query value. After the second event, IDS writes shared dictionary state and emits a report. A later IPS denies `/flow/protected` for that same key. The first two requests are not blocked retroactively.

Threat model: the client is untrusted. The `tx` query parameter is only a correlation key; it proves no user identity, role, or authorization. The fixture accepts an arbitrary key for isolation testing. A caller can change the key to evade a key-scoped quarantine, so production policy must use identity established by a trusted authentication boundary and a server-issued, collision-resistant transaction key. Query transport is used to align with the already-qualified IDS concurrency and IPS fixtures; it is not an authentication mechanism.

## Files and linkage

- `enterprise.ars`: IPS allow/deny/forwarding and IDS two-event correlation.
- `enterprise.conf`: dedicated loopback listener, isolated ports, and `LbUser_LspCode=enterprise.scm`.
- `enterprise.scm`: minimal bootstrap importing the deployed `(mtfa eis)` and `(mtfa va)` modules; no custom policy callback is required.
- `start-services.sh`, `stop-services.sh`: two existing DOC-002 generic Python backend instances.
- `run-va.sh`, `stop-va.sh`: run DCSSF inside the project Docker image and stop only this lab container.
- `verify.py`: PASS/FAIL/SKIP verifier for HTTP, backend counters, report and transaction partitioning.
- `../../doc002/server/org_app.py`: reused HTTP fixture with authenticated local admin state endpoint.
- `../../manual/labs/dcssf-011-guided/index.html`: detailed professional manual page.

## Run (runtime qualification, intentionally not run during authoring)

Terminal 1, from repository root:

```sh
bash labs/dcssf-011-guided/start-services.sh
```

Terminal 2 (Docker image is `francoarcieri/dcssf:07.05` by default; `DCSSF_IMAGE` can select an already-qualified image):

```sh
bash labs/dcssf-011-guided/run-va.sh
```

Terminal 3:

```sh
python3 labs/dcssf-011-guided/verify.py
```

Stop the container with Ctrl-C in terminal 2 or, from another terminal, `bash labs/dcssf-011-guided/stop-va.sh`. Then clean up backend processes:

```sh
bash labs/dcssf-011-guided/stop-services.sh
```

The Linux Docker host-network mode shares host loopback: DCSSF listener 32681 (virtual listener 32682), backend services 32781/32782, control ports 61280 and 61285–61288. Docker mounts only the lab directory at `/lab` (working directory `/lab`); the image supplies installed modules and libraries. DCSSF loads the installed modules and libraries supplied by the image through `GUILE_LOAD_PATH`, `GUILE_LOAD_COMPILED_PATH` and `LD_LIBRARY_PATH`; source files from the development environment are neither required nor mounted. Overrides: `DCSSF_GUILE_LOAD_PATH`, `DCSSF_GUILE_LOAD_COMPILED_PATH`, `DCSSF_LD_LIBRARY_PATH`, and `DCSSF_IMAGE`. A preflight that does not start `/va` checks `/va`, lab configuration/policy/bootstrap files, the Guile module path and required installed `.go` files. It does not impose existence/content checks on native-library directories. Ensure ports are free first. The runner refuses an existing lab container or occupied DCSSF/control port. The verifier exits 0 when all required assertions pass, 1 on failed assertions, and 2 when prerequisites are missing. SKIP records semantic limitations that cannot be certified as a positive runtime property.

## Scheme bootstrap and ARS diagnostic

DCSSF loads `enterprise.scm` before compiling `enterprise.ars`; the file is in the `/lab` bind mount. No deployment source tree is required or mounted. Guile uses the preinstalled modules and native libraries in the image; no mount overlays those directories. This policy’s IDS shared-state `SET` may emit `GetOther(action): unsupported atype=12 observable=0`. In the permitted source, action type 12 is `SET_SHARED_VALUE`; `GetOther` is the HTTP-observable collector and does not special-case that action type when its `observable` is NONE. The transaction key is selected through `http.query["tx"]`, following existing qualified fixtures, and the executor has a separate `SET_SHARED_VALUE` path. Treat the message as a collector diagnostic, not evidence that the SET failed. Verify the report and subsequent IPS behavior in runtime qualification.

## Expected evidence and limitations

The verifier expects service-a and service-b counters to increment for forwarded workflow events, no increment for IPS-denied requests, and a report containing `QUARANTINED_TX=<id>` before testing subsequent denial. It interleaves `mix-A` and `mix-B`; checks out-of-order, duplicate, missing and mismatched IDs; and probes a client-forged role header. A duplicate start is expected to leave a viable pending IDS instance, after which a matching commit completes one sequence. Confirm that behavior on the target build.

IDS state belongs to runtime instances, and the rule explicitly compares the captured transaction key at the second step; transaction IDs do not implicitly isolate instances. Shared dictionary writes are not a transactional compare-and-set. A race between the second observation and an in-flight protected request can allow that request through. REPORT is asynchronous. No retroactive blocking, durable state, expiry policy, or production authentication is provided by this fixture.
