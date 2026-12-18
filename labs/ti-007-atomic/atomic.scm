;; Minimal Guile bootstrap, matching the working Supply Chain lab.
(use-modules (mtfa eis) (mtfa va))

;; Some installed (mtfa va) module revisions export these aliases before the
;; C++ initializer assigns the actual primitives. Define only missing targets
;; so older deployed modules can complete that existing set! sequence.
(let ((va-module (resolve-module '(mtfa va))))
  (for-each
   (lambda (name)
     (let ((variable (module-variable va-module name)))
       (unless (and variable (variable-bound? variable))
         (module-define! va-module name #f)
         (module-export! va-module (list name)))))
   '(va::vaeng::hyperscan-prepare
     va::vaeng::hyperscan-prepare-external
     va::vaeng::hyperscan-scan
     va::vaeng::hyperscan-clear-profile)))
