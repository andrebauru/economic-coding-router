# 2026-12-22 · Rules synchronization, storage and System Health

| Check | Scope and result |
|---|---|
| Global Continue rules | Detected Continue 2.0.0. Installed Token Economy, Security, Internationalization, GitHub Publishing and Storage and Artifact Management in the authorized global rules directory. Verified frontmatter and installed content. The installed loader includes global Markdown files. Five custom files remained byte-identical. Activation in an editor chat was not exercised. |
| Historical CSV migration | Verified headers, elapsed duration, paired process samples, exclusive access and SHA-256 after relocation. Moved 16 aggregate reports and 15 process companions. One adaptive 24-hour run ended after 60,688.14 seconds and is preserved as interrupted evidence. No live writer or historical file deletion. Offline report reader found all four series at the new location. |
| Automated tests | 33 passed with temporary fixtures and MockTransport. Coverage includes custom rule conflicts, rotated log compression and verified restore, retention and cleanup, unchanged ledger bytes, workspace warnings without tool mutation, idle GUI intervals and locale parity. |
| Windows supervisor | Short isolated regression on port 18999 with simulated upstream. Network recovery, server exit and suspension, UI restart, manual stop/start, and shutdown under SSE passed. The last sample measured 211.29 MiB summed RSS and 1.90 ms API health latency over 12 seconds. Port 8000 remained assigned to the existing application. |
| Desktop | Captured the actual Storage Manager and System Health widgets with isolated fixtures and Windows fonts in [English](../../docs/screenshots/en-US/storage-manager.png) and [Japanese](../../docs/screenshots/ja-JP/storage-manager.png). Resource values in the screenshots are fixtures. |
| Supporting checks | Python compilation, Git whitespace check, `pip check` and `pip_audit --local` passed. Git review found the tracked CSV files in the existing evidence namespace, with no managed runtime storage or credential files tracked. |
| Scope | No paid inference, prolonged stability campaigns, new benchmark runs, installed application changes or unrelated Continue configuration writes. Additional inference spend was USD 0. |

~~~powershell
$env:PYTHONPATH = 'src;tests/unit'
.\.venv\Scripts\python.exe -m unittest -v test_router test_upgrade
.\.venv\Scripts\python.exe tests/unit/stability.py --regression --port 18999
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit --local
~~~

# 2026-12-21 · HTTP 400 and connection recovery preview

| Check | Scope and result |
|---|---|
| Incident diagnosis | Read-only local ledger inspection found five upstream HTTP 400 rows for `nvidia/nemotron-3-ultra-550b-a55b:free` between 11:01:57 and 11:08:48 JST, four under AUTO CODING and one under AUTO ECONOMIC. Confirmed cost was absent for all five. The previous response handler discarded the rejection body. Provider and exact reason are unknown. |
| Public metadata | GET /models returned HTTP 200. The incident model currently advertises a 1,000,000-token context, a 65,536-token output limit and tool support. This describes the current public catalog. |
| Python suite | 30 passed with temporary fixtures and MockTransport. Coverage includes request eligibility, context rejection, upstream HTTP 400 classification, unchanged service health, authorization, SSE, legacy Apply, DPAPI configuration backups, schema checks for generated YAML, conflict and invalid-config recovery, rotated-log archival, reviewed temporary-file cleanup, metrics retention and SQLite history. |
| Desktop | Offscreen Qt checked locale key parity and captured the actual window with isolated fixtures in English and Japanese. The first captures lacked fonts in the offscreen renderer. Regenerated captures include readable glyphs. [English](../../docs/screenshots/en-US/connection-manager.png) · [Japanese](../../docs/screenshots/ja-JP/connection-manager.png) |
| Windows supervisor | Short isolated regression on loopback port 18999 with simulated upstream. Network recovery, worker exit and suspension, desktop restart, manual stop/start and shutdown under SSE load passed. The final sample measured 205.41 MiB total RSS and 2.63 ms health latency over 12 seconds. |
| Dependencies | `pip check` and `pip_audit --local` passed. Python compilation and Git diff whitespace checks passed. |
| End to end | Live Continue inference, installed configuration writes, prolonged stability tests, new benchmark runs and billing reconciliation were not executed. New inference spend was USD 0. |

