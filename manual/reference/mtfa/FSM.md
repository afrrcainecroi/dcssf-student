# FSM Scheme e workflow

`(mtfa fsm)` rappresenta definizioni di FSM tramite identificativi di FSM/stato/evento/transizione, mappe runtime e tabella transizioni. Le procedure leggibili nel file sono `AddTransiction`, `GetTransiction`, `SetInitialState`, `GetInitialState`, `InitRunTimeFsm`, `UpdateRunTimeFsm`, `GetRunTimeFsmState`; naming e spelling sono mantenuti come nel sorgente. Le definizioni/azioni vengono mantenute esternamente; FSM conserva stato corrente e dati associati, secondo commenti del modulo.

Persistenza dichiarata tramite `simple_db`/SQLite: `persistent_ids`, `persistent_current_state`; setup recupera ID e stato/data serializzato base64. Persistenza transazionale, escaping SQL, recovery atomico e concorrenza non sono garantiti; file contiene query costruite concatenando stringhe, da esaminare per SQL injection/corruzione. Timeout e comunicazione tra FSM non risultano contratti consolidati nell'API esaminata.

## IDS/DCSSF

Le IDS sono macchine di riconoscimento del runtime DCSSF (`VAengine`); non assumere che coincidano con `(mtfa fsm)`. Possono essere composte a livello applicativo: evento/Observation DCSSF aggiorna una IDS, callback Scheme esegue azione, FSM Scheme orchestra fasi di processo e persiste stato. Per workflow distribuiti occorrono idempotenza, storage e protocollo esterno espliciti. `DEFINE OBSERVABLE` non è implementato qui: interfacce ResolveObservable, ARObservableContext e generazione Observation del DCSSF sono candidati riusabili, ma requisito e grammatica vanno affrontati in task separato.
