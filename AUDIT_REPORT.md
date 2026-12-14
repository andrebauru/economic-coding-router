# Auditoria / Audit · 2026-12-14

## Atualização de homologação / Integration update · 2026-12-14

Prevalece sobre a linha de base abaixo. This update supersedes the historical baseline.

|Requisito / Scope|Arquivo e função / Owner|Teste / Evidence|Resultado / Result|Pendente / Gap|
|---|---|---|---|---|
|Sessão real / Desktop|router.pyw · clicked, closeEvent, save|[Explorer, WM_CLOSE, HKCU](TEST_REPORT.md)|IMPLEMENTADO PARCIALMENTE|Login após reinício e sessão sem VS Code / fresh login and editor closed|
|Perfis virtuais / Virtual routing|storage.VIRTUAL, server.models, server.chat|test_virtual, GET /v1/models|IMPLEMENTADO E VALIDADO|Modelo premium requer aprovação / explicit approval required|
|Continue 2.0.0|integration.yaml_config|test_schema, test_yaml, cópia verificada e aplicação autorizada / verified backup and authorized merge|IMPLEMENTADO PARCIALMENTE|Editor pode manter seleção anterior / editor may retain previous selection|
|Modelos e classificação / Catalog and routing|model_audit.report, routing.classify, Router.choose|[11 simulations](MODEL_AUDIT.md)|IMPLEMENTADO E VALIDADO|Sem comprovação de qualidade por linguagem / language-specific quality unknown|
|Qualidade / Quality|quality_check.inspect|[Playwright fixture](QUALITY.md)|IMPLEMENTADO PARCIALMENTE|Sem saídas reais para comparar / no actual model comparison|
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
| 10. Notas técnicas e visuais / technical and visual ratings | router.pyw, routing.py | approve, choose | routing | IMPLEMENTADO PARCIALMENTE | U, notas sintéticas e sinal WebDev / synthetic ratings and WebDev hint | Avaliação humana de saídas reais / actual human review |
| 10. Benchmark próprio em modelos reais / live comparative benchmark | — | — | — | NÃO IMPLEMENTADO | Sem inferências / no inference | Requer avaliação controlada autorizada / authorized evaluation needed |
| 11. Contabilidade por modelo / usage | server.py, router.pyw | record, finish, credits | stream_tools_corrupt, run | IMPLEMENTADO PARCIALMENTE | U, W, SQLite temporário / temporary SQLite | Reconciliação real, respostas interrompidas, limites opcionais sem UI / reconciliation and interrupted requests |
| 11. Sem orçamento obrigatório ou POST ocioso / no required cap or idle inference | server.py | monitor, check, update | reconnect_prices | IMPLEMENTADO E VALIDADO | U, zero POST no teste de metadados / zero metadata POSTs | Sem alteração financeira / financial settings untouched |
| 12. Continue YAML, backup, credencial / YAML integration | integration.py | yaml_config | schema, yaml | IMPLEMENTADO E VALIDADO | U, schema 2.0.0, merge temporário / temporary merge | Sem alteração no arquivo real / live config unchanged |
| 12. Chat, SSE, tools, IDs / API contract | server.py | read_body, chat, stream | stream_tools_corrupt, run | IMPLEMENTADO PARCIALMENTE | U, W, dados incrementais simulados / mock deltas | Tool loop completo, function_call legado e cancelamento remoto / full loop and remote cancellation |
| 12. Chat, Agent, Edit, Apply reais / live editor | integration.py | yaml_config | schema | IMPLEMENTADO SEM VALIDAÇÃO | Apenas schema / schema only | Seleção e operação no VS Code / actual editor session |
| 12. Autocomplete opcional / optional autocomplete | server.py | completion, chat | autocomplete | IMPLEMENTADO PARCIALMENTE | U, /completions com prompt e sufixo / prompt and suffix | Sem FIM nativo, validar Continue real / native FIM absent |
| 13. Afinidade e continuidade / session affinity | routing.py, server.py | choose, read_body | stream_tools_corrupt | IMPLEMENTADO PARCIALMENTE | U, mesmo ID e histórico / model and history retained | Hash pode coincidir entre conversas. Parâmetros fora da lista não são enviados / heuristic collisions and parameter allowlist |
| 14. Encerramento sob carga / shutdown | resident.py, server.py | stop, lifespan, finish | run | IMPLEMENTADO PARCIALMENTE | W, SSE ativo, porta liberada, 12 POST anteriores / active SSE and prior load | Simultaneidade exata com commit SQLite, falha de rede e gravação pendente / database commit and network races |
| 15. CPU, RAM, handles, conexões / resource measurement | stability.py | run | run | IMPLEMENTADO E VALIDADO | M, CSVs curtos / short CSVs | Crescimento de handles / handle trend |
| 15. 30 min, 2 h, 8 h, 24 h / endurance | stability.py | run | --minutes | IMPLEMENTADO SEM VALIDAÇÃO | M, comandos reproduzíveis / runnable commands | Quatro durações pendentes / all four pending |
| 16. Regressões / regressions | test_router.py, stability.py | Tests, run | suíte / suite | IMPLEMENTADO PARCIALMENTE | U, W | Matriz de falhas combinadas / combined failures |
| 17. Credenciais, permissões e loopback / security | storage.py, server.py, resident.py | token, restrict, auth, run | yaml, health_auth, run | IMPLEMENTADO PARCIALMENTE | U, W, D, DPAPI e ACL / DPAPI and ACL | Processos do mesmo usuário, clipboard, logs e ACL herdada no SQLite / same-user access and inherited database ACL |
| 17. Dependências / packages | requirements*.txt | pip check, pip-audit | verificação local / local check | IMPLEMENTADO E VALIDADO | D, 53 pacotes / packages | Repetir após upgrades / recheck upgrades |
| 18–20. Matriz, documentação, autorização / documentation and scope | seis arquivos Markdown / six Markdown files | revisão / review | I | IMPLEMENTADO E VALIDADO | Documentos bilíngues, sem push ou alteração financeira / bilingual docs, no push or financial change | Manter dados atualizados / maintain evidence |

