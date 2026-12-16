# Auditoria / Audit · 2026-12-15

## Matriz atual / Current matrix

| Atualização / Upgrade | Evidência / Evidence | Estado / Status |
|---|---|---|
| Regras e compatibilidade / Continue rules and compatibility | [Rules](rule_manager.py), [tests](TEST_REPORT.md) | Oito regras testadas com diretório temporário e lógica do Continue 2.0.0 instalada. A ativação ao vivo depende do perfil. / Eight temporary rule fixtures checked with installed 2.0.0 loader logic. |
| Autoria, licença e Git / Author, license and Git | [Profile](author_profile.py), [tests](test_upgrade.py) | Perfil privado, backup, prévia e aplicação validados com repositório temporário e Git simulado. / Private profile, backup, preview and application checked in temporary data with mocked Git. |
| Contabilidade, projetos e exportação / Accounting, projects and export | [Ledger](usage.py), [tests](TEST_REPORT.md) | Migração, backup, geração duplicada, filtros de sessão, uso sem projeto e formatos validados com dados sintéticos. / Migration, backup, duplicate generations, session filters, unassigned usage and export formats checked with synthetic data. |
| Interface e modelos / Desktop and models | [Qt views](desktop_tools.py), [model evidence](model_intelligence.py), [tests](TEST_REPORT.md) | Qt offscreen com gráficos e clipboard. Catálogo público por GET e roteamento em mocks. / Native charts and clipboard offscreen. Public catalog GET and mocked routing. |
| Supervisor e ponta a ponta / Supervisor and end to end | [Windows regression](TEST_REPORT.md) | Processos e sockets reais em porta isolada com upstream simulado. Inference ponta a ponta desta revisão pendente, em preview. / Real isolated Windows processes and sockets with simulated upstream. Live inference remains unverified for this preview. |


|Escopo / Scope|Evidência / Evidence|Estado e lacuna / Status and gap|
|---|---|---|
|Continue · Chat, Agent, Edit, Apply, SSE, tools|[Painel e SQLite / Panel and SQLite](TEST_REPORT.md)|Painel real isolado em 14/12 para AUTO FREE. Rechecagem HTTP em 15/12. Demais perfis validados por catálogo e mocks. / Live isolated AUTO FREE panel on December 14, HTTP recheck on December 15. Other profiles checked by catalog and mocks.|
|Custos / Accounting|[SQLite atual / Current SQLite](evidence/validation-20261215/loopback.json) · [Comparação / Comparison](QUALITY.md)|Custo zero confirmado no painel histórico e nos fluxos HTTP com Nemotron de 15/12. Custos pagos medidos na comparação direta. / Confirmed zero for the historical panel and December 15 live HTTP Nemotron streams. Paid metering used the direct comparison. Paid panel reconciliation remains open.|
|Seleção e catálogo / Routing and catalog|[routing.py](routing.py) · [Tests](TEST_REPORT.md)|Catálogo dinâmico, evidência pública e SQLite. Escopo econômico explícito validado com modelos e tarifas simulados. / Dynamic catalog, public benchmarks and SQLite evidence. Explicit economic scope checked against mock models and rates.|
|Qualidade de código e design / Code and design quality|[Comparação / Comparison](QUALITY.md) · [Métricas / Metrics](evidence/validation-20261215/results.md)|35/56 tarefas aprovadas. Seis páginas e 18 capturas em três larguras. Contraste inconclusivo em elementos com fundos complexos e amostra de um brief por tarefa. / 35/56 task passes, six pages and 18 screenshots across three widths. Some contrast cases remain inconclusive, and each task has one brief.|
|Regressão / Regression|[Test report](TEST_REPORT.md)|Suíte com mocks e regressão isolada em Windows. / Mock suite and isolated Windows regression.|
|Duração e recursos / Endurance and resources|[Snapshot](evidence/current-soak-recheck.md) · [Handles por hora / Handles per hour](evidence/validation-20261215/supervisor-trend.md)|30 min, 2 h e 8 h completos. Série de 24 h em andamento com crescimento de handles no supervisor. Coleta liberou handles em uma cópia instrumentada. / Three runs complete. Supervisor handles are trending upward in the 24-hour run. Collection released handles in an instrumented copy.|

