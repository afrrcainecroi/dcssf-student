# Database, serializzazione e AI

Persistenza: `simple_db.scm` SQLite e `mtfa_db_mysql.cpp` MySQL; FSM usa SQLite per ID/stato. Serializer Scheme e compress/base64 costituiscono codec, ma compatibilità/versioning e sicurezza su input ostile vanno verificati. File FSM concatena query SQL: rischio di quoting/injection da valutare.

AI/dati: `nn.scm` più snapshot temporali; binding OpenCV include DNN/ML dipendenze dichiarate, `mtfa_opencv.cpp`, conversione immagini, detector/interpolazione e PH-tree; CUDA/cuDNN/ZED sono elencati nella build, non prova di accelerazione utilizzabile. Non è stata accertata semantica/accuratezza del training o inferenza NN.

IDS: classificazione o anomaly detection può essere proposta come pipeline asincrona/analisi differita su eventi campionati; il percorso IPS sincrono deve rimanere leggero. Nessuna elaborazione costosa nel path normale senza benchmark e soglie.
