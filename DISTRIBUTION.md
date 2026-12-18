# Student distribution

This repository is the student-facing distribution. It contains two manuals: the technical reference under `manual/reference/` and the professional cybersecurity manual under `manual/cybersecurity/`. The manuals, labs, starter policies, synthetic services, fixtures, and user-facing scripts are the material intended for student review and use.

## Manuals and offline assets

Open `manual/index.html` to choose a manual. Each manual includes its own navigation and search assets and links to the other manual from every internal page. A rendered website is an artifact, not a second source tree. `scripts/build-distributions.py` creates the Pages preview and manifest-verified ZIP; GitHub Actions publishes the preview from `main`.

## Scope and exclusions

The student distribution preserves the approved MIT license, editorial scope, examples, and limits described in `README.md`. It excludes native DCSSF implementation sources, deployed runtime copies, instructor answer keys, internal qualification suites, developer-only harnesses, logs, caches, and transient build output. Students use the published runtime image described by the first-page lab; they do not build VA from this repository.

## Runtime output

Scripts may create `run/`, `logs/`, and other temporary output while a student performs a lab. These paths, Python caches, local environments, and credentials are excluded by `.gitignore` and from the packaged file manifest. Do not commit generated lab output.

## Package manifest

`STUDENT-PACKAGE-MANIFEST.json` records the files and hashes in this student distribution. It is package metadata and does not contain runtime results.
