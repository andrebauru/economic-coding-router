# Arquitetura / Architecture

## Integração / Integration

IDs virtuais definem o perfil por requisição, sem gravar a seleção global. O alias economic-router usa a bandeja. OPENROUTER_API_KEY tem precedência sobre upstream.dpapi quando uma migração local autorizada existe. Alternativas diretas no Continue usam referências a segredos. Proteja também o .env local e backups históricos.

Virtual IDs select a per-request profile. The legacy alias uses the tray selection. OPENROUTER_API_KEY takes precedence over an optional local DPAPI migration. Direct emergency entries use Continue secret references. Protect local .env and historic backups.


## Português brasileiro

Iniciar.cmd → router.pyw (lançador) → resident.py → dois Jobs privados do Windows, um por componente filho. O supervisor mantém um bloqueio de arquivo por diretório de dados. Cada filho começa suspenso, entra no Job e é retomado. Fechar o Job elimina os descendentes, inclusive lançadores da venv. A janela não controla a vida da API. A falha do próprio supervisor encerra seus Jobs e exige nova abertura.

A interface consulta um named pipe autenticado com desafio e resposta e mensagens JSON limitadas. Uma thread de fundo evita bloquear o Qt. O supervisor consulta /health/live e verifica o identificador aleatório antes de usar o token administrativo em /internal. Os caminhos /v1 exigem um token diferente. Os endpoints de saúde são públicos em loopback e expõem estado, sem a chave. Tokens em disco usam [DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata). O usuário local e processos com sua identidade permanecem dentro da fronteira de confiança. O YAML contém o bearer local em texto simples. A chave upstream vem do ambiente. A interface filha não a recebe.

STOPPED → STARTING → RUNNING ou DEGRADED. Falhas locais levam a STOPPING e RECOVERING com intervalos de 2, 4 e 8 segundos. A quarta falha leva a ERROR. Após 120 segundos saudáveis o contador zera. Uma parada explícita cancela o reinício. O monitor de rede usa GET de modelos, chave e créditos. Um catálogo válido não prova que um modelo esteja disponível. ready descreve serviço HTTP local, inference_ready reflete condições conhecidas e available o último resultado observado.

Store usa FileLock, arquivos temporários no mesmo volume, fsync, os.replace e espelho válido. Recuperação no início segue atual → backup → padrão. Uma atualização inválida preserva o estado em memória. O snapshot é capturado por requisição. SQLite guarda hora, ID e custos por tentativa com resposta bem-sucedida. A conexão é encerrada por operação. Não há persistência de prompts.

Router.choose filtra autorização, perfil, parâmetros, modalidade e janela estimada. Afinidade por sessão ou hash da primeira mensagem de usuário dura 15 minutos, até 1.024 entradas. Critérios de desempate incluem notas, custo estimado e ID. O fallback ocorre antes de uma futura chamada. Nenhuma falha dispara novo POST. O filtro de provedor é enviado ao OpenRouter. Tokens são aproximados por caracteres, cache e raciocínio são cenários, não telemetria garantida. Sem dados suficientes a opção é desconhecida ou rejeitada.

## English

The launcher starts a file-locked supervisor. Two private [Windows Jobs](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects) contain suspended-then-resumed UI and API children. UI loss leaves the server running. Supervisor loss closes both Jobs and requires a fresh launch. A background UI worker uses authenticated named-pipe messages. The supervisor checks a per-start identifier and uses a distinct admin bearer. Loopback health endpoints are public. API clients use a separate token protected at rest by DPAPI but readable in Continue YAML. Same-user processes are trusted. The upstream key comes from the environment.

STOPPED → STARTING → RUNNING or DEGRADED. Local failure uses STOPPING and RECOVERING with 2/4/8-second backoff and ERROR after the fourth failure. Healthy operation for 120 seconds resets the counter. Stop cancels recovery. Metadata probes use GET only. Local readiness differs from inference readiness and last observed model availability.

File locks, same-volume atomic replacement and validated mirrors implement current → backup → default recovery. Invalid runtime updates preserve in-memory snapshots. SQLite stores timestamp, model, estimated and reported costs without prompts, closing each connection after use. Eligibility precedes 15-minute affinity, quality hints and estimated cost. Affinity uses a session identifier or first-user-message hash and is capped at 1,024 entries. Provider restrictions are forwarded. No inference replay occurs. Token counts, cache and reasoning charges are estimates.
