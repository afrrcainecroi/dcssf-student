# Binding Guile e corrispondenza nativa

I file `.cpp` di `guile-development/` sono binding o loader; una parte termina con `scm_c_define_gsubr`/registrazioni equivalenti. Artefatti `.so` presenti: mtfa_lib, fs3/fs3s, db_mysql, cipher, star, brg, string_sequences, opencv, onvif, bchain, ph, su. Presenza ≠ caricabilità o versione DEPLOYED.

| Scheme/funzione | Binding | Backend/riferimento | Stato
|---|---|---|---|
| `(mtfa websocket)` | `mtfa_ws.cpp` e primitive DCSSF | `mtfa_fs3.h`/MyWebSocket; Libevent/stream DCSSF | PARTIAL, ws `.so` commentato nel Makefile
| `(mtfa opencv)` | `mtfa_opencv.cpp` | OpenCV, PH-tree e dipendenze CUDA/ZED dichiarate | EXPOSED/PARTIAL, hardware TO-VERIFY
| `(mtfa simple_db)` | `mtfa_db_mysql.cpp` più wrapper Scheme | `mtfa_db_mysql.h`, MySQL; SQLite lato Scheme | PARTIAL
| `(mtfa fsm)` | nessun singolo binding FSM | serializer + simple_db/SQLite | Scheme-first
| `(mtfa ethlib)` | `mtfa_bchain.cpp` e binding correlati | secp256k1, RLP, UniValue | PARTIAL/TO-VERIFY
| `(mtfa star-map)` | `mtfa_star.cpp` | strutture mtfa/map | EXPOSED, API e ownership da verificare
| `(mtfa va)` | `mtfa_va.cpp` e runtime `va/` | VAengine/Guile inverso | EXPOSED
| serializer/base64/sha-1 | moduli Scheme e utility native | `mtfa_utils`, `base64`, librerie Guile | esposizione mista

## Vita e GC

`mtfa_ws.cpp` crea foreign object con finalizer che chiude e cancella `MyWebSocket`. Callback Scheme è conservata come `void*` e invocata (`scm_call_1`): il rooting/tracciamento GC di tale callback e l'esecuzione dal thread di rete vanno verificati. Bytevector costruite tramite `scm_pointer_to_bytevector(..., free)` trasferiscono free al finalizzatore; le superfici native devono rimanere valide per la durata del wrapper.

Il codice DCSSF invoca Guile con `scm_init_guile`, `scm_call_1/2` e converte stringhe in bytevector con deleter `free`. Non emerge evidenza sufficiente di `scm_without_guile` per operazioni bloccanti: non assumere rilascio del runtime. Thread safety e deadlock sono TO-VERIFY.
