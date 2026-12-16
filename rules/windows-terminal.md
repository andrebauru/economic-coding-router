---
name: Windows terminal
---

Detect the OS and active shell. In PowerShell use native commands and UTF-8; avoid Bash heredocs, multiline python -c, and nested shell quoting. For complex operations use temporary script files or native file tools. Verify paths and dependencies, inspect exit codes, and diagnose failures. Switch to a script file after a quoting failure; never retry unchanged failures or report false success. Prefer native syntax checks (php -l, python -m py_compile, node --check) and clean up temporary files when appropriate.
