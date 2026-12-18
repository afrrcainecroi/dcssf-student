# Roadmap capability native non completamente esposte

Valutazione statica; ogni binding candidato va prima qualificato con arità, proprietà e test. Priorità P1 alto valore/complessità ragionevole; P2 medio; P3 hardware o rischio elevato.

| Area/simboli sorgente | Classe | API Scheme candidata | Utilità/priorità | Complessità e rischi
|---|---|---|---|
| libcurl: `mtfa_lib.cpp`/Makefile `-lcurl` | TO-VERIFY | `(mtfa http) request(method,url,headers,body,opts)` | REST client riusabile ARS/lab, P1 | callback/bytevector, timeout/cancel, TLS e thread; verificare se primitive già esistono
| Libevent/DCSSF stream: `BindGuileStream`, `ResumeGuileStream`, `CloseAfterFlush`, `GetConnectionId` commentati in `websocket.scm` | PARTIAL | procedure DCSSF già dichiarate | backpressure microservizi/WS, P1 | ownership connection e thread callback, mantenere interfaccia esistente
| WebSocket `mtfa_ws.cpp`: `mtfa_wss_make`, close/send etc. | PARTIAL | `(mtfa websocket)` | didattica/stream, P1 | foreign object/finalizer/SCM callback rooting; Makefile esclude `mtfa_ws.so`
| HTTP parser `http_parser.h`, `c_http_parser.h`, DCSSF parser | NATIVE-ONLY/TO-VERIFY | request parser pure o API DCSSF | parsing controllato, P2 | chiarire quale parser sia attivo; non duplicare DCSSF
| `mtfa_threadpool.h`, `mtfa_shared_mutex.*` | NATIVE-ONLY | pool/job e mutex wrappers | compiti differiti IDS, P2 | cancellation, GC SCM, shutdown, thread safety
| DB: `mtfa_db.h`, `mtfa_db_mysql.h`; `mtfa_db_mysql.cpp` | PARTIAL | cursori/parametri prepared | persistenza servizi, P1 | ownership result, prepared statements; confrontare simple_db SQLite
| PH-tree `mtfa_ph.cpp`, `mtfa_ph.h`, `mtfa_opencv.cpp` | PARTIAL | spatial index 2D/3D | IDS/eventi geografici, P2 | handle GC e costo query; già esposto da opencv in parte
| OpenCV DNN/CUDA: `mtfa_opencv.cpp` | PARTIAL | inferenza modello separata | IDS asincrono, P2 | hardware/deps variabili, modelli e blocking, non nel IPS path
| `mtfa_bchain.cpp`, symbols Guile registrati; secp256k1/RLP | PARTIAL | transazione/receipt, verify evidence | certificazione workflow, P1 dopo crypto review | chiavi/segreti, rete e finalità; dipendenze esterne
| `mtfa_cipher.cpp`, `mtfa_brg.cpp` | TO-VERIFY/LEGACY | hash/signature moderne se esistenti | certificazione, P1 audit prima | evitare promozione di Blum/SHA-1; scrutinio crittografico
| `mtfa_fuzzyfind.cpp`, `mtfa_find.cpp` | NATIVE-ONLY/TO-VERIFY | fuzzy-match/search APIs | enrichment IDS, P2 | API/complessità e ownership da estrarre dagli header
| `sendmail.cpp`, `runextprog.cpp`, `ConfigFile.cpp` | NATIVE-ONLY | utility safe subprocess/mail/config | integrazioni didattiche, P3 | injection, blocking e deployment security
| `mtfa_qt.*`, `mtfa_gfx.cpp`, `mtfa_cimg.cpp` | LEGACY/TO-VERIFY | non raccomandata senza domanda | bassa priorità | dipendenze UI/immagini e lifecycle

Possibili estensioni concrete: HTTP client solo dopo inventario di `mtfa_lib.cpp`; native thread pool esponendo task senza SCM cross-thread; DB prepared API; adapter PH-tree indipendente da OpenCV; evidence verify/on-chain separando chiavi e I/O. Utilità didattica alta per FFI/ownership, ma evitare di replicare funzioni già in Guile standard o DCSSF.
