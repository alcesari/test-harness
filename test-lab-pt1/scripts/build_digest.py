#!/usr/bin/env python3
"""build_digest.py — assembla il digest di una sessione di test per una skill.

Orchestra, su tutti gli eval della skill (o su quelli indicati):
  1. analyze_runs.py   -> check deterministici (invarianti di conteggio)
  2. grade_runs.py     -> grading LLM sulle expectation soggettive
e scrive in runs/<skill>/:
  - DIGEST.md    leggibile (corpo di una eventuale PR)
  - DIGEST.json  con il campo `action`: "ok" | "open_pr"

Uso:
    python3 build_digest.py <skill> [--mock] [--evals 1,2,5]

Decisione `action` (conservativa — PR solo su segnali concreti):
  A. INFRA      — un run in errore (file run_*.err non vuoto).
  B. BEHAVIOR   — una expectation soggettiva ha almeno un verdetto `fail` (grader).
  C. REGRESSION — un invariante di conteggio dichiarato nell'eval è violato in
                  almeno un run (conteggio != equals).
Uno qualsiasi di A/B/C -> action = "open_pr". Il merge resta umano.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness_lib as h  # noqa: E402

SCRIPTS_DIR = Path(__file__).resolve().parent


def count(text: str, pattern: str) -> int:
    return len(re.findall(re.escape(pattern), text, flags=re.IGNORECASE))


def parse_args(argv):
    mock = "--mock" in argv
    evals = None
    if "--evals" in argv:
        evals = [int(x) for x in argv[argv.index("--evals") + 1].split(",")]
    positional = [a for a in argv if not a.startswith("--")
                  and not (a.replace(",", "").isdigit())]
    return positional[0], mock, evals


def capture(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    return (res.stdout or "") + (("\n[stderr]\n" + res.stderr) if res.stderr.strip() else "")


def invariant_regressions(skill: str, e: dict) -> list[str]:
    anomalies = []
    rd = h.run_dir(skill, e["eval_name"])
    for f in sorted(rd.glob("run_*.txt")):
        text = f.read_text()
        for inv in e.get("invariants", []):
            exp = inv.get("equals")
            if exp is None:
                continue
            c = count(text, inv["pattern"])
            if c != exp:
                anomalies.append(f"{f.name}: {inv.get('label', inv['pattern'])}={c} (atteso {exp})")
    return anomalies


def errored_runs(skill: str, eval_name: str) -> list[str]:
    rd = h.run_dir(skill, eval_name)
    return [f.name for f in sorted(rd.glob("run_*.err")) if f.stat().st_size > 0]


def main():
    skill, mock, only = parse_args(sys.argv[1:])
    data = h.load_eval_set(skill)
    evals = [e for e in data["evals"] if (only is None or e["id"] in only)]
    mode = h.skill_mode(skill)

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    md = [f"# Digest test — {skill} — {ts}",
          f"Modalità: **{mode}**{'  _(MOCK: grading LLM non eseguito)_' if mock else ''}", ""]
    anomalies_all, per_eval = [], []

    for e in evals:
        name = e["eval_name"]
        rd = h.run_dir(skill, name)
        md += [f"## Eval {e['id']} — `{name}`", ""]
        if not rd.exists() or not list(rd.glob("run_*.txt")):
            md += ["> Nessun run: eval non eseguito in questa sessione.", ""]
            per_eval.append({"id": e["id"], "eval_name": name, "status": "not_run"})
            continue

        eval_anoms = []
        errs = errored_runs(skill, name)
        if errs:
            eval_anoms.append(f"INFRA: run in errore -> {', '.join(errs)}")
        reg = invariant_regressions(skill, e)
        if reg:
            eval_anoms.append("REGRESSION invarianti:\n    - " + "\n    - ".join(reg))

        det = capture([sys.executable, str(SCRIPTS_DIR / "analyze_runs.py"), skill, str(e["id"])])
        md += ["### Check deterministici", "", "```", det.strip(), "```", ""]

        grade_cmd = [sys.executable, str(SCRIPTS_DIR / "grade_runs.py"), skill, str(e["id"])]
        if mock:
            grade_cmd.append("--mock")
        capture(grade_cmd)
        gpath = rd / "_grading.json"
        subj = []
        if gpath.exists():
            g = json.loads(gpath.read_text())
            for s in g.get("summary", []):
                subj.append(s)
                if s.get("fail", 0) > 0:
                    eval_anoms.append(f"BEHAVIOR: expectation soggettiva #{s['index']} "
                                      f"fallita in {s['fail']}/{g['n_runs']} run — {s['text']}")
        md += ["### Grading LLM (soggettive)", ""]
        md += ([f"- **#{s['index']}** pass={s['pass']} fail={s['fail']} "
                f"uncertain={s['uncertain']} — {s['text']}" for s in subj]
               or ["_Nessuna expectation soggettiva o grading non disponibile._"])
        md.append("")

        status = "anomaly" if eval_anoms else "ok"
        if eval_anoms:
            md += ["### ⚠ Anomalie", ""] + [f"- {a}" for a in eval_anoms] + [""]
            anomalies_all += [f"[eval {e['id']} {name}] {a}" for a in eval_anoms]
        else:
            md += ["### ✓ Nessuna anomalia", ""]
        per_eval.append({"id": e["id"], "eval_name": name, "status": status,
                         "anomalies": eval_anoms, "subjective_summary": subj})

    action = "open_pr" if anomalies_all else "ok"
    md = md[:3] + [f"**Esito: `{action.upper()}`** — "
                   + (f"{len(anomalies_all)} anomalie, apri PR di finding."
                      if anomalies_all else "tutto verde, nessuna azione.") + "\n"] + md[3:]

    out_dir = h.runs_root(skill)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "DIGEST.md").write_text("\n".join(md))
    (out_dir / "DIGEST.json").write_text(json.dumps(
        {"skill": skill, "mode": mode, "generated_at": ts, "mock": mock,
         "action": action, "anomalies": anomalies_all, "evals": per_eval},
        indent=2, ensure_ascii=False))

    print(f"skill={skill} action={action} anomalie={len(anomalies_all)}")
    print(f"Scritti: {out_dir/'DIGEST.md'}\n         {out_dir/'DIGEST.json'}")


if __name__ == "__main__":
    main()
