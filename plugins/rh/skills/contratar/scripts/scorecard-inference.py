#!/usr/bin/env python3
"""
Scorecard inference adapter for /rh:contratar (v0.3.0+).

Adapted from matriz:contratar 5.5.0's `scorecard-inference.py`, with these
context shifts:

| Aspect             | matriz (multi-empresa)              | rh (any project)              |
|--------------------|-------------------------------------|-------------------------------|
| Active company     | UUID-resolved via _session_helper   | Always cwd                    |
| Brand context      | .claude/brand/*.md (required)       | Optional — skipped if absent  |
| Company profile    | .claude/company.md (required)       | Optional — skipped if absent  |
| Team state         | .claude/employees.json              | .claude/agents/*.md           |
| Local skills       | (not part of inference)             | ~/.claude/skills/ + plugins   |

Purpose: produce a DRAFT scorecard with mechanical facts pre-filled and
[INFER_LLM] slots where semantic inference belongs to the calling LLM.

The output of this script feeds Stage SCORE-1 (parallel skill discovery) by
giving it: cargo, scorecard_draft.core_skills, scorecard_draft.gaps_vs_team,
and the inventory of existing local skills.

Usage:
  scorecard-inference.py --cargo copywriter-de-lancamento
  scorecard-inference.py --cargo X --prompt "user briefing text"
  scorecard-inference.py --cargo X --yaml
  scorecard-inference.py --cargo X --project-root /path/to/project

Output: JSON (default) or YAML with sections:
  meta                                — cargo, slug, timestamp, version
  sources_read                        — what was found and parsed
  team_state_mechanical               — agents in .claude/agents/
  local_skills_inventory              — skills installed in user's env
  prompt_analysis_mechanical          — keywords/priorities/constraints from prompt
  scorecard_draft                     — with [INFER_LLM] slots
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from datetime import datetime

HOME = Path.home()
INFER_PLACEHOLDER = "[INFER_LLM]"
INFERENCE_VERSION = "0.3.0"


def log(msg: str, verbose: bool = False) -> None:
    if verbose:
        print(f"  [scorecard] {msg}", file=sys.stderr)


def resolve_project_root(arg_path: str | None) -> Path:
    if arg_path:
        return Path(arg_path).expanduser().resolve()
    return Path(os.getcwd()).resolve()


def read_frontmatter(md_path: Path) -> dict:
    """Parse YAML-ish frontmatter from a markdown file. Returns {} if absent."""
    if not md_path.exists():
        return {}
    content = md_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return {}
    fm = {}
    for line in m.group(1).split("\n"):
        if ":" in line and not line.startswith(" "):
            k, _, v = line.partition(":")
            fm[k.strip()] = v.strip().strip('"\'')
    return fm


def extract_description(md_path: Path) -> str:
    """Extract description field from frontmatter (possibly multiline)."""
    if not md_path.exists():
        return ""
    content = md_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return ""
    fm = m.group(1)
    desc_m = re.search(r"^description:\s*>?\s*\n?([\s\S]*?)(?=^\w+:|\Z)", fm, re.MULTILINE)
    if not desc_m:
        return ""
    return desc_m.group(1).strip()[:400]


def extract_team_state(project_root: Path, verbose: bool = False) -> dict:
    """Read .claude/agents/*.md as team state. Frontmatter name + description."""
    agents_dir = project_root / ".claude" / "agents"
    state = {"agents": [], "agents_count": 0}
    if not agents_dir.exists():
        return state
    for md in sorted(agents_dir.glob("*.md")):
        if md.name.startswith("."):
            continue
        fm = read_frontmatter(md)
        if not fm.get("name"):
            continue
        state["agents"].append({
            "id": fm["name"],
            "description_summary": extract_description(md)[:200],
            "skills_declared": _parse_skills_from_fm_text(md),
            "path": str(md.relative_to(project_root)),
        })
    state["agents_count"] = len(state["agents"])
    log(f"team_state: {state['agents_count']} agentes em .claude/agents/", verbose)
    return state


def _parse_skills_from_fm_text(md_path: Path) -> list[str]:
    """Extract `skills:` list items from frontmatter (best-effort YAML parse)."""
    content = md_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"^---\n(.*?)\n---", content, re.DOTALL)
    if not m:
        return []
    fm = m.group(1)
    skills_m = re.search(r"^skills:\s*\n((?:\s+-\s+.+\n?)+)", fm, re.MULTILINE)
    if not skills_m:
        return []
    return [
        line.strip().lstrip("-").strip()
        for line in skills_m.group(1).splitlines()
        if line.strip().startswith("-")
    ]


def scan_local_skills(verbose: bool = False) -> list[dict]:
    """Scan ~/.claude/skills/ and plugin caches for installed skills."""
    found: dict[str, dict] = {}

    # Standalone user skills
    user_skills_dir = HOME / ".claude" / "skills"
    if user_skills_dir.exists():
        for skill_md in user_skills_dir.glob("*/SKILL.md"):
            fm = read_frontmatter(skill_md)
            name = fm.get("name") or skill_md.parent.name
            if name in found:
                continue
            found[name] = {
                "name": name,
                "description": extract_description(skill_md)[:300],
                "source": "user_standalone",
                "path": str(skill_md),
            }

    # Plugin marketplace caches
    plugins_cache = HOME / ".claude" / "plugins" / "cache"
    if plugins_cache.exists():
        # Pattern: ~/.claude/plugins/cache/<marketplace>/<plugin>/<version>/skills/<skill>/SKILL.md
        for skill_md in plugins_cache.glob("*/*/*/skills/*/SKILL.md"):
            fm = read_frontmatter(skill_md)
            name = fm.get("name") or skill_md.parent.name
            if name in found:
                continue
            parts = skill_md.parts
            marketplace = parts[-6] if len(parts) >= 6 else "?"
            plugin = parts[-5] if len(parts) >= 5 else "?"
            found[name] = {
                "name": name,
                "description": extract_description(skill_md)[:300],
                "source": f"plugin:{marketplace}/{plugin}",
                "path": str(skill_md),
            }

    log(f"local_skills: {len(found)} skills indexadas", verbose)
    return list(found.values())


