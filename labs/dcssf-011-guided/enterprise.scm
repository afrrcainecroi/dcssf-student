;; Minimal Guile bootstrap for the guided enterprise VA runtime.
;; The deployed, precompiled modules are mounted read-only by run-va.sh.
;; No custom CALL callbacks are needed by enterprise.ars.
(use-modules (mtfa eis) (mtfa va))