~~~powershell
$env:PYTHONPATH = 'src;tests/unit'
.\.venv\Scripts\python.exe -m unittest -v test_router test_upgrade
.\.venv\Scripts\python.exe tests/unit/stability.py --regression --port 18999
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit --local
~~~

# 2026-12-19 · Desktop standardization preview

| Check | Scope and result |
|---|---|
| Python suite | **28 passed.** Temporary SQLite and MockTransport cover routing and model approvals, authenticated access, historical ledger migration, usage aggregation, project binding, exports, rule management and backups. |
| Windows supervisor | **Passed** with simulated upstream on loopback port 18999. UI restart preserved the API. Worker exit and suspension recovered. Manual stop/start, simulated network recovery and shutdown under SSE load passed. The last 12.66-second sample reported 200.96 MiB summed RSS and 4.09 ms health response time. This is an isolated local measurement. |
| Windows launcher and Qt | **Passed**. Iniciar.cmd started the isolated supervisor and native UI with the server disabled for the launcher probe. Qt exercised all three selections, persisted and restored Japanese, checked 268 keys per locale, rendered the English and Japanese views and copied a local report. A synthetic DPAPI credential round trip passed and produced ciphertext. |
| OpenRouter metadata | Existing DPAPI credential was present and metadata verification returned HTTP 200. Public catalog audit accepted 349 of 475 entries in a temporary workspace. These were GET requests. |
| VS Code and Continue | VS Code 1.151.1 and Continue 2.0.0 detected. The inspected YAML parsed as schema v1 with ten models across two provider types. The eight loopback model entries had the expected IDs and their authentication matched the DPAPI-protected local token. Four installed Markdown rules were observed. The default endpoint returned readiness 200, with model metadata 401 anonymously and 200 authenticated. These live GET checks describe the running installation. |
| Supporting checks | Python compilation, pip check and pip audit passed. The browser fixture passed nine checks at each of three widths. The two historical series reconciled offline. The soak report reader ran against existing samples. |
| Scope | The first language-persistence probe selected the already-selected OS language and incorrectly expected a new saved value. The corrected probe explicitly switched languages and passed. Default-port stability, extended soak, installed Continue writes and end-to-end inference were not run. Additional inference spend **USD 0**. |

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v test_router test_upgrade
.\.venv\Scripts\python.exe stability.py --regression --port 18999
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit --local
~~~

# 2026-12-16 · Unified upgrade preview / Atualização unificada

| Check / Verificação | Scope and result / Escopo e resultado |
|---|---|
| Python suite | **28 passed.** Temporary SQLite, local fixtures and MockTransport. Rules CRUD and backup safety, legacy ledger migration, precise and deduplicated costs, session binding, output formats, private author profile, README and license application, mocked Git metadata, dynamic routing, authorization and SSE. |
| Continue 2.0.0 | Installed extension schema and extracted loader logic checked offline with fixtures. Eight Markdown rules discovered in the simulated global directory. Six general rules apply without file context. The design rule matches frontend file context and respects an off policy. The publishing rule is available on demand. The installed configuration and rules directory were not written. |
| Qt desktop | Offscreen local smoke test with synthetic usage and a project. Opened native tabs in Portuguese and English, rendered all eight chart selections and exercised the Qt clipboard for report, usage and model evidence. Also opened the rule previews and author editor. |
| Windows supervisor | Short isolated regression on loopback port 18999. Simulated upstream, real process and socket checks. UI restart preserved the API instance. The API recovered from exit and suspension, networking recovered, manual stop/start worked, and shutdown under SSE load released the port. Final sample at 12.7 s showed 205.75 MiB summed RSS across launcher and worker processes, 5.33 ms health latency and zero sampled errors/restarts during the measurement window. The running router occupied port 8000. |
| Supporting checks | Python syntax, diff whitespace check, `pip check` and `pip_audit --local` passed. Both stored series reconciled offline. The browser fixture passed nine checks at each of 360, 768 and 1440 px. The public metadata-only catalog audit accepted 349 of 473 entries in a temporary copy. The soak report reader ran against available measurements. |
| Ponta a ponta / End to end | No live Continue inference, live billing reconciliation or production data migration was performed. The older live observations below describe the earlier revision. No new soak campaign or default-port interruption. **Additional inference spend USD 0.** |

