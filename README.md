# DCSSF — Distributed Cooperative Systems Security Framework

**Project edition: 4.5**

DCSSF is a framework for applying policy to application requests and correlating observed events across services that cooperate in distributed workflows. It provides mechanisms for inline request handling and asynchronous event processing. Applications and participating organizations remain responsible for identity, authorization, data integrity, and transaction commits.

This student repository includes the technical reference, the professional cybersecurity manual, runnable synthetic service examples, WAF labs, starter policies, and fixtures. The examples support study and design work; “didactic” describes the manual and fixtures, not a restriction on how the project may be used.

- **Manuals, online:** [open the manual portal](https://afrrcainecroi.github.io/dcssf-student/manual/index.html), the [technical reference](https://afrrcainecroi.github.io/dcssf-student/manual/reference/index.html), or the [professional cybersecurity manual for WAF/IDS/IPS](https://afrrcainecroi.github.io/dcssf-student/manual/cybersecurity/index.html).
- **Manuals, offline:** open [`manual/index.html`](manual/index.html) for the two-document portal.
- **Language guide:** [`manual/reference/language/index.html`](manual/reference/language/index.html).
- **HTTP observation reference:** [`manual/reference/language/http-observations.html`](manual/reference/language/http-observations.html).
- **Distribution notes:** [`DISTRIBUTION.md`](DISTRIBUTION.md).

## Quick start

The first guided lab requires Linux, Docker Engine, Python 3.9 or later, and `curl`. From the repository root:

```sh
./scripts/check-runtime-image.sh
./scripts/pull-runtime-image.sh
cd labs/first-page
```

In one terminal start the synthetic backend with `./start-backend.sh`; in another start DCSSF with `./start-dcssf.sh`. Then compare the protected and public paths:

```sh
curl -i http://127.0.0.1:35400/riservata
curl -i http://127.0.0.1:35400/pubblica
```

The first request should receive HTTP 403 without reaching the backend; the second should be forwarded and receive HTTP 200. Follow the lab page for backend counters and cleanup. The runtime image is `francoarcieri/dcssf:07.05`; this repository does not ask users to build VA.

## License

Unless a file or bundled third-party component states otherwise, this project is distributed under the MIT License in [`LICENSE`](LICENSE). The license permits commercial use, modification, redistribution, and sublicensing subject to its notice and warranty terms. The Docker image and third-party components may carry separate terms; consult their respective notices.

## Scope of examples

Services and records in the labs are synthetic. Test results are limited to the named fixtures, binaries, and environments and do not establish security or production suitability for other deployments. The manuals describe the scope and limits of each lab and example.
