# Protocolo de qualidade / Quality protocol

## Comparação atual / Current comparison · 2026-12-15 JST

**35 de 56 tarefas passaram.** Seis correções recuperaram quatro tarefas. As cobranças informadas em 61 respostas somaram **US$ 0,076950698**, com 7.712 tokens de entrada e 91.322 de saída. O tempo da tabela soma a duração das chamadas por modelo, incluindo rejeições. USD/OK divide o custo conhecido, inclusive de falhas e correções, pelo número de tarefas aprovadas. / **35 of 56 tasks passed.** Six repairs recovered four tasks. The 61 metered responses cost **USD 0.076950698**, with 7,712 input and 91,322 output tokens. The table sums request times by model, including rejections. USD/OK divides known spend, including failed attempts and repairs, by passed tasks.

- **DeepSeek e Gemini passaram em 7/8.** DeepSeek custou US$ 0,000606 por sucesso e Gemini US$ 0,003106. Gemini respondeu em 22,39 s somados e DeepSeek em 102,30 s. Gemini passou em Kumo e DeepSeek em Maré Azul. / **DeepSeek and Gemini passed 7/8.** DeepSeek was cheaper per success and Gemini was faster in summed request time. They passed different design briefs.
- **MiniMax e Nemotron passaram em 6/8.** MiniMax levou 75,78 s e custou US$ 0,000622 por sucesso. Nemotron levou 284,30 s e teve custo confirmado de zero. Ambos passaram nas seis tarefas técnicas. Flint passou apenas em JavaScript, apesar do custo zero. / **MiniMax and Nemotron passed the six technical tasks.** MiniMax cost USD 0.000622 per success and took 75.78 s, while zero-cost Nemotron took 284.30 s. Zero-cost Flint passed only JavaScript.
- **GLM passou em Rust e Maré Azul.** O festival do GLM custou US$ 0,000664, o menor valor entre as duas páginas aprovadas desse brief. Kimi passou em 6/8, com US$ 0,007305 por sucesso. Sua primeira revisão de segurança sugeriu registrar a query string bruta. A correção recomendou apenas metadados seguros e rotas normalizadas, e incluiu testes de supressão. / **GLM passed Rust and Maré Azul.** Its festival page was the cheaper of the two passing pages for that brief. Kimi passed 6/8. A repair replaced unsafe raw query logging advice with normalized routes and explicit omission tests.

Foram 40 rejeições HTTP 400 na configuração inicial e um HTTP 429 do Kimi para o festival na configuração revisada. Essas respostas vieram sem metadados de uso. A rodada revisada fixou endpoints por provedor e omitiu a solicitação de desligar raciocínio. Essa mudança conjunta impede atribuir os 400 a uma causa única. Dezenove respostas terminaram por limite de saída. / There were 40 HTTP 400 rejections in the initial configuration and one HTTP 429 for the Kimi festival request under the revised configuration, all with unknown usage. The revised run pinned provider endpoints and omitted the request to disable reasoning. The combined changes make it impossible to isolate the cause of the 400s. Nineteen responses hit the output limit.

O conjunto usa oito briefs sintéticos em todos os modelos, com no máximo uma correção orientada pelo teste por tarefa. Python usa valores monetários exatos, Rust usa fatias Unicode, PHP valida JSON, TypeScript e JavaScript testam ordenação e identificadores incomuns, e a revisão de segurança trata logs de requisições fictícias. Kumo e Maré Azul são páginas originais em PHP, HTML e CSS. / Each model receives the same eight synthetic briefs, with at most one test-driven correction per task. The two visual briefs cover a coffee roaster and a jazz festival. Security grading covers defensive recommendations on a synthetic logging snippet.