Reprodução rápida / Quick reproduction:

~~~powershell
.\.venv\Scripts\python.exe -m unittest -v test_router test_upgrade
.\.venv\Scripts\python.exe stability.py --regression --port 18999
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit --local
~~~

# Testes / Tests · 2026-12-15

## Preview · seleção dinâmica / Dynamic routing

- 22 testes automatizados aprovados com dados temporários e MockTransport. A suíte cobre descoberta de um ID novo, atualização de tarifas e benchmarks, exclusão por expiração, escopo econômico e bloqueio do envio quando as tarifas do provedor excedem a autorização. / 22 automated tests passed using temporary data and MockTransport. Coverage includes new model discovery, price and benchmark updates, expiration, economic scope, and refusal to dispatch above authorized provider rates.
- Continue e Windows foram verificados com schema instalado, autenticação de loopback, SSE, ferramentas, autorização de modelos premium e regressão isolada do supervisor. As validações prolongadas anteriores continuaram separadamente. / Continue and Windows checks used the installed schema, loopback authentication, SSE, tools, premium approval and isolated supervisor regression. Existing soak runs continued separately.
- A revisão verificou caminhos de autenticação, DPAPI, falhas sem repetição, dependências e ausência de credenciais nos arquivos publicados. A validação desta etapa usou mocks e dados locais, com US$ 0 em novas inferências. A homologação ponta a ponta desta revisão permanece pendente, sob classificação preview. / Checks covered authentication, DPAPI, lack of automatic replay, dependencies and the publication's secret scan. This round used mocks and local data with USD 0 in new inference spend. End-to-end validation of this revision remains pending under preview status.

## Revalidação / Revalidation · 2026-12-15 JST

