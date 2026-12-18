;; Teaching bridge for the deterministic external and internal Hyperscan profiles.
(use-modules (mtfa va) (mtfa eis) (rnrs bytevectors) (ice-9 format)
             (ice-9 threads) (srfi srfi-13))

(define lab-hs-external-profile (string->utf8 "sqli-teaching-external"))
(define lab-hs-internal-profile (string->utf8 "sqli-teaching-internal"))
(define lab-hs-invalid-profile (string->utf8 "sqli-teaching-invalid"))
(define lab-hs-set (string->utf8 "hs_teaching_patterns"))
(define lab-hs-invalid-set (string->utf8 "hs_teaching_invalid"))
(define lab-hs-active-profile (string->utf8 "sqli-teaching-not-prepared"))
(define lab-hs-mode "not-prepared")
(define lab-hs-lock (make-mutex))

;; These UTF-8 bytes must equal pattern-manifest.json after ARS string unescaping.
(define lab-hs-patterns-v1
  (list (string->utf8 "'\\s*OR\\s*'[^']*'\\s*=")
        (string->utf8 "\\bUNION\\s+SELECT\\b")))
(define lab-hs-patterns-v2
  (append lab-hs-patterns-v1
          (list (string->utf8 "\\bDROP\\s+TABLE\\b"))))

(define (lab-hs-field result name)
  (let ((entry (assoc name result))) (and entry (cdr entry))))