As páginas são renderizadas com PHP-Wasm e abertas em Playwright/Edge offline, em 360, 768 e 1.440 px. A verificação inclui menu, teclado, dimensões, animação e `prefers-reduced-motion`. O axe-core verifica regras WCAG 2 A/AA e 2.1 AA selecionadas. Casos de contraste inconclusivos precisam de revisão manual. Os tempos registram carregamento local, sem rede ou métricas de campo. / PHP-Wasm and offline Playwright/Edge render and capture three widths. Automation checks navigation, focus, layout, motion and selected axe rules. Inconclusive contrast findings require manual review. Load timings are local and contain no network or real-user timings.

Os arquivos `screens/report.json` registram os checks por largura e as regras que o axe-core 4.14.1 marcou como violação ou inconclusivas. O comparador reconhece a ferramenta opcional por `ECR_AXE_SCRIPT`. / Per-viewport reports capture browser checks and any violations or incomplete findings from axe-core 4.14.1. Set `ECR_AXE_SCRIPT` to the local axe script when reproducing the browser audit.

A nota visual de 0 a 20 soma originalidade, acabamento, tipografia e paleta, cada item de 0 a 5. Animação, responsividade, acessibilidade e tempo de carregamento aparecem nas medições por viewport. / The manual visual score sums originality, polish, typography and palette, each from 0 to 5. Per-viewport evidence records motion, responsiveness, accessibility and load time.

O ranking usa o maior entre a previsão corrigida pela taxa de sucesso suavizada e o custo observado por sucesso. No teste de 13 tarefas com um sucesso e custo observado de US$ 0,013 por tarefa concluída, a previsão anterior chegava a US$ 0,0737 ao aplicar a taxa uma segunda vez. A nova previsão permanece em US$ 0,013 nesse caso. / The ranking projects the larger of the estimate adjusted by the smoothed success rate and the observed cost per success. In the 13-task regression fixture with one success and an observed USD 0.013 per completion, the prior calculation yielded USD 0.0737 by adjusting twice. The new projection retains USD 0.013 for the same fixture.

