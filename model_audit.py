"""Public metadata and deterministic routing simulation only. No API key required."""
import json
from datetime import date
from pathlib import Path

import httpx

from routing import FREE, WEB, Router, catalog, complexity
from storage import Settings

SOURCE = "https://openrouter.ai/api/v1/models"
ROOT = Path(__file__).resolve().parent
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
    sample = FREE | WEB | {"qwen/qwen4-35b-a3b", "deepseek/deepseek-v4.1-flash",
                           "minimax/minimax-m4", "z-ai/glm-5.4", "moonshotai/kimi-k3.1-pro",
                           "mistralai/mistral-large-4-0"}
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
        extra = ", ".join(f"{k}={v}" for k, v in p.items() if k not in ("prompt", "completion")) or "—"
        bench = m.get("benchmarks") or {}
        tech = (bench.get("artificial_analysis") or {}).get("coding_index")
        visual = next((e["elo"] for e in bench.get("design_arena", [])
                       if e["arena"] == "models" and e["category"] == "website"), None)
        profile = "AUTO FREE" if name in FREE else "manual review"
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
              "Categories describe tasks, not verified model expertise. A, B, C are snapshot aliases.", ""]
    alias = {k: chr(65+i) for i, k in enumerate(sorted(FREE))}
    lines.extend(f"- {code} = {name}" for name, code in alias.items())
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
            ranked.append(alias[model])
            cfg["blocked"].append(model)
        if not ranked:
            raise RuntimeError("No eligible model")
        why = {"CREATIVE": "sinal visual / Web evidence", "REASONING": "reasoning",
               "SECURITY": "tools"}.get(kind, "compatibilidade / compatibility")
        lines.append(f"|{task}|{lang}|{kind}|{complexity(body)}|{ranked[0]}|{', '.join(ranked[1:])}|"
                     f"{first_cost:.6f}|{why}, custo e ID / cost and ID|")
    lines += ["", "Os três IDs gratuitos são candidatos de teste. Em igualdade de nota e custo, o ID desempata. "
              "A complexidade é uma heurística lexical de relatório. O custo não inclui correções futuras. "
              "These are trial candidates. IDs resolve equal ratings and cost. Complexity is a lexical reporting heuristic. "
              "Future repairs are excluded. See [quality protocol](QUALITY.md)."]
    (ROOT / "MODEL_AUDIT.md").write_text("\n".join(lines) + "\n", "utf8")
    (ROOT / "catalog-sample.json").write_text(json.dumps(dict(date=day, source=SOURCE, total=len(raw),
                                      accepted=len(rows), sample=evidence), indent=2), "utf8")


if __name__ == "__main__":
    report()
