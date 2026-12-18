;; Questo esercizio usa le azioni HTTP native: non richiede funzioni Scheme.
;; La funzione seguente è un esempio Scheme locale che mostra una piccola
;; trasformazione di testo; la policy ARS non la invoca.
(use-modules (mtfa eis) (mtfa va))

(define (etichetta-percorso percorso)
  (string-append "Percorso richiesto: " percorso))
