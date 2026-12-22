# Desktop and repository standardization

## Implementation

- The PySide6 dashboard now has a compact action layout and a visible selector for English, Japanese and Brazilian Portuguese. The dashboard and tray update immediately. Reporting and author dialogs pick up the selection when reopened. The preference is stored in the existing versioned settings, with Windows locale detection and English fallback.
- The three UTF-8 catalogs share 268 keys. Coverage includes dashboard controls, tray actions, model authorization prompts, common reporting controls, chart categories, Rules Manager actions and credential entry. Some diagnostics, table strings, rule content, report fields retain their source language. Locale-aware display includes Qt's locale and the account usage display. Machine-readable fields and technical IDs are stable.
- A masked OpenRouter credential dialog verifies an entered key via the metadata endpoint and uses the existing Windows DPAPI storage. An inherited environment credential takes precedence, and the supervisor passes the desktop a presence flag while withholding the environment secret.
- Relocated architecture and changelog material to `docs/`, audits and supporting reports to `docs/reports/`, and the test report to `tests/reports/`. Existing project-root logs and error outputs were moved to ignored `storage/logs/`. The Windows launcher, Python entry points, test modules and historical evidence paths were retained for compatibility.
- Updated the English and Portuguese README content, added a Japanese README, and included the application icon and nine screenshots per language. Each set captures the dashboard (including startup settings), language choices, four reporting views, Rules Manager, masked credential dialog and the Continue confirmation. The captures use temporary demonstration data.
- The eight bundled rules remain available. The Project Architecture and GitHub Publishing templates were expanded. The installed Continue rules directory contained four Markdown files, one sharing a bundled filename. No installed file was changed.
- Existing routing policies, approvals, project accounting, SQLite history, supervised processes, loopback binding, IPC and background execution remain on their existing paths. See the [validation record](../../tests/reports/TEST_REPORT.md) and [traceability matrix](AUDIT_REPORT.md).

## GitHub presentation

| Item | Proposed value |
|---|---|
| Repository | `andrebauru/economic-coding-router` |
| Target branch | `main` |
| Title | Economic Coding Router |
| Description | Cost-aware Windows desktop router for Continue and OpenRouter, with dynamic model selection, local usage analytics, and an independent service supervisor. |
| Topics to merge with existing topics | `openrouter`, `continue-dev`, `vscode`, `ai-coding`, `llm-router`, `model-routing`, `cost-optimization`, `python`, `pyside6`, `fastapi`, `sqlite`, `developer-tools`, `internationalization` |
| Status | Preview. The existing `v0.1.0-preview.1` tag is identified separately from this worktree update. |
| License | No top-level license in the checkout. Selection pending. |
| Proposed commit | Localize desktop controls and prepare multilingual preview documentation |

Publication remains pending explicit authorization. No remote metadata, Continue configuration or financial settings were edited.