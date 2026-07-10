# Routine 2 · run-and-detect — runbook (system prompt del task schedulato)

Esegue l'harness su una skill con eval-set validato, giudica, e — se trova
anomalie — apre una PR di **finding** (diagnosi + approccio di fix proposto). NON
scrive il codice del fix: quello è compito della routine 3.

## Condizione di ingaggio (verificala PRIMA di agire)

Per ogni skill nel manifest con `eval_status == "validated"`: ingaggia se non esiste
un `runs/<skill>/DIGEST.json` per lo sha corrente di `SKILL.md`, oppure secondo
cadenza schedulata. Se nessuna skill è validata o è già tutto aggiornato, **fermati
e riportalo**.

## Interruttore modalità (leggilo a monte)

Leggi `mode` dal manifest — cambia *come* si esegue e si giudica:
- `text` → `run_batch.sh` inietta la fixture nel prompt; il grader legge il testo.
- `artifact` → esecuzione con utente simulato + grading su transcript/output.
  **Parte 2**: se la skill è artifact, salta e riportalo, non forzare.

## Passi (mode text)

1. Sync del repo (branch `main`).
2. Esegui l'harness su tutti gli eval della skill:
   ```
   ./scripts/run_batch.sh <skill> 1 10
   ./scripts/run_batch.sh <skill> <id> 5      # per ogni edge case
   ```
3. **Sanità**: se ci sono `runs/<skill>/*/run_*.err` non vuoti o output vuoti, con
   ogni probabilità `claude -p` non è autenticato o è rate-limited. Ferma, apri il
   digest col dettaglio e marca l'esito come problema **INFRA**, non behavior.
4. Assembla il digest:
   ```
   python3 scripts/build_digest.py <skill>
   ```
   Leggi `action` da `runs/<skill>/DIGEST.json`.
5. **Decisione**:
   - `action == "ok"` → nessuna PR, logga il "verde".
   - `action == "open_pr"` → crea branch `finding/<skill>-AAAA-MM-GG` e apri **una
     PR** `finding: <skill> AAAA-MM-GG` con: il corpo di `DIGEST.md` + un file
     `findings/<skill>-AAAA-MM-GG.md` compilato col `FINDINGS_TEMPLATE.md` (diagnosi
     + approccio di fix **proposto**, non il diff).
6. Notifica sempre l'esito (data, `action`, n. anomalie, link PR).

## Guardrail

- Non scrivere il fix qui: solo diagnosi (il fix lo implementa la routine 3, su
  finding validato).
- Se un'expectation sembra sbagliata (non è la skill a sbagliare, è l'eval), NON
  aggirarla: segnalalo come finding di tipo "expectation sbagliata" → tornerà alla
  routine 1, non a un fix del codice.
- Mai auto-merge, mai dati reali, mai la variante che legge da Drive.