## Evidências atuais / Current evidence

[Operações reais e estabilidade / Live operations and endurance](TEST_REPORT.md) · [Comparação / Comparison](QUALITY.md#pilot). A matriz abaixo incorpora o piloto. Seções anteriores de homologação são históricas. / The updated matrix supersedes older integration claims. An isolated Continue panel was subsequently exercised through the local API. The main profile stayed unchanged.


## Atualização de homologação / Integration update · 2026-12-14

Prevalece sobre a linha de base abaixo. This update supersedes the historical baseline.

|Requisito / Scope|Arquivo e função / Owner|Teste / Evidence|Resultado / Result|Pendente / Gap|
|---|---|---|---|---|
|Sessão real / Desktop|router.pyw · clicked, closeEvent, save|[Explorer, WM_CLOSE, HKCU](TEST_REPORT.md)|IMPLEMENTADO PARCIALMENTE|Login após reinício e sessão sem VS Code / fresh login and editor closed|
|Perfis virtuais / Virtual routing|storage.VIRTUAL, server.models, server.chat|test_virtual, GET /v1/models|IMPLEMENTADO E VALIDADO|Modelo premium requer aprovação / explicit approval required|
|Continue 2.0.0|integration.yaml_config|test_schema, test_yaml, cópia verificada e aplicação autorizada / verified backup and authorized merge|IMPLEMENTADO PARCIALMENTE|Editor pode manter seleção anterior / editor may retain previous selection|
|Modelos e classificação / Catalog and routing|model_audit.report, routing.classify, Router.choose|[11 simulations](MODEL_AUDIT.md)|IMPLEMENTADO E VALIDADO|Sem comprovação de qualidade por linguagem / language-specific quality unknown|
|Qualidade / Quality|quality_check.inspect|[Playwright](QUALITY.md#pilot)|IMPLEMENTADO PARCIALMENTE|Três páginas renderizadas, falta replicação / three pages rendered, replication pending|
|Handles e duração / Handles and endurance|stability.run, soak_report.summarize|[Snapshot](ENDURANCE.md)|IMPLEMENTADO PARCIALMENTE|Aguardar quatro durações / await four durations|
|Dependências / Dependencies|requirements-dev.txt|pip check, [pip-audit](audit-deps.json), 55 pacotes / packages|IMPLEMENTADO E VALIDADO|Repetir após upgrades / recheck upgrades|

Após o aquecimento, a maior variação de handles na amostra de 30 minutos ocorreu no supervisor. O valor caiu e voltou a subir. Contagens estáveis de conexões e arquivos nessa janela e oscilação nas threads não demonstram vazamento progressivo. A UI, API e lançadores foram medidos separadamente. Não foi possível atribuir handles individuais a timers Qt, HTTPX, SQLite ou IPC. O teste ocioso não mantém gravação contínua. Não há base para uma correção especulativa. A análise final depende de amostras prolongadas.

The supervisor showed the largest fluctuations after warm-up in the 30-minute target run. Declines and subsequent rises do not establish a monotonic leak. Open files, threads and connections were tracked separately. These counters cannot attribute individual handles to Qt, HTTPX, IPC or SQLite. The idle test does not simulate sustained database writes.

Continue now uses a local bearer for eight profiles and [Continue secrets](https://docs.continue.dev/faqs) for two direct emergency alternatives. No automatic direct fallback. The previous YAML backup may contain sensitive data. Protect it. A local DPAPI copy supplies the server if its environment variable is absent. The GitHub repository excludes local settings, credentials, backups and process logs.

## Linha de base anterior / Historical baseline


**Decisão:** uso permanente ainda não aprovado. **Decision:** continuous operation is not yet certified.

## Evidência / Evidence

U = [testes automatizados / automated tests](evidence/tests.txt), funções em [test_router.py](test_router.py) com prefixo test_. W = regressão Windows / Windows regression (TEST_REPORT.md) por [stability.run](stability.py). C = [amostra pública / public sample](catalog-sample.json). D = [dependências / dependencies](audit-deps.json). M = [medições / measurements](TEST_REPORT.md). I = inspeção de código / code inspection only.

Estados aplicados por escopo. IMPLEMENTADO E VALIDADO = implemented and validated in the stated scope. IMPLEMENTADO PARCIALMENTE = partial. IMPLEMENTADO SEM VALIDAÇÃO = implemented, unverified. NÃO IMPLEMENTADO = absent. BLOQUEADO PELO AMBIENTE = environment blocked. Nenhum teste com mock comprova desempenho de um modelo real. Mocks do not verify actual model performance.

## Matriz de rastreabilidade / Traceability

| Requisito / Requirement | Arquivo / File | Função / Function | Teste / Test | Resultado / Status | Evidência / Evidence | Pendências / Gaps |
|---|---|---|---|---|---|---|
| 1. JSON, versão, backup, recuperação / JSON recovery | storage.py | validate, Store.load, commit | recovery | IMPLEMENTADO E VALIDADO | U, três arquivos corrompidos preservados / three preserved | Falta de espaço / full disk |
| 1. Escrita concorrente / concurrency | storage.py | Store.save, atomic | recovery | IMPLEMENTADO PARCIALMENTE | U, rejeição de cópia obsoleta / stale write rejected | Corrida com editores externos / external writers |
| 2. Processos separados, queda da janela / isolation | resident.py | Child, Supervisor.tick | run | IMPLEMENTADO E VALIDADO | W, mesmo ID / same API ID | Queda do supervisor exige reabertura / supervisor loss needs relaunch |
| 2. Instância, Jobs, IPC / singleton and IPC | resident.py | main, listen, rpc, Child.close | run | IMPLEMENTADO PARCIALMENTE | W, jobs próprios e pipe autenticado / private jobs and authenticated pipe | Segunda sessão de login e cliente IPC travado / multiple logins and stalled pipe clients |
| 3. Saúde sem argumento / health without arguments | server.py | health, Runtime.health | health_auth | IMPLEMENTADO E VALIDADO | U, quatro GET / four GETs | ready é local / local readiness |
| 3. Modelo e créditos / model and balance | server.py | check, health, chat | reconnect_prices, errors_no_replay | IMPLEMENTADO PARCIALMENTE | U, estados simulados / simulated | GET de catálogo não confirma execução. Última observação pode expirar / last observation may be stale |
| 4. Snapshot e alteração durante SSE / live configuration | storage.py, server.py | refresh, watch, chat | stream_tools_corrupt, run | IMPLEMENTADO E VALIDADO | U, W, API respondeu após corrupção / API responded after corruption | Janela com edições pendentes / unsaved UI conflict |
| 5. Chave, DNS, timeout, 401/402/403/404/429/5xx / errors | server.py | failure, check, state, chat | dns, errors_no_replay, health_auth | IMPLEMENTADO PARCIALMENTE | U, classificação e um POST / classification and single POST | DNS depende da causa disponível, 403 não identifica política específica / cause visibility varies |
| 5. Retorno da internet / reconnect | server.py | monitor, check | reconnect_prices | IMPLEMENTADO PARCIALMENTE | U, GET simulado / mock GET | Sem desconexão física. Erro de inferência pode persistir até novo pedido / physical outage untested |
| 6. Sete estados, backoff, parada manual / recovery | resident.py | command, tick, failure | supervisor_limit, run | IMPLEMENTADO E VALIDADO | U, W, término e travamento / exit and hang | Estabilidade prolongada / endurance |
| 7. X, minimizar, restaurar e perfil / tray actions | router.pyw | closeEvent, changeEvent, clicked, select | ui | IMPLEMENTADO E VALIDADO | U, Qt offscreen | Clique físico / physical click |
| 7. Onze ações, ícones, tooltip e login / menus and startup | router.pyw | Window.__init__, status, save | ui | IMPLEMENTADO PARCIALMENTE | I, U, janela criada / widget creation | Explorer, reinício do Windows, HKCU / actual login |
| 8. Avisos e categorias / notifications | router.pyw, server.py | receive, alert, notify | reconnect_prices, run | IMPLEMENTADO PARCIALMENTE | U, W, eventos de preço e recuperação / price and recovery events | Entrega nativa, alertas agrupados, qualquer variação conta / native delivery and significance threshold |
| 9. Catálogo, preços, atualização / catalog | routing.py, server.py | catalog, update, monitor | reconnect_prices | IMPLEMENTADO PARCIALMENTE | C, U, GET real e variação simulada / real GET and simulated change | Intervalo de seis horas e botão / six-hour schedule and button |
| 9. Custos, ferramentas, provedores / pricing and constraints | routing.py, server.py | estimate, choose, chat | routing, stream_tools_corrupt | IMPLEMENTADO PARCIALMENTE | U, custo e bloqueio de fallback remoto / price and provider flags | Cache, áudio, imagem, reasoning e contexto são aproximações. Streaming pode ser desconhecido / estimates and unknown capability |
| 9. Fallback e autorização / fallback and authorization | routing.py | Router.choose | routing, errors_no_replay | IMPLEMENTADO E VALIDADO | U, bloqueio premium e novo ID / premium and unknown ID rejected | Usuário classifica modelos pagos / paid models classified manually |
| 10. Oito perfis, linguagens e tarefas / eight profiles | storage.py, routing.py | Settings, classify, choose | routing, ui | IMPLEMENTADO PARCIALMENTE | U, PHP, Python, design e segurança / sample tasks | Heurística lexical. Linguagem detectada não atribui nota específica / no per-language score |
| 10. Ranking adaptativo / adaptive ranking | routing.py, router.pyw | metrics, choose, history | test_adaptive, test_ui | IMPLEMENTADO PARCIALMENTE | [UI](evidence/series/ui-1.png) | Amostra pequena / small samples |
| 10. Benchmark / comparison | trials.py, series_report.py | run, reconcile | [144 tentativas / attempts](QUALITY.md) | IMPLEMENTADO E VALIDADO | US$ 0,1744861043 informados / reported | Seis erros sem uso informado / six errors missing usage |
| 11. Contabilidade / accounting | server.py, series_report.py | record, reconcile | [Ledger](evidence/series/usage.json) | IMPLEMENTADO PARCIALMENTE | 138 cobranças diretas e 12 chamadas gratuitas pelo painel / 138 metered direct responses and 12 free panel results | Custo de cancelamento desconhecido / cancellation cost unknown |
| 11. Sem orçamento obrigatório ou POST ocioso / no required cap or idle inference | server.py | monitor, check, update | reconnect_prices | IMPLEMENTADO E VALIDADO | U, zero POST no teste de metadados / zero metadata POSTs | Sem alteração financeira / financial settings untouched |
| 12. Continue YAML, backup, credencial / YAML integration | integration.py | yaml_config | schema, yaml | IMPLEMENTADO E VALIDADO | U, schema 2.0.0, merge temporário / temporary merge | Sem alteração no arquivo real / live config unchanged |
| 12. Chat, SSE, tools, IDs / API contract | server.py | read_body, chat, stream | stream_tools_corrupt, run | IMPLEMENTADO PARCIALMENTE | U, W, dados incrementais simulados / mock deltas | Tool loop completo, function_call legado e cancelamento remoto / full loop and remote cancellation |
| 12. Chat, Agent, Edit, Apply | server.py | chat, completion | [VS Code](TEST_REPORT.md) | IMPLEMENTADO E VALIDADO | Perfil isolado, SSE, cancelamento e continuidade / isolated live panel | Tarifas e disponibilidade variam / availability varies |
| 12. Autocomplete | server.py | StopFilter | [Tab](evidence/series/autocomplete.png), test_local_stop | IMPLEMENTADO E VALIDADO | Perfil temporário, sugestão aceita / temporary profile, suggestion accepted | Não habilitado no perfil principal / main profile unchanged |
| 13. Afinidade e continuidade / session affinity | routing.py, server.py | choose, read_body | stream_tools_corrupt | IMPLEMENTADO PARCIALMENTE | U, mesmo ID e histórico / model and history retained | Hash pode coincidir entre conversas. Parâmetros fora da lista não são enviados / heuristic collisions and parameter allowlist |
| 14. Encerramento sob carga / shutdown | resident.py, server.py | stop, lifespan, finish | run | IMPLEMENTADO PARCIALMENTE | W, SSE ativo, porta liberada, 12 POST anteriores / active SSE and prior load | Simultaneidade exata com commit SQLite, falha de rede e gravação pendente / database commit and network races |
| 15. CPU, RAM, handles, conexões / resource measurement | stability.py | run | run | IMPLEMENTADO E VALIDADO | M, CSVs curtos / short CSVs | Crescimento de handles / handle trend |
| 15. 30 min, 2 h, 8 h, 24 h | stability.py | run | [CSV summary](evidence/current-soak-live.md) | IMPLEMENTADO PARCIALMENTE | 30 min completos na base anterior / prior baseline complete at 30 min | Quatro repetições em andamento / four rechecks running |
| 16. Regressões / regressions | test_router.py, stability.py | Tests, run | suíte / suite | IMPLEMENTADO PARCIALMENTE | U, W | Matriz de falhas combinadas / combined failures |
| 17. Credenciais, permissões e loopback / security | storage.py, server.py, resident.py | token, restrict, auth, run | yaml, health_auth, run | IMPLEMENTADO PARCIALMENTE | U, W, D, DPAPI e ACL / DPAPI and ACL | Processos do mesmo usuário, clipboard, logs e ACL herdada no SQLite / same-user access and inherited database ACL |
| 17. Dependências / packages | requirements*.txt | pip check, pip-audit | verificação local / local check | IMPLEMENTADO E VALIDADO | D, 53 pacotes / packages | Repetir após upgrades / recheck upgrades |
| 18–20. Matriz, documentação, autorização / documentation and scope | seis arquivos Markdown / six Markdown files | revisão / review | I | IMPLEMENTADO E VALIDADO | Documentos bilíngues, sem push ou alteração financeira / bilingual docs, no push or financial change | Manter dados atualizados / maintain evidence |

## Pesquisa e limites / Research and limits

[Catálogo oficial](https://openrouter.ai/api/v1/models) consultado em 14/12/2026. Dos 466 registros, 352 passaram no filtro local de metadados para texto. A amostra C inclui Qwen, Gemini, DeepSeek, Kimi, GLM, MiniMax, Mistral, Gemma e Nemotron. A lista varia. IDs com preços negativos, modalidades incompatíveis ou campos exigidos ausentes podem ser descartados. [WebDev Arena](https://arena.ai/leaderboard/code/webdev) forneceu um sinal fraco de participação para variantes específicas. A configuração de esforço pode diferir. O [Aider](https://aider.chat/docs/leaderboards/) e o [SWE-bench](https://www.swebench.com/) não justificam transferir notas entre versões ou agentes. Não há nota técnica pública importada. Nenhuma família foi declarada superior.

Consulted the [Continue reference](https://docs.continue.dev/reference) and [OpenAI-compatible provider instructions](https://docs.continue.dev/customize/model-providers/top-level/openai) for roles, tool_use and apiBase. Inspected the installed YAML without printing credentials. Neither existing model used the local endpoint. The public sample includes nine model families. Public WebDev participation is a weak creative hint, not a benchmark score. No technical score is transferred across model versions. A paid model always requires approval. [OpenRouter key metadata](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key), [credits](https://openrouter.ai/docs/api/api-reference/credits/get-remaining-credits) and [error guidance](https://openrouter.ai/docs/api/reference/errors-and-debugging) informed the monitor. The initial review did not verify a live account. The integration update above covers metadata verification.
