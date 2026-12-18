# Inventario dei moduli Scheme

I moduli Scheme di deployment sono distribuiti nell’immagine runtime in una directory Guile installata. Il namespace si ricava da `(define-module ...)`; la corrispondenza prevalente è `(mtfa basename)`. Moduli e responsabilità ricavabili dal nome/codice: `avl` albero AVL; `base64`; `brg` binding BRG; `certs`; `compress`; `domain-fiber-server`; `eis` interfaccia eventi; `eqt`; `error-handler`; `ethlib`; `extset`; `fsm`; `lazy-seq`; `nn`; `onvif-client`; `opencv`; `serializer`; `sha-1`; `simple_db`; `star-map`; `umset`; `union-find`; `unordered-map`; `unordered-set`; `utils`; `va`; `web`; `websocket`; `x11draw`. `usemodules` e `usemodulesinmodule` sono aggregatori/loader.

Presenti anche `nn-13022026.scm`, `nn-15022026.scm`, `nn-19022026.scm`: snapshot duplicati/temporali, da trattare come LEGACY finché non si accerta quale sia canonico. `pfds/` contiene lista package/test e non è incluso nel conteggio moduli framework.

Non tutti i moduli dichiarano `#:export`; `define-public` e `(export ...)` sono esportazioni distinte da helper `define` privati. La ricognizione puntuale di simboli è affidata al sorgente: conteggi export automatici non sono affidabili per macro multi-linea o export aggiunti a fine file.

| Gruppo | Moduli | Dipendenze/consumo |
|---|---|---|
| Collections | avl, extset, lazy-seq, star-map, umset, unordered-map/set, union-find | Scheme, alcuni binding mtfa_star/mtfa_fs3 |
| Runtime/integrazione | va, eis, web, websocket, domain-fiber-server, fsm | primitive DCSSF, SRFI thread, Libevent via runtime |
| Data/codec | serializer, base64, compress, sha-1, simple_db | SQLite e primitive native variabili |
| Crypto/distribuito | certs, ethlib, brg | OpenSSL, secp256k1, rlpvalue/univalue (Makefile) |
| Vision/IO | opencv, onvif-client, x11draw, nn | OpenCV/CUDA/ZED, ONVIF |
| Support | error-handler, utils, eqt, usemodules* | Guile core |

Manutenzione: sorgenti deployati mescolano codice recente e snapshot datati; nessuna cronologia Git è stata modificata o usata come verità sul deploy. Gli esempi applicativi si trovano nei file Scheme/ARS di `va/`, `waf/` e `dcssf-student-lab/waf/`.
