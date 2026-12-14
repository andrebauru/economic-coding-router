# 2026-12-14

### Homologação / Integration

Perfis virtuais, ajuste de restauração da bandeja, simulações econômicas, medições por processo e verificação offline de páginas. / Virtual profiles, tray restoration fix, simulated routing, per-process measurements and offline page checks.


## Português brasileiro

- Separação do supervisor, API e bandeja. Recuperação limitada, isolamento de processos e quatro endpoints de saúde.
- Migração para esquema 2 em LocalAppData, backup, recuperação, atualização em memória, controles de acesso e tokens locais. A credencial fictícia anterior precisa ser substituída.
- Perfis automáticos e manuais, classificação local, catálogo e preços, afinidade, registro SQLite e notificações.
- Integração YAML com confirmação, testes de processos reais e medições de curta duração. Validação prolongada pendente.

## English

- Separated the supervisor, API and tray. Added bounded recovery, process isolation and four health endpoints.
- Moved to schema 2 in LocalAppData with recovery, live snapshots, access control and local tokens. Replace the previous placeholder credential.
- Added automatic and manual profiles, local classification, price updates, affinity, SQLite usage and notifications.
- Added confirmation-based YAML integration, process tests and short measurements. Long-duration validation is pending.
