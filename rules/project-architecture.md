---
name: Project architecture
---

Inspect the stack and structure before editing. Separate source, public entry points, configuration, translations and templates, tests, docs, and generated files where appropriate. Keep private configuration outside the public root. Use storage/logs, storage/cache, storage/tmp, storage/exports and storage/backups when suitable. Place test output and screenshots under tests/reports, audits under docs/reports, changelogs and supplementary docs in docs, and reusable scripts in scripts. Keep the root README and files required by tools or licensing in place. Create directories only when needed. Preserve framework conventions and update references when moving files.

Classify files by purpose. Put runtime logs and diagnostic text in storage/logs/, test text and screenshots in tests/reports/ and tests/reports/screenshots/, and approved application screenshots in docs/screenshots/. Keep temporary scripts in storage/tmp/ and preserve historical logs, backups, databases, and user configuration when relocating files. Verify entry points, imports, launchers, and external-tool paths after a move.
