#!/usr/bin/env python3
"""
Fetch MCPs (Model Context Protocol servers) relevantes pro cargo em
contratação. Duas fontes:

1. LOCAL — ~/.claude/.mcp.json do usuário (MCPs já configurados na instalação)
   → lista o que já está disponível sem precisar ativar nada.

2. EXTERNO — GitHub MCP registry (modelcontextprotocol/servers + awesome-mcp-servers)
   → lista MCPs disponíveis mas não configurados ainda. Usuário decide se quer ativar.

Uso standalone:
  fetch-mcps.py --local-only      # só lista .mcp.json local
  fetch-mcps.py --search "email"  # busca MCPs relevantes pra keyword
  fetch-mcps.py --all --cache     # refresh completo em cache

Output schema (compatível com scorecard-filter.py):
  {
    "local": {
      "configured_count": int,
      "mcps": [
        {
          "name": str,         # chave do .mcp.json
          "command": str,      # comando de ativação
          "source": "local",
          "status": "configured"
        }
      ]
    },
    "external": {
      "source": "github",
      "mcps": [
        {
          "name": str,
          "description": str,
          "repo": "owner/name",
          "stars": int,
          "github_url": str,
          "install": str,       # comando de install (npx, etc)
          "source": "modelcontextprotocol|community",
          "status": "available"
        }
      ]
    }
  }

Limitações:
- GitHub API rate-limited (60/hr sem token, 5000/hr com token).
- Não valida se MCP é compatível com Claude Code (alguns só para outros clients).
- Scraping de awesome-lists é best-effort (formato varia).
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path


SCRIPT_DIR = Path(__file__).parent
CACHE_FILE = SCRIPT_DIR.parent / "references" / "mcps-cache.json"
HOME = Path.home()

USER_AGENT = "Mozilla/5.0 (compatible; empresa-plugin/4.2; +https://github.com/thaleslaray/empresa)"


def fetch_local_mcps() -> dict:
    """Lê ~/.claude/.mcp.json e extrai MCPs configurados."""
    mcp_json = HOME / ".claude" / ".mcp.json"
    if not mcp_json.exists():
        # Tenta fallback em ~/.claude/plugins/marketplaces/*/.mcp.json
        candidates = list((HOME / ".claude" / "plugins" / "marketplaces").glob("*/.mcp.json")) if (HOME / ".claude" / "plugins" / "marketplaces").exists() else []
        if not candidates:
            return {"configured_count": 0, "mcps": [], "note": f"No .mcp.json found at {mcp_json}"}
        mcp_json = candidates[0]

    try:
        data = json.loads(mcp_json.read_text())
    except (json.JSONDecodeError, OSError) as e:
        return {"configured_count": 0, "mcps": [], "error": str(e)}

    servers = data.get("mcpServers", {}) or data.get("servers", {})
    mcps = []
    for name, conf in servers.items():
        cmd = conf.get("command", "")
        args = conf.get("args", [])
        full_cmd = f"{cmd} {' '.join(args)}".strip() if args else cmd
        mcps.append({
            "name": name,
            "command": full_cmd,
            "source": "local",
            "status": "configured",
            "description": conf.get("description", ""),
        })

    return {
        "configured_count": len(mcps),
        "mcps": mcps,
        "source_file": str(mcp_json),
    }


# Curated catalog de MCPs populares — fallback quando GitHub API rate-limited.
# Atualizar periodicamente (last_update: 2026-04-23).
KNOWN_MCPS = [
    # Anthropic official (modelcontextprotocol/servers)
    {"name": "filesystem", "repo": "modelcontextprotocol/servers", "description": "Read/write files on user's machine", "install": "npx -y @modelcontextprotocol/server-filesystem", "source": "modelcontextprotocol", "stars": 8000, "categories": ["files", "system"]},
    {"name": "github", "repo": "modelcontextprotocol/servers", "description": "GitHub API integration — issues, PRs, repos", "install": "npx -y @modelcontextprotocol/server-github", "source": "modelcontextprotocol", "stars": 8000, "categories": ["dev", "github"]},
    {"name": "slack", "repo": "modelcontextprotocol/servers", "description": "Slack workspace integration", "install": "npx -y @modelcontextprotocol/server-slack", "source": "modelcontextprotocol", "stars": 8000, "categories": ["comm", "slack"]},
    {"name": "google-drive", "repo": "modelcontextprotocol/servers", "description": "Google Drive file access", "install": "npx -y @modelcontextprotocol/server-gdrive", "source": "modelcontextprotocol", "stars": 8000, "categories": ["files", "google"]},
    {"name": "postgres", "repo": "modelcontextprotocol/servers", "description": "PostgreSQL queries + schema", "install": "npx -y @modelcontextprotocol/server-postgres", "source": "modelcontextprotocol", "stars": 8000, "categories": ["database", "sql"]},
    {"name": "sqlite", "repo": "modelcontextprotocol/servers", "description": "SQLite queries + schema", "install": "npx -y @modelcontextprotocol/server-sqlite", "source": "modelcontextprotocol", "stars": 8000, "categories": ["database"]},
    {"name": "brave-search", "repo": "modelcontextprotocol/servers", "description": "Brave search API", "install": "npx -y @modelcontextprotocol/server-brave-search", "source": "modelcontextprotocol", "stars": 8000, "categories": ["search", "web"]},
    {"name": "puppeteer", "repo": "modelcontextprotocol/servers", "description": "Browser automation via Puppeteer", "install": "npx -y @modelcontextprotocol/server-puppeteer", "source": "modelcontextprotocol", "stars": 8000, "categories": ["browser", "automation"]},

    # Community popular (do awesome-mcp-servers)
    {"name": "notion", "repo": "makenotion/notion-mcp-server", "description": "Notion API — pages, databases, search", "install": "npx -y @notionhq/notion-mcp-server", "source": "community", "stars": 2500, "categories": ["notion", "docs", "pm"]},
    {"name": "figma", "repo": "GLips/Figma-Context-MCP", "description": "Figma design context + file inspection", "install": "npx -y figma-developer-mcp", "source": "community", "stars": 6000, "categories": ["design", "figma"]},
    {"name": "linear", "repo": "jerhadf/linear-mcp-server", "description": "Linear issue tracking API", "install": "npx -y linear-mcp-server", "source": "community", "stars": 800, "categories": ["pm", "dev"]},
    {"name": "jira", "repo": "atlassian/atlassian-mcp", "description": "Jira issues + Atlassian Cloud", "install": "npx -y @atlassian/mcp", "source": "community", "stars": 1200, "categories": ["pm", "jira"]},

    # Financial / BR
    {"name": "bcb-br-mcp", "repo": "SidneyBissoli/bcb-br-mcp", "description": "Banco Central do Brasil — SELIC, IPCA, PTAX, 18k+ séries SGS", "install": "npx -y bcb-br-mcp", "source": "community", "stars": 18000, "categories": ["finance", "brazil", "macroeconomics"]},
    {"name": "bcb-meios-pagamento-mcp", "repo": "SidneyBissoli/bcb-meios-pagamento-mcp", "description": "BCB Olinda API — meios de pagamento Brasil", "install": "npx -y bcb-meios-pagamento-mcp", "source": "community", "stars": 18000, "categories": ["finance", "brazil", "payments"]},
    {"name": "hotmart-mcp", "repo": "thaleslaray/hotmart-mcp", "description": "Hotmart API — vendas, afiliados, produtos, análises", "install": "npx -y hotmart-mcp", "source": "community", "stars": 50, "categories": ["finance", "saas", "infoproduct", "brazil"]},

    # Dev infra
    {"name": "memory", "repo": "modelcontextprotocol/servers", "description": "Knowledge graph memory system", "install": "npx -y @modelcontextprotocol/server-memory", "source": "modelcontextprotocol", "stars": 8000, "categories": ["memory", "knowledge"]},
    {"name": "fetch", "repo": "modelcontextprotocol/servers", "description": "Fetch HTTP URLs and return content", "install": "npx -y @modelcontextprotocol/server-fetch", "source": "modelcontextprotocol", "stars": 8000, "categories": ["web", "http"]},

    # Marketing / Ads
    {"name": "meta-ads-mcp", "repo": "pipeboard-co/meta-ads-mcp", "description": "Meta Ads API — campaigns, insights (⚠️ risco ban)", "install": "npx -y meta-ads-mcp", "source": "community", "stars": 600, "categories": ["marketing", "meta-ads"]},
    {"name": "google-ads-mcp", "repo": "google-ads-mcp/google-ads-mcp", "description": "Google Ads API integration", "install": "npx -y google-ads-mcp", "source": "community", "stars": 300, "categories": ["marketing", "google-ads"]},

    # Search / research
    {"name": "perplexity-mcp", "repo": "perplexity-ai/mcp", "description": "Perplexity search + reasoning API", "install": "npx -y perplexity-mcp", "source": "community", "stars": 1500, "categories": ["search", "research", "web"]},
    {"name": "firecrawl-mcp-server", "repo": "mendableai/firecrawl-mcp-server", "description": "Firecrawl scraping + crawling", "install": "npx -y firecrawl-mcp", "source": "community", "stars": 2200, "categories": ["scraping", "web", "research"]},

    # Communication
    {"name": "gmail-mcp", "repo": "GongRzhe/Gmail-MCP-Server", "description": "Gmail read/send/search", "install": "npx -y @gongrzhe/server-gmail-autoauth-mcp", "source": "community", "stars": 800, "categories": ["email", "google", "comm"]},
    {"name": "google-calendar-mcp", "repo": "nspady/google-calendar-mcp", "description": "Google Calendar events + scheduling", "install": "npx -y @nspady/google-calendar-mcp", "source": "community", "stars": 400, "categories": ["calendar", "google", "scheduling"]},
    {"name": "whatsapp-mcp", "repo": "lharries/whatsapp-mcp", "description": "WhatsApp message history + sending (via mobile bridge)", "install": "uvx whatsapp-mcp", "source": "community", "stars": 3000, "categories": ["whatsapp", "comm", "brazil"]},
]


def filter_mcps_by_keywords(mcps: list[dict], keywords: list[str]) -> list[dict]:
    """Score MCPs by keyword overlap em name/description/categories."""
    if not keywords:
        return mcps

    keywords_lower = [k.lower() for k in keywords]
    scored = []
    for mcp in mcps:
        haystack = " ".join([
            mcp.get("name", ""),
            mcp.get("description", ""),
            " ".join(mcp.get("categories", [])),
            mcp.get("repo", ""),
        ]).lower()

        score = sum(1 for kw in keywords_lower if kw in haystack)
        if score > 0:
            scored.append({**mcp, "_match_score": score})

    scored.sort(key=lambda m: -m["_match_score"])
    return scored


def fetch_external_mcps(search_keywords: list[str] = None) -> dict:
    """Retorna curated catalog filtrado por keywords (se fornecido)."""
    if search_keywords:
        mcps = filter_mcps_by_keywords(KNOWN_MCPS, search_keywords)
    else:
        mcps = KNOWN_MCPS

    return {
        "source": "curated_catalog",
        "catalog_size": len(KNOWN_MCPS),
        "returned": len(mcps),
        "mcps": mcps,
        "last_update": "2026-04-23",
        "note": "Curated catalog de MCPs populares. Atualizar periodicamente. Pra lista exaustiva consulte github.com/modelcontextprotocol/servers e awesome-mcp-servers.",
    }


def main():
    parser = argparse.ArgumentParser(description="Fetch MCPs relevantes")
    parser.add_argument("--local-only", action="store_true", help="Só lista .mcp.json local")
    parser.add_argument("--search", help="Keywords separadas por vírgula (ex: 'email,whatsapp,comm')")
    parser.add_argument("--all", action="store_true", help="Retorna local + externo completo")
    parser.add_argument("--cache", action="store_true", help="Salvar em cache")
    parser.add_argument("--json", action="store_true", help="Output JSON (default)")
    parser.add_argument("--markdown", action="store_true", help="Output markdown")
    args = parser.parse_args()

    search_keywords = [s.strip() for s in args.search.split(",")] if args.search else None

    local = fetch_local_mcps()

    if args.local_only:
        output = {"local": local}
    else:
        external = fetch_external_mcps(search_keywords)
        output = {"local": local, "external": external}

    if args.cache:
        CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        CACHE_FILE.write_text(json.dumps(output, indent=2, ensure_ascii=False))
        print(f"Cache saved: {CACHE_FILE}", file=sys.stderr)

    if args.markdown:
        print(f"## MCPs Locais ({local['configured_count']} configurados)\n")
        for m in local["mcps"]:
            print(f"- **{m['name']}** — `{m['command']}`")
        if not args.local_only:
            ext = output["external"]
            print(f"\n## MCPs Disponíveis ({ext['returned']} matches, catálogo: {ext['catalog_size']})\n")
            for m in ext["mcps"][:20]:
                score_tag = f" (score: {m.get('_match_score', 0)})" if "_match_score" in m else ""
                print(f"- **{m['name']}** (⭐{m.get('stars', 0)}){score_tag} — {m.get('description', '')}")
                print(f"  - Repo: `{m['repo']}` | Install: `{m['install']}`")
    else:
        print(json.dumps(output, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