- GitHub e a base do checkout apontavam para `901f104`. A validação local incluiu as alterações de trabalho existentes e as alterações desta rodada. / GitHub and the checkout base both resolved to `901f104`. Local checks included the existing worktree changes and this round's changes.
- API ativa em `127.0.0.1:8000`. Readiness 200, catálogo sem autenticação 401 e catálogo autenticado 200 com oito perfis virtuais e o alias legado. A leitura do YAML instalado encontrou os oito IDs com Chat, Edit e Apply no mesmo endpoint. As três sondagens SSE `auto-free`, uma delas com ferramenta sintética, receberam 429. O SQLite registrou Gemma 4 26B no perfil AUTO FREE, estimativa zero e custo confirmado ausente. / The live loopback service returned 200 for readiness, 401 without catalog authentication and 200 with authentication. The installed YAML matched the eight IDs. Three SSE probes, including one requesting a synthetic tool, were rate limited and retained unknown confirmed cost in SQLite. [Loopback and ledger](../../evidence/validation-20261215/loopback.json)
- Continue 2.0.0 segue instalado. A evidência de Chat, Agent, Edit, Apply, streaming e ferramentas no painel vem da sessão de 14/12 descrita abaixo. O teste HTTP de 15/12 exercita o serviço Python ativo por fora da interface. / The recorded desktop evidence is from December 14. The December 15 HTTP probe exercised the Python service directly.
- Em quatro solicitações sintéticas distintas e consecutivas, as duas Gemma responderam 429. Em seguida, o Nemotron atendeu tool calling com 17 eventos SSE e Apply por `/v1/completions` com 16. Ambos os fluxos terminaram em `[DONE]`. O perfil registrado foi AUTO FREE, com modelo selecionado e servido idênticos e custo confirmado de US$ 0 nas linhas 33 e 34. / Four distinct requests exercised the cooldown on the live router. Two Gemma calls were rate limited, then Nemotron served tool calling and legacy Apply through SSE. Both completed and matched AUTO FREE with confirmed zero cost. [Loopback ledger](../../evidence/validation-20261215/loopback.json)
- Novos probes HTTP de Chat e Edit passaram com 22 e 32 eventos SSE e `[DONE]`. O Nemotron também coincidiu com o modelo selecionado e confirmou US$ 0 nas linhas 35 e 36. A sequência completa do dia soma quatro fluxos bem-sucedidos e cinco respostas 429 em nove solicitações distintas. / New Chat and Edit HTTP probes also completed with 22 and 32 SSE events. Nemotron matched the selected model and reported zero charge. Across nine distinct live requests, four streams succeeded and five returned 429. [Loopback ledger](../../evidence/validation-20261215/loopback.json)
- [20 testes / tests](../../evidence/tests-current.txt) com dados temporários e MockTransport. `pip check` passou e `pip-audit --local` não encontrou vulnerabilidades conhecidas no snapshot. A regressão pós-alteração usou porta isolada 18999 e upstream simulado. Recuperou rede, API, UI e travamento, e encerrou sob SSE com liberação da porta. / The post-change isolated Windows regression passed recovery and SSE shutdown with a simulated upstream. Port 8000 served the live app during the checks. [CSV](../../evidence/validation-20261215/regression.csv)
- As repetições de 30 min, 2 h e 8 h atingiram suas durações com zero erros e reinícios amostrados. A de 24 h permanece em execução. / The 30-minute, two-hour and eight-hour rechecks reached their target duration with zero sampled errors or restarts. The 24-hour process is still monitored on loopback. [Snapshot](../../evidence/current-soak-recheck.md)
- Repeti o diagnóstico local de handles. Em 3.000 ciclos, 222→274 handles acompanharam 0→52 objetos PoolRequest. Após GC, 223/1. Nas duas repetições com GC suspenso, 200 GETs acrescentaram exatamente 200 handles, liberados na coleta. / The match between objects and handles supports delayed reclamation under the probe. The production soak remains sampled, and this probe alone cannot exclude slow leaks.
- Na série de 24 h, as medianas horárias de handles do supervisor passaram de 232 na primeira hora para 330 na 16ª hora completa. API e UI ficaram em 206 e 249 nas medianas das primeiras e últimas 120 amostras após aquecimento. RSS mediano caiu nos três processos. Numa cópia temporária, o supervisor sondou a cada 50 ms, aguardou comandos por 25 ms e coletou lixo uma vez no ciclo 500. A coleta eliminou 10 PoolRequests e dez handles. / In the simulated-upstream soak, hourly supervisor medians grew from 232 to 330 by the sixteenth full hour. Post-warmup API and UI medians were flat. A temporary supervisor copy polled every 50 ms, waited 25 ms for commands and collected once at cycle 500, releasing ten PoolRequest objects and ten handles. Attribution of the long-run growth remains open. [Probe](../../evidence/validation-20261215/supervisor-probe.txt)
- Playwright/Edge executou a fixture em 360/768/1440 px, com 9 verificações por largura, sem exceções JS. Os testes de páginas geradas usam outro conjunto de evidências. / The browser fixture tests the harness. Generated artifacts have separate evidence. [Qualidade / Quality](../../docs/reports/QUALITY.md)
- A bateria direta ao OpenRouter fez 102 solicitações, com 61 cobranças reconciliadas e total conhecido de US$ 0,076950698. Os 41 erros HTTP vieram sem uso informado. Seis correções recuperaram quatro tarefas, para 35 de 56 aprovadas. Playwright capturou 18 screenshots de seis páginas geradas. / The direct provider run made 102 requests, reconciled 61 metered charges and spent a known USD 0.076950698. Usage was absent for 41 HTTP rejections. Six repairs recovered four tasks, for 35 passes out of 56. Playwright captured 18 screenshots across six generated pages. [Resultados / Results](../../evidence/validation-20261215/results.md) · [Metadados / Metadata](../../evidence/validation-20261215/reconciliation.json)

