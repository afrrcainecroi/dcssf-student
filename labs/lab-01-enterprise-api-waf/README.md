# LAB-01 — Enterprise API & WAF

Questo laboratorio usa un servizio HTTP sintetico in memoria; non esegue query SQL e non accede a dati reali. La regola SQLi è una firma esatta, utile per mostrare un controllo inline e i suoi falsi negativi.

## Esecuzione dalla copia ``

Terminale 1: avvia il backend sintetico.

```sh
./scripts/setup-python.sh
./scripts/check-python.sh
bash labs/lab-01-enterprise-api-waf/start-services.sh
```

Terminale 2: prova prima il profilo permissivo, poi arrestalo con Ctrl-C e avvia il profilo protetto.

```sh
bash labs/lab-01-enterprise-api-waf/run-va.sh config/baseline.conf
# dopo aver fermato il processo
bash labs/lab-01-enterprise-api-waf/run-va.sh config/protected.conf
```

Terminale 3: invia la richiesta lecita e i casi sintetici usando l'indirizzo e i comandi della pagina <a href="../../manual/labs/lab-01-enterprise-api-waf/index.html">LAB-01 nel Manuale professionale di cybersecurity</a>. Confronta risposte e contatori backend. Le policy baseline e protetta sono incluse in `policies/`; non è necessario installare file da un altro progetto.

Arresta VA con Ctrl-C o `bash labs/lab-01-enterprise-api-waf/stop-va.sh`; termina il backend con `bash labs/lab-01-enterprise-api-waf/stop-services.sh`.

Il mock interpreta un marker esatto e restituisce record sintetici aggiuntivi. La policy protetta blocca solo la rappresentazione esatta codificata nella fixture: le varianti non corrispondenti devono essere controllate mediante contatore e JSON. In un'applicazione reale usare query parametrizzate e autorizzazione lato servizio; il filtro tenant fornito dal client non identifica l'utente.
