#!/usr/bin/env python3
"""analyze_runs.py — check deterministici (generici) su un eval di una skill.

Uso:
    python3 analyze_runs.py <skill> <eval_id> [suffisso]

Legge gli invarianti di conteggio dichiarati nel campo `invariants` dell'eval
(lista di {pattern, equals, label}) e riporta, per ciascun pattern, i conteggi
per run + media/stddev + pass-rate rispetto al valore atteso. Poi elenca le
expectation marcando quelle che richiedono grading LLM. Nessuna logica
skill-specifica hardcoded: tutto viene dai dati dell'eval-set.
"""
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness_lib as h  # noqa: E402


def count(text: str, pattern: str) -> int:
    return len(re.findall(re.escape(pattern), text, flags=re.IGNORECASE))


def main():
    if len(sys.argv) not in (3, 4):
        print(__doc__); sys.exit(1)
    skill, eid = sys.argv[1], int(sys.argv[2])
    suffix = sys.argv[3] if len(sys.argv) == 4 else ""

    e = h.load_eval(skill, eid)
    rd = h.run_dir(skill, e["eval_name"], suffix)
    if not rd.exists():
        raise SystemExit(f"Nessuna run in {rd}. Esegui prima run_batch.sh.")
    runs = [(f.name, f.read_text()) for f in sorted(rd.glob("run_*.txt"))]
    if not runs:
        raise SystemExit(f"Nessun run_*.txt in {rd}")

    print(f"=== analyze: {skill} / eval {eid} — {e['eval_name']}{suffix} "
          f"({len(runs)} run) ===\n")

    invs = e.get("invariants", [])
    if invs:
        print("--- Invarianti di conteggio ---")
        for inv in invs:
            counts = [count(t, inv["pattern"]) for _, t in runs]
            exp = inv.get("equals")
            passc = sum(1 for c in counts if c == exp) if exp is not None else "-"
            print(f"[{inv.get('label', inv['pattern'])}] atteso={exp}  {counts}  "
                  f"media={statistics.mean(counts):.2f}  "
                  f"stddev={statistics.pstdev(counts):.2f}  pass={passc}/{len(runs)}")
        print()
    else:
        print("(nessun invariante di conteggio dichiarato per questo eval)\n")

    print("--- Expectations ---")
    for ex in e.get("expectations", []):
        chk = (ex.get("programmatic_check") or "").lower()
        tag = "[LLM]" if ("manual" in chk or "llm" in chk) else "[det]"
        print(f"{tag} {ex['text']}")


if __name__ == "__main__":
    main()
