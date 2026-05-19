#!/usr/bin/env python3
"""
PreToolUse hook — bloqueia Write em .claude/agents/*.md quando a state
machine de /rh:contratar não validou Stages 3 e 4.

Lê stdin (JSON do Claude Code hook protocol). Exit 2 com mensagem no
stderr = bloqueia a tool call. Exit 0 = permite.

Log de violação em .claude/rh-violations.log (telemetria — M8).

Regras:
- Só age se o tool é Write E target casa .claude/agents/*.md
- Se não há .claude/rh-state.json → permite (Write fora do fluxo /rh:contratar)
- Se há rh-state.json mas stages 3 ou 4 não estão complete → BLOQUEIA
- Se há rh-state.json e stage 3 tem verifier_verdict != "pass" → BLOQUEIA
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
        msg = f"BLOCKED: .claude/rh-state.json existe mas está corrompido ({e}). /rh:contratar não pode continuar. Aborte e reinicie a contratação."
        log_violation("state_corrupted", target, {"error": str(e)})
        print(msg, file=sys.stderr)
        return 2

    stages = state.get("stages", {})
    s3 = stages.get("3", {})
    s4 = stages.get("4", {})

    def fail(reason: str) -> int:
        msg = (
            f"BLOCKED: /rh:contratar tentou criar agente sem completar pipeline.\n"
            f"  Razão: {reason}\n"
            f"  Target: {raw_path}\n"
            f"  Stage 3 status: {s3.get('status', '<missing>')}\n"
            f"  Stage 3 verifier_verdict: {s3.get('verifier_verdict', '<missing>')}\n"
            f"  Stage 4 status: {s4.get('status', '<missing>')}\n\n"
            f"Hook M3. Retorne ao stage que falhou e complete-o conforme SKILL.md."
        )
        log_violation(reason, target, {"stage3": s3, "stage4": s4})
        print(msg, file=sys.stderr)
        return 2

    if s3.get("status") != "complete":
        return fail("Stage 3 (pesquisa) não está complete")
    if s3.get("verifier_verdict") != "pass":
        return fail(f"Stage 3 verifier_verdict != 'pass' (atual: {s3.get('verifier_verdict')})")
    if s4.get("status") != "complete":
        return fail("Stage 4 (scorecard) não está complete — aluno não aprovou")
    if not s4.get("approved_at"):
        return fail("Stage 4 sem approved_at — aluno não aprovou o scorecard")

    return 0


if __name__ == "__main__":
    sys.exit(main())
