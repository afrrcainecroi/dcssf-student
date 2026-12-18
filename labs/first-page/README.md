# Una pagina da proteggere

Esercitazione HTTP locale: il backend offre `/riservata` senza protezione; il gateway risponde 403 prima dell'inoltro e inoltra `/pubblica`. Backend e listener si legano a `127.0.0.1`.

## Requisiti runtime

- Linux con Docker Engine e Docker CLI.
- Immagine `francoarcieri/dcssf:07.05`.
- Python 3 standard library e `curl`.
- Le librerie e i moduli Scheme compilati sono forniti dall'immagine; non copiare sorgenti o sovrascrivere i percorsi interni dell'immagine.

Dalla radice copiata ``:

```sh
./scripts/check-runtime-image.sh
./scripts/pull-runtime-image.sh
```

Per l'uso senza registry, fornire un archivio Docker dell'immagine e usare `./scripts/load-runtime-image.sh FILE.tar`.

## Avvio e prove

Aprire tre terminali. Nel primo, dalla radice ``:

```sh
cd labs/first-page
./start-backend.sh
```

Attendere `BACKEND_READY http://127.0.0.1:35410`. In un altro terminale, dalla stessa directory copiata:

```sh
cd labs/first-page
curl -i http://127.0.0.1:35410/riservata
curl -i http://127.0.0.1:35410/__lab/state
```

La prima risposta è HTTP 200: il servizio non sa che la pagina dovrebbe essere protetta. Il contatore `riservata` aumenta.

Nel secondo terminale:

```sh
cd labs/first-page
./start-dcssf.sh
```

Il gateway si avvia in primo piano e stampa l'output del processo. Nel terminale delle prove:

```sh
curl -i http://127.0.0.1:35400/riservata
curl -i http://127.0.0.1:35400/pubblica
curl -i http://127.0.0.1:35400/__lab/state
```

La prima richiesta attraverso il gateway risponde HTTP 403 con `Accesso negato`; il contatore `riservata` resta invariato. `/pubblica` risponde HTTP 200 dal backend e incrementa il contatore `pubblica`.

Per fermare il gateway da un altro terminale, dalla directory `labs/first-page`:

```sh
./stop-dcssf.sh
```

Interrompere il backend con Ctrl-C nel terminale in cui è in esecuzione. Verificare che tutte le porte siano libere:

```sh
./check-ports.sh
```

Il controllo deve stampare `PORTS_FREE` seguito dalle porte del laboratorio. Non usare comandi globali di terminazione Docker o processi.
