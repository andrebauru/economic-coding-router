[English](#english) · [日本語](docs/README.ja-JP.md) · [Português brasileiro](#portugues)

# Economic Coding Router

![Economic Coding Router](assets/icons/router.png)

[![Windows](https://img.shields.io/badge/Windows-Desktop-0078D4?logo=windows)](#english)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-local_API-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Qt](https://img.shields.io/badge/PySide6-System_Tray-41CD52?logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![Continue](https://img.shields.io/badge/Continue-OpenAI_compatible-5C46FF)](https://docs.continue.dev/reference)
[![OpenRouter](https://img.shields.io/badge/OpenRouter-routing-222222)](https://openrouter.ai/models)
[![Validation](https://img.shields.io/badge/status-preview-orange)](tests/reports/TEST_REPORT.md)

[![Tagged preview](https://img.shields.io/badge/tag-v0.1.0--preview.1-blue)](https://github.com/andrebauru/economic-coding-router/tree/v0.1.0-preview.1)
[![SQLite](https://img.shields.io/badge/SQLite-local%20history-003B57?logo=sqlite)](https://sqlite.org/)
[![Desktop languages](https://img.shields.io/badge/UI-en--US%20%7C%20ja--JP%20%7C%20pt--BR-526782)](docs/README.ja-JP.md)

<a id="english"></a>
## Recovering a rejected Continue request

Open **Connection Manager → View Last Request Error** or **Copy Sanitized Diagnostics**. A rejected request can appear alongside a healthy local service. HTTP 400 and 413 identify request rejection or size limits. HTTP 401 and 403 identify credential or access problems, 402 identifies payment rejection, 404 points to an unavailable model or endpoint, 429 indicates rate limiting, and 5xx or transport errors indicate upstream or connectivity problems. A request rejected before dispatch has confirmed zero inference cost. An upstream rejection without usage has unknown cost. The router never automatically replays it.

For context errors, start a fresh conversation or divide the work into smaller stages. For tool history errors, start a fresh conversation to clear incomplete tool calls. For unsupported options, check the selected routing profile and the requested capabilities. The router estimates context locally and searches models eligible under the existing profile and approvals. Provider catalog entries and token estimates can differ from actual endpoint behavior.

**Connection Manager** edits the local Continue 2.x YAML after preview and confirmation. [Connection Manager preview](docs/screenshots/en-US/connection-manager.png). Open Continue?s **Local Config** first to confirm the target, then select the managed model in Continue after applying. **Economic Coding Router** uses the authenticated loopback service. **OpenRouter Direct** adds the selected catalog model with `https://openrouter.ai/api/v1` and a Continue secret reference. Direct requests bypass router model selection, financial authorizations, project attribution, routing analytics and model restrictions. OpenRouter can charge for direct requests. Continue resolves the secret from its supported sources. The manager can reuse an existing OpenRouter secret reference or recognize the global `OPENROUTER_API_KEY` entry. The router credential stays protected by DPAPI. [Continue secret configuration](https://docs.continue.dev/faqs#managing-local-secrets-and-environment-variables)

Use **Create Backup** before changing the profile. **Restore Original Configuration** restores the earliest verified managed snapshot for that file. **Restore Previous Configuration** restores the snapshot before the latest managed change. A pre-existing `config.*.bak` can be reviewed explicitly as a legacy backup. Its provenance must be verified by the user. If the file changed since the last managed operation, review unrelated changes before confirming restoration. A DPAPI-protected, checksummed current copy is saved before each replacement. Hosted profiles, JSON migration and effective `config.ts` overrides require review in Continue.

## Rules, storage and system health

**Rules Manager** compares ten bundled rules with managed copies, lists topic overlaps and updates installed managed rules after saving backups. Enable and disable control file discovery. The global Continue 2.0.0 sync preserved five existing rules and added Token Economy, Security, Internationalization, GitHub Publishing and Storage and Artifact Management. Reload Continue or start a new chat to refresh its rule context.

[Storage Manager screenshot](docs/screenshots/en-US/storage-manager.png) · [System Health screenshot](docs/screenshots/en-US/system-health.png)

**Storage Manager** inventories logs, metrics, archives, cache, temporary files and backups. Preview affected files and bytes before clearing expired managed files. Restore verified archives to a separate folder. Each log stream defaults to a 5 MiB active file and three uncompressed rotations before gzip archival. Detailed health samples are retained for seven days with daily summaries of older samples. Archive and abandoned-write thresholds default to 30 days and 24 hours. Automatic deletion is off by default. The controls set retention and sampling intervals without applying retention to SQLite or historical test evidence.

Closed stability runs belong in `tests/reports/stability/`. Active aggregate and process CSVs use `storage/metrics/stability/` and `storage/metrics/processes/`. Regular dashboard updates generate no CSVs.

**System Health** shows the supervisor, API, active process count, uptime, last successful API check and router process-tree CPU and RAM. CPU is relative to one core. RAM is summed RSS and can count shared pages more than once. Idle Mode lowers UI and metrics refresh rates. Default health samples are 30 seconds with the dashboard open and 300 seconds with it hidden. Essential API recovery keeps running.

Workspace warnings require an authenticated client to explicitly supply a resolvable local path using `X-ECR-Workspace`. Standard Continue integrations may provide no workspace header. The router can flag structured, absolute local paths in tool arguments. It leaves legitimate external operations to client approval, leaves commands and JSON unchanged, and cannot enforce filesystem isolation. Use the client tool execution layer for enforcement.


## English

Economic Coding Router is a Windows tray application that connects Continue in VS Code to OpenRouter through a local FastAPI endpoint. Keep one address in your editor and choose a routing policy for coding, creative work, reasoning or review. The Python router classifies tasks locally without a second AI request.

**Status: under validation.** The app uses a real upstream when configured. The included tests use simulated inference. Continuous operation and model quality still need longer and end-to-end checks. [Evidence and limitations](tests/reports/TEST_REPORT.md).

### Desktop preview

Screenshots show the actual PySide6 interface with a demonstration project and temporary data.

![Economic Coding Router dashboard](docs/screenshots/en-US/dashboard.png)

[Usage & Analytics](docs/screenshots/en-US/usage-analytics.png) · [Model Intelligence](docs/screenshots/en-US/model-intelligence.png) · [Project Usage](docs/screenshots/en-US/project-usage.png) · [History](docs/screenshots/en-US/history.png) · [Rules Manager](docs/screenshots/en-US/rules-manager.png) · [Language selector](docs/screenshots/en-US/language-selector.png) · [OpenRouter credential](docs/screenshots/en-US/openrouter-credential.png) · [Continue integration confirmation](docs/screenshots/en-US/continue-integration.png)

### Install and launch

Use Windows with an interactive desktop, Git, Python 3.12 and the Continue extension for VS Code. Run these commands in PowerShell.

~~~powershell
git clone https://github.com/andrebauru/economic-coding-router.git
cd economic-coding-router
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

1. Keep port 8000 free and run **Iniciar.cmd**. The router address is `http://127.0.0.1:8000/v1`.
2. Open **OpenRouter credential…** and enter your key. The app verifies it using a metadata GET and stores it with Windows DPAPI. Restart the server to activate it. An existing `OPENROUTER_API_KEY` environment setting takes precedence.
3. Select **Apply to Continue…** to confirm a merge into `~/.continue/config.yaml` with a backup. **Copy Continue YAML** copies a standalone configuration. Continue uses a local bearer token, which authorizes requests that can incur charges.
4. Reload Continue, select the local configuration and choose **Economic Router · AUTO ECONOMIC**. Its model ID is economic-coder. Existing direct providers remain separate manual alternatives. Check the selected model before sending a request.
5. Check metadata without inference using the command below. The ready endpoint describes the local service. Check inference_ready, valid, connected and issue as well. Model availability may remain unknown.

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/health
~~~

### Profiles and cost

|Continue ID|Policy|Use|
|---|---|---|
|economic-coder|AUTO ECONOMIC|Detect coding, design, reasoning and security review tasks|
|auto-coding|AUTO CODING|Prefer technical ratings|
|auto-creative|AUTO CREATIVE|Prefer visual ratings for UI and landing pages|
|auto-reasoning|AUTO REASONING|Favor reasoning support|
|auto-security|AUTO SECURITY|Review tasks with tool support|
|auto-free|AUTO FREE|Exclude positive catalog prices|
|premium-manual|PREMIUM MANUAL|Require explicit premium approval and a fixed ID|
|custom|CUSTOM|Use an approved fixed model|

The legacy economic-router alias follows the active tray profile. Explicit virtual IDs override it per request. The local catalog refreshes about every six hours and includes OpenRouter's published Artificial Analysis and Design Arena scores where available. Routing combines compatibility, context, prices, reviewed quality, and recent SQLite delivery, speed and cost. Unknown outcomes and delivery signals carry no verified code quality. If evidence is sparse, compatible free models take priority.

Use **Authorize / rate selected model** to block or authorize a specific ID and record technical and visual ratings. **Economic and equivalents (charges possible)** explicitly extends approval to current and future compatible models whose advertised rates fit the selected reference at approval time. The API checks eligible provider rates before dispatch. Choosing a different authorization for that reference removes its scope. Existing ID approvals and separate premium approval retain their original meaning. The refresh uses [OpenRouter model metadata](https://openrouter.ai/docs/guides/overview/models) through GET requests.

The router checks compatibility, session affinity, ratings and estimated cost. No daily or monthly cap is enforced. Prices can change. Check **Account usage** for account totals and local estimates versus reported costs. Incomplete streams can still be billable. The app never automatically replays an inference. Compare total spend including corrections per completed task using the [quality protocol](docs/reports/QUALITY.md).

### Desktop and troubleshooting

- Close or minimize to hide. Click the tray icon to restore. Right-click for profiles, notifications and service controls. **Quit application and server** ends the managed processes. Closing VS Code does not stop the server.
- Green means local service and upstream metadata checks succeeded. Yellow indicates a transition, degraded state or uncertainty. Red indicates a critical error. Gray means stopped. A successful catalog lookup alone does not verify a model.
- Optional startup uses the current user's Windows Run key. Disable before moving the folder. Manual stop cancels automatic recovery for the session. Retry delays are 2, 4 and 8 seconds.
- Inspect router.log and server.log under %LOCALAPPDATA%\EconomicCodingRouter. The same directory holds settings.json, models.json, usage.db, .bak mirrors, .corrupt diagnostics and DPAPI secrets. Protect local data. grace sets shutdown seconds (1–120), providers limits allowed providers, and notices controls notification categories.
- Chat, Edit and Apply use chat completions. Agent needs compatible tools. Experimental autocomplete uses /v1/completions with AUTO FREE. Duplicate the YAML block under a new name, use roles [autocomplete] and useLegacyCompletionsEndpoint true. This adapter accepts a text prompt and optional suffix without native FIM. Actual extension behavior needs verification.

### Usage, model evidence and projects

Open **Usage, models and projects** for Analytics, Model Intelligence, Project Usage and History. Apply filters to refresh a local snapshot. Date ranges use Windows local time and include the last selected day. The date is when usage was recorded. The graphs show up to ten recorded dates or ten models. History displays the latest 500 matching rows. Copy and export use the full loaded filter result. CSV, JSON and Markdown are generated locally, with the application-data `exports` folder offered as the default save location.

- **Usage and costs.** The router keeps the original SQLite records and backs up an existing ledger before extending it. Token totals use the provider total when reported, or input plus output when both are known. Cache and reasoning tokens are subsets. Unknown values are shown separately from zero. Confirmed USD is provider-reported usage, reconciled locally by generation ID when available. Estimates cover route pricing and can overlap confirmed totals. The report also shows estimate-only amounts and counts requests with neither amount. Availability, rate class and cost can differ between the catalog and a particular response. Account balance appears when the existing OpenRouter credentials can read it.
- **Model evidence.** Compare catalog candidates and models in the filtered ledger. Catalog availability describes candidacy and can differ from actual provider availability or authorization. Public scores are attributed to their reported source, and missing benchmark dates are shown as unknown. Verified task outcomes come from existing reviewed evidence, separately from HTTP delivery. Cost per completed task requires known reviewed costs. Sparse and missing evidence stay visible. Model intelligence does not send new inference requests.
- **Project binding.** Start a project and copy its generated ID. Configure a **dedicated** Continue profile or another isolated authenticated client to send this value as `x-session-id`. In Continue 2.0.0, set `requestOptions.headers` on the model in the dedicated profile. Use a separate ID for each project that can run concurrently. Back up the Continue configuration before editing. Projects can be paused, resumed or ended. Attribution is captured at dispatch. The router stores a fingerprint of a valid client session ID, plus the manual project ID if it matches an active project. Shared clients with no reliable binding appear under **Unassigned**. Wall-clock session duration and accumulated time waiting for upstream responses are separate. Older records may have no project or inference duration. Exports omit credentials, prompts and source code.

~~~yaml
requestOptions:
  headers:
    x-session-id: REPLACE_WITH_COPIED_PROJECT_ID
~~~

### Continue rules and private author profile

Open **Continue rules** to preview the ten bundled rules. On the verified Continue 2.0.0 installation the manager uses the current home and `.continue/rules`, or the supported layout under `CONTINUE_GLOBAL_DIR`. Confirm installation, updates and removals in the dialog. Existing custom files are protected. Managed replacements are backed up under application data, and modified managed files prompt for confirmation. You can import or export Markdown for a bundle slot, restore a backup or restore the bundled default. Enable and disable add or remove a managed file from discovery. Reload the Continue profile or editor if files are still cached.

Continue applies rules according to the selected profile, mode and context. The design rule uses frontend file globs and the GitHub rule is available to Agent on demand. Rule text in context may consume input tokens. The router does not add a second copy. Unsupported extension versions or directory layouts provide preview and export. [Continue rules documentation](https://docs.continue.dev/customize/deep-dives/rules)

Open **Author profile** to save private author, contact, documentation language, visibility and license preferences. Fields start blank and are stored in application data. Preview and explicitly export README sections. To apply a license, review the text and choose the Git repository root. Standard terms come from the SPDX license list. For other terms, supply approved text. The dialog can add a README license section and badge, preserves existing contributor text, and backs up reviewed files before changes. Git inspection shows the local branch and sanitized destination. Publication requires separate authorization.

### Language, architecture and tests

Choose **Language** to switch the dashboard and tray immediately. Reopened dialogs use the new language. The first launch uses a supported Windows locale and falls back to English. The app saves your choice in local settings. Diagnostic text, rule bodies and some export fields retain their source language.

The native PySide6 UI, supervisor and FastAPI worker run in separate processes with authenticated IPC. SQLite stores usage history locally. Top-level Python modules and launchers are kept together for Windows startup and existing tools. Translation catalogs live in `resources/i18n/`, Continue templates in `rules/`, and documentation and validation in `docs/` and `tests/reports/`.

[Architecture](docs/ARCHITECTURE.md) · [Changelog](docs/CHANGELOG.md) · [Test commands and evidence](tests/reports/TEST_REPORT.md)

### License and author

This checkout has no top-level license file. A license selection is pending.

**Developed by André Silva**
Software Engineer | Automation · Backend Development · Custom Software Solutions · AI Integration
FinanceSelf Japan

[Website](https://financeself.jp) · [GitHub](https://github.com/andrebauru) · [LinkedIn](https://www.linkedin.com/in/andretscjp/) · [Contact](mailto:hello@financeself.jp)

<a id="portugues"></a>
## Português brasileiro

[English](#english) · [日本語](docs/README.ja-JP.md) · Português brasileiro

Use **Idioma** para alternar entre inglês, japonês e português brasileiro. A preferência é salva localmente. Para cadastrar a chave com DPAPI, use **Credencial do OpenRouter…**.

O Economic Coding Router conecta o Continue do VS Code ao OpenRouter por uma API local no Windows. Você pode escolher perfis para programação, design, raciocínio e revisão. A classificação roda em Python, sem chamada extra de IA. O supervisor mantém o servidor ativo mesmo se a interface fechar ou falhar.

**Em homologação.** Os testes usam inferências simuladas. A estabilidade prolongada e a qualidade dos modelos ainda exigem validação. Consulte os [resultados e limitações](tests/reports/TEST_REPORT.md).

### Instalação e primeiro uso

Use Windows com sessão gráfica, Git, Python 3.12 e a extensão Continue no VS Code. Execute no PowerShell.

~~~powershell
git clone https://github.com/andrebauru/economic-coding-router.git
cd economic-coding-router
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

1. Crie uma [chave OpenRouter](https://openrouter.ai/settings/keys). Configure OPENROUTER_API_KEY nas **variáveis de ambiente do usuário** no Windows. Abra uma nova sessão para carregar a variável. Não coloque a chave no código nem no YAML.
2. Abra **Iniciar.cmd** e aguarde o catálogo. Mantenha a porta 8000 livre. A API fica em http://127.0.0.1:8000/v1.
3. Clique em **Aplicar no Continue** e confirme a integração com backup de ~/.continue/config.yaml. Para um arquivo independente, use **Copiar YAML do Continue**. Proteja a área de transferência e os backups. A credencial local permite gerar solicitações com custo.
4. Recarregue o Continue e selecione a configuração local e **Economic Router · AUTO ECONOMIC**. O ID é economic-coder. As alternativas diretas existentes continuam disponíveis por escolha manual. Confira o modelo selecionado antes de enviar.
5. Verifique o estado sem gerar inferência. ready indica o serviço local. Confira também inference_ready, valid, connected e issue. A disponibilidade do modelo pode continuar desconhecida.

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/health
~~~

### Perfis e custos

|ID no Continue|Perfil|Uso|
|---|---|---|
|economic-coder|AUTO ECONOMIC|Reconhecer programação, design, raciocínio e segurança|
|auto-coding|AUTO CODING|Priorizar notas técnicas|
|auto-creative|AUTO CREATIVE|Priorizar notas visuais para interfaces e landing pages|
|auto-reasoning|AUTO REASONING|Favorecer suporte a raciocínio|
|auto-security|AUTO SECURITY|Revisão com suporte a ferramentas|
|auto-free|AUTO FREE|Excluir preços positivos no catálogo|
|premium-manual|PREMIUM MANUAL|Exigir autorização premium e ID fixo|
|custom|CUSTOM|Usar modelo fixo aprovado|

O alias anterior economic-router segue a bandeja. Cada ID virtual escolhe o perfil por requisição. O catálogo local é atualizado aproximadamente a cada seis horas e inclui os índices do Artificial Analysis e do Design Arena publicados pelo OpenRouter quando disponíveis. A seleção combina compatibilidade, contexto, preço, qualidade revisada e histórico recente de entrega, tempo e cobrança no SQLite. Resultados desconhecidos e sinais de entrega ficam separados da qualidade verificada do código. Com pouca evidência, modelos gratuitos compatíveis têm prioridade.

Use **Autorizar / avaliar modelo selecionado** para bloquear ou aprovar um ID e registrar notas técnica e visual. **Econômico e equivalentes (pode cobrar)** estende explicitamente a aprovação a modelos atuais e futuros compatíveis dentro das tarifas anunciadas pela referência no momento da aprovação. A API verifica as tarifas dos provedores elegíveis antes do envio. Escolher outra autorização para a referência remove seu escopo. As aprovações existentes por ID e as permissões premium conservam seu significado. A atualização consulta [metadados de modelos do OpenRouter](https://openrouter.ai/docs/guides/overview/models) por GET.

O roteador considera compatibilidade, afinidade, notas e custo estimado. Não há limite obrigatório diário ou mensal. Preços podem mudar. Em **Consumo de créditos**, compare o total da conta com estimativas e custos informados localmente. Uma resposta interrompida pode ter sido cobrada. O aplicativo não repete inferências automaticamente. Compare o custo total com correções por tarefa concluída usando o [protocolo de qualidade](docs/reports/QUALITY.md).

### Operação e diagnóstico

- Fechar ou minimizar oculta a janela. Clique no ícone para restaurar e use o botão direito para controlar perfis, avisos e servidor. **Sair completamente** encerra os processos gerenciados. Fechar o VS Code não interrompe a API.
- Verde indica serviço local e metadados upstream verificados. Amarelo indica transição, estado parcial ou desconhecido. Vermelho indica falha crítica e cinza indica parada. Acesso ao catálogo não garante disponibilidade de um modelo.
- A inicialização opcional usa o registro do usuário atual. Desative antes de mover a pasta. A parada manual cancela a recuperação durante a sessão. As tentativas ocorrem após 2, 4 e 8 segundos.
- Consulte router.log e server.log em %LOCALAPPDATA%\EconomicCodingRouter. Proteja settings.json, models.json, usage.db, cópias .bak, diagnósticos .corrupt e segredos DPAPI. O campo grace define o encerramento em segundos (1–120), providers restringe provedores e notices ajusta avisos.
- Chat, Edit e Apply usam chat completions. Agent exige ferramentas compatíveis. O autocomplete experimental usa /v1/completions e AUTO FREE. Para testar, duplique o bloco YAML com outro nome, roles [autocomplete] e useLegacyCompletionsEndpoint true. Aceita prompt e sufixo opcional sem FIM nativo. Falta confirmação no editor real.

### Uso, modelos e projetos

Abra **Uso, modelos e projetos** e aplique os filtros para atualizar o relatório local. As datas usam o horário do Windows e incluem o último dia selecionado. Os gráficos mostram até dez datas registradas ou dez modelos. O histórico exibe as últimas 500 linhas, e a cópia e a exportação em CSV, JSON e Markdown usam todo o conjunto filtrado. Por padrão, os arquivos são sugeridos na pasta `exports` dos dados do aplicativo.

- **Uso e custos.** O SQLite preserva os registros antigos e faz backup antes da migração. Tokens de cache e raciocínio são subconjuntos. Valores ausentes ficam separados de zero. O custo confirmado vem do uso reportado pelo provedor e é reconciliado por geração quando o ID existe. As estimativas podem se sobrepor aos valores confirmados. O relatório também mostra valores apenas estimados e a quantidade de solicitações sem nenhum valor. O saldo aparece quando a credencial tem acesso.
- **Modelos.** A lista usa candidatos do catálogo e modelos registrados no recorte selecionado. Indica preço, contexto, ferramentas, modalidades, observações locais e evidências públicas disponíveis. Entrega HTTP e sucesso de tarefa verificado são métricas diferentes. O custo por tarefa concluída depende de evidência revisada com custos conhecidos.
- **Projetos.** Inicie uma sessão e configure um perfil dedicado do Continue para enviar seu ID em `requestOptions.headers.x-session-id`. Faça backup antes de editar a configuração. Use IDs distintos em projetos simultâneos. Sem vínculo válido, o tráfego permanece sem projeto. Pause, retome ou encerre na interface. O relatório separa tempo corrido do tempo acumulado de espera pelas respostas. Os arquivos exportados excluem credenciais, prompts e código-fonte.

### Regras do Continue e perfil de autoria

Abra **Regras do Continue** para visualizar, instalar, editar, ativar, desativar, importar, exportar e restaurar as oito regras. O gerenciador verifica a instalação 2.0.0 e a pasta `.continue/rules`, confirma mudanças e protege regras personalizadas. Backups de regras gerenciadas ficam nos dados do aplicativo. Recarregue o Continue se precisar atualizar a descoberta. A regra de design usa arquivos em contexto. A regra de publicação no GitHub é disponibilizada sob demanda no Agent. Regras incluídas no contexto podem consumir tokens de entrada. [Documentação de regras do Continue](https://docs.continue.dev/customize/deep-dives/rules)

Use **Perfil de autoria** para editar e salvar preferências privadas e gerar uma prévia de assinatura, licença e selo do README. A aplicação de uma licença exige revisão, escolha do repositório e confirmação. Uma seção existente do README deve ser preservada e revisada antes de uma troca. A inspeção Git mostra branch e destino. Enviar mudanças exige autorização separada.

## Documentation · Documentação

[Architecture / Arquitetura](docs/ARCHITECTURE.md) · [Models / Modelos](docs/reports/MODEL_AUDIT.md) · [Audit / Auditoria](docs/reports/AUDIT_REPORT.md) · [Tests / Testes](tests/reports/TEST_REPORT.md) · [Changes / Alterações](docs/CHANGELOG.md)

**Website:** [https://financeself.jp](https://financeself.jp)

**Contact · Contato:** [hello@financeself.jp](mailto:hello@financeself.jp)
