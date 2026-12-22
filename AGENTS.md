# Orientações / Contributor guide

## Português brasileiro

- Preserve os três processos, o loopback, o protocolo autenticado e o formato versionado. Nunca encerre por nome de processo ou por porta.
- Use MockTransport e dados temporários nos testes. O script de estabilidade exige a porta 8000 livre. Não use uma chave real em fixtures ou logs.
- Alterações no Continue exigem confirmação e backup. Não altere orçamento, guardrails ou recarga. Não faça inferências pagas, commits ou pushes sem autorização.
- Rode os comandos de tests/reports/TEST_REPORT.md e atualize o relatório e a matriz. Diferencie testes em mocks, medições locais e validação ponta a ponta.

## English

- Keep separate processes, authenticated IPC, loopback binding and versioned data. Never kill by name or port.
- Use temporary fixtures and MockTransport. Keep port 8000 free for stability tests. Never log credentials or use live keys in fixtures.
- Confirm and back up Continue changes. Leave all financial settings alone. Obtain authorization before paid inference, commits or pushes.
- Run the tests/reports/TEST_REPORT.md commands and update evidence and traceability. Distinguish mocks from local measurements and end-to-end checks.