## Série complementar / Supplemental run

Teto autorizado da sessão US$ 0,30. As duas séries somam 144 tentativas, 138 respostas com cobrança reconciliada, 6 erros HTTP 400 sem uso informado. Total conhecido US$ 0,1744861043. Nenhum limite persistente alterado. [JavaScript e festival / JS and festival](../../docs/reports/QUALITY.md) · [Screenshots](../../evidence/series/festival.png).

Run `python series_report.py --reconcile` and `python series_report.py --extra --reconcile` offline. The two series reconcile to USD 0.1410155403 and 0.033470564. The six unpriced errors are excluded. No paid requests are made by either command. Active service processes were not restarted to install the updated interface.

### Handles do supervisor / Supervisor handles

[Experimento local / Local experiment](../../handle_probe.py) · [saída / output](../../evidence/handles.txt). Servidor temporário em loopback, sem credenciais. Dois GETs por ciclo. Em 3.000 ciclos, 223→276 handles acompanharam 0→53 PoolRequests do HTTPCore. Após coleta, 224 e 1. Duas repetições com coleta suspensa no processo de teste reproduziram exatamente +200 handles em 200 GETs, liberados após coleta. Controles separados com 1.500 operações de IPC autenticado, fila e transporte simulado não reproduziram o crescimento. Os semáforos explicam a variação observada no instantâneo do Windows. Não houve alteração no supervisor.

The controlled loopback run reproduced one extra Windows handle per uncollected HTTP pool request. Collection released them. This supports delayed reclamation as a mechanism without proving that every live handle has the same cause. No garbage collection policy was changed in production.


## Validação adaptativa / Adaptive validation

[108 chamadas diretas / 108 direct calls](../../docs/reports/QUALITY.md) · [Custos / Costs](../../evidence/series/usage.json). Total US$ 0,1410155403. `python series_report.py --reconcile` confere as 108 tarifas por provedor e o cache sem rede. O script não inicia inferências. A execução foi interrompida ao exceder a reserva individual do Kimi e retomada sem repetir IDs já enviados, após reconciliação. Todos os IDs terminaram. No automatic retry. The local SQLite ledger is separate from the direct benchmark. Paid usage is reconciled against response metadata, not a monthly invoice.

[Histórico simulado / Mock history](../../evidence/series/ui-0.png) · [Classificação / Ranking](../../evidence/series/ui-1.png). Qt nativo com dados temporários. A tabela usa a base versionada, não grava prompts nem respostas. The first screen uses temporary mock data. The second uses local evidence.

### Continue 2.0.0 no VS Code / Live panel

Em janela separada, com autorização e backup protegido por DPAPI, usei um diretório temporário para o Continue e apenas `auto-free` em `127.0.0.1:8000/v1`. O YAML principal permaneceu idêntico ao backup. O perfil Auto Code original é direto e não foi usado. A janela e a pasta temporárias foram encerradas e removidas. [SQLite sem conteúdo / Content-free ledger](../../evidence/series/continue.json).

