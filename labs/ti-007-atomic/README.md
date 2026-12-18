# TI-007-ATOMIC-TEST-001 — fixture IPS/IDS

Fixture isolata per la qualificazione manuale del binario DCSSF già aggiornato. Non è collegata ai laboratori DOC-002. Usa ARS con ENABLE IPS, DISABLE IPS, SET IPS AT key EQUAL observable, report IDS, risposte HTTP, redirect TCP a backend loopback e comando amministrativo ips-list.

## File

- atomic.ars: regole dedicate e prefissate ATOMIC.
- atomic.conf / atomic.scm: configurazione DCSSF autonoma e bootstrap Guile Supply Chain, con compatibilità condizionale per alias Hyperscan non esportati.
- backend.py: due backend loopback; OLD può trattenere una richiesta snapshot fino al rilascio del verifier.
- start-backends.sh / stop-backends.sh: avvio/arresto del solo processo backend della fixture.
- run-va.sh / stop-va.sh: avvio/arresto del solo container con etichetta dedicata. Monta soltanto questa directory in /lab; librerie e moduli arrivano dall’immagine.
- verify.py: verifier runtime automatico, preparato ma non eseguito.

## Esecuzione manuale — solo dopo disponibilità del binario aggiornato

Su Linux con Docker, dalla radice copiata di `dcssf`:

1. Verificare che siano libere le porte 32981–32987, 32991 e 32992.
2. Avviare l’intero laboratorio con un comando: bash labs/ti-007-atomic/start-lab.sh
   Lo script avvia i backend, esegue il preflight Docker e mantiene DCSSF in foreground. Alla chiusura arresta il processo backend della fixture.
   Il default è francoarcieri/dcssf:07.05; impostare DCSSF_IMAGE se l’utente ha predisposto un’immagine locale con il binario aggiornato. Lo script non scarica immagini e stampa SHA-256 di /va nel preflight. Controllare manualmente che il digest corrisponda al binario qualificato.
4. In un terzo terminale eseguire il verifier: python3 labs/ti-007-atomic/verify.py
5. Se DCSSF è stato avviato direttamente con run-va.sh, arrestarlo con Ctrl-C oppure bash labs/ti-007-atomic/stop-va.sh; arrestare i backend con bash labs/ti-007-atomic/stop-backends.sh.

Il verifier rifiuta URL DCSSF non-loopback, usa il report IDS come barriera di completamento, controlla ips-list prima/dopo azioni a nome inesistente e accetta entrambi gli esiti di richieste che competono con un toggle. Lo snapshot è sincronizzato: OLD segnala che la richiesta è arrivata al backend dopo che l’IPS ha selezionato il percorso; il verifier aggiorna il valore IPS, poi rilascia la risposta OLD e richiede una nuova route verso NEW.

## Interpretazione

Gli esiti funzionali sono deterministici dove è presente una barriera report o backend. Per richieste stress concorrenti non si prescrive ordine tra HTTP e IDS: sono validi solo gli stati completi noti. Un PASS senza ThreadSanitizer non prova assenza di data race. La fixture non prova callback Scheme rientranti, non misura hard real-time e non certifica altre race del motore. Non usa dati TI, set, nuove dipendenze o nuove immagini.
