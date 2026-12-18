# Hyperscan Guile bridge qualification

These fixtures describe the structured API added by V3-013D. They are prepared for runtime qualification and have **not** been run in this change. Scheme calls pass a list as the required native argument, matching the existing DCSSF bridge convention.

## Scheme contract

All byte payloads and identifiers are Guile bytevectors. No implicit string/UTF-8 conversion occurs. Internal preparation is:

```scheme
(va::vaeng::hyperscan-prepare (list profile-id set-name regex?))
(va::vaeng::hyperscan-scan (list profile-id payload [max-results]))
(va::vaeng::hyperscan-clear-profile (list profile-id))
```

External preparation and scan use (the optional manifest is an ordered list of pattern bytevectors matching serialized IDs):

```scheme
(va::vaeng::hyperscan-prepare-external (list profile-id database-path [pattern-manifest]))
```

A result is an alist with `status`, `database-id`, `generation`, `truncated?`, `match-count`, `pattern-ids`, `offsets`, `pattern-map`, and `diagnostic`. `pattern-map` is populated by the prepare result and maps numeric IDs to bytevectors; scan results leave it empty to avoid rebuilding a large mapping on every request. Keep the prepare mapping with the profile. External databases need the optional ordered manifest passed as a third prepare argument, otherwise the mapping is empty. Status values include `SUCCESS_NO_MATCH`, `SUCCESS_MATCH`, `INVALID_INPUT`, `PROFILE_NOT_FOUND`, `COMPILE_ERROR`, `DESERIALIZE_ERROR`, `SCRATCH_ERROR`, `SCAN_ERROR`, `RESOURCE_LIMIT`, and `INCOMPATIBLE_DATABASE`. Pattern IDs are zero-based in the input set's iteration order; duplicate pattern text at distinct vector positions remains distinct IDs. `match-count` counts callbacks, including repeated matches of a pattern, up to the configured retained-result limit. Each offset entry is `(id from to)`; Hyperscan's `to` is an end offset. `from` is not guaranteed to be an exact start because SOM is not enabled. Results are ordered by callback arrival, not sorted by pattern ID or source position. The result limit is enforced in the callback: on the first match beyond the cap, the callback returns nonzero and terminates `hs_scan`. `truncated?=#t` therefore means scanning stopped early and the retained match list is incomplete; the limit does not merely cap collection while allowing the scan to continue. Treat truncated results as partial.

The process cache holds at most 256 profiles; clear unused entries explicitly. Concurrent calls through the Guile bridge must enter through Guile-managed threads; this code does not attach arbitrary native threads to Guile. Preparation and scanning are separate; external files are re-read when explicitly prepared. The legacy external wrapper skips reload while the full file signature (device, inode, size, high-resolution mtime and ctime) is unchanged; explicit prepare always reloads. Failed reload leaves the last published generation available to ongoing and subsequent scans. `clear-profile` drops cache references; active scans retain their own database reference.

Legacy internal matching now uses exact regex mode (the old PREFILTER flag could return candidate false positives); the Boolean convention is unchanged. Legacy `fast-scan-stringset` and `fast-scan-external` retain `#f` on match and `#t` on no-match. Operational errors also collapse to `#t` for compatibility. Migrate consumers to inspect the structured `status` before using match data. These procedures and the new APIs accept bytevectors, including embedded NUL in scan input; patterns containing NUL are rejected. Regex mode is exact Hyperscan regex mode without PREFILTER; literal mode uses `hs_compile_lit_multi`. Both remain BLOCK mode with CASELESS matching; regex additionally uses DOTALL.

## Qualification fixture

The qualification config loads the existing WAF Scheme module and then runs `fixture.scm`; its valid and invalid pattern sets are in `waf/internal.ars`. `fixture.scm` asserts no/one/multiple matches, literal/regex compilation, binary NUL payload, invalid profile, compile failure, generation replacement, concurrent scans, result cap, legacy inversion, and corrupt artifact handling when `HS_CORRUPT_DB_ARTIFACT` is set. `HS_DB_ARTIFACT` enables external load/reload assertions. Platform incompatibility and allocation/scan failure require separately generated artifacts or native fault injection.

`benchmark.scm` is a measurement harness for an initialized DCSSF Guile process with named pattern sets and optional `HS_PROFILE`, `HS_SETS`, `HS_REGEX`, `HS_SAMPLES`, and `HS_WORKERS` environment variables. It sweeps payload size, zero/one/dense match, and Scheme worker count; reads native phase timings for prepare, scratch allocation, Hyperscan scan, and result construction, and reports p50/p95/p99, aggregate throughput, and RSS. Set `HS_DB_ARTIFACT` to include external load/deserialization. The structured result includes `prepare-ms`, `scratch-ms`, `scan-ms`, and `result-ms` phase fields. No measurements have been collected.

## Runner isolato dalla directory WAF

La configurazione `qualification.conf` carica `qualification.scm` e `qualification.ars`, senza caricare la suite generale `internal.ars`. Il file ARS minimo contiene solo i due set usati dalla fixture, una route di readiness e la route che invoca il preflight e quindi carica lo script originale `hyperscan/fixture.scm` dopo la registrazione delle primitive native.

Dalla directory `waf/`, eseguire una sola volta:

```sh
./run-hyperscan-qualification.sh
```

Il runner avvia VA con `qualification.conf`, attende la route locale di readiness, invia la richiesta di qualifica e controlla la risposta PASS. In caso di errore mostra il log di avvio salvato in `/tmp`. Per includere il benchmark originale:

```sh
HS_RUN_BENCH=1 ./run-hyperscan-qualification.sh
```

I test runtime non sono stati eseguiti durante questa modifica. Il runner richiede Docker e `curl` quando verrà qualificato nell’ambiente previsto.
