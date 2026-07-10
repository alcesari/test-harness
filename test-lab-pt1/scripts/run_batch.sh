#!/bin/bash
# run_batch.sh — lancia N run indipendenti (claude -p) per un eval di una skill.
#
# DA ESEGUIRE IN CLAUDE CODE (serve la CLI `claude` autenticata). Ogni `claude -p`
# è una sessione fresca: è ciò che rende le run indipendenti e la varianza reale.
#
# Uso:
#   ./run_batch.sh <skill> <eval_id> [num_run]
# Esempio:
#   ./run_batch.sh job-alert-config 1 10
#
# La modalità (text/artifact) è letta dal manifest. In artifact-mode lo script si
# ferma con codice 2: quel percorso (utente simulato + cattura output) è parte 2.

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="${1:?Uso: ./run_batch.sh <skill> <eval_id> [num_run]}"
EVAL_ID="${2:?Uso: ./run_batch.sh <skill> <eval_id> [num_run]}"
NUM_RUNS="${3:-}"

# Un solo blocco Python risolve mode, prompt (con fixture sostituita) e cartella.
INFO=$(python3 - "$SCRIPT_DIR" "$SKILL" "$EVAL_ID" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import harness_lib as h
skill, eid = sys.argv[2], int(sys.argv[3])
mode = h.skill_mode(skill)
if mode != "text":
    print("MODE_UNSUPPORTED\t" + mode); sys.exit(0)
e = h.load_eval(skill, eid)
fixture = (h.HARNESS_DIR / e["fixture"]).read_text()
prompt = e["prompt"].replace("{{FIXTURE_YAML}}", fixture)
rd = h.run_dir(skill, e["eval_name"]); rd.mkdir(parents=True, exist_ok=True)
(rd / "_prompt.txt").write_text(prompt)
print("OK\t" + e["eval_name"] + "\t" + str(e.get("runs_per_query", 10)) + "\t" + str(rd))
PY
)

STATUS=$(printf '%s' "$INFO" | cut -f1)
if [ "$STATUS" = "MODE_UNSUPPORTED" ]; then
    MODE=$(printf '%s' "$INFO" | cut -f2)
    echo "Modalità '$MODE' non ancora supportata per '$SKILL' (parte 2: utente simulato). Stop." >&2
    exit 2
fi

EVAL_NAME=$(printf '%s' "$INFO" | cut -f2)
DEF_RPQ=$(printf '%s' "$INFO" | cut -f3)
RUN_DIR=$(printf '%s' "$INFO" | cut -f4)
NUM_RUNS="${NUM_RUNS:-$DEF_RPQ}"
PROMPT="$(cat "$RUN_DIR/_prompt.txt")"

echo "Skill $SKILL — eval $EVAL_ID ($EVAL_NAME) — $NUM_RUNS run — mode text"
echo "Output in: $RUN_DIR"
echo "---"
for i in $(seq 1 "$NUM_RUNS"); do
    OUT="$RUN_DIR/run_$(printf '%02d' "$i").txt"
    echo "Run $i/$NUM_RUNS -> $OUT"
    claude -p "$PROMPT" > "$OUT" 2>"$RUN_DIR/run_$(printf '%02d' "$i").err"
done
echo "---"
echo "Fatto. Prossimo: python3 $SCRIPT_DIR/build_digest.py $SKILL"
