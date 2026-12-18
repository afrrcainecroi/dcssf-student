# Integrazione DCSSF

Nel repository sorgente, il sottosistema runtime è organizzato sotto `va/`; parser ARS, runtime eventi, sessioni, regole, action e Observation appartengono a quel componente. Moduli Scheme distribuiti: `(mtfa va)` e `(mtfa eis)`. Runtime C++→Scheme: criteri CALL convertono valori osservabili in bytevector e invocano predicate; azioni CALL invocano funzione Scheme; MANAGE valuta osservazioni e modifica i dati in ingresso/uscita. Il codice mostra `scm_call_1`/`scm_call_2`, `scm_pointer_to_bytevector` e contesti con agent/session/event.

Il parser DSL e DCSSF espongono accesso a eventi/sessioni, response HTTP, routing e collezioni secondo sorgenti e app ARS/SCM; la firma esatta dipende dal tipo azione e non è normalizzata in questo documento. Modifiche comunicazione e gestione sessione sono nel runtime DCSSF, non API Guile generiche.

`VAengine.cpp` contiene `ResolveObservable`, `ARObservableContext`, descriptor e gestione IDS/Observation; `thfunct.cpp` contiene `EvalArObservation`, `GetValueFromRunningData`, `BuildObservationFromSAData` e CALL/MANAGE. Questi sono candidati di riuso per `DEFINE OBSERVABLE`; non è stata implementata né qualificata tale estensione.

Lab recuperato: `waf/internal.ars` + `internal.scm`; `dcssf-student-lab/waf/cyber.ars` + `cyber.scm`; applicazioni DCSSF `login`, `picaso`, `tcp`. Test/documenti esistenti: language conformance, parity HTTP, timeout IDS, string expression, groups logici e timeset.
