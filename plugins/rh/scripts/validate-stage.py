#!/usr/bin/env python3
"""
Validador de stages de /rh:contratar.

Uso:
  validate-stage.py state <path-to-rh-state.json>
  validate-stage.py research <path-to-research.json>

Exit 0 = válido. Exit 1 = inválido (com mensagem em stderr).

Sem dependências externas (jsonschema opcional). Validação manual quando
jsonschema não está disponível.
"""
import json
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIR = PLUGIN_ROOT / "skills" / "contratar" / "schema"


def load_json(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def err(msg: str) -> None:
    print(f"INVALID: {msg}", file=sys.stderr)


def validate_state(state: dict) -> bool:
    ok = True
    for field in ("version", "slug", "started_at", "current_stage", "stages"):
        if field not in state:
            err(f"missing field: {field}")
            ok = False
    if state.get("version") not in ("0.2.0", "0.3.0"):
        err(f"version must be 0.2.0 or 0.3.0 (got {state.get('version')})")
        ok = False
    cs = state.get("current_stage")
    max_stage = 8 if state.get("version") == "0.3.0" else 6
    if not isinstance(cs, int) or not (1 <= cs <= max_stage):
        err(f"current_stage must be 1-{max_stage} (got {cs})")
        ok = False
    return ok


def validate_research(r: dict) -> bool:
    ok = True
    mins = {
        "core_responsibilities": 5,
        "entregaveis_tipicos": 3,
        "frameworks": 3,
        "anti_patterns": 3,
        "input_tipico": 2,
        "ferramentas": 1,
        "fontes": 2,
    }
    for field in ("cargo", "date", *mins.keys()):
        if field not in r:
            err(f"missing field: {field}")
            ok = False
            continue
        if field in mins:
            v = r[field]
            if not isinstance(v, list) or len(v) < mins[field]:
                err(f"{field}: need >= {mins[field]} items (got {len(v) if isinstance(v, list) else type(v).__name__})")
                ok = False

    fontes = r.get("fontes", [])
    if isinstance(fontes, list):
        domains = set()
        ab_count = 0
        for i, src in enumerate(fontes):
            if not isinstance(src, dict):
                err(f"fontes[{i}] not an object")
                ok = False
                continue
            for f in ("url", "tier", "domain", "evidence"):
                if f not in src:
                    err(f"fontes[{i}] missing {f}")
                    ok = False
            if src.get("tier") in ("A", "B"):
                ab_count += 1
                domains.add(src.get("domain", ""))
            craap = src.get("craap")
            if craap:
                if not craap.get("evidence") or len(craap.get("evidence", "")) < 20:
                    err(f"fontes[{i}].craap.evidence < 20 chars (CRAAP inflation)")
                    ok = False
        if ab_count < 2:
            err(f"need >= 2 fontes Tier A/B (got {ab_count})")
            ok = False
        if len(domains) < 2:
            err(f"need >= 2 Tier A/B em domínios distintos (got {len(domains)})")
            ok = False
    return ok


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: validate-stage.py {state|research} <path>", file=sys.stderr)
        return 1
    kind, path = sys.argv[1], sys.argv[2]
    try:
        data = load_json(path)
    except Exception as e:
        err(f"cannot read {path}: {e}")
        return 1

    if kind == "state":
        return 0 if validate_state(data) else 1
    if kind == "research":
        return 0 if validate_research(data) else 1
    err(f"unknown kind: {kind}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
