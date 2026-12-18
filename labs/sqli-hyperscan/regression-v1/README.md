# Hyperscan didattico: fixture di regressione

Questa cartella contiene input, manifest, database serializzati didattici e strumenti per prove controllate. La presenza dei file non costituisce una nuova generazione, riproducibilità o qualificazione runtime.

## Stato e provenienza disponibile

- `teaching.hdb` e `teaching-v2.hdb` sono già presenti nella fixture. I rispettivi SHA-256 documentati sono `b16c4fcb14b1309fc8c522411bf02c2b8d1d86ed33c1e269335341c06e66a524` e `72f64d5078d1f7d1c7cad1f362d503f29983c6af0931e03d87748d4572e74146`.
- `pattern-manifest.json`, `pattern-manifest-v2.json`, `patterns.txt`, `patterns-v2.txt` e `build-databases.py` descrivono input e generazione prevista. Lo script dipende dal compilatore C++ Hyperscan e dalla libreria target; non è stato eseguito in questa revisione. Non si dichiara qui che i file presenti siano stati ricreati in modo riproducibile.
- DOC-028B conserva l'esito complessivo **BLOCKED**: le evidenze storiche riportano risultati per alcune modalità, ma il requisito di aggiornamento dinamico interno HS-02 non è superato. `SKIP` e oracoli pendenti non sono PASS. L'ambiente e il percorso di quella prova sono storici e non qualificano i launcher attuali.
- In questa revisione statica non sono stati avviati VA, container, backend o casi di prova.

## Come vengono scelti i file

Il launcher monta la radice della distribuzione in `/dcssf-test` e imposta la directory corrente nel container a `/dcssf-test/labs/sqli-hyperscan`. `lab.scm` usa percorsi relativi a quella directory: `regression-v1/teaching.hdb`, `regression-v1/teaching-v2.hdb`, `regression-v1/missing.hdb` e `../../waf/hyperscan/corrupt.hdb`. I punti di preparazione sono le route definite in `../lab.ars`, per esempio `/__lab/hs/external/v1/prepare`, `/__lab/hs/external/v2/prepare`, `/__lab/hs/external/bad-reload` e `/__lab/hs/external/missing`.

`DCSSF_HS_DB_PATH` e `HS_DB_CASE` non selezionano i file letti da `lab.scm`; i launcher non li esportano più. Per i casi mancanti/corrotti il codice richiama i relativi percorsi fissi. Qualsiasi diversa selezione richiederebbe una modifica esplicita di policy/Scheme e una nuova prova runtime, non un override ambientale.

## Mount dei report

`lab.conf` configura `LbUser_VA_VReports=run/reports`. Entrambi i launcher montano la directory host dei report esattamente in `/dcssf-test/labs/sqli-hyperscan/run/reports`, coerente con la directory di lavoro e la configurazione. Il contenuto prodotto è output runtime e non fa parte del consolidato o dei pacchetti.

## Limiti della prova

La matrice di `cases.jsonl` è una specifica di esiti attesi, non un risultato. Per distinguere forwarding, blocco e aggiornamenti del backend serve eseguire il harness in un runtime autorizzato e raccogliere nuove evidenze. La qualificazione storica DOC-028B non va estesa ai launcher, mount o binari di altre installazioni. Il report DOC-028B resta **BLOCKED** finché il requisito HS-02 non è qualificato.
