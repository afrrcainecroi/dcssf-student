;; Scheme interno a DCSSF: adatta il matcher nativo alle condizioni IPS/IDS.
;; I backend HTTP applicativi sono processi Python separati in ../servers/.
(use-modules (mtfa eis) (mtfa va))

;; L'API nativa restituisce #f quando trova una firma. La condizione IPS/IDS
;; richiede #t per proseguire: qui si esplicita l'inversione in un solo punto.
(define* (lab-matched args #:optional pbuf)
  (display "=== CYBER: funzione lab-matched CHIAMATA ===")
  (newline)
  (display "argomenti: ")
  (display args)
  (newline)
  (not (va::vaeng::fast-scan-stringset args pbuf)))

;; ============================================================
;; ESEMPI DIDATTICI — COMMENTATI, NON CARICATI COME CODICE
;; Il laboratorio operativo sopra resta invariato. Le forme seguenti
;; mostrano Scheme di base e l'API di registrazione presente in EIS.
;; Rimuovere i commenti solo dopo aver verificato gli argomenti e il
;; contratto di ritorno richiesto dalla regola che effettua CALL.
;; ============================================================
;; Variabile e funzione con parametro: restituisce #t quando il metodo è GET.
;; (define metodo-esempio "GET")
;; (define (metodo-consentito? metodo)
;;   (if (equal? metodo "GET") #t #f))
;;
;; Funzione Scheme con argomento. Un predicato richiamato dalla DSL deve
;; restituire un valore booleano secondo la semantica attesa dall'engine.
;; (define (esempio-predicato args)
;;   (if (pair? args) #t #f))
;;
;; Registrazione: EIS espone eis::function-pointer-add (eis.scm).
;; Questa definizione è solo illustrativa e non è registrata dal laboratorio.
;; (define (esempio-callback args pbuf)
;;   #t)
;; (eis::function-pointer-add "esempio-callback" esempio-callback)
;;
;; Chiamata corrispondente da ARS, solo dopo aver attivato e verificato
;; la funzione e il formato degli argomenti:
;; CALL "esempio-callback" WITH http.method
;;
;; Esempio stateful: una hash table e un contatore in memoria possono
;; aiutare a correlare richieste; una policy reale richiede scadenze,
;; sincronizzazione e una chiave client attendibile.
;; (define demo-counter (make-hash-table))
;; (define (demo-count! key)
;;   (let ((n (+ 1 (hash-ref demo-counter key 0))))
;;     (hash-set! demo-counter key n)
;;     n))
;;
;; Esempio storico rate limiter (sdc-1604.scm), non parte attiva del
;; laboratorio. La CALL documentata nel relativo sdc-1604.ars è:
;; CALL "RateLimit" WITH net.ipsrc, ipclient_bloccati
