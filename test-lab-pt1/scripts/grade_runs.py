#!/usr/bin/env python3
"""grade_runs.py — grading LLM delle SOLE expectation soggettive di un eval.

Complementa analyze_runs.py: quello fa i check deterministici, questo giudica via
`claude -p` le expectation marcate `manual/LLM grading` nell'eval-set — quelle che
una regex non sa valutare.

Uso:
    python3 grade_runs.py <skill> <eval_id> [suffisso] [--mock]

Output:
    runs/<skill>/<eval_name><suffisso>/_grading.json + riepilogo a stdout.

Con --mock non chiama l'LLM (verdetti 'uncertain'): serve a validare wiring e
parsing senza costo/auth. Il contratto di output è allineato a quello del grader
di skill-creator (agents/grader.md): verdetto + evidenza per ogni expectation.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness_lib as h  # noqa: E402

GRADER_TEMPLATE = h.HARNESS_DIR / "prompts" / "grader.md"
CLAUDE_BIN = os.environ.get("CLAUDE_BIN", "claude")


def subjective_expectations(eval_obj: dict) -> list[dict]:
    out = []
    for exp in eval_obj.get("expectations", []):
        check = (exp.get("programmatic_check") or "").lower()
        if "manual" in check or "llm" in check:
            out.append(exp)
    return out


def build_prompt(eval_obj: dict, exps: list[dict], run_text: str) -> str:
    template = GRADER_TEMPLATE.read_text()
    exp_lines = "\n".join(f"{i+1}. {e['text']}" for i, e in enumerate(exps))
    return (template
            .replace("{{EVAL_NAME}}", eval_obj["eval_name"])
            .replace("{{EXPECTED_OUTPUT}}", eval_obj.get("expected_output", "(non specificato)"))
            .replace("{{EXPECTATIONS}}", exp_lines)
            .replace("{{RUN_TEXT}}", run_text))


def extract_json_array(text: str):
    fence = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", text, re.DOTALL)
    candidate = fence.group(1) if fence else None
    if candidate is None:
        start, end = text.find("["), text.rfind("]")
        if start != -1 and end != -1 and end > start:
            candidate = text[start:end + 1]
    if candidate is None:
        return None
    try:
        return json.loads(candidate)
    except json.JSONDecodeError:
        return None


def grade_run(prompt: str, n_exps: int, mock: bool) -> list[dict]:
    if mock:
        return [{"index": i + 1, "verdict": "uncertain", "rationale": "mock"}
                for i in range(n_exps)]
    try:
        res = subprocess.run([CLAUDE_BIN, "-p", prompt],
                             capture_output=True, text=True, timeout=300)
    except FileNotFoundError:
        raise SystemExit(f"CLI '{CLAUDE_BIN}' non trovata. Imposta CLAUDE_BIN o usa --mock.")
    parsed = extract_json_array(res.stdout)
    if parsed is None:
        return [{"index": i + 1, "verdict": "uncertain",
                 "rationale": "grader non parsabile", "raw": res.stdout[:500]}
                for i in range(n_exps)]
    return parsed


def main():
    args = [a for a in sys.argv[1:] if a != "--mock"]
    mock = "--mock" in sys.argv
    if len(args) not in (2, 3):
        print(__doc__); sys.exit(1)
    skill, eid = args[0], int(args[1])
    suffix = args[2] if len(args) == 3 else ""

    e = h.load_eval(skill, eid)
    exps = subjective_expectations(e)
    print(f"=== grading LLM: {skill} / eval {eid} — {e['eval_name']}{suffix} "
          f"{'(MOCK)' if mock else ''} ===\n")
    if not exps:
        print("Nessuna expectation soggettiva: niente da valutare via LLM.")
        return

    rd = h.run_dir(skill, e["eval_name"], suffix)
    runs = [(f.name, f.read_text()) for f in sorted(rd.glob("run_*.txt"))]
    if not runs:
        raise SystemExit(f"Nessun run_*.txt in {rd}")
    print(f"Expectation soggettive: {len(exps)} | Run: {len(runs)}\n")

    per_run, tally = [], {i + 1: {"pass": 0, "fail": 0, "uncertain": 0}
                          for i in range(len(exps))}
    for name, text in runs:
        verdicts = grade_run(build_prompt(e, exps, text), len(exps), mock)
        per_run.append({"run": name, "verdicts": verdicts})
        for v in verdicts:
            idx, verdict = v.get("index"), v.get("verdict", "uncertain")
            if idx in tally and verdict in tally[idx]:
                tally[idx][verdict] += 1
        print(f"[{name}] " + " | ".join(f"{v.get('index')}:{v.get('verdict')}" for v in verdicts))

    summary = []
    print("\n--- Riepilogo per expectation ---")
    for i, ex in enumerate(exps, start=1):
        t = tally[i]
        summary.append({"index": i, "text": ex["text"], **t})
        print(f"[{i}] pass={t['pass']} fail={t['fail']} uncertain={t['uncertain']} — {ex['text'][:70]}...")

    out = {"skill": skill, "eval_id": eid, "eval_name": e["eval_name"], "suffix": suffix,
           "mock": mock, "n_runs": len(runs),
           "expectations": [ex["text"] for ex in exps],
           "summary": summary, "per_run": per_run}
    (rd / "_grading.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"\nScritto: {rd / '_grading.json'}")


if __name__ == "__main__":
    main()
