#!/usr/bin/env python3
"""
PreToolUse hook — bloqueia Write em .claude/agents/*.md quando a state
machine de /rh:contratar não validou Stages bloqueantes.

Stages bloqueantes v0.3.0:
- Stage 3 (scorecard) — status: complete + approved_at presente
- Stage 5 (curation) — status: complete
- Stage 6 (gaps research) — status: complete + verifier_verdict: pass

Hook permite quando rh-state.json não existe (Write fora do fluxo).

Telemetria de violação em .claude/rh-violations.log.
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

AGENTS_DIR = ".claude/agents"
STATE_FILE = ".claude/rh-state.json"
VIOLATION_LOG = ".claude/rh-violations.log"


def log_violation(reason: str, target: str, state_dump: dict) -> None:
    try:
        Path(".claude").mkdir(exist_ok=True)
        with open(VIOLATION_LOG, "a") as f:
            entry = {
                "ts": datetime.now().isoformat(),
                "target": target,
                "reason": reason,
                "state": state_dump,
            }
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    tool_name = payload.get("tool_name") or payload.get("toolName") or ""
    tool_input = payload.get("tool_input") or payload.get("toolInput") or {}
    cwd = payload.get("cwd") or os.getcwd()

    if tool_name != "Write":
        return 0

    raw_path = tool_input.get("file_path") or tool_input.get("path") or ""
    if not raw_path:
        return 0

    target = raw_path if os.path.isabs(raw_path) else os.path.join(cwd, raw_path)
    norm_target = os.path.normpath(target)
    parts = norm_target.split(os.sep)

    in_agents_dir = False
    for i in range(len(parts) - 1):
        if parts[i] == ".claude" and parts[i + 1] == "agents":
            in_agents_dir = True
            break
    if not in_agents_dir:
        return 0
    if not norm_target.endswith(".md"):
        return 0
    if os.path.basename(norm_target).startswith("."):
        return 0

    state_path = os.path.join(cwd, STATE_FILE)
    if not os.path.exists(state_path):
        return 0

    try:
        with open(state_path) as f:
            state = json.load(f)
    except Exception as e:
        msg = (
            f"BLOCKED: .claude/rh-state.json existe mas está corrompido ({e}). "
            f"/rh:contratar não pode continuar. Aborte e reinicie a contratação."
        )
        log_violation("state_corrupted", target, {"error": str(e)})
        print(msg, file=sys.stderr)
        return 2

    stages = state.get("stages", {})
    s3 = stages.get("3", {})
    s5 = stages.get("5", {})
    s6 = stages.get("6", {})

    state_dump = {"stage3": s3, "stage5": s5, "stage6": s6}

    def fail(reason: str, next_action: str) -> int:
        msg = (
            f"BLOCKED: /rh:contratar tentou criar agente sem completar pipeline.\n"
            f"  Razão: {reason}\n"
            f"  Target: {raw_path}\n"
            f"  Stage 3 (scorecard) status: {s3.get('status', '<missing>')}, approved_at: {s3.get('approved_at', '<missing>')}\n"
            f"  Stage 5 (curation) status: {s5.get('status', '<missing>')}\n"
            f"  Stage 6 (gaps research) status: {s6.get('status', '<missing>')}, verifier_verdict: {s6.get('verifier_verdict', '<missing>')}\n"
            f"\n"
            f"Próximo passo: {next_action}"
        )
        log_violation(reason, target, state_dump)
        print(msg, file=sys.stderr)
        return 2

    if s3.get("status") != "complete":
        return fail("Stage 3 (scorecard) não está complete", "Rode scorecard-inference.py + LLM completa slots + AskUserQuestion de aprovação.")
    if not s3.get("approved_at"):
        return fail("Stage 3 sem approved_at — fundador não aprovou scorecard", "Apresente scorecard via AskUserQuestion e marque approved_at no rh-state.json.")
    if s5.get("status") != "complete":
        return fail("Stage 5 (curation) não está complete", "Rode TaskCreate granular pra cada candidate, espere fundador resolver, persista curation.json.")
    if s6.get("status") != "complete":
        return fail("Stage 6 (gaps research) não está complete", "Rode scripts/run-pesquisa.sh nos gaps + verifier externo.")
    if s6.get("verifier_verdict") != "pass":
        return fail(
            f"Stage 6 verifier_verdict != 'pass' (atual: {s6.get('verifier_verdict')})",
            "Verifier rejeitou a research. Repita Stage 6 ou aplique fixes do verifier_report.",
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
