# Concorrenza

`fsm.scm` importa SRFI-18 e Guile threads; il codice WebSocket importa SRFI-18/thread. Il Makefile usa `-pthread`, e il runtime DCSSF contiene codice concorrente/event-driven. `mtfa_threadpool.h` e `mtfa_shared_mutex.h` forniscono capability C++ native. La directory include `domain-fiber-server.scm`, ma la semantica e l'API fiber non sono certificate da una prova runtime.

Non è stata trovata evidenza uniforme che le primitive native rilascino il lock/runtime Guile durante blocking I/O. Distinguere thread Guile, callback Libevent e threadpool C++; non passare SCM tra thread senza verificare rooting e requisiti Guile. Shared maps/fsm mutabili vanno protette secondo l'uso concreto.

Punti da qualificare: lifetime callback, finalizer concorrenti, lock ordering DCSSF↔Guile, stop/shutdown, backpressure, timeout, eccezioni attraversanti il confine C. Complexity: nessuna stima affidabile senza benchmark.
