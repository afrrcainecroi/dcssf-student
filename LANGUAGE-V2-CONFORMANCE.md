# DCSSF language v2 conformance status

This is the status source for the active language v2 runtime conformance lab. The active rules remain in the single `waf/internal.ars`; executable requests and expected REPORT records live under `rules/`, with run evidence under `logs/`. Status is based on Franco's runtime results, not source inspection or compilation.

## Overall status

**IMPLEMENTED** and **RUNTIME VERIFIED** for the capability groups listed below. Franco's closeout gate, without restarting DCSSF between tests, was:

```text
NEXT-B-FIRST-REPEAT-001 x3  PASS
NEXT-B-FIRST-001 x2         PASS
vr-basic x2                 PASS
vr-logic                    PASS
all-v2 x2                   PASS
```

The second `all-v2` ran on the same DCSSF process as the first. This verifies suite repeatability while partial and concurrent VR instances persist.

## Observation and predicates

- **RUNTIME VERIFIED** — The current Observation is the only new datum that advances a VR instance. Runtime state retains consumed/completed branches, current NEXT stage, per-instance VAR and logical state; completed conditions are not rematched.
- **RUNTIME VERIFIED** — Multiple predicates in one leaf must match the same Observation.
- **RUNTIME VERIFIED** — WAF `NET_TCP_RECV` events can produce Observations whose HTTP request fields are empty. This is valid input to the language runtime; events are not globally filtered.
- **RUNTIME VERIFIED** — `TRUE` is an always-matching candidate, including on an Observation with empty HTTP fields. An uncorrelated TRUE can consume the next Observation reaching its stage. OR ELSE fixtures correlate the decision to the intended application Observation on that same Observation.

## AR

**RUNTIME VERIFIED**: `AR-001`, `AR-002-POSITIVE`, `AR-002-NEGATIVE`, `AR-FIRST-001`.

- The first fully matching AR wins; later AR rules are not evaluated.
- Multiple actions are supported.
- `NET.IPDST` denotes the local listener/bound endpoint.

## VR logical operators

### AND

**RUNTIME VERIFIED**: `AND-A-B-001`, `AND-B-A-001`, `AND-A-ONLY-001`, `AND-B-ONLY-001`, `AND-SAME-OBS-001`.

AND is stateful and order-independent: A then B and B then A complete; either child alone does not. A single Observation consumes at most one pending child, choosing the first matching pending child in source order. The same-Observation case verifies completion only after a second Observation.

REPORT under AND is a logical-completion action: although the grammar attaches the action physically to a factor, runtime queues REPORT on the nearest runtime AND owner and releases it when that owner completes. Other historical actions remain match-local.

### NEXT

**RUNTIME VERIFIED**: `NEXT-A-B-001`, `NEXT-B-FIRST-001`, `NEXT-B-FIRST-REPEAT-001`, `NEXT-UNRELATED-001`.

Only the current stage is evaluated. Earlier completed stages are not rematched; unrelated Observations do not reset NEXT; B before A does not complete `A NEXT B`. Partial instances can remain alive. Transaction tests that leave partial instances alive must use unique correlation values; the repeat fixture uses per-invocation `__RUN_ID__` and two distinct transaction suffixes.

### OR

**RUNTIME VERIFIED**: `OR-BEST-001`, `OR-TIE-001`, `OR-CURRENT-STEP-001`, `OR-PROBE-NONMUTATING-001`.

OR uses best-match over candidates for the current Observation. Probe does not mutate runtime state, VAR or REPORT/ACTION state. Specificity counts satisfied atomic predicates in the current candidate step only; prior history does not count. Highest specificity wins; ties choose the first branch in source order. Only the winner commits state, VAR and actions.

**KNOWN LIMITATION** — CALL inside an OR probe may have Scheme side effects; CALL is not covered by the probe-purity guarantee and is not used by conformance fixtures.

### OR ELSE

**RUNTIME VERIFIED**: `ORELSE-A-001`, `ORELSE-B-001`, `ORELSE-FALLBACK-001`.

OR ELSE is a dedicated `VA_LogicalTypes::OR_ELSE` node with procedural left-to-right semantics: the first complete matching branch wins and later branches are short-circuited. Fixtures apply a same-Observation correlation so intermediate WAF events cannot trigger the TRUE fallback accidentally.

### NEXT + AND

**RUNTIME VERIFIED**: `NEXT-AND-B-C-001`, `NEXT-AND-C-B-001`, `NEXT-AND-B-ONLY-001`, `NEXT-AND-C-ONLY-001`, `NEXT-AND-UNRELATED-001`, `NEXT-AND-SAME-OBS-001`. Both child orders complete after the NEXT stage, one child alone remains incomplete, unrelated Observations preserve state, and a single Observation consumes only one child.

## VAR and concurrent instances

**RUNTIME VERIFIED**: `VAR-A-A-001`, `VAR-A-B-001`, `VAR-NEXT-001`, `VR-CONCURRENT-INSTANCES-001`.

VAR state is per instance and correlates later stages. One VR definition supports multiple concurrent instances, each with its own runtime clone, logical state and VAR state; interleaved transactions complete with their own values.

## StringExpression and REPORT

**RUNTIME VERIFIED**: `REPORT-DIRECT-001`, `REPORT-CAT-001`, `REPORT-FORMAT-001`, `CAT-OBS-001`, `FORMAT-ESCAPE-001`, `VAR-NEXT-001`, `PATTERN-001`, `NESTED-001`, `FORMAT-MISMATCH-001`, `DEPTH-64-001`, `DEPTH-65-001`, `REPORT-LEGACY-001`, and equivalence of direct REPORT/CAT/FORMAT.

Verified coverage includes literals, variables, scalar and indexed observables, CAT, FORMAT, PATTERN and nested expressions. Depth 64 succeeds; depth 65 and FORMAT mismatch fail in a controlled way without writing a record. Direct REPORT, CAT and FORMAT forms produce equivalent payloads.

## Harness and repeatability

The conformance lab keeps one active `internal.ars`, immutable request/expected fixtures, and REPORT files as semantic oracles. Negative cases pass only when the forbidden REPORT is absent and DCSSF remains alive. Each test clears/checks its own report target. Stateful transactions use explicit correlation; tests that can leave partial instances use unique per-invocation IDs. `AND-SAME-OBS-001`, `NEXT-B-FIRST-REPEAT-001`, `NEXT-AND-SAME-OBS-001`, `OR-PROBE-NONMUTATING-001` and `VR-CONCURRENT-INSTANCES-001` are retained regression cases.

Run the groups from `dcssf-test`:

```bash
./scripts/run-tests.sh --group vr-basic
./scripts/run-tests.sh --group vr-logic
./scripts/run-tests.sh --group all-v2
```

Run runner diagnostics when needed with `DCSSF_TEST_DEBUG=1`; normal output does not print the detailed per-test DEBUG records.
