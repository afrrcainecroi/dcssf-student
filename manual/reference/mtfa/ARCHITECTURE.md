# Architettura ricostruita

## Catena

Applicazione Scheme → moduli `(mtfa ...)` → primitive Guile in `guile-development/*.cpp` (caricate tramite `%load-compiled-path` `/new_devs/usr/local/mtfa-guile-libs/`) → libreria MTFA C++ in `mtfa_libraries/` e dipendenze esterne. DCSSF (`va/`) usa Guile al contrario: il runtime C++ inizializza Guile, risolve procedure e invoca callback per CALL/action/condition.

La build `guile-development/Makefile` descrive Guile 3.0, C++17, `-lmtfa`, curl, sqlite3, OpenSSL, libevent, MySQL, secp256k1, libRLP/libUniValue, PH-tree, X11, zlib e altri. È configurazione dichiarata, non prova dell'ambiente effettivamente linkato.

## Piani funzionali

- Scheme: collezioni, serializzazione, FSM persistente SQLite, HTTP/event framework e adattatori DCSSF.
- C++ binding: filesystem/FS3, database MySQL, crypto, blockchain, PH-tree/OpenCV, ONVIF, WebSocket e utility.
- DCSSF: parser ARS e valutatore di regole/IDS; scambio Observation e accesso a sessione/evento.

## Versioni

I root indicati includono sorgenti e shared object nella directory di sviluppo, e moduli Scheme nella posizione DEPLOYED. Il Makefile copia moduli in `/new_devs/usr/local/mtfa-guile-libs/mtfa/`; questo dimostra l'intento di deploy, non che tali file coincidano con quelli installati oggi. Il runtime DCSSF locale ha binario/oggetti presenti ma non interrogati. Differenze binarie e installazioni correnti: TO-VERIFY.

## Confini della ricostruzione

Esclusi gli alberi vendor annidati nel root `mtfa_scm/mtfa` (es. Texmaker). I sorgenti di build possono riferire dipendenze fuori dai root richiesti; consultate soltanto per identificare nomi/path richiesti, non scansionate integralmente.
