#!/usr/bin/env python3
"""
Filtra skills do cache externo pelo scorecard gerado no Step 2 do /contratar.

Pipeline:
1. Carrega cache (ou fetch online se --online)
2. Para cada skill candidata, calcula coverage_score:
     - quantos items do scorecard a skill cobre via match semântico em
       name + description
     - % do total de items do scorecard cobertos
3. Ranqueia por score híbrido:
     0.50 × coverage
   + 0.30 × authority (stars normalized)
   + 0.20 × recency (se metadata disponível)
4. Retorna top N como JSON estruturado pra main session agregar.

Uso:
  scorecard-filter.py --scorecard /path/to/scorecard.yaml --top 20
  scorecard-filter.py --scorecard-items "fechamento,darf,conciliacao" --top 10

Input scorecard.yaml (esperado):
  core_skills:
    - fechamento mensal
    - DARFs trimestrais
    - reconciliação bancária
  priority_items:
    - regularização Meta Ads cartão PF
    - reconciliação OFX Launch Pad SCD
"""

import argparse
import json
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

SCRIPT_DIR = Path(__file__).parent
REFS_DIR = SCRIPT_DIR.parent / "references"
CACHE_FILE = REFS_DIR / "external-skills-cache.json"
REGISTRIES_CACHE_FILE = REFS_DIR / "registries-cache.json"


def load_scorecard(scorecard_path: str | None, items_csv: str | None) -> list[str]:
    """Extrai lista de items do scorecard (YAML file ou CSV inline)."""
    if items_csv:
        return [s.strip().lower() for s in items_csv.split(",") if s.strip()]

    if not scorecard_path:
        print("ERROR: precisa de --scorecard ou --scorecard-items", file=sys.stderr)
        sys.exit(2)

    if yaml is None:
        print("ERROR: PyYAML não instalado — use --scorecard-items CSV", file=sys.stderr)
        sys.exit(2)

    with open(scorecard_path) as f:
        sc = yaml.safe_load(f)

    items = []
    for key in ("core_skills", "priority_items", "filtered_by_context"):
        vals = sc.get(key, []) or []
        if isinstance(vals, list):
            for v in vals:
                if isinstance(v, str):
                    items.append(v.lower())
                elif isinstance(v, dict):
                    # priority_items pode ser dict com "skill" ou "nome"
                    for subkey in ("skill", "nome", "descrição", "descricao"):
                        if subkey in v:
                            items.append(str(v[subkey]).lower())
                            break
    return items


STOPWORDS = {
    "para", "sobre", "com", "mensal", "de", "da", "do", "e", "ou",
    "the", "a", "an", "of", "for", "to", "in", "on", "and", "or",
}


def normalize_text(s: str) -> str:
    """Lowercase + troca separadores (-_/) por espaço → haystack uniforme."""
    import re

    s = s.lower()
    s = re.sub(r"[-_/\\.]+", " ", s)  # traços/underscores/slashes viram espaço
    s = re.sub(r"\s+", " ", s).strip()
    return s


def tokenize_meaningful(text: str) -> set[str]:
    """Tokeniza texto JÁ normalizado (sem separadores)."""
    import re

    words = re.findall(r"[a-záàâãéèêíïóôõöúüçñ]{4,}", text)
    return {w for w in words if w not in STOPWORDS}


def coverage_score(skill: dict, scorecard_items: list[str]) -> tuple[float, list[str]]:
    """Calcula % de items cobertos.

    Normaliza separadores (traços, underscores) antes de comparar.

    Match rules (por item):
    (a) phrase match: item normalizado aparece como substring no haystack
    (b) token overlap estrito: exige ≥2 tokens significativos compartilhados
        E ratio ≥50%. Single-token overlap não conta como match — causa falsos
        positivos massivos (ex: "testing" bate com "webapp-testing" e com
        "A/B testing emails" → ambos scored como relacionados).
    """
    if not scorecard_items:
        return 0.0, []

    raw = (skill.get("name", "") + " " + skill.get("description", ""))
    haystack_text = normalize_text(raw)
    haystack_tokens = tokenize_meaningful(haystack_text)

    covered = []
    for item in scorecard_items:
        item_norm = normalize_text(item)

        # (a) phrase substring
        if item_norm in haystack_text:
            covered.append(item)
            continue

        # (b) token overlap — exige ≥2 tokens compartilhados E ratio ≥50%
        item_tokens = tokenize_meaningful(item_norm)
        if len(item_tokens) < 2:
            # Items de 1 token só passam via phrase match; overlap single-token é ruído
            continue
        overlap = item_tokens & haystack_tokens
        overlap_ratio = len(overlap) / len(item_tokens)
        if len(overlap) >= 2 and overlap_ratio >= 0.5:
            covered.append(item)

    return len(covered) / len(scorecard_items), covered


# Threshold mínimo de coverage — skills abaixo disso são ruído, não entram no ranked.
# Scorecards típicos têm 6-10 items; 15% = ~1 item coberto, geralmente sinal fraco.
MIN_COVERAGE_THRESHOLD = 0.15


def normalize_authority(stars: int) -> float:
    """Stars → score 0-1 (log scale, saturação em 50k)."""
    if stars <= 0:
        return 0.0
    import math

    return min(1.0, math.log10(stars + 1) / math.log10(50000))


