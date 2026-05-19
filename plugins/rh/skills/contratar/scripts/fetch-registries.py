#!/usr/bin/env python3
"""
Fetch skills from external registries (aiskillstore.io, agentskill.sh,
aiagentsdirectory.com) via HTML scraping.

Complementa `fetch-external-skills.py` (que cobre 7 repos GitHub canônicos)
adicionando 3 registries com skills comunitárias + metadata (ratings,
install counts, stars) que GitHub sozinho não tem.

Priority de fetch:
1. urllib básico — rápido (~1s por site), funciona com HTML estático
2. firecrawl_scrape (se disponível) — headless, pega Next.js client-rendered
3. Fallback: retorna vazio + warning, não quebra pipeline

Uso standalone (debug + testar scraping):
  fetch-registries.py --search "finance"
  fetch-registries.py --registry aiskillstore --search "controller"
  fetch-registries.py --all --json

Cache: registries_cache.json em references/ (mesma convenção do fetch-external-skills.py).

Schema do output (compatível com scorecard-filter.py):
  {
    "source": "aiskillstore|agentskill|aiagents",
    "stars": int (se aplicável),
    "description": str,
    "url": str,
    "type": "registry_html",
    "skills": [
      {
        "name": str,
        "description": str,
        "github_url": str (se extraível),
        "import_url": str (se aplicável),
        "metadata": {
          "downloads": int (se aplicável),
          "rating": float (se aplicável),
          "last_updated": str (se aplicável)
        }
      }
    ]
  }

Limitações conhecidas:
- Next.js sites renderizam via JS; urllib pega apenas o skeleton.
  Se Next.js: scraper retorna dados parciais ou vazio. Precisa firecrawl
  pra dados completos (TODO: integrar firecrawl quando pipeline formal).
- Rate limits: sem headers especiais, sites podem bloquear após ~30 req/min.
  Retry com backoff NÃO implementado; se falhar, retorna parcial.
- Schema de cada site pode mudar; scrapers precisam manutenção periódica.
"""

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path


SCRIPT_DIR = Path(__file__).parent
CACHE_FILE = SCRIPT_DIR.parent / "references" / "registries-cache.json"

USER_AGENT = "Mozilla/5.0 (compatible; empresa-plugin/3.22; +https://github.com/thaleslaray/empresa)"


REGISTRIES = {
    "aiskillstore": {
        "base_url": "https://aiskillstore.io",
        "search_path": "/skills?q={keyword}",
        "type": "registry_html",
        "scraper": "scrape_aiskillstore",
        "notes": "Next.js client-rendered. urllib pega skeleton; dados vêm via JS. Idealmente firecrawl.",
    },
    "agentskill": {
        "base_url": "https://agentskill.sh",
        "search_path": "/?q={keyword}",
        "type": "registry_html",
        "scraper": "scrape_agentskill",
        "notes": "Client-rendered (Next.js). Inclui stars por skill. Idealmente firecrawl.",
    },
    "aiagents": {
        "base_url": "https://aiagentsdirectory.com",
        "search_path": "/skills?search={keyword}",
        "type": "registry_html",
        "scraper": "scrape_aiagents",
        "notes": "Next.js + ISR caching. Categorizado. Idealmente firecrawl.",
    },
}


def http_get(url: str, timeout: int = 15) -> str | None:
    """HTTP GET básico via urllib com User-Agent."""
    req = urllib.request.Request(url)
    req.add_header("User-Agent", USER_AGENT)
    req.add_header("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="ignore")
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
        print(f"  [http_get] {url} failed: {e}", file=sys.stderr)
        return None


def detect_nextjs(html: str) -> bool:
    """Detecta se HTML é Next.js client-rendered (indicador: __NEXT_DATA__)."""
    return "__NEXT_DATA__" in html or "_next/static" in html


def extract_nextjs_initial_data(html: str) -> dict | None:
    """Tenta extrair __NEXT_DATA__ (JSON embutido pelo Next.js com dados SSR)."""
    match = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        html, re.DOTALL
    )
    if not match:
        return None
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return None


