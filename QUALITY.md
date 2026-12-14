# Protocolo de qualidade / Quality protocol

Comparar A, B e C de [MODEL_AUDIT.md](MODEL_AUDIT.md) somente após autorização aplicável. Sem resultados reais nesta versão. Use tarefas idênticas, versões fixas, três execuções independentes por candidato e ordem cega para avaliação. Não forneça código proprietário nem segredos. Interrompa ao atingir os critérios ou depois de três correções. Registre falhas mesmo com custo zero.

Compare A, B and C from the model audit under applicable authorization. No live model scores are reported. Keep the same prompts, versions and acceptance checks. Run three independent trials per candidate. Blind the review order. Use only synthetic inputs. Stop on success or after three fixes and retain failed runs.

|Tarefa / Task|Contrato de aceitação / Acceptance|
|---|---|
|Geral / General|Ordenar registros com empate estável, vazio e duplicatas / stable sorting, empty and duplicate inputs|
|Python|Agregar centavos por mês sem arredondamento, testar dezembro / sum integer cents by month including December|
|Rust|Refatorar parser UTF-8 sem panic, incluir testes de erro / refactor UTF-8 parser without panic and include error tests|
|PHP / Laravel|API de tarefas com validação, paginação e testes 201/422 / validated, paginated task API with status tests|
|JS / TS|Busca com debounce e cancelamento de resultado antigo / debounced search discarding stale responses|
|React|Menu responsivo acessível por teclado, foco restaurado / keyboard responsive menu with focus return|
|Design|Página PHP original para uma cafeteria fictícia, hero, menu, CTA e movimento reduzido / original fictional café page with menu, CTA and reduced motion|
|Raciocínio / Reasoning|Comparar duas filas de trabalho e justificar o tratamento de duplicatas / compare two queue designs and explain deduplication|
|Segurança / Security|Revisar logs sintéticos, remover dados pessoais e testar redação / redact personal data from synthetic logs with tests|

Avaliar cada dimensão de 0 a 4 com evidência. Zero significa falha e quatro significa atendimento integral. Dimensões gerais incluem legibilidade, correção funcional, segurança, criatividade, qualidade visual, responsividade e acessibilidade. Para design, pontuar também originalidade, tipografia, hierarquia, paleta, animações, mobile e desempenho. Marcar N/A quando não couber. Falhas de segurança ou função impedem aprovação mesmo com boa média.

Score each dimension from 0 (failed) to 4 (fully met), citing evidence or N/A. Review readability, functionality, safety, creativity, visuals, responsiveness and accessibility. Also assess originality, typography, hierarchy, palette, motion, mobile and performance for design. Safety and functionality are hard gates.

~~~powershell
.\.venv\Scripts\python.exe quality_check.py
.\.venv\Scripts\python.exe quality_check.py reviewed.html --output quality-results/model-a
~~~

Use somente HTML autocontido revisado, exportado de uma renderização segura. O primeiro comando exercita uma fixture, não uma resposta de IA. Playwright usa Edge offline, captura telas em 360/768/1440 px e verifica overflow, título, idioma, heading, alt, viewport, foco inicial e erros JS. Confira manualmente contraste, leitores de tela, navegação completa, originalidade e fluidez. O tempo local não é uma medição de produção.

Use reviewed self-contained HTML exports only. The first command exercises a fixture. Offline Edge screenshots and DOM checks are smoke tests. Manually check contrast, screen readers, navigation, motion and originality. Local timings are not production measurements.

**Registro / Ledger** — trial, task, model ID, version, prompt revision, attempt, input tokens, output tokens, cache, reasoning, actual USD, estimated USD, minutes, tests, rubric, corrections, accepted. Sum confirmed charges across all attempts and corrections. Divide all spend, including failed runs, by accepted tasks for each candidate. Report success rate and median time separately. Missing charges remain unknown. Do not rank by token price alone. / Some cobranças de todas as tentativas e divida o gasto, incluindo falhas, pelas tarefas aprovadas. Informe taxa de sucesso e tempo mediano separadamente. Nunca trate custo desconhecido como zero.