|Operação / Operation|Evidência / Evidence|Resultado / Result|
|---|---|---|
|Chat e SSE / streaming|11|Texto incremental, oito cores / incremental output|
|Continuidade / continuity|12|Recuperou AURORA-27 no segundo turno / recalled on follow-up|
|Cancelamento / cancellation|13|Stop interrompeu a geração, custo desconhecido / stopped, usage unknown|
|Agent, ferramenta / tool|14–15|read_file em demo.py, respondeu twice / read synthetic file and named first function|
|Edit|16|Diff aceito e salvo, n + 2 → n * 2 / saved correction|
|Autocomplete|18–20|Duas respostas 429, depois [sugestão y](../../evidence/series/autocomplete.png) aceita com Tab / two rate limits, then accepted completion|
|Apply completo / full block|21|[Diff](../../evidence/series/apply.png) aceito sem inferência extra / applied locally|
|Apply parcial / partial merge|22–27|Duas respostas 429, depois [merge](../../evidence/series/merge.png) via completions, preservou subtract e double, acrescentou half / AST verified after saving|

17 linhas no banco, 12 respostas Nemotron Ultra com custo confirmado zero, 4 erros 429 e 1 cancelamento sem confirmação. Antes de recarregar a API, também houve tentativas sem linha contábil, incluindo limitação de taxa e indisponibilidade de modelo. As falhas não foram reenviadas automaticamente. Cada teste usou entrada nova. O painel selecionado só podia chamar o roteador. Não houve captura de todo o tráfego do sistema.

The live panel used an isolated profile backed up under DPAPI. Real UI operations were correlated with router events and SQLite. We observed 12 zero-cost Nemotron completions, four 429 entries and one cancellation without confirmed cost. Earlier failed calls did not create ledger rows on the pre-reload service. The main profile retains its direct alternatives. Local Apply may need no extra model call. No network-wide interception was used.

O catálogo gratuito não declarava stop. O adaptador de completions passou a filtrar localmente quando o modelo não anuncia suporte. Mantém fragmentos entre deltas e lê o restante para contabilizar o uso. O encerramento visível não garante economia de tokens no provedor. Server restarted via authenticated supervisor IPC. Mock tests cover split markers, unfinished prefixes, final usage and absence of retries. Provider-side token savings are not guaranteed.

## Verificação anterior por HTTP / Earlier HTTP validation · 2026-12-14

GitHub HEAD = main local `901f104`. Resultados incluem alterações locais sem commit. Esta seção substitui resultados históricos conflitantes. / Includes uncommitted changes and supersedes historical figures below.

### API real / Live API

Continue YAML lido sem alterações. `127.0.0.1:8000/health/ready` 200, catálogo sem token 401, oito perfis do YAML autenticados e presentes em /v1/models. Chamadas HTTP sintéticas pelo Python com auto-free e SSE, usando o endpoint e a autenticação locais do Continue. Cada fluxo bem-sucedido terminou com [DONE]. SQLite usage + response_stats confirmou modelo escolhido e servido nvidia/nemotron-3-ultra-550b-a55b:free, AUTO FREE, estimativa e custo confirmado zero em cada linha.

|Operação / Operation|HTTP|SSE JSON|In/out|ms|Resultado / Result|
|---|---|---|---|---|---|
|Chat|429 → 200|10|19/19|1281|OK|
|Agent|200|11|241/43|2078|get_color, tool_calls|
|Edit|429 → 200|11|33/35|2062|x = 3|
|Apply /v1/completions|200|16|50/64|1719|x = 3|

Six live attempts via Python, four accepted streams and two rate-limit responses. Each successful request matched the selected free profile and recorded USD 0. The client used Continue's local configuration directly. The VS Code accessibility tree did not expose usable Continue controls. No IDE button, tool execution, file diff, paid accounting or editor-side profile switch was verified. / Sem confirmação pelo painel da IDE, execução de ferramenta, aplicação de diff em arquivo ou contabilidade paga.

### Testes locais / Local checks