def scrape_aiskillstore(keyword: str = "") -> list[dict]:
    """Scraper AI Skill Store. Tenta __NEXT_DATA__ primeiro, fallback heuristic."""
    url = REGISTRIES["aiskillstore"]["base_url"] + REGISTRIES["aiskillstore"]["search_path"].format(keyword=keyword)
    html = http_get(url)
    if not html:
        return []

    # Tenta __NEXT_DATA__
    nd = extract_nextjs_initial_data(html)
    if nd:
        # Path esperado: pageProps.skills ou similar (depende do schema deles)
        page_props = nd.get("props", {}).get("pageProps", {})
        skills_raw = page_props.get("skills") or page_props.get("initialSkills") or []
        out = []
        for s in skills_raw[:50]:
            if isinstance(s, dict):
                out.append({
                    "name": s.get("name") or s.get("title") or s.get("slug", ""),
                    "description": (s.get("description") or s.get("summary") or "")[:300],
                    "github_url": s.get("githubUrl") or s.get("repository") or "",
                    "import_url": f"https://aiskillstore.io/skills/{s.get('id', s.get('slug', ''))}",
                    "metadata": {
                        "downloads": s.get("downloads") or s.get("downloadCount"),
                        "rating": s.get("rating") or s.get("averageRating"),
                        "last_updated": s.get("updatedAt") or s.get("lastUpdated"),
                    },
                })
        return out

    # Fallback: regex básico em HTML (frágil, depende de class names)
    skills = []
    card_pattern = re.compile(r'<a[^>]*href="/skills/([^"]+)"[^>]*>.*?<h\d[^>]*>([^<]+)</h\d>', re.DOTALL)
    for match in card_pattern.finditer(html):
        slug, name = match.group(1), match.group(2).strip()
        skills.append({
            "name": name,
            "description": "",
            "github_url": "",
            "import_url": f"https://aiskillstore.io/skills/{slug}",
            "metadata": {},
        })
        if len(skills) >= 50:
            break
    return skills


def scrape_agentskill(keyword: str = "") -> list[dict]:
    """Scraper agentskill.sh. Next.js — precisa firecrawl pra qualidade real."""
    url = REGISTRIES["agentskill"]["base_url"] + REGISTRIES["agentskill"]["search_path"].format(keyword=keyword)
    html = http_get(url)
    if not html:
        return []

    nd = extract_nextjs_initial_data(html)
    if nd:
        page_props = nd.get("props", {}).get("pageProps", {})
        skills_raw = page_props.get("skills") or page_props.get("results") or []
        out = []
        for s in skills_raw[:50]:
            if isinstance(s, dict):
                out.append({
                    "name": s.get("displayName") or s.get("name") or "",
                    "description": (s.get("description") or "")[:300],
                    "github_url": s.get("githubUrl") or s.get("sourceUrl") or "",
                    "import_url": f"https://agentskill.sh/{s.get('slug', '')}",
                    "metadata": {
                        "stars": s.get("stars") or s.get("starCount"),
                        "last_updated": s.get("updatedAt"),
                    },
                })
        return out

    # Fallback mínimo
    return []


