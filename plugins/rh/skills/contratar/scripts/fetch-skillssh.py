#!/usr/bin/env python3
"""
Fetch skills from skills.sh — the only registry with install counts as
quality signal.

Endpoint: https://www.skills.sh/api/search?q=KEYWORD
- HTTP GET, no auth, returns JSON: {count, duration_ms, query, searchType, skills}
- Each skill has: {id, skillId, name, installs, source}
- Default: 100 results per keyword, fuzzy match

Por que: o fetch-external-skills.py é offline (cache estático de 7 repos).
fetch-registries.py é HTML scraping e quebra com Next.js client-rendered.
skills.sh tem API JSON estável + install counts (social proof real, não só
stars). Captura skills emergentes que não estão nos repos canônicos.

Uso:
  fetch-skillssh.py --keywords "copy,launch,sales-page,email" --json
  fetch-skillssh.py --keyword "copywriting" --min-installs 100
  fetch-skillssh.py --keywords-file /tmp/keywords.txt --top 50
"""

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict

API_BASE = "https://www.skills.sh/api/search"
UA = "rh-plugin/0.4.0 (+https://github.com/thaleslaray/plugins)"
TIMEOUT = 15


def fetch_one(keyword):
    qs = urllib.parse.urlencode({"q": keyword})
    url = "{}?{}".format(API_BASE, qs)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return json.loads(r.read())
    except (urllib.error.URLError, urllib.error.HTTPError, json.JSONDecodeError, TimeoutError) as e:
        sys.stderr.write("[skills.sh] query={!r} error={}: {}\n".format(keyword, type(e).__name__, e))
        return {"skills": [], "_error": str(e)}


def build_github_url(skill_id):
    parts = skill_id.split("/")
    if len(parts) >= 3:
        owner, repo = parts[0], parts[1]
        slug = "/".join(parts[2:])
        return "https://github.com/{}/{}/tree/main/skills/{}".format(owner, repo, slug)
    return None


def main():
    ap = argparse.ArgumentParser(description="Fetch skills from skills.sh API")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--keyword", "-q")
    g.add_argument("--keywords", "-Q")
    g.add_argument("--keywords-file", "-F")
    ap.add_argument("--min-installs", type=int, default=0)
    ap.add_argument("--top", type=int, default=0)
    ap.add_argument("--json", "-j", action="store_true")
    args = ap.parse_args()

    if args.keyword:
        keywords = [args.keyword]
    elif args.keywords:
        keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    else:
        with open(args.keywords_file) as f:
            keywords = [ln.strip() for ln in f if ln.strip()]

    merged = OrderedDict()
    queries_meta = []
    for kw in keywords:
        payload = fetch_one(kw)
        skills = payload.get("skills") or []
        queries_meta.append({"q": kw, "count": payload.get("count", 0), "returned": len(skills)})
        for s in skills:
            sid = s.get("id")
            if not sid or sid in merged:
                continue
            merged[sid] = {
                "id": sid,
                "skillId": s.get("skillId"),
                "name": s.get("name"),
                "installs": int(s.get("installs", 0)),
                "source_repo": s.get("source") or "",
                "github_url": build_github_url(sid),
            }

    results = list(merged.values())
    if args.min_installs > 0:
        results = [r for r in results if r["installs"] >= args.min_installs]
    results.sort(key=lambda r: -r["installs"])
    if args.top > 0:
        results = results[: args.top]

    output = {
        "source": "skills.sh",
        "queries": queries_meta,
        "total_unique": len(results),
        "results": results,
    }

    if args.json:
        print(json.dumps(output, indent=2, ensure_ascii=False))
    else:
        print("# skills.sh — {} keywords, {} unique results".format(len(keywords), len(results)))
        for r in results:
            print("{:>8}  {}".format(r["installs"], r["id"]))


if __name__ == "__main__":
    main()
