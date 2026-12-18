# Strutture dati

- `mtfa_fs`/FS3: storage/indici nativi, binding `mtfa_fs3.cpp`, `mtfa_fs3s.cpp`; API persistente/serializzazione va letta dai wrapper.
- `unordered-map`, `unordered-set`, `umset`: mappe/set Scheme, spesso chiavi testuali; persistente o no secondo modulo. `umset` descrive map key→insiemi stringa e mappe-lista.
- `star-map`: ricerca wildcard/pattern; binding nativo `mtfa_star.cpp`.
- `extset`: set di stringhe con clone/unione/check/get-all e macro di classi condivise.
- `avl`, `union-find`, `lazy-seq`: albero bilanciato, disjoint set, sequenza lazy Scheme.
- PH-tree via OpenCV binding: punti/box 2D/3D, range e nearest-neighbor; implementazione esterna phtree-cpp.
- native C++: `mtfafs`, `mtfa_fs3`, `mtfa_find`, `mtfa_fuzzyfind`, setunion, `mtfa_threadpool`.

Complessità: hash map/set sono attese O(1) lookup/insert sotto hash uniforme; AVL O(log n); union-find quasi O(α(n)) se compressione/rank è implementata; PH-tree e wildcard dipendono da dimensione/dataset. Queste sono proprietà algoritmiche generali, non misure dei sorgenti/build specifici; indicare come stime, non benchmark. Non migrare a BIP.