O comparador guarda a configuração de teste e o uso. A reconciliação de cobranças consulta os metadados de cada geração por GET. A triagem de artefatos precisa preceder a execução local dos trechos gerados. / The comparison preserves request configuration and metered usage. Reconciliation reads generation metadata with GET requests. Generated snippets require review before local execution. [Runner](../../validation_run.py) · [Evaluator](../../validation_report.py) · [OpenRouter generation metadata](https://openrouter.ai/docs/api/api-reference/generations/get-generation)

[Resultados por modelo / Per-model results](../../evidence/validation-20261215/results.md) · [Uso / Usage](../../evidence/validation-20261215/usage.json) · [Notas visuais / Visual scores](../../evidence/validation-20261215/visual.json) · [Reconciliação / Reconciliation](../../evidence/validation-20261215/reconciliation.json)

Seis páginas renderizadas geraram 18 capturas completas. Três passaram no conjunto de verificações. As medições de carregamento local ficaram entre 98 e 419 ms. O teste de movimento reduzido suprimiu as animações em todas as capturas avaliadas. / Six rendered pages produced 18 full-page screenshots and three passed the checks. Local load measurements ranged from 98 to 419 ms. Reduced-motion mode suppressed animations on all evaluated pages.

|Página / Page|Amostra a 768 px / 768 px sample|Nota visual / Visual score|Validação / Outcome|
|---|---|---:|---|
|Kumo · DeepSeek|[Screenshot](../../evidence/validation-20261215/deepseek-landing-0/screens/768.png)|18/20|2 violações de contraste e correção truncada / two contrast violations and truncated repair|
|Kumo · Gemini|[Screenshot](../../evidence/validation-20261215/gemini-landing-r/screens/768.png)|15/20|Passou / passed|
|Maré Azul · DeepSeek|[Screenshot](../../evidence/validation-20261215/deepseek-festival-0/screens/768.png)|17/20|Passou / passed|
|Maré Azul · GLM|[Screenshot](../../evidence/validation-20261215/glm-festival-r/screens/768.png)|17/20|Passou / passed|
|Maré Azul · Gemini|[Screenshot](../../evidence/validation-20261215/gemini-festival-r/screens/768.png)|14/20|Foco sem indicador visível e 2 violações de contraste / no visible focus indicator and two contrast violations|
|Maré Azul · Gemini · correção / repair|[Screenshot](../../evidence/validation-20261215/gemini-festival-1/screens/768.png)|15/20|Foco visível, uma violação de contraste remanescente / visible focus, one remaining contrast violation|

O ranking recebe um resultado por tarefa e configuração revisada, incluindo custo e tempo da correção. As rejeições da configuração inicial permanecem no histórico de tentativas. A amostra de um brief por tarefa mede estes prompts em seus limites de saída. / The ranking receives one outcome per task under the usable request configuration, including any repair cost and time. The initial configuration rejections remain in the attempt history. One brief per task measures these prompts at the tested output limits.

## Série complementar / Supplemental series · 2026-12-14

[Galeria de 15 páginas / 15-page gallery](../../evidence/series/festival.png) · [Uso / Usage](../../evidence/series/extra.json)

|Model|JS|Festival|OK|USD|USD/OK|In|Out|Reason|Cache read/write|s|
|---|---|---|---|---|---|---|---|---|---|---|
|deepseek|3/3|2/3|5/6|0.003398834|0.0006798|657|7021|0|128/0|32.1|
|glm|0/3|0/3|0/6|-|-|0|0|0|0/0|0.3|
|kimi|2/3|2/3|4/6|0.019787500|0.0049469|690|7777|0|0/0|308.7|
|nemotron|3/3|1/3|4/6|0.000000000|0.0000000|750|8930|0|0/0|277.2|
|gemini|1/3|3/3|4/6|0.003697100|0.0009243|651|9080|0|0/0|42.5|
|minimax|3/3|3/3|6/6|0.006587130|0.0010979|1551|6490|0|0/0|50.8|

Três solicitações independentes por tarefa e modelo. Compactação de eventos em JavaScript ES2022 (1.536 tokens) e programação de festival de jazz em PHP (4.096). Foi pedido raciocínio desativado. O GLM retornou HTTP 400 nas seis chamadas. Não há informação de uso para elas. Contam como indisponibilidade na tabela, sem inferir deficiência técnica ou lançar custo zero. As 30 respostas com uso custaram US$ 0,033470564. O MiniMax passou em 6/6 nesta configuração. Não é possível isolar o efeito do raciocínio porque as tarefas e os limites também mudaram.

Three fresh requests per task and model. We requested disabled reasoning and changed the briefs and output caps. GLM's six HTTP 400 responses lack billing metadata. They are included in the attempt denominator but excluded from grading. MiniMax passed all six with these settings. Do not attribute the difference to one factor. HTTP 200 usage matched endpoint rates including 128 cached input tokens.

JS executado com Node, entrada congelada, ids vazios, __proto__, empates e ordem de inserção. O Gemini gerou eventos inexistentes para a entrada vazia na primeira execução. Kimi perdeu um empate na terceira. Foram 12 aprovações em JS e 11 em design, sem correções. JavaScript is evaluated separately from TypeScript. Tests cover immutability, empty input, unusual identifiers, ties and ordering.

Playwright avaliou três larguras em cada uma das 15 páginas geradas. Os arquivos ficam em `evidence/series/<modelo>-<índice>-festival/` (índices de 0 a 2). A primeira página DeepSeek transbordou nas três larguras, a segunda Kimi exibiu texto CSS e duas páginas Nemotron falharam no menu. O teste de renderização aceita funções auxiliares de formatação em PHP. Não verifica limite de palavras, contraste WCAG, qualidade dos textos ou originalidade automaticamente.

Visual review of [DeepSeek 3](../../evidence/series/deepseek-2-festival/1440.png), [MiniMax 1](../../evidence/series/minimax-0-festival/1440.png) and [Kimi 3](../../evidence/series/kimi-2-festival/1440.png) found distinctive poster typography, clear palettes and structured spacing. Gemini passed layout checks but the first CTA has weak visual contrast. [Kimi 2](../../evidence/series/kimi-1-festival/1440.png) showed oversized CSS text. Automated checks cannot establish professional quality. Fictional schedule data was never published.

A classificação agrega as duas amostras de landing pages ao piloto, até sete observações por modelo. As tabelas separam os experimentos. The router combines both landing briefs with the pilot, at most seven outcomes per model. All confidence labels remain low.



## Três rodadas / Three rounds · 2026-12-14

[Uso por tentativa / Per-attempt usage](../../evidence/series/usage.json) · [Preços / Rates](MODEL_AUDIT.md) · [Resultados / Results](../../evidence/series/results.md)

|Model|Py|Rust|PHP|TS|Web|Sec|OK|USD|USD/OK|In|Out|Reason|Cache read/write|s|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|deepseek|0/3|2/3|1/3|3/3|0/3|0/3|6/18|0.005939176|0.0009899|2100|12210|11451|832/0|65.5|
|glm|3/3|3/3|3/3|3/3|1/3|3/3|16/18|0.000686214|0.0000429|1728|7665|969|0/0|84.6|
|kimi|3/3|3/3|3/3|3/3|0/3|2/3|14/18|0.114638000|0.0081884|1731|45509|37794|0/0|1848.7|
|nemotron|1/3|2/3|0/3|3/3|1/3|3/3|10/18|0.000000000|0.0000000|1914|12081|6862|0/0|378.6|
|gemini|0/3|1/3|0/3|3/3|0/3|3/3|7/18|0.005439900|0.0007771|1623|13194|6778|0/0|89.8|
|minimax|0/3|0/3|0/3|0/3|0/3|0/3|0/18|0.014312250|-|4527|13824|13105|0/0|74.6|

US$ 0,1410155403 em 108 chamadas diretas ao OpenRouter, todas HTTP 200. 53 aprovadas, 53 truncadas e duas falhas de contrato. A coluna Reason é parte de Out. Tempo em segundos acumulado. Sem correções ou repetição de chamadas interrompidas. Cada tarefa foi enviada três vezes, em sessões independentes com o mesmo enunciado sintético, sem histórico. A ordem foi fixa. O cache do provedor pode ser compartilhado. Os números do piloto abaixo não entram nesta tabela.

108 stateless direct calls, 53 passes, 53 length stops and two contract failures. Each cell shows accepted/attempted. Reasoning is included in output. Time sums request seconds. Three independent requests per case, fixed order, no repairs. Prompts in benchmark.TASKS, provider filters and limits in trials.py. This measures performance under requested output caps, not intrinsic model quality. Identical tasks and shared provider cache limit statistical independence.

Código recebeu até 512 tokens, segurança 768, landing page 1.792. Os provedores diferiram no tratamento de raciocínio. MiniMax truncou todas as respostas, e o Kimi excedeu limites solicitados. GLM obteve 16/18 e menor custo por aprovação entre os pagos. Nemotron entregou 10/18 gratuitamente. TS foi executado como JS. Não houve ensaio independente de JavaScript. Nenhum resultado define preferência fixa.

The same acceptance fixtures ran locally after source review. Defensive logging required structured JSON and explicit checks for credentials, cookies and personal data. The first Kimi answer lacked a specific personal data test. For web tasks the evaluator required a PHP menu, inline animation, reduced motion, local assets, no JS errors and passing browser checks at 360, 768 and 1440 px. No aesthetic score was inferred from truncated output.

### Playwright

- [GLM 1](../../evidence/series/glm-0-landing/report.json) falhou em limites visíveis e navegação a 360 px. Mobile bounds and navigation failed.
- [GLM 3](../../evidence/series/glm-2-landing/360.png) e [Nemotron 1](../../evidence/series/nemotron-0-landing/360.png) passaram nas três larguras. Both passed across all widths. PNGs and load measurements are stored together.
- As outras 15 páginas truncaram. The remaining 15 pages stopped at length. Scores do not certify accessibility or perceived originality.

### Classificação / Ranking

O roteador lê o piloto e as novas observações a cada 60 s sob demanda. Mede aprovação, disponibilidade HTTP, correções por tarefa, latência e custo acumulado por sucesso. A qualidade objetiva padrão é a aceitação do contrato, complementada pelas notas técnicas e visuais manuais. O peso da evidência é n/(n+8). O custo projetado usa o maior valor entre custo observado por sucesso e estimativa com correções, ajustado pela taxa suavizada. O custo tem mais peso em operações simples. A afinidade e os filtros de compatibilidade, bloqueio e autorização continuam valendo.

Evidence refreshes on demand. Scores combine observed performance, manual technical or visual ratings and capability checks. Session continuity takes precedence among eligible models. The cost penalty is strongest on simple tasks. The confidence label describes sample volume only, low below 10, medium below 30, higher thereafter. Before the supplemental series the pilot and three trials yielded at most four observations per category, with different limits. No automatic grading of private requests. JavaScript, TypeScript, PHP and Laravel remain separate. Architecture, complex coding and reasoning use separate evidence keys.



<a id="pilot"></a>
## Piloto local / Local pilot · 2026-12-14

Respostas reais já existentes em `quality-results/comparison`, obtidas diretamente do OpenRouter. Reexecutei os avaliadores após revisar os trechos completos. Uma tarefa por coluna, até uma correção. Valores em segundos somam as chamadas, sem avaliação local. ✓ passou, × falhou, * houve correção, – sem dado. A coluna OK mede aceitação final. O custo por sucesso inclui tentativas malsucedidas.

Existing direct OpenRouter responses, locally rechecked. One case per column, at most one repair (*). ✓ accepted, × failed, – unavailable. Seconds sum request elapsed times. OK is final acceptance. USD/OK divides reported spend including failures by accepted cases. This pilot lacks blind repetitions and does not establish a general ranking.

|Model|USD/M in · out|Py|Rust|PHP|TS→JS|Web|Sec|Tokens in/out|USD¹|s|Fix|OK|USD¹/OK|
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
|deepseek/deepseek-v4.1-flash|0.05/0.48|✓|✓|✓|✓|✓*|✓|881/6943|0.00337669|30.716|1|6/6 (100%)|0.0005628|
|moonshotai/kimi-k2.5|0.5/2.5|✓|✓|✓|✓|✓|✓|583/14159|0.0356890|577.466|0|6/6 (100%)|0.0059482|
|nvidia/nemotron-3-ultra-550b-a55b:free|0/0|✓|✓|✓|✓|×*|✓|829/5636|0|132.989|1|5/6 (83%)|0.0000000|
|z-ai/glm-5.3-flash|0.074/0.24|✓|✓|✓|✓|×*|✓|582/2929|0.0002594327|28.897|1|5/6 (83%)|0.0000519|
|google/gemini-2.5-flash-lite|0.1/0.4|×*|✓|✓|✓*|×*|✓*|1032/5842|0.0024400|42.911|4|4/6 (67%)|0.0006100|
|minimax/minimax-m3|0.3/1.2|×*|✓|✓*|✓|×*|✓|2348/13178|0.01319092|55.024|3|4/6 (67%)|0.0032977|
|liquid/lfm-3-1.7b:free|0/0|×|×|✓|✓|×*|×|800/13409|0|54.034|1|2/6 (33%)|0.0000000|
|nvidia/nemotron-3.5-lightning:free|0/0|×|✓|×|×|×*|×|828/14232|0|129.173|1|1/6 (17%)|0.0000000|
|google/gemma-4-31b-it:free|0/0|×|–|–|–|–|–|0/0|–|0.125|0|0/1 (0%)|–|

¹ [Preços por milhão de tokens / USD per million](https://openrouter.ai/api/v1/models) · [Tentativas, tempos e uso / Attempts, timing and usage](../../evidence/quality.json). Total informado / reported total USD 0.0549560427. Gemma HTTP 429 e correção GLM HTTP 400 sem uso informado. Valores ausentes não são cobranças zero. Missing fees remain unknown. The Gemma availability failure is excluded from quality scoring. Kimi returned 2,085–3,584 output tokens on four calls, above the current harness assumption. No independent billing reconciliation. No new paid requests.

A tarifa de texto atual multiplicada pelos tokens coincide com o valor informado de DeepSeek, Gemini e Kimi. Para GLM resulta em US$ 0,000746028 e para MiniMax em US$ 0,016518. Sem dados de cache e tarifa efetiva por provedor, não atribuí causa à diferença. / Current list prices reproduce DeepSeek, Gemini and Kimi usage charges. GLM and MiniMax differ from list prices. The table retains reported usage rather than imputing a charge.

Python testa centavos exatos e entradas inválidas. Rust usa WASI com Unicode. PHP executa um handler em WASM. TypeScript estrito é transpilado e executado em Node, inclusive com `__proto__`. Segurança exige JSON, campos mínimos e testes de exclusão de tokens, cookies e dados pessoais. Liquid omitiu cookies. Gemini ainda usa ponto flutuante após a correção. Truncamentos não passam.

Tests cover exact cents, Unicode slices, a PHP handler, strict TS executed as JS and manual review of defensive logging advice. No standalone JavaScript task, deployed API or real application audit. Scoring uses the last attempt. Historical corrections may differ in instructions and reasoning settings. Only reviewed code should be run with `evaluate_reviewed.py`. The local harness also needs Node, TypeScript, php-wasm, Wasmtime and rustc with wasm32-wasip1 under the paths specified there.

### Revisão visual / Visual review

[Comparação / Overview](../../evidence/overview.png) · [DeepSeek](../../evidence/deepseek/report.json) · [Kimi](../../evidence/kimi/report.json) · [Nemotron](../../evidence/nemotron/report.json). PNGs de 360, 768 e 1440 px nas mesmas pastas. Capturas com animações desabilitadas. Os três incluem keyframes e redução de movimento. Verificações de DOM, Tab e clique não certificam WCAG. Tempos locais de carregamento em ms, uma medição por largura.

- DeepSeek (326/158/141) combina xícaras em CSS e contraste preto e cobre. Identidade distinta, hierarquia clara, texto secundário pequeno. Passou após correção.
- Kimi (240/126/109) usa verde profundo, serifas e CTA terracota. Acabamento consistente e composição mais convencional. Passou na primeira tentativa.
- Nemotron (143/95/92) usa creme e azul escuro. Título e texto disputam espaço com o botão. A 360 px houve conteúdo fora dos limites e falha no menu.
- Gemini e MiniMax não renderizaram os três nomes no ambiente PHP local. MiniMax usa mb_substr, dependência adicional. GLM truncou a página. Não há nota estética para respostas incompletas.

Offline Edge tested three widths. DeepSeek's copper cup artwork stood out despite small copy. Kimi had polished typography and a conventional composition. Nemotron's mobile hero crowded the CTA and failed bounds and navigation checks. All three included animation and reduced-motion CSS. Motion smoothness, screen readers, contrast compliance and production performance remain unverified. Web acceptance measures rendering and interaction. The creative review is qualitative.

## Protocolo para replicação / Replication protocol

Comparar A, B e C de [MODEL_AUDIT.md](MODEL_AUDIT.md) somente após autorização aplicável. Use tarefas idênticas, versões fixas, três execuções independentes por candidato e ordem cega para avaliação. Não forneça código proprietário nem segredos. Interrompa ao atingir os critérios ou depois de três correções. Registre falhas mesmo com custo zero.

Compare A, B and C from the model audit under applicable authorization. Keep the same prompts, versions and acceptance checks. Run three independent trials per candidate. Blind the review order. Use only synthetic inputs. Stop on success or after three fixes and retain failed runs.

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