def extract_prompt_hints(prompt: str | None) -> dict:
    if not prompt:
        return {"raw": None, "keywords": [], "priorities": [], "constraints": []}

    keywords = re.findall(r"\b[A-Za-záàâãéèêíïóôõöúüçñ]{4,}\b", prompt.lower())
    stopwords = {
        "para", "sobre", "muito", "pouco", "mais", "menos", "porque", "quero",
        "preciso", "tenho", "algum", "alguma", "sendo", "essa", "esse", "isso",
        "aqui", "onde", "como", "when", "what", "that", "this", "with", "from",
        "have", "want", "need", "fazer", "ter", "ser", "estar",
    }
    kw_unique = list(dict.fromkeys(w for w in keywords if w not in stopwords))[:20]

    priority_patterns = [
        r"prioridade\s+(?:é|seria|=)\s*([^.,]+)",
        r"foco\s+(?:em|seria)\s*([^.,]+)",
        r"principal(?:mente)?\s+([^.,]+)",
    ]
    priorities: list[str] = []
    for pattern in priority_patterns:
        priorities += [m.strip()[:80] for m in re.findall(pattern, prompt, re.IGNORECASE)]

    constraint_patterns = [
        r"(?:não|nao)\s+(?:deve|pode|faz)\s+([^.,]+)",
        r"evitar\s+([^.,]+)",
        r"sem\s+([^.,]+)",
    ]
    constraints: list[str] = []
    for pattern in constraint_patterns:
        constraints += [m.strip()[:80] for m in re.findall(pattern, prompt, re.IGNORECASE)]

    return {
        "raw": prompt[:500],
        "keywords": kw_unique,
        "priorities": priorities[:5],
        "constraints": constraints[:5],
    }


