---
name: Workspace Integrity
description: Preserve the active workspace and existing edits
alwaysApply: true
---
Verify the active editor workspace, terminal directory, and Git root before editing. Use that workspace's environment and preserve existing changes. Never infer a path from a repository name or treat the installed application's directory as the workspace.

Review absolute target paths before running tools. Warn before touching another checkout or the installed router. Honor explicitly authorized external operations. Client tools enforce filesystem permissions.