(define (lab-hs-hex bytes)
  (let ((digits "0123456789abcdef"))
    (let loop ((index 0) (out '()))
      (if (= index (bytevector-length bytes))
          (list->string (reverse out))
          (let ((value (bytevector-u8-ref bytes index)))
            (loop (+ index 1)
                  (cons (string-ref digits (modulo value 16))
                        (cons (string-ref digits (quotient value 16)) out))))))))

(define (lab-hs-map-text result)
  (let ((mapping (lab-hs-field result 'pattern-map)))
    (if (not mapping) ""
        (string-join
         (map (lambda (entry)
                (format #f "~a:~a" (car entry) (lab-hs-hex (cdr entry))))
              mapping)
         ","))))

(define (lab-hs-log-prepare mode profile result)
  (format (current-error-port)
          "LAB-HS prepare mode=~a status=~a profile=~a generation=~a database-id=~a pattern-map=~a diagnostic=~a~%"
          mode (lab-hs-field result 'status) (lab-hs-hex profile)
          (lab-hs-field result 'generation) (lab-hs-hex (lab-hs-field result 'database-id))
          (lab-hs-map-text result) (lab-hs-field result 'diagnostic))
  (force-output (current-error-port)))

(define (lab-hs-publish mode profile result)
  (lab-hs-log-prepare mode profile result)
  (if (eq? (lab-hs-field result 'status) 'SUCCESS_NO_MATCH)
      (begin
        (with-mutex lab-hs-lock
          (set! lab-hs-active-profile profile)
          (set! lab-hs-mode mode))
        #t)
      #f))

(define* (lab-hs-prepare-external-v1 args #:optional pbuf)
  (let ((result
         (va-c::vaeng::hyperscan-prepare-external
          (list lab-hs-external-profile
                (string->utf8 "regression-v1/teaching.hdb")
                lab-hs-patterns-v1))))
    (lab-hs-publish "external-v1" lab-hs-external-profile result)))

(define* (lab-hs-prepare-external-v2 args #:optional pbuf)
  (let ((result
         (va-c::vaeng::hyperscan-prepare-external
          (list lab-hs-external-profile
                (string->utf8 "regression-v1/teaching-v2.hdb")
                lab-hs-patterns-v2))))
    (lab-hs-publish "external-v2" lab-hs-external-profile result)))

(define* (lab-hs-prepare-external-bad args #:optional pbuf)
  (let ((result
         (va-c::vaeng::hyperscan-prepare-external
          (list lab-hs-external-profile
                (string->utf8 "../../waf/hyperscan/corrupt.hdb")
                lab-hs-patterns-v2))))
    (lab-hs-log-prepare "external-invalid" lab-hs-external-profile result)
    (eq? (lab-hs-field result 'status) 'SUCCESS_NO_MATCH)))

(define* (lab-hs-prepare-external-missing args #:optional pbuf)
  (let ((result
         (va-c::vaeng::hyperscan-prepare-external
          (list lab-hs-external-profile
                (string->utf8 "regression-v1/missing.hdb")
                lab-hs-patterns-v2))))
    (lab-hs-log-prepare "external-missing" lab-hs-external-profile result)
    (eq? (lab-hs-field result 'status) 'SUCCESS_NO_MATCH)))

(define* (lab-hs-prepare-internal args #:optional pbuf)
  (let ((result
         (va-c::vaeng::hyperscan-prepare
          (list lab-hs-internal-profile lab-hs-set #t))))
    (lab-hs-publish "internal" lab-hs-internal-profile result)))

(define* (lab-hs-prepare-internal-invalid args #:optional pbuf)
  (let ((result
         (va-c::vaeng::hyperscan-prepare
          (list lab-hs-invalid-profile lab-hs-invalid-set #t))))
    (lab-hs-log-prepare "internal-invalid" lab-hs-invalid-profile result)
    (eq? (lab-hs-field result 'status) 'SUCCESS_NO_MATCH)))

(define* (lab-sqli-match args #:optional pbuf)
  (let ((profile (with-mutex lab-hs-lock lab-hs-active-profile))
        (mode (with-mutex lab-hs-lock lab-hs-mode)))
    (catch #t
      (lambda ()
        (let* ((result (va-c::vaeng::hyperscan-scan (list profile (car args))))
               (status (lab-hs-field result 'status)))
          (format (current-error-port)
                  "LAB-HS scan mode=~a status=~a profile=~a generation=~a count=~a ids=~s truncated=~a payload=~a~%"
                  mode status (lab-hs-hex profile) (lab-hs-field result 'generation)
                  (lab-hs-field result 'match-count) (lab-hs-field result 'pattern-ids)
                  (lab-hs-field result 'truncated?) (lab-hs-hex (car args)))
          (force-output (current-error-port))
          (cond ((eq? status 'SUCCESS_MATCH) #t)
                ((eq? status 'SUCCESS_NO_MATCH) #f)
                (else
                 (format (current-error-port)
                         "LAB-HS scan status=~a diagnostic=~a; fail-closed~%"
                         status (lab-hs-field result 'diagnostic))
                 (force-output (current-error-port))
                 #t))))
      (lambda (key . details)
        (format (current-error-port)
                "LAB-HS scan status=EXCEPTION mode=~a key=~a details=~s; fail-closed~%"
                mode key details)
        (force-output (current-error-port))
        #t))))

(define* (lab-hs-limit-probe args #:optional pbuf)
  (let* ((profile (string->utf8 "sqli-teaching-limit"))
         (result (va-c::vaeng::hyperscan-prepare
                  (list profile (string->utf8 "hs_teaching_limit") #t))))
    (lab-hs-log-prepare "limit-probe" profile result)
    (if (eq? (lab-hs-field result 'status) 'SUCCESS_NO_MATCH)
        (let ((scan (va-c::vaeng::hyperscan-scan
                     (list profile (string->utf8 "aaaaa") 1))))
          (format (current-error-port)
                  "LAB-HS limit status=~a count=~a ids=~s truncated=~a payload=6161616161~%"
                  (lab-hs-field scan 'status) (lab-hs-field scan 'match-count)
                  (lab-hs-field scan 'pattern-ids) (lab-hs-field scan 'truncated?))
          (force-output (current-error-port))
          (eq? (lab-hs-field scan 'truncated?) #t))
        #f)))
