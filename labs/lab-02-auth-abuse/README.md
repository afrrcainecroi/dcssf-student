# LAB-02 — Authentication abuse and IDS

**State:** IMPLEMENTED; Python/shell/HTML statically verified; ARS not compiled; runtime not yet qualified. The service has synthetic users and always returns a synthetic failure; no real password is accepted or checked.

## Run

From repository root, Terminal 1:

```sh
bash labs/lab-02-auth-abuse/start-services.sh
```

Terminal 2, baseline VA in foreground:

```sh
bash labs/lab-02-auth-abuse/run-va.sh config/baseline.conf
```

Terminal 3:

```sh
python3 labs/lab-02-auth-abuse/tests/verify.py --profile baseline
```

Stop VA with Ctrl-C or `stop-va.sh`. The protected policy used by this package is included at `policies/protected.ars`; no file from another project directory is required. Restart Terminal 2 using `config/protected.conf`, then run `--profile protected` in Terminal 3. Finally run `stop-va.sh` and `stop-services.sh`.

The bounded attack sends two form POST requests using `student-01`, `student-02` and the fake password `fake-invalid`. Run it against each profile with `python3 labs/lab-02-auth-abuse/attacks/simulate.py`; the script rejects non-loopback targets. Backend listens only on 127.0.0.1:32802; VA is Docker image `francoarcieri/dcssf:07.05` on the isolated host loopback.

The protected IDS observes two distinct usernames in ordered login requests, emits `auth_abuse`, and updates an in-memory scalar. The subsequent `/account` IPS denies access. The verifier checks 401 for both forwarded synthetic attempts, waits asynchronously for REPORT, then requires 403 plus an unchanged backend counter for `/account`. The detection is deliberately global to this isolated process and can flag legitimate multi-user activity. It is not a production rate limiter, identity system, or evidence that DCSSF inspected application login results. `tx` or user names are not authenticated identity; credential validity and authorization belong to the application.