def build_scorecard_draft(
    cargo: str,
    team: dict,
    local_skills: list[dict],
    hints: dict,
) -> dict:
    skill_names = [s["name"] for s in local_skills]
    agent_skills_declared = set()
    for a in team.get("agents", []):
        agent_skills_declared.update(a.get("skills_declared", []))

    return {
        "meta": {
            "cargo": cargo,
            "cargo_slug": re.sub(r"\s+", "-", cargo.lower().strip()),
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "inference_version": INFERENCE_VERSION,
        },
        "sources_read": {
            "agents_count": team.get("agents_count", 0),
            "local_skills_count": len(local_skills),
            "prompt_provided": hints.get("raw") is not None,
        },
        "team_state_mechanical": team,
        "local_skills_inventory": {
            "count": len(local_skills),
            "names_only": skill_names,
            "with_descriptions": local_skills,
            "already_used_by_other_agents": sorted(agent_skills_declared),
        },
        "prompt_analysis_mechanical": hints,
        "scorecard_draft": {
            "_instructions": (
                "Este é um DRAFT mecânico produzido por scorecard-inference.py. "
                "Slots [INFER_LLM] devem ser completados pelo LLM no pipeline "
                "do /rh:contratar com base nas fontes acima + domain knowledge "
                "do cargo + (opcional) pesquisa externa em Stage 3."
            ),
            "core_skills": INFER_PLACEHOLDER,
            "core_skills_instructions": (
                f"LLM: liste 5-8 core skills universais do cargo '{cargo}'. "
                "Use verbos de ação ('escrever VSL', 'configurar pixel'). "
                "Não invente skills fora do escopo do cargo."
            ),
            "candidate_local_skills": INFER_PLACEHOLDER,
            "candidate_local_skills_instructions": (
                "LLM: percorra `local_skills_inventory.with_descriptions` e "
                "identifique skills que parecem cobrir ≥1 das core_skills. "
                "Liste {name, why_relevant, covers_which_core_skills}. "
                "NÃO invente: só pode citar skills que aparecem no inventory. "
                "Não filtre por authority — Stage SCORE-2 vai apresentar essas "
                "candidatas ao fundador item-a-item."
            ),
            "external_search_keywords": INFER_PLACEHOLDER,
            "external_search_keywords_instructions": (
                "LLM: extraia 5-10 keywords (em inglês + português) pra alimentar "
                "fetch-external-skills.py e fetch-registries.py. Devem refletir "
                "o cargo + domínio (ex: 'copywriting', 'landing page', 'meta ads')."
            ),
            "gaps_vs_team": INFER_PLACEHOLDER,
            "gaps_vs_team_instructions": (
                f"LLM: cruze core_skills com o que os agentes existentes em "
                f"team_state_mechanical já cobrem (via description_summary). "
                f"Classifique cada core_skill como: 'já coberto' / 'parcial' / 'gap'. "
                f"Itens 'gap' alimentam Stage 3 (pesquisa externa)."
            ),
            "confidence": INFER_PLACEHOLDER,
            "confidence_instructions": (
                "LLM: HIGH se cargo é canonical + inventory cobre bem; "
                "MEDIUM se cargo é nicho OU inventory raso; "
                "LOW se cargo nicho E inventory raso (Stage 3 deve ser mais profundo)."
            ),
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Scorecard inference for /rh:contratar (v0.3.0+)")
    parser.add_argument("--cargo", required=True, help="Cargo name/slug (ex: copywriter-de-lancamento)")
    parser.add_argument("--prompt", help="Founder's prompt/briefing text (optional)")
    parser.add_argument("--project-root", help="Project path (default: cwd)")
    parser.add_argument("--yaml", action="store_true", help="Output YAML (requires pyyaml)")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    root = resolve_project_root(args.project_root)
    log(f"project_root: {root}", args.verbose)

    team = extract_team_state(root, args.verbose)
    local_skills = scan_local_skills(args.verbose)
    hints = extract_prompt_hints(args.prompt)

    draft = build_scorecard_draft(args.cargo, team, local_skills, hints)

    if args.yaml:
        try:
            import yaml
            print(yaml.safe_dump(draft, allow_unicode=True, sort_keys=False))
        except ImportError:
            print("ERROR: pyyaml not installed. Use default JSON output or `pip install pyyaml`.", file=sys.stderr)
            return 2
    else:
        print(json.dumps(draft, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
