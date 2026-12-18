# Guided enterprise WAF, IDS and IPS lab (DOC-011)

This guided companion uses the DOC-002 `health` profile's existing Python
services (`hospital`, `laboratory`, `records`), `labctl.py`, `prepare_config.py`,
and `verify.py`. It does not alter DOC-002 starters or its instructor solutions.
The profile accepts requests only through the loopback DCSSF on port 32651; backend
ports are 32751–32753. Application fixtures record request method, path and
`X-Correlation-ID`; that header is a lab correlation value, not authenticated
identity. The stock profile/policy exercises workflow correlation and is not an
IPS policy. The IPS demonstration available in `waf/internal.ars`
is a separate verified single-event shared-dictionary example.

## Run DOC-002 autonomous health exercise

Follow `../README.md`: copy `health/starter.ars` to `health/lab.ars`, complete
the exercise, prepare config, start the services, run `/va lab.conf`, then run
`python3 tools/verify.py health`. Stop the DCSSF with Ctrl-C and services with
`python3 tools/labctl.py stop health`. Never run the runtime commands during
static documentation qualification.

## Security properties and evidence

| Property | Mechanism/evidence | Test |
|---|---|---|
| Only approved routes reach backends | IPS route allowlist and method checks | HTTP status plus per-service `/__lab/state` |
| IDS detects a sequence | IDS AND/NEXT documented in manual; each leaf predicates one observation | report marker and event ordering |
| Transaction identity is explicit | send a per-flow `X-Correlation-ID`; IDS `DCSSFR` captures and compares it | interleave IDs A/B and reverse branch order |
| IDS changes shared state | `DEFINE DICTIONARY` plus IDS `SET`; IPS reads the dictionary | report then later request receives deny |
| IPS is prospective | IPS denies only after state is set; observation request itself is not recalled | observation returns/forwards, next protected request denied |
| No trust in client identity | role and identity headers are caller-controlled in the fixture | negative tests omit/forge role; production must authenticate upstream |

The state transition is not a transaction spanning the request, IDS and a later
IPS. Concurrent requests can race between observing and setting state; compound
read-modify-write atomicity is not promised. A report is an asynchronous
observation, not a blocking acknowledgment. Do not treat arbitrary client IDs
as principals or authorization. Use a trusted identity assertion from an
authenticated upstream and a server-minted correlation key in production.

## Static/runtime separation

This companion intentionally adds no duplicate services or runner. Runtime
commands above are prepared instructions; do not run them for documentation
qualification. The existing verifier exercises DOC-002, not the new guided
sequence. A future runtime qualification must add a dedicated profile and
assert HTTP status, all backend counters, IDS report, shared state and interleaved
concurrent transactions before claiming end-to-end verification.
