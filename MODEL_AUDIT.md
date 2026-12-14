# Auditoria de modelos / Model audit

2026-12-14 · [OpenRouter](https://openrouter.ai/api/v1/models) · 466 entradas / entries · 352 aceitas / accepted.
USD por milhão de tokens de entrada e saída. Extras por unidade original da API. Input/output in USD per million tokens. Extras use original API units. AA = Artificial Analysis coding_index. DA = Design Arena website Elo (models). Ambos vêm dos metadados públicos do ID exato. Both are reported by the catalog for the exact ID. ? = desconhecido / unknown. Sem extrapolação entre versões. No cross-version scoring.

|Modelo / Model|ID|In|Out|Extras USD|Context|Tools|Technical AA|Creative DA|Perfil sugerido / suggested|Source|Date|
|---|---|---:|---:|---|---:|---|---|---|---|---|---|
|Qwen: Qwen4 35B A3B|qwen/qwen4-35b-a3b|0.024|0.144|input_cache_read=0.0000000012|1048576|yes|?|?|manual review|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|MiniMax: MiniMax M4|minimax/minimax-m4|0.8|3.1|input_cache_read=0.00000005|1000000|yes|?|?|manual review|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|Z.ai: GLM 5.4|z-ai/glm-5.4|1.4|4.4|input_cache_read=0.00000026|1048576|yes|?|1317|manual review · creative|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|Google: Gemini 4 Neon|google/gemini-4-neon|3|15|image=0.000003, audio=0.000003, input_audio_cache=0.00000015, web_search=0.014, internal_reasoning=0.000015, input_cache_read=0.00000015, input_cache_write=0.0000000833333333333333|1048576|yes|?|1384|manual review · creative|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|Qwen: Qwen4 Max|qwen/qwen4-max|1.425|4.275|input_cache_read=0.00000007125, input_cache_write=0.00000178125|1000000|yes|?|?|manual review|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|Google: Gemini 4 Carbon|google/gemini-4-carbon|4|20|image=0.000004, audio=0.000004, input_audio_cache=0.0000002, web_search=0.014, internal_reasoning=0.00002, input_cache_read=0.0000002, input_cache_write=0.000000375|1048576|yes|?|1386|manual review · creative|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|MoonshotAI: Kimi K3.1 Pro|moonshotai/kimi-k3.1-pro|0.23|8.1|input_cache_read=0.00000018|1048576|yes|?|1375|manual review · creative|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|DeepSeek: DeepSeek V4.1 Flash 1017|deepseek/deepseek-v4.1-flash-1017|0.3|1.2|input_cache_read=0.000000006, overrides=[{'utc_days': ['saturday', 'sunday'], 'prompt': '0.00000015', 'completion': '0.0000006', 'input_cache_read': '0.000000003'}, {'utc_days': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'], 'utc_start': 0, 'utc_end': 100, 'prompt': '0.00000015', 'completion': '0.0000006', 'input_cache_read': '0.000000003'}, {'utc_days': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'], 'utc_start': 100, 'utc_end': 400, 'prompt': '0.0000003', 'completion': '0.0000012', 'input_cache_read': '0.000000006'}, {'utc_days': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'], 'utc_start': 400, 'utc_end': 600, 'prompt': '0.00000015', 'completion': '0.0000006', 'input_cache_read': '0.000000003'}, {'utc_days': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'], 'utc_start': 600, 'utc_end': 1000, 'prompt': '0.0000003', 'completion': '0.0000012', 'input_cache_read': '0.000000006'}, {'utc_days': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday'], 'utc_start': 1000, 'utc_end': 0, 'prompt': '0.00000015', 'completion': '0.0000006', 'input_cache_read': '0.000000003'}]|1048576|yes|?|1339|excluded · incompatible metadata|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|Mistral: Mistral Large 4|mistralai/mistral-large-4-0|0.7|2.1|input_cache_read=0.00000007|1048576|yes|?|1333|manual review · creative|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|DeepSeek: DeepSeek V4.1 Flash|deepseek/deepseek-v4.1-flash|0.05|0.48|input_cache_read=0.000000018|1048576|yes|?|?|manual review|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|NVIDIA: Nemotron 3 Ultra (free)|nvidia/nemotron-3-ultra-550b-a55b:free|0|0|—|1000000|yes|?|1181|AUTO FREE · creative|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|Google: Gemma 4 26B A4B  (free)|google/gemma-4-26b-a4b-it:free|0|0|—|262144|yes|?|?|AUTO FREE|[API](https://openrouter.ai/api/v1/models)|2026-12-14|
|Google: Gemma 4 31B (free)|google/gemma-4-31b-it:free|0|0|—|262144|yes|?|?|AUTO FREE|[API](https://openrouter.ai/api/v1/models)|2026-12-14|

## AUTO ECONOMIC · simulação / simulation

Configuração padrão, sem aprovações pagas, sem afinidade prévia. Cada linha apresenta até três candidatos em ordem. A categoria indica a tarefa, não uma especialização comprovada do modelo. Defaults, no paid approvals or prior affinity. Up to three candidates per row. Categories describe tasks, not verified model expertise. A, B, C are snapshot aliases.

- A = google/gemma-4-26b-a4b-it:free
- B = google/gemma-4-31b-it:free
- C = nvidia/nemotron-3-ultra-550b-a55b:free

|Pedido / Request|Linguagem|Categoria|Complexidade|Escolha|Alternativas|USD est.|Motivo / Reason|
|---|---|---|---|---|---|---:|---|
|Corrigir um bug em Python|python|CODING|low|A|B, C|0.000000|compatibilidade / compatibility, custo e ID / cost and ID|
|Refatorar um módulo Rust|rust|CODING|medium|A|B, C|0.000000|compatibilidade / compatibility, custo e ID / cost and ID|
|Criar uma API REST em PHP|php|CODING|medium|A|B, C|0.000000|compatibilidade / compatibility, custo e ID / cost and ID|
|Desenvolver uma landing page moderna e criativa em PHP|php|CREATIVE|medium|C|A, B|0.000000|sinal visual / Web evidence, custo e ID / cost and ID|
|Criar uma interface responsiva em React|react|CREATIVE|medium|C|A, B|0.000000|sinal visual / Web evidence, custo e ID / cost and ID|
|Auditar uma aplicação contra vazamentos de credenciais|unknown|SECURITY|high|A|B, C|0.000000|tools, custo e ID / cost and ID|
|Corrigir consultas MySQL|mysql|CODING|low|A|B, C|0.000000|compatibilidade / compatibility, custo e ID / cost and ID|
|Analisar uma arquitetura complexa|unknown|REASONING|high|A|B, C|0.000000|reasoning, custo e ID / cost and ID|
|Organizar testes de programação geral|unknown|CODING|low|A|B, C|0.000000|compatibilidade / compatibility, custo e ID / cost and ID|
|Validar entrada em PHP e Laravel|php|CODING|low|A|B, C|0.000000|compatibilidade / compatibility, custo e ID / cost and ID|
|Refatorar JavaScript e TypeScript|javascript|CODING|medium|A|B, C|0.000000|compatibilidade / compatibility, custo e ID / cost and ID|

Os três IDs gratuitos são candidatos de teste. Em igualdade de nota e custo, o ID desempata. A complexidade é uma heurística lexical de relatório. O custo não inclui correções futuras. These are trial candidates. IDs resolve equal ratings and cost. Complexity is a lexical reporting heuristic. Future repairs are excluded. See [quality protocol](QUALITY.md).
