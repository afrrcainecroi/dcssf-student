# Networking, HTTP, REST e microservizi

Il modulo `web.scm` è un layer applicativo collegato a EIS/DCSSF, database, collezioni e JSON. `websocket.scm` dichiara che C++/Libevent gestisce socket/TLS/evbuffer/callback e Guile gestisce handshake Upgrade, framing RFC6455, masking, frammentazione, ping/pong/close e dispatch. Le primitive richieste al DCSSF sono `BindGuileStream(pb, service-name) -> boolean`, `ResumeGuileStream(pb) -> boolean`, `CloseAfterFlush(pb) -> boolean`, `GetConnectionId(pb) -> integer` (commento nel modulo; implementazione effettiva da confrontare).

DCSSF include server HTTP/event-driven, parsing e azioni nel runtime C++; il codice WebSocket è esplicitamente dipendente da tale infrastruttura. La build lega curl e Libevent/OpenSSL, ma ciò non dimostra l'esistenza di client REST pubblici completi. Routing, parsing header/cookie, sessioni e risposte vanno documentati tramite `va.scm`, `web.scm`, `VAengine` e sorgenti parser: non attribuire al modulo Guile un'API standardizzata senza controllo delle export.

## Esempio recuperato

Le app `va/picaso.scm`, `va/login.scm`, `va/dothejob.scm`, e `waf/internal.scm`/`dcssf-student-lab/waf/cyber.scm` sono esempi concreti Scheme legati a configurazioni ARS. Il lab contiene script di avvio e traffico. Sono evidenza storica/testuale, non prove di esecuzione in questo audit.

## Microservizio minimo

Percorso raccomandato: configurare listener/route nel runtime DCSSF; usare callable Scheme EIS/DCSSF già prevista per dispatch; restituire la risposta mediante API già presenti nel modulo DCSSF; usare JSON esistente per payload. Prima di copiare un esempio, verificare la lista export e il contratto della callback nel codice corrente. Client HTTP: libcurl è dipendenza nativa dichiarata; individuare nel binding eventuale API prima di reimplementare. REST come convenzione è componibile, ma non emerge un modulo separato con router REST indipendente. TLS è abilitato sul piano C++/OpenSSL, la configurazione runtime va verificata.
