# Hyperscan didattico: profili statici e dinamici

## Stato e qualificazione DOC-028B

La fixture contiene i due HDB didattici `regression-v1/teaching.hdb` e `regression-v1/teaching-v2.hdb`; hash e risultati storici sono riportati in `docs/qualification/DOC-028B-QUALIFICATION.md`. La presenza statica degli artefatti non dimostra che siano stati generati nuovamente o che siano compatibili con ogni runtime. DOC-028B conserva l'esito complessivo **BLOCKED** perché l'aggiornamento dinamico del SET HS-02 non è qualificato: il report storico registra `409 SET_MEMBER_MISSING` e una mappa invariata. I risultati storici delle altre modalità non qualificano una diversa installazione o i launcher correnti. Il laboratorio è didattico e non è una protezione di produzione.

Il corpus è definito in `regression-v1/pattern-manifest.json`; le espressioni del SET ARS devono corrispondere esattamente ai byte UTF-8 del manifest. `build-databases.py` usa un compilatore C++ autonomo collegato alla libreria Hyperscan del runtime. Generare gli artefatti nello stesso ambiente/versione Hyperscan che li caricherà; i database serializzati da versioni diverse possono risultare incompatibili.

## Profili

- **HS-01 — External static:** carica `teaching.hdb` tramite `hyperscan-prepare-external` con la mappa ordinata del manifest. Lo script `regression-v1/build-databases.py` descrive la generazione, ma non è stato eseguito in questa revisione.
- **HS-02 — Internal dynamic:** compila `hs_teaching_patterns` tramite `hyperscan-prepare`; confronta `pattern-map` con le regex dichiarate. La mutazione/runtime rebuild è attualmente bloccata dal comportamento osservato della fixture; non presentare questo profilo come dinamicamente qualificato.
- **HS-03 — External dynamic:** carica `teaching.hdb`, quindi lo sostituisce in-process con `teaching-v2.hdb`. La seconda versione aggiunge `\\bDROP\\s+TABLE\\b`; generation e match devono cambiare. Il tentativo di sostituzione con artefatto corrotto deve fallire conservando il profilo valido.

Nessun database OWASP CRS fa parte di questi profili. L'integrazione CRS è una possibile estensione concettuale futura, separata e soggetta ad autorizzazione. L'artefatto sperimentale `owasp_core.hdb`, se presente nell'albero di sviluppo, è escluso dal pacchetto didattico.

## Stato delle procedure operatore

I vecchi comandi di generazione e qualificazione dipendevano da un container e da mount specifici dell'ambiente storico. Non sono istruzioni riproducibili per un ambiente generico e non vanno eseguiti finché immagine, bind mount `/dcssf-test`, sorgente degli HDB e harness non siano verificati insieme dall'operatore. I launcher correnti impostano `/dcssf-test/labs/sqli-hyperscan` come directory di lavoro e montano i report in `/dcssf-test/labs/sqli-hyperscan/run/reports`; lo Scheme usa i percorsi relativi descritti nel README della fixture. La variabile `DCSSF_HS_DB_PATH` non è un selettore supportato.

Le evidenze DOC-028B riportano storicamente risultati per HS-01, la parte iniziale di HS-02 e HS-03, ma l'esito complessivo resta **BLOCKED** per l'aggiornamento dinamico interno HS-02. La matrice specifica expected; questa revisione non ha eseguito il generatore né una prova runtime.

## Limite dei risultati

Il callback interrompe `hs_scan` al primo match oltre il limite configurato. `truncated?=#t` significa quindi che la scansione è stata terminata e l'elenco conservato è incompleto, non che la scansione completa è stata raccolta con un semplice tetto di output.

Consulta anche `../../waf/hyperscan/README.md` per la forma delle API strutturate e la distinzione dai wrapper legacy.
