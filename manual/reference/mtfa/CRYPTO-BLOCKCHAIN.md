# Crittografia e blockchain

Presenza codice: `(mtfa sha-1)`, `(mtfa base64)`, `(mtfa certs)`, `(mtfa ethlib)`, `(mtfa brg)`; binding `mtfa_cipher.cpp`, `mtfa_bchain.cpp`, `mtfa_brg.cpp`; Makefile collega OpenSSL, secp256k1, rlpvalue/univalue. Sono disponibili primitive/capability, ma non equivalgono a una pipeline certificativa pronta. Certificati/TLS e hashing sono distinti da firma verificabile; per prove workflow usare primitive crittografiche documentate e un formato canonico versionato.

`web.scm` contiene anche Blum toy scheme e token basato su Blum: non usarlo come cifratura/autenticazione production. SHA-1 è legacy e inadatto a nuove firme/evidenze. Non risulta qualificata una gestione chiavi sicura (custodia/rotazione/zeroization), né verificata interazione Ethereum live. `ethlib`/bchain richiedono mapping simbolo per simbolo e verifica dipendenze. Stato delle feature: code-present, runtime TO-VERIFY.

Workflow: serializzare Observation con serializer, calcolare hash moderno approvato (se disponibile; non presumere SHA-1), firmare con chiave gestita esternamente, registrare hash/metadata on-chain via binding esistente; testare canonicalizzazione, nonce, retry e finalità blockchain in task dedicato.
