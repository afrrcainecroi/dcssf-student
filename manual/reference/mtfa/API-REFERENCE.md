# Riferimento API Scheme

## Come leggere le firme

La forma dell'argomento è riportata solo per definizioni lette; `define-public` indica visibilità Scheme, non garanzia di contratto stabile. Le funzioni C++ registrate con `scm_c_define_gsubr` hanno arità nel binding stesso. Errori, effetti, thread safety e complessità non sono deducibili in generale senza esecuzione: sono TO-VERIFY e non vanno inferiti.

## API individuabili

- `(mtfa lazy-seq)`: `make-lazy-seq` (il modulo esporta anche operazioni associate; consultare la lista `#:export` del file).
- `(mtfa websocket)`: `EnableWebSocket` — abilita il servizio WS nel framework DCSSF; i primitive stream richiesti sono documentati in [NETWORKING-REST.md](NETWORKING-REST.md). Framing/upgrade sono Scheme.
- `(mtfa fsm)`: procedure operative interne `AddTransiction(fsm-id, ista-id, fsta-id, evnt-id, action)`, `GetTransiction(fsm-id, ista-id, evnt-id)`, `SetInitialState(nam-id, ista-id, fsta-id, fsm-error-action)`, `GetInitialState(fsm-id)`, `InitRunTimeFsm(iden-id,state-id,actual-data)`, `UpdateRunTimeFsm(iden-id,state-id,actual-data,update-disk)`, `GetRunTimeFsmState(iden-id)`. Non risultano tutte pubbliche: non trattarle come API esterna senza controllare export.
- `(mtfa opencv)`: API pubbliche per interpolazione, detector, PH-tree 2D/3D, conversione bytevector/immagine. Esempi di firma: `mtfa-opencv-bytevector-to-imgmat(bv)`; `mtfa-opencv-imgmat-to-bytevector(imgmat,format)`; query `mtfa-phtree-2d-query-points(ph-tree,min-range,max-range)`. Valori `format` indicati come estensioni immagine. Puntatori nativi opachi: ownership da verificare.
- `(mtfa simple_db)`: include `db-interface::DoConnect(db-pars)`, `db-interface::Sqlite3::Do(connector,sql)`, `Open(connector)`, `Close(connector)`. Tabelle/valori dipendono da connector.
- `(mtfa va)`, `(mtfa eis)`, `(mtfa web)`: API centrali, ma usare le liste export nei file per nomi e firme aggiornate; non inventare firme derivate dal DSL.

## Sicurezza dei contratti

Per ogni API: argomenti Scheme possono essere stringhe, simboli, liste, bytevector o foreign object secondo il wrapper; valori di errore talvolta passano da `mtfa-noerr` o sentinel e non necessariamente eccezioni. Il comportamento di blocco, GC rooting e thread safety è specifico al binding. Riferimento per binding e simboli: [NATIVE-BINDINGS.md](NATIVE-BINDINGS.md). Esempi minimi copiabili sono limitati agli esempi già presenti; vedere [EDUCATIONAL-EXAMPLES.md](EDUCATIONAL-EXAMPLES.md).

Questo documento non sostituisce un dump automatizzato delle forme export e delle arità primitive: il conteggio completo per simbolo richiede parsing Scheme robusto e confronto con le shared library della versione installata.