- [19 testes / tests](../../evidence/tests-current.txt) OK, dados temporários e MockTransport. pip check OK. pip-audit sem vulnerabilidade conhecida / no known vulnerabilities. Starlette emitiu aviso de depreciação de TestClient com httpx.
- [Regressão / Regression](../../evidence/current-stability-0.2.csv) repetida após carregar quality.json, porta 18999, upstream simulado. Recuperação de API, UI, rede e encerramento com SSE. Port 8000 remained occupied by the live service. Isolated run exited 0.
- [Qualidade / Quality](../../docs/reports/QUALITY.md#pilot) usa respostas preexistentes. Playwright executou a fixture e três páginas geradas. / Offline replay of prior outputs plus a separate browser fixture.
- [Execuções anteriores / Prior runs](../../evidence/current-soak-live.md) 30 min completos e cerca de 96 min nas outras três durações. Sem erro ou reinício amostrado. Medianas das primeiras e últimas 15 amostras após 60 s nos três testes longos, perto de 95 min, indicam API 207→206 handles e UI 249→249. Supervisor +11 em cada série. Medianas por janelas de 10 min sobem e recuam, pico 239. RSS mediano caiu nos três processos. Isso não exclui vazamento.
- [Repetições / Rechecks](../../evidence/current-soak-recheck.md) iniciadas com `stability.py --revision --minutes M --port P` para 30/19030, 120/21120, 480/21480, 1440/19440. Relatório local atualizado por `soak_report.py --revision --watch`. Simulated upstream, concurrent tests on isolated ports. Supervisor handles rose by 11 then fluctuated, while API and UI were stable and median RSS fell. No sustained memory growth established. Rechecks remain incomplete. No 24/7 certification.

## Histórico / Historical results


## Homologação de integração / Integration run

**14/12/2026 · Windows interativo.** Iniciar.cmd abriu uma janela visível. WM_CLOSE a ocultou e o mesmo ID da API continuou respondendo. A automação do Explorer encontrou o ícone oculto. A primeira tentativa de restaurar com Invoke não abriu a janela. Depois de aceitar ativação simples e duplo clique, Invoke restaurou a janela. Inicialização minimizada confirmada com API ativa. O comando gravado temporariamente em HKCU foi executado e preservou a instância. A preferência original foi restaurada. Não houve logoff, reinicialização do computador ou fechamento forçado do VS Code.

Windows desktop checks covered visible startup, close-to-tray without instance change, hidden startup, Explorer tray activation after a single-click fix and the HKCU startup command. The original login preference was restored. No OS restart or VS Code shutdown was performed.

- [13 tests / testes](../../evidence/tests.txt) passed including virtual profile dispatch and refusal of unapproved premium selection. Real loopback GET returned nine IDs including the legacy alias. Continue 2.0.0 config validated against the installed schema after backup and merge, with eight virtual IDs followed by two direct alternatives. No IDE inference was attempted. / O YAML foi aplicado e validado. O fluxo de inferência no editor segue pendente.
- Real OpenRouter metadata GETs verified key status without exposing it to Continue YAML. Zero live model calls in this validation. / Metadados reais, sem inferência real. The local service and four simulated tests used separate ports.
- Final isolated regression on 18999 passed with simulated connection loss and return, UI crash, API exit and hang, manual stop, concurrency, cancellation, corruption, shutdown and port release. [CSV](../../evidence/stability-0.2.csv) covers only the short measurement interval. The older regression log below is historical.
- Playwright with Edge tested a synthetic page on 360, 768 and 1440 px. All eight smoke checks passed with zero JS errors at each width. This is a harness check only. / Fixture sintética, sem avaliação de modelos reais.
- [Snapshot / amostra](../../docs/reports/ENDURANCE.md) includes per-process data. The four runs began from a pre-merge code snapshot before the virtual profile and tray changes. No 24/7 approval. The isolated final regression covers the updated code. / As quatro execuções longas começaram antes da alteração dos perfis virtuais e da bandeja. Será necessário repetir para certificar a versão final.

### Reprodução atual / Current reproduction

~~~powershell
.\.venv\Scripts\python.exe stability.py --regression --port 18999
.\.venv\Scripts\python.exe model_audit.py
.\.venv\Scripts\python.exe quality_check.py
.\.venv\Scripts\python.exe soak_report.py
~~~

The following section records the earlier baseline. / A seção seguinte registra a linha de base anterior.


## Reprodução / Reproduction

Windows, Python 3.12.4. Feche o aplicativo antes de reservar a porta de teste. Close the app before reserving the test port.

~~~powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest -v test_router
.\.venv\Scripts\python.exe stability.py --regression
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m pip_audit --local -f json -o docs/reports/audit-deps.json
~~~

## Português brasileiro

- 12 testes aprovados na fase anterior. Os avisos de configuração e erros de supervisor simulam falhas deliberadas. Starlette emitiu aviso de depreciação do TestClient com httpx. O arquivo do Continue e o YAML gerado passaram pelo schema local 2.0.0. O merge foi testado em arquivo temporário.
- Regressão Windows concluída com código zero. Cópia temporária do projeto, transporte HTTP de teste, Qt offscreen, supervisão e sockets reais. Queda e retorno da interface com mesmo ID da API, recuperação após término e suspensão do worker, parada manual, reinício, 12 requisições em até seis threads, desconexão SSE, configuração corrompida durante stream, saída sob streaming e porta liberada. A desconexão do cliente não prova cancelamento de cobrança remota.
- [Medição exploratória anterior](../../evidence/stability-40s.csv) de 40,31 s com seis processos incluindo os lançadores. RSS somado 200,37 → 200,78 MiB, CPU 0–1,50% de um núcleo, 23–29 threads, 811–827 handles, seis conexões e latência 1,58–15,83 ms. Handles terminaram 13 acima do início. Amostra histórica da regressão de 12,5 s com RSS 202,13 → 202,19 MiB e handles 835 → 842. A soma de RSS pode contar páginas compartilhadas. Amostras curtas não descartam vazamento.
- [Auditoria](../../docs/reports/audit-deps.json) sem vulnerabilidades conhecidas após atualização do pip da venv. pip check sem incompatibilidades. Não constitui prova de segurança. Nenhum POST de inferência real. O Continue foi atualizado apenas na fase seguinte.

## English

Originally, all 12 unit and integration tests passed. Warnings include intentional failures and the Starlette httpx TestClient deprecation. Installed Continue 2.0.0 and generated YAML passed schema checks. Only temporary files were merged. The Windows regression exited successfully using a temporary copy, simulated upstream, real child processes, sockets and offscreen Qt. It exercised UI loss and restart, worker failure and suspension, manual stop, 12 requests across six threads, SSE disconnect, corrupted configuration during streaming, shutdown and port release.

The exploratory 40.31-second sample measured six processes, 200.37–200.78 MiB aggregate RSS, 0–1.50% of one CPU core, 23–29 threads, 811–827 handles, six connections and 1.58–15.83 ms health latency. The final 12.5-second sample ended at 202.19 MiB and 842 handles. Shared pages may be counted twice. Handle growth requires longer observation. No known dependency vulnerabilities remained after upgrading pip. No live inference or financial or user Continue changes occurred.

## Durações em andamento / Durations in progress

Reprodução com portas separadas. Separate ports, simulated upstream, one CSV pair per run. Do not overlap another run of the same duration.

~~~powershell
.\.venv\Scripts\python.exe stability.py --minutes 30 --port 19030
.\.venv\Scripts\python.exe stability.py --minutes 120 --port 19120
.\.venv\Scripts\python.exe stability.py --minutes 480 --port 19480
.\.venv\Scripts\python.exe stability.py --minutes 1440 --port 20440
~~~
