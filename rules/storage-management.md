---
name: Storage and Artifact Management
description: Organize generated files and preserve evidence
alwaysApply: true
---
Keep project roots clean. Keep README.md as the primary documentation and preserve LICENSE, manifests, launchers, and required configuration. Adapt these directories to the stack:

- Runtime logs and diagnostic TXT: storage/logs/. Rotate continuous logs and bound archives.
- Runtime metrics: storage/metrics/. Stability test reports: tests/reports/stability/.
- Other test CSV, JSON, or TXT: tests/reports/. Supplementary Markdown: docs/. Audits: docs/reports/.
- Temporary scripts: storage/tmp/. Backups: storage/backups/. Generated exports: storage/exports/.

Reuse reports and avoid unnecessary timestamped files. Exclude private runtime artifacts from Git. Preserve unrelated projects, active files, and historical or financial records. Apply retention or deletion only with an appropriate policy and authorization.
