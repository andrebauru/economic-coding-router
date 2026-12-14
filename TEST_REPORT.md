# Testes / Tests · 2026-12-14

## Homologação de integração / Integration run

**14/12/2026 · Windows interativo.** Iniciar.cmd abriu uma janela visível. WM_CLOSE a ocultou e o mesmo ID da API continuou respondendo. A automação do Explorer encontrou o ícone oculto. A primeira tentativa de restaurar com Invoke não abriu a janela. Depois de aceitar ativação simples e duplo clique, Invoke restaurou a janela. Inicialização minimizada confirmada com API ativa. O comando gravado temporariamente em HKCU foi executado e preservou a instância. A preferência original foi restaurada. Não houve logoff, reinicialização do computador ou fechamento forçado do VS Code.

Windows desktop checks covered visible startup, close-to-tray without instance change, hidden startup, Explorer tray activation after a single-click fix and the HKCU startup command. The original login preference was restored. No OS restart or VS Code shutdown was performed.

- [13 tests / testes](evidence/tests.txt) passed including virtual profile dispatch and refusal of unapproved premium selection. Real loopback GET returned nine IDs including the legacy alias. Continue 2.0.0 config validated against the installed schema after backup and merge, with eight virtual IDs followed by two direct alternatives. No IDE inference was attempted. / O YAML foi aplicado e validado. O fluxo de inferência no editor segue pendente.
- Real OpenRouter metadata GETs verified key status without exposing it to Continue YAML. Zero live model calls in this validation. / Metadados reais, sem inferência real. The local service and four simulated tests used separate ports.
- Final isolated regression on 18999 passed with simulated connection loss and return, UI crash, API exit and hang, manual stop, concurrency, cancellation, corruption, shutdown and port release. [CSV](evidence/stability-0.2.csv) covers only the short measurement interval. The older regression log below is historical.
- Playwright with Edge tested a synthetic page on 360, 768 and 1440 px. All eight smoke checks passed with zero JS errors at each width. This is a harness check only. / Fixture sintética, sem avaliação de modelos reais.
- [Snapshot / amostra](ENDURANCE.md) includes per-process data. The four runs began from a pre-merge code snapshot before the virtual profile and tray changes. No 24/7 approval. The isolated final regression covers the updated code. / As quatro execuções longas começaram antes da alteração dos perfis virtuais e da bandeja. Será necessário repetir para certificar a versão final.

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
.\.venv\Scripts\python.exe -m pip_audit --local -f json -o audit-deps.json
~~~

## Português brasileiro

- 12 testes aprovados na fase anterior. Os avisos de configuração e erros de supervisor simulam falhas deliberadas. Starlette emitiu aviso de depreciação do TestClient com httpx. O arquivo do Continue e o YAML gerado passaram pelo schema local 2.0.0. O merge foi testado em arquivo temporário.
- Regressão Windows concluída com código zero. Cópia temporária do projeto, transporte HTTP de teste, Qt offscreen, supervisão e sockets reais. Queda e retorno da interface com mesmo ID da API, recuperação após término e suspensão do worker, parada manual, reinício, 12 requisições em até seis threads, desconexão SSE, configuração corrompida durante stream, saída sob streaming e porta liberada. A desconexão do cliente não prova cancelamento de cobrança remota.
- [Medição exploratória anterior](evidence/stability-40s.csv) de 40,31 s com seis processos incluindo os lançadores. RSS somado 200,37 → 200,78 MiB, CPU 0–1,50% de um núcleo, 23–29 threads, 811–827 handles, seis conexões e latência 1,58–15,83 ms. Handles terminaram 13 acima do início. Amostra histórica da regressão de 12,5 s com RSS 202,13 → 202,19 MiB e handles 835 → 842. A soma de RSS pode contar páginas compartilhadas. Amostras curtas não descartam vazamento.
- [Auditoria](audit-deps.json) sem vulnerabilidades conhecidas após atualização do pip da venv. pip check sem incompatibilidades. Não constitui prova de segurança. Nenhum POST de inferência real. O Continue foi atualizado apenas na fase seguinte.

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
