;; Scheme interno a DCSSF: adatta il matcher nativo alle condizioni IPS/IDS.
;; I backend HTTP applicativi sono processi Python separati in ../servers/.
(use-modules (mtfa eis) (mtfa va) (rnrs bytevectors))

;; L'API nativa restituisce #f quando trova una firma. La condizione IPS/IDS
;; richiede #t per proseguire: qui si esplicita l'inversione in un solo punto.
(define* (lab-matched args #:optional pbuf)
  (display "=== CYBER: funzione lab-matched CHIAMATA ===")
  (newline)
  (display "argomenti: ")
  (display args)
  (newline)
  (not (va::vaeng::fast-scan-stringset args pbuf)))

;; Funzioni isolate per la qualificazione ARS V3 011A. L'engine chiama
;; queste procedure con la lista di argomenti bytevector e, per IPS, l'evento.
(define (sv3a-call-next args . event)
  (let ((next (+ 1 (va::vaeng::observable-get "sv3a_call_count"))))
    (va::vaeng::observable-set! "sv3a_call_count" next)
    next))

(define (sv3a-call-reset args . event)
  (va::vaeng::observable-set! "sv3a_call_count" 0)
  #t)

(define (sv3a-return-false args . event) #f)
(define (sv3a-return-null args . event) 'null)
(define (sv3a-return-undefined args . event) 'undefined)
(define (sv3a-return-unsupported args . event) (list 'unsupported))
(define (sv3a-pattern-reset args . event)
  (va::vaeng::observable-set! "sv3a_pattern_call_count" 0)
  #t)
(define (sv3a-pattern-argument args . event)
  (let ((next (+ 1 (va::vaeng::observable-get "sv3a_pattern_call_count"))))
    (va::vaeng::observable-set! "sv3a_pattern_call_count" next)
    (and (pair? args)
         (equal? (utf8->string (car args)) "POST-MATCH"))))

(define (sv3a-api-roundtrip args . event)
  (and
   (va::vaeng::observable-set! "sv3a_api_false" #f)
   (va::vaeng::observable-set! "sv3a_api_null" 'null)
   (va::vaeng::observable-set! "sv3a_api_undefined" 'undefined)
   (va::vaeng::dictionary-set! "sv3a_api_dictionary" "delete-me" "present")
   (va::vaeng::dictionary-set! "sv3a_api_dictionary" "false" #f)
   (va::vaeng::dictionary-set! "sv3a_api_dictionary" "null" 'null)
   (va::vaeng::dictionary-delete! "sv3a_api_dictionary" "delete-me")
   (eq? (va::vaeng::observable-get "sv3a_api_false") #f)
   (eq? (va::vaeng::observable-get "sv3a_api_null") 'null)
   (eq? (va::vaeng::observable-get "sv3a_api_undefined") 'undefined)
   (eq? (va::vaeng::dictionary-get "sv3a_api_dictionary" "false") #f)
   (eq? (va::vaeng::dictionary-get "sv3a_api_dictionary" "null") 'null)
   (eq? (va::vaeng::dictionary-get "sv3a_api_dictionary" "delete-me") 'undefined)))

(define (sv3a-vr-api-write args)
  (and (va::vaeng::observable-set! "sv3a_vr_api_value" "written-by-guile")
       (va::vaeng::dictionary-set! "sv3a_vr_api_dictionary" "vr-key" 214)
       #t))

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


;; 012: prova che un argomento aritmetico di CALL viene valutato una volta e
;; attraversa il bridge storico come bytevector UTF-8.
(define (sv3-012-number-argument args . event)
  (let ((next (+ 1 (va::vaeng::observable-get "sv3_012_call_count"))))
    (va::vaeng::observable-set! "sv3_012_call_count" next)
    (string->number (utf8->string (car args)))))
