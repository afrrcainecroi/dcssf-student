# MTFA per Guile — documentazione tecnica

Documentazione ricostruita staticamente dai root autorizzati. La libreria deployata contiene 34 file Scheme al primo livello (`mtfa_scm/mtfa/*.scm`), di cui 3 snapshot NN; restano 31 file/moduli Scheme attivi potenziali. Non è stato eseguito codice o caricato alcun `.so`; non attribuire quindi stato runtime verified.

## Navigazione

- [Architettura](ARCHITECTURE.md), [moduli](MODULES.md), [API](API-REFERENCE.md), [binding](NATIVE-BINDINGS.md)
- [Networking](NETWORKING-REST.md), [concorrenza](CONCURRENCY.md), [FSM](FSM.md), [DCSSF](DCSSF-INTEGRATION.md)
- [Strutture dati](DATA-STRUCTURES.md), [crittografia e blockchain](CRYPTO-BLOCKCHAIN.md), [database e AI](DATABASE-AI.md)
- [Esempi didattici](EDUCATIONAL-EXAMPLES.md), [roadmap native](NATIVE-CAPABILITIES-ROADMAP.md), [stato qualifica](QUALIFICATION-STATUS.md)

Le firme complete sono documentate solo quando deducibili da definizioni Scheme o registrazioni primitive. I moduli senza export esplicito, firma ambigua, o API interna sono dichiarati tali. Fonte primaria per la verifica di questa reference: i moduli Scheme di deployment installati nell’immagine. I sorgenti non sono richiesti per utilizzare i manuali o le fixture.
