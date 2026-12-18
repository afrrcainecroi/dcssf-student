# Cybersecurity: gateway applicativo

Copia `starter.ars` in `lab.ars` e `starter.scm` in `lab.scm`, poi completa la policy. Aggiungi callback Scheme solo se una regola usa CALL. Le soluzioni complete restano in `docs/instructor/solutions/doc002/` e non vengono distribuite. Il bundle studente non include le soluzioni.

Da `labs/doc002`, avvia `python3 tools/labctl.py start cybersecurity`. In un altro terminale, esegui `bash run-va.sh cybersecurity`; da un terzo, `python3 tools/verify.py cybersecurity`. Arresta i servizi con `python3 tools/labctl.py stop cybersecurity`. `/__lab/state` richiede il token amministrativo loopback; il verifier controlla che i deny non raggiungano l'applicazione.