## Pesquisa e limites / Research and limits

[Catálogo oficial](https://openrouter.ai/api/v1/models) consultado em 14/12/2026. Dos 466 registros, 352 passaram no filtro local de metadados para texto. A amostra C inclui Qwen, Gemini, DeepSeek, Kimi, GLM, MiniMax, Mistral, Gemma e Nemotron. A lista varia. IDs com preços negativos, modalidades incompatíveis ou campos exigidos ausentes podem ser descartados. [WebDev Arena](https://arena.ai/leaderboard/code/webdev) forneceu um sinal fraco de participação para variantes específicas. A configuração de esforço pode diferir. O [Aider](https://aider.chat/docs/leaderboards/) e o [SWE-bench](https://www.swebench.com/) não justificam transferir notas entre versões ou agentes. Não há nota técnica pública importada. Nenhuma família foi declarada superior.

Consulted the [Continue reference](https://docs.continue.dev/reference) and [OpenAI-compatible provider instructions](https://docs.continue.dev/customize/model-providers/top-level/openai) for roles, tool_use and apiBase. Inspected the installed YAML without printing credentials. Neither existing model used the local endpoint. The public sample includes nine model families. Public WebDev participation is a weak creative hint, not a benchmark score. No technical score is transferred across model versions. A paid model always requires approval. [OpenRouter key metadata](https://openrouter.ai/docs/api/api-reference/api-keys/get-current-key), [credits](https://openrouter.ai/docs/api/api-reference/credits/get-remaining-credits) and [error guidance](https://openrouter.ai/docs/api/reference/errors-and-debugging) informed the monitor. The initial review did not verify a live account. The integration update above covers metadata verification.
