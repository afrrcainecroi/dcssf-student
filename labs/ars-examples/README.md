# ARS examples qualification suite

Il catalogo `catalog.json` è la sorgente dei 77 micro-esempi. `tools/render_manual.py` genera la biblioteca in `manual/cybersecurity/tutorials/ars-examples/` (Manuale professionale di cybersecurity); la cartella generata in `manual/reference/language/` è rimossa dal renderer per evitare una copia nel Riferimento tecnico. Le pagine del Riferimento tecnico possono rimandare alla biblioteca, ma restano un riferimento tecnico del linguaggio.

La suite contiene fixture isolate per categoria, un backend sintetico e il runner `run_suite.py`. Tutti i listener del backend e le URL client usano `127.0.0.1`; DCSSF usa l'immagine autorevole `francoarcieri/dcssf:07.05` con rete host. Il runner avvia una categoria per volta, riserva una porta TCP loopback effimera e la passa al backend che la eredita. Crea una copia temporanea isolata della fixture sostituendo il solo endpoint di forwarding; non modifica gli esempi sorgente.

Per qualificare in un container di sviluppo già avviato e autorizzato, senza crearne altri, usare la modalità esplicita:

```sh
python3 run_suite.py --reuse-container 24d7770ee762
```

Questa modalità accetta esclusivamente quell'ID autorizzato, verifica stato/immagine, disponibilità di `/va`, mount host `/` → `/altro` e assenza di processi VA preesistenti. Usa `docker exec` per ogni categoria e termina soltanto il processo VA avviato dal runner; non arresta né riavvia il container. Le fixture temporanee e i report restano sotto `run/<run-id>/`. L'opzione è specifica per l'ambiente di sviluppo assegnato: non dimostra la portabilità con mount minimali. La modalità predefinita resta quella dei container temporanei isolati descritta sotto.

## Qualificazione completa — singolo comando

```sh
cd labs/ars-examples
python3 run_suite.py
```

La prima qualificazione dopo una modifica infrastrutturale deve limitarsi ad IPS-01:

```sh
cd labs/ars-examples && python3 run_suite.py --id IPS-01
```

Il runner genera `run/<run-id>/summary.json` e `summary.jsonl`, aggiornando il JSON dopo ogni risultato. Prima dei casi registra separatamente readiness backend diretta, avvio DCSSF, listener frontend, una canary IPS che deve rispondere HTTP 418 e una canary di forwarding che deve produrre HTTP 200 e incrementare il backend; il contatore viene poi azzerato. Un errore in questi controlli marca la categoria BLOCKED, non produce FAIL applicativi. PASS/FAIL sono valutazioni degli oracoli del catalogo. Un probe observe-only completato produce SKIP se manca un oracolo; se la richiesta non viene completata viene registrata BLOCKED. Un conflitto di porta o un bootstrap fallito è BLOCKED infrastrutturale, distinto dai FAIL ARS; il processo non interrompe né termina listener esterni. Se `ss` o `lsof` sono disponibili, registra una diagnosi del proprietario, senza inviare segnali. Exit status: 1 per FAIL, 2 per BLOCKED/infrastruttura, 0 se non ci sono FAIL o blocchi.

Per diagnosi, la stessa infrastruttura accetta `python3 run_suite.py --category ips` o `python3 run_suite.py --id IPS-01`; `--list` elenca gli ID senza avviare servizi. La suite elimina esclusivamente i report dentro le proprie directory `labs/ars-examples/<categoria>/run/reports`, così i report residui non possono soddisfare un controllo freshness.

## Prerequisiti e confini

- Python 3 standard library e Docker CLI autorizzato per l’operatore.
- Immagine già disponibile `francoarcieri/dcssf:07.05`; il runner non effettua pull espliciti.
- Le porte DCSSF/agente della categoria e i source-port IPSET devono essere liberi. Un lock esclusivo impedisce due istanze concorrenti della suite; il backend usa una porta loopback effimera riservata per la durata del gruppo e non dipende dal numero fisso `32950`.
- Nessuna policy di categoria viene unita alle altre. Ogni gruppo usa `examples.conf` e `examples.ars` propri.
- Le variabili Guile e linker seguono il profilo approvato. In modalità predefinita il runner monta soltanto la copia temporanea della fixture; in modalità `--reuse-container` usa il mount `/altro` già configurato. I moduli e le librerie già installati non sono sovrascritti.
- In modalità predefinita il container usa `/lab/<categoria>` come working directory; in modalità reuse viene usato il percorso host della fixture sotto `/altro/tmp`. Entrambe eseguono `/va` con `examples.conf`, così `LbUser_VA_VRules=examples.ars`, `LbUser_LspCode=../empty.scm` e `LbUser_VA_VReports=run/reports` si risolvono nella copia temporanea.
- Le operazioni verso gli endpoint vulnerabili simulati sono locali, piccole e deterministiche. Non usare il runner per destinazioni esterne.

Il backend espone `/__lab/state` e `/__lab/reset` solo sul loopback; richiede `X-Lab-Admin` e viene avviato dal runner. Nessun servizio applicativo è esposto sulla LAN.

## Interpretazione della qualificazione

Il catalogo `catalog.json` contiene 77 esempi stabili, i passi HTTP e gli oracoli previsti. `status` e `static_status` registrano i controlli statici strutturali e la coerenza del catalogo; `runtime_status` diventa RUNTIME QUALIFIED solo dopo aver raccolto l’evidenza runtime dell’operatore per quello specifico ID. Il controllo statico esterno non sostituisce il parser del runtime. La presenza di analoghe fixture qualificate in altri laboratori non qualifica questi micro-esempi.