def score_hybrid(coverage: float, authority: float, recency: float = 0.5) -> float:
    """Score composto: 50% coverage + 30% authority + 20% recency."""
    return 0.50 * coverage + 0.30 * authority + 0.20 * recency


def main():
    parser = argparse.ArgumentParser(description="Filtra skills externas pelo scorecard")
    parser.add_argument("--scorecard", help="Path YAML com core_skills/priority_items")
    parser.add_argument("--scorecard-items", help="CSV inline (fallback sem PyYAML)")
    parser.add_argument("--top", type=int, default=20, help="Top N skills (default 20)")
    parser.add_argument("--json", action="store_true", help="Output JSON (default)")
    parser.add_argument("--markdown", action="store_true", help="Output markdown human-readable")
    args = parser.parse_args()

    # 1. Carrega scorecard
    items = load_scorecard(args.scorecard, args.scorecard_items)
    if not items:
        print("ERROR: scorecard vazio", file=sys.stderr)
        sys.exit(2)

    print(f"Scorecard carregado: {len(items)} items", file=sys.stderr)

    # 2. Carrega caches (skills GitHub canônicos + registries externos)
    ranked = []

    # 2a. GitHub canonical cache (external-skills-cache.json — 7 repos)
    if CACHE_FILE.exists():
        with open(CACHE_FILE) as f:
            cache = json.load(f)
        print(f"Cache GitHub: {sum(len(r.get('skills', [])) for r in cache.values())} skills", file=sys.stderr)

        for repo_key, repo_data in cache.items():
            repo_stars = repo_data.get("stars", 0)
            repo_type = repo_data.get("type", "skills")
            authority = normalize_authority(repo_stars)

            for skill in repo_data.get("skills", []):
                coverage, covered = coverage_score(skill, items)
                if coverage < MIN_COVERAGE_THRESHOLD:
                    continue
                score = score_hybrid(coverage, authority)
                ranked.append({
                    "skill_name": skill.get("name"),
                    "repository": repo_key,
                    "repo_type": repo_type,
                    "stars": repo_stars,
                    "github_url": skill.get("github_url"),
                    "import_url": skill.get("import_url"),
                    "description": skill.get("description", ""),
                    "coverage_ratio": round(coverage, 3),
                    "items_covered": covered,
                    "authority_score": round(authority, 3),
                    "final_score": round(score, 3),
                    "source": "github_canonical",
                })
    else:
        print(f"Cache GitHub não encontrado em {CACHE_FILE} (rode fetch-external-skills.py --online)", file=sys.stderr)

    # 2b. Registries externos (registries-cache.json — aiskillstore, agentskill, aiagents)
    if REGISTRIES_CACHE_FILE.exists():
        with open(REGISTRIES_CACHE_FILE) as f:
            reg_cache = json.load(f)
        total_reg_skills = sum(r.get("skills_count", 0) for r in reg_cache.values())
        print(f"Cache Registries: {total_reg_skills} skills", file=sys.stderr)

        for reg_key, reg_data in reg_cache.items():
            for skill in reg_data.get("skills", []):
                # Skip skills sem nome (scraper retornou schema incompleto)
                if not skill.get("name"):
                    continue
                coverage, covered = coverage_score(skill, items)
                if coverage < MIN_COVERAGE_THRESHOLD:
                    continue
                # Authority vem do metadata da skill (stars do source_repo no github)
                skill_stars = (skill.get("metadata") or {}).get("stars", 0) or 0
                authority = normalize_authority(skill_stars)
                score = score_hybrid(coverage, authority)
                ranked.append({
                    "skill_name": skill.get("name"),
                    "repository": (skill.get("metadata") or {}).get("source_repo") or reg_key,
                    "repo_type": "registry_html",
                    "stars": skill_stars,
                    "github_url": skill.get("github_url"),
                    "import_url": skill.get("import_url"),
                    "description": skill.get("description", ""),
                    "coverage_ratio": round(coverage, 3),
                    "items_covered": covered,
                    "authority_score": round(authority, 3),
                    "final_score": round(score, 3),
                    "source": f"registry_{reg_key}",
                })
    else:
        print(f"Cache Registries não encontrado em {REGISTRIES_CACHE_FILE} (opcional — rode fetch-registries.py --all --cache)", file=sys.stderr)

    if not ranked:
        print("ERROR: nenhuma skill encontrada (ambos caches vazios ou scorecard não matchou nada)", file=sys.stderr)
        sys.exit(2)

    ranked.sort(key=lambda x: x["final_score"], reverse=True)
    top = ranked[: args.top]

    # 4. Output
    if args.markdown:
        print(f"## Top {len(top)} skills (scorecard: {len(items)} items)\n")
        for i, s in enumerate(top, 1):
            print(
                f"{i}. **{s['skill_name']}** ({s['repository']} ⭐{s['stars']}) "
                f"— coverage {s['coverage_ratio']*100:.0f}%, score {s['final_score']:.2f}"
            )
            if s["description"]:
                print(f"   {s['description'][:100]}")
            if s["items_covered"]:
                print(f"   cobre: {', '.join(s['items_covered'][:3])}")
            print()
    else:
        # JSON default
        out = {
            "scorecard_items_count": len(items),
            "total_candidates_scored": len(ranked),
            "top_returned": len(top),
            "skills": top,
        }
        print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