def scrape_aiagents(keyword: str = "") -> list[dict]:
    """Scraper aiagentsdirectory.com. Next.js + ISR.

    Schema real (validated 2026-04-22):
      displayName / skillName / description / shortDescription /
      sourceRepo / githubTreeUrl / githubStars / lastCommitAt / slug
    """
    url = REGISTRIES["aiagents"]["base_url"] + REGISTRIES["aiagents"]["search_path"].format(keyword=keyword)
    html = http_get(url)
    if not html:
        return []

    nd = extract_nextjs_initial_data(html)
    if nd:
        page_props = nd.get("props", {}).get("pageProps", {})
        skills_raw = page_props.get("skills") or page_props.get("agents") or []
        out = []
        for s in skills_raw[:50]:
            if isinstance(s, dict):
                out.append({
                    "name": s.get("displayName") or s.get("skillName") or s.get("name") or "",
                    "description": (s.get("shortDescription") or s.get("description") or "")[:300],
                    "github_url": s.get("githubTreeUrl") or "",
                    "import_url": f"https://aiagentsdirectory.com/skills/{s.get('slug', '')}",
                    "metadata": {
                        "stars": s.get("githubStars"),
                        "source_repo": s.get("sourceRepo"),
                        "source_provider": s.get("sourceProvider"),
                        "last_commit": s.get("lastCommitAt"),
                        "install_command": s.get("installCommand"),
                    },
                })
        return out
    return []


SCRAPERS = {
    "aiskillstore": scrape_aiskillstore,
    "agentskill": scrape_agentskill,
    "aiagents": scrape_aiagents,
}


def fetch_all(keyword: str = "") -> dict:
    """Roda todos os scrapers sequencialmente (paralelismo de verdade via subagent)."""
    result = {}
    for reg_name, config in REGISTRIES.items():
        print(f"  [fetch] {reg_name}...", file=sys.stderr)
        scraper_fn = SCRAPERS[reg_name]
        try:
            skills = scraper_fn(keyword)
            result[reg_name] = {
                "base_url": config["base_url"],
                "type": config["type"],
                "skills_count": len(skills),
                "skills": skills,
                "notes": config.get("notes", ""),
            }
            print(f"  [fetch] {reg_name}: {len(skills)} skills", file=sys.stderr)
        except Exception as e:
            print(f"  [fetch] {reg_name} ERROR: {e}", file=sys.stderr)
            result[reg_name] = {
                "base_url": config["base_url"],
                "type": config["type"],
                "skills_count": 0,
                "skills": [],
                "error": str(e),
                "notes": config.get("notes", ""),
            }
    return result


def save_cache(data: dict):
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CACHE_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"✓ Cache: {CACHE_FILE}", file=sys.stderr)


def load_cache() -> dict | None:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text())
        except json.JSONDecodeError:
            return None
    return None


def main():
    parser = argparse.ArgumentParser(description="Fetch skills from external registries")
    parser.add_argument("--search", "-s", default="", help="Keyword pra busca")
    parser.add_argument("--registry", "-r", choices=list(REGISTRIES.keys()), help="Apenas 1 registry")
    parser.add_argument("--all", "-a", action="store_true", help="Todos os registries")
    parser.add_argument("--json", "-j", action="store_true", help="Output JSON")
    parser.add_argument("--cache", "-c", action="store_true", help="Salvar cache após fetch")
    parser.add_argument("--from-cache", action="store_true", help="Ler só do cache, sem rede")
    args = parser.parse_args()

    if args.from_cache:
        data = load_cache()
        if not data:
            print("Cache vazio. Rode primeiro com --all --cache.", file=sys.stderr)
            sys.exit(2)
    elif args.registry:
        scraper_fn = SCRAPERS[args.registry]
        skills = scraper_fn(args.search)
        config = REGISTRIES[args.registry]
        data = {args.registry: {"base_url": config["base_url"], "skills_count": len(skills), "skills": skills}}
    else:
        data = fetch_all(args.search)
        if args.cache:
            save_cache(data)

    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        for reg_name, reg_data in data.items():
            print(f"\n## {reg_name} ({reg_data.get('skills_count', 0)} skills)")
            if reg_data.get("error"):
                print(f"  ⚠️  {reg_data['error']}")
            for s in reg_data.get("skills", [])[:5]:
                print(f"  - {s['name']}")
                if s.get("description"):
                    print(f"    {s['description'][:100]}")
            if reg_data.get("skills_count", 0) > 5:
                print(f"  ... +{reg_data['skills_count'] - 5} mais")


if __name__ == "__main__":
    main()
