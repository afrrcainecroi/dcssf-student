# DCSSF DOC-002: laboratori didattici locali

I server applicativi sono Python standard library e ascoltano esclusivamente su `127.0.0.1`. Usano porte dedicate 32741–32773; i listener DCSSF sono 32641–32671. Le porte di controllo sono derivate da `control_base` nei profili. Tutte le policy sono esempi da qualificare nell’immagine Docker DCSSF approvata.

## Avvio dei server applicativi

Da `labs/doc002`: `python3 tools/labctl.py start cybersecurity` (o `health`, `supplychain`, `finance`). Stato: `python3 tools/labctl.py status health`. Arresto: `python3 tools/labctl.py stop health`. I server sono permissivi e registrano richieste: le decisioni attribuite alla policy avvengono in DCSSF. Le route amministrative richiedono loopback e header `X-Lab-Admin`.

## Preparazione ed esecuzione DCSSF

DCSSF viene eseguito nell’immagine Docker del progetto con `--net host`; il launcher monta la fixture sotto `/lab`, senza sovrascrivere le librerie Guile/native installate nell’immagine. Le variabili `GUILE_LOAD_PATH`, `GUILE_LOAD_COMPILED_PATH` e `LD_LIBRARY_PATH` accettano gli override `DCSSF_GUILE_LOAD_PATH`, `DCSSF_GUILE_LOAD_COMPILED_PATH` e `DCSSF_LD_LIBRARY_PATH`. I backend Python restano processi loopback sull’host; il container li raggiunge tramite host networking. I report DCSSF sono l’unica sottodirectory scrivibile del mount laboratorio.

Da `labs/doc002`, scegli uno scenario esplicito, per esempio `health`, e copia gli starter con questi comandi:

```bash
scenario=health
cp "$scenario/starter.ars" "$scenario/lab.ars"
cp "$scenario/starter.scm" "$scenario/lab.scm"
```

Completa `lab.ars`; aggiungi callback in `lab.scm` solo se la policy usa `CALL`. Poi esegui `python3 tools/prepare_config.py "$scenario"`: genera `$scenario/lab.conf` da `waf/internal.conf`, sostituendo i riferimenti di porta e file del profilo. Se manca una policy, il generatore si ferma. Avvia quindi `bash run-va.sh "$scenario"` dalla directory `labs/doc002`; il runner genera la configurazione e avvia `/va lab.conf` nel container. DCSSF resta in foreground. Ctrl-C ferma il container; in alternativa usa `bash stop-va.sh "$scenario"`.

In un secondo terminale, con DCSSF attivo, eseguire `python3 tools/verify.py health`. Arrestare VA con Ctrl-C e i servizi con `python3 tools/labctl.py stop health`. I comandi per singolo scenario sono riportati nelle pagine del manuale.

## Evidenza

`verify.py` è predisposto ma non eseguito durante la preparazione documentale. Le policy sono artefatti creati dal partecipante; il server non simula decisioni DCSSF. Le nuove fixture non sostituiscono le suite V2, V3-011A o V3-012.

## Attacchi riproducibili

Dopo aver avviato i servizi, DCSSF protetto e verificatore, si possono eseguire le simulazioni limitate da `labs/doc002`: `python3 tools/attack.py health`, `python3 tools/attack.py finance` o `python3 tools/attack.py supplychain`. Lo script rifiuta base URL non loopback e invia al massimo due richieste sintetiche. Verificare anche `python3 tools/verify.py <scenario>` per gli assert HTTP e contatori. Le policy complete sono materiali soluzione mantenuti nel repository e non distribuiti agli studenti; gli starter sono i punti di partenza del pacchetto.
