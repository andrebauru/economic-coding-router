"""Public metadata and deterministic routing simulation only. No API key required."""
import json
from datetime import date
from pathlib import Path

import httpx

from routing import Router, catalog, complexity
from storage import Settings
from validation_run import MODELS as VALIDATION_MODELS

SOURCE = "https://openrouter.ai/api/v1/models"
ROOT = Path(__file__).resolve().parent
VALIDATION_SECTION = "## Validação autorizada / Authorized validation"
TASKS = [
    "Corrigir um bug em Python",
    "Refatorar um módulo Rust",
    "Criar uma API REST em PHP",
    "Desenvolver uma landing page moderna e criativa em PHP",
    "Criar uma interface responsiva em React",
    "Auditar uma aplicação contra vazamentos de credenciais",
    "Corrigir consultas MySQL",
    "Analisar uma arquitetura complexa",
    "Organizar testes de programação geral",
    "Validar entrada em PHP e Laravel",
    "Refatorar JavaScript e TypeScript",
]


def report():
    response = httpx.get(SOURCE, timeout=25)
    response.raise_for_status()
    raw = response.json()["data"]
    rows = catalog(raw)
    day = date.today().isoformat()
    sample = {"qwen/qwen4-35b-a3b", "deepseek/deepseek-v4.1-flash",
                           "minimax/minimax-m4", "z-ai/glm-5.4", "moonshotai/kimi-k3.1-pro",
                           "mistralai/mistral-large-4-0"}
    sample |= {model[0] for model in VALIDATION_MODELS.values()}
    lines = ["# Auditoria de modelos / Model audit", "",
             f"{day} · [OpenRouter]({SOURCE}) · {len(raw)} entradas / entries · {len(rows)} aceitas / accepted.",
             "USD por milhão de tokens de entrada e saída. Extras por unidade original da API. "
             "Input/output in USD per million tokens. Extras use original API units. "
             "AA = Artificial Analysis coding_index. DA = Design Arena website Elo (models). "
             "Ambos vêm dos metadados públicos do ID exato. Both are reported by the catalog for the exact ID. "
             "? = desconhecido / unknown. Sem extrapolação entre versões. No cross-version scoring.", "",
             "|Modelo / Model|ID|In|Out|Extras USD|Context|Tools|Technical AA|Creative DA|Perfil sugerido / suggested|Source|Date|",
             "|---|---|---:|---:|---|---:|---|---|---|---|---|---|"]
    evidence = {}
    for m in raw:
        name = m["id"]
        if name not in sample:
            continue
        p = m["pricing"]
        extra = ", ".join(f"{k}={v}" for k, v in p.items()
                          if k not in ("prompt", "completion", "overrides")) or "—"
        if p.get("overrides"):
            extra += " · faixa horária / timed pricing"
        bench = m.get("benchmarks") or {}
        tech = (bench.get("artificial_analysis") or {}).get("coding_index")
        visual = next((e["elo"] for e in bench.get("design_arena", [])
                       if e["arena"] == "models" and e["category"] == "website"), None)
        profile = "AUTO FREE" if name in rows and not any(rows[name]["pricing"].values()) else "manual review"
        if visual is not None:
            profile += " · creative"
        if name not in rows:
            profile = "excluded · incompatible metadata"
        tools = "yes" if "tools" in m["supported_parameters"] else "?"
        evidence[name] = dict(name=m["name"], pricing=p, context=m["context_length"],
                              tools=tools, coding_index=tech, website_elo=visual)
        lines.append(f"|{m['name']}|{name}|{float(p['prompt'])*1e6:g}|{float(p['completion'])*1e6:g}|"
                     f"{extra}|{m['context_length']}|{tools}|{tech if tech is not None else '?'}|"
                     f"{visual or '?'}|{profile}|[API]({SOURCE})|{day}|")
    lines += ["", "## AUTO ECONOMIC · simulação / simulation", "",
              "Configuração padrão, sem aprovações pagas, sem afinidade prévia. Cada linha apresenta até três candidatos "
              "em ordem. A categoria indica a tarefa, não uma especialização comprovada do modelo. "
              "Defaults, no paid approvals or prior affinity. Up to three candidates per row. "
              "Categories describe tasks, not verified model expertise. Choices use catalog model IDs.", ""]
    lines += ["", "|Pedido / Request|Linguagem|Categoria|Complexidade|Escolha|Alternativas|USD est.|Motivo / Reason|",
              "|---|---|---|---|---|---|---:|---|"]
    for task in TASKS:
        cfg = Settings().model_dump()
        body = {"messages": [{"role": "user", "content": task}]}
        ranked = []
        for _ in range(3):
            try:
                model, cost, kind, lang = Router().choose(body, cfg, rows)
            except LookupError:
                break
            if not ranked:
                first_cost = cost
            ranked.append(model)
            cfg["blocked"].append(model)
        if not ranked:
            raise RuntimeError("No eligible model")
        why = {"CREATIVE": "evidência visual / visual evidence", "REASONING": "reasoning",
               "SECURITY": "tools"}.get(kind, "compatibilidade / compatibility")
        lines.append(f"|{task}|{lang}|{kind}|{complexity(body)}|{ranked[0]}|{', '.join(ranked[1:])}|"
                     f"{first_cost:.6f}|{why}, custo e ID / cost and ID|")
    lines += ["", "Os candidatos gratuitos são identificados pelo catálogo. Em igualdade de nota e custo, o ID desempata. "
              "A complexidade é uma heurística lexical de relatório. O custo não inclui correções futuras. "
              "The catalog identifies zero-price candidates. IDs resolve equal ratings and cost. Complexity is a lexical reporting heuristic. "
              "Future repairs are excluded. See [quality protocol](QUALITY.md)."]
    lines += ["", "## Evidência por tarefa / Task evidence · 2026-12-14", "",
              "[Comparação de nove candidatos / Nine candidates](QUALITY.md#pilot) · "
              "[Registros sem conteúdo / Content-free records](../../evidence/quality.json).",
              "A simulação gratuita inclui métricas locais. O roteador suaviza o sinal por n/(n+8), "
              "separa linguagens e pondera disponibilidade, qualidade, custo e latência. "
              "Free simulation includes local outcomes. Paid models require an exact approval or an explicitly authorized economic scope. Premium IDs still require manual approval.",
              "", "### Reconciliação / Reconciliation", "",
              "[Catálogo / Catalog](https://openrouter.ai/api/v1/models) · "
              "[Tarifas por endpoint / Endpoint rates](../../evidence/providers.json) · "
              "[Série / Series](../../evidence/series/results.md).", "",
              "US$/milhão entrada/saída/leitura de cache. GLM Relace FP4 0.0356/0.0815/0.03, "
              "MiniMax CoreWeave FP4 0.23/0.96/0.05, Kimi SiliconFlow INT4 0.5/2.5/0.15. "
              "Todos os 6, 9 e 6 registros históricos com uso batem com essas tarifas sem cache. "
              "Isso reconcilia os valores, embora os nomes dos provedores históricos não tenham sido registrados.",
              "", "USD per million input/output/cache read. All 21 historical charges match the above endpoint rates "
              "without cache discounts. Old logs lack provider IDs. For new calls we retain provider, usage and "
              "cache details. Reasoning is a subset of completion tokens here. Avoid double counting. "
              "Kimi Python trial 0 reported 90 input and 4,514 output including 4,379 reasoning, USD 0.01133.",
              "", "Texto sem busca. Reserva inicial aproximada US$ 0,09, com 1.024 tokens de entrada, "
              "512 de saída para código, 768 para segurança e 1.792 para design. Kimi ultrapassou a saída solicitada. "
              "Com reserva de 5.120 para Kimi e 2.048 para os demais, o cenário conservador exige até US$ 0,35. "
              "The original estimate assumed output caps would hold. The revised reserve includes cache writes and "
              "separate reasoning fees where listed. Per-call price filters do not guarantee a hard invoice ceiling. "
              "No permanent financial setting changed."]
    lines += ["", "### Total da sessão / Session total", "",
              "US$ 0,1744861043 de US$ 0,30 autorizados. O cenário anterior de US$ 0,35 não foi autorizado. "
              "Em 144 tentativas, 138 respostas têm custo reconciliado e 6 erros GLM não informam uso. "
              "Kimi chegou a 5.574 tokens de saída. A reserva individual passou a 8.192 sem elevar o teto nessa etapa. "
              "Known charges across 138 metered responses total USD 0.1744861043, including the "
              "[supplemental series](../../evidence/series/extra.md). Six errors have unknown usage. "
              "USD 0.30 applies to this validation session only."]
    audit = ROOT / "docs" / "reports" / "MODEL_AUDIT.md"
    if audit.exists():
        _, marker, section = audit.read_text("utf8").partition(VALIDATION_SECTION)
        if marker:
            lines.extend(("", marker + section.rstrip()))
    audit.write_text("\n".join(lines) + "\n", "utf8")
    (ROOT / "catalog-sample.json").write_text(json.dumps(dict(date=day, source=SOURCE, total=len(raw),
                                      accepted=len(rows), sample=evidence), indent=2), "utf8")


if __name__ == "__main__":
    report()
