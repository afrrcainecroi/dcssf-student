;; Test-only model of the future TI task lifecycle.
;; This file is not loaded by VA and performs no network or filesystem I/O.
(use-modules (ice-9 threads))

(define ti-state-mutex (make-mutex))
(define ti-task-state 'STOPPED)
(define ti-task-thread #f)
(define ti-stop-requested? #f)
(define ti-candidate-generation #f)
(define ti-last-error #f)
(define ti-start-count 0)

(define (ti-state)
  (with-mutex ti-state-mutex ti-task-state))

(define (ti-candidate)
  (with-mutex ti-state-mutex ti-candidate-generation))

(define (ti-error)
  (with-mutex ti-state-mutex ti-last-error))

(define (ti-start-count-value)
  (with-mutex ti-state-mutex ti-start-count))

(define (ti-idle-until-stop)
  (let loop ()
    (unless (with-mutex ti-state-mutex ti-stop-requested?)
      (usleep 1000)
      (loop))))

(define (ti-worker discover-current validate-candidate)
  (with-mutex ti-state-mutex
    (unless ti-stop-requested? (set! ti-task-state 'REFRESHING)))
  (catch #t
    (lambda ()
      ;; Discovery fixes the generation once. Validation receives that pinned value.
      (let* ((candidate (discover-current))
             (status (and candidate (validate-candidate candidate))))
        (with-mutex ti-state-mutex
          (unless ti-stop-requested?
            (set! ti-candidate-generation candidate)
            (set! ti-task-state (if (eq? status 'FRESH) 'RUNNING 'DEGRADED))))))
    (lambda (key . args)
      (with-mutex ti-state-mutex
        (unless ti-stop-requested?
          (set! ti-last-error (cons key args))
          (set! ti-task-state 'DEGRADED)))))
  (ti-idle-until-stop)
  'STOP_ACKNOWLEDGED)

(define* (ti-bootstrap-start! discover-current validate-candidate
                              #:optional (spawn-worker call-with-new-thread))
  (with-mutex ti-state-mutex
    (cond
      ((memq ti-task-state '(STARTING RUNNING REFRESHING DEGRADED STOPPING))
       'ALREADY_STARTED)
      ((eq? ti-task-state 'FAILED) 'FAILED_REQUIRES_STOP)
      (else
       (set! ti-task-state 'STARTING)
       (set! ti-stop-requested? #f)
       (set! ti-candidate-generation #f)
       (set! ti-last-error #f)
       (set! ti-start-count (+ ti-start-count 1))
       (catch #t
         (lambda ()
           (set! ti-task-thread
             (spawn-worker
               (lambda () (ti-worker discover-current validate-candidate))))
           'STARTED)
         (lambda (key . args)
           (set! ti-last-error (cons key args))
           (set! ti-task-state 'FAILED)
           'START_FAILED))))))

(define (ti-bootstrap-stop!)
  (let ((thread
         (with-mutex ti-state-mutex
           (if ti-task-thread
               (begin
                 (set! ti-stop-requested? #t)
                 (set! ti-task-state 'STOPPING)
                 ti-task-thread)
               #f))))
    (if thread
        (let ((ack (join-thread thread)))
          (with-mutex ti-state-mutex
            (set! ti-task-thread #f)
            (set! ti-task-state 'STOPPED)
            (set! ti-stop-requested? #f))
          ack)
        (with-mutex ti-state-mutex
          (if (eq? ti-task-state 'FAILED)
              (begin (set! ti-task-state 'STOPPED) 'STOPPED)
              'ALREADY_STOPPED)))))

(define (ti-wait-for-state expected)
  (let loop ((remaining 5000))
    (cond ((eq? (ti-state) expected) #t)
          ((zero? remaining) #f)
          (else (usleep 1000) (loop (- remaining 1))))))
