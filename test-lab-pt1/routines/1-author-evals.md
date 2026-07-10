# Routine 1 · author-evals — runbook (system prompt del task schedulato)

Abbozza l'eval-set di una skill quando la skill è nuova o è cambiata, e apre una
PR da validare. NON esegue test, NON tocca il codice della skill.

## Condizione di ingaggio (verificala PRIMA di agire)

Per ogni skill nel `skills-manifest.json`, calcola lo sha attuale di `SKILL.md`
(`python3 scripts/harness_lib.py` espone `skill_md_sha`). Ingaggia se:
- `eval_set` non esiste ancora (skill nuova), **oppure**
- lo sha attuale ≠ `last_evaluated_sha` (SKILL.md modificata dall'ultima validazione).

Se nessuna skill soddisfa la condizione, **fermati e riportalo**: non c'è nulla da fare.

## Interruttore modalità (leggilo a monte)

Leggi `mode` dal manifest. Se la skill è nuova e `mode` manca, **inferiscilo**: la
skill produce file o chiama tool/script? → `artifact`; altrimenti → `text`. Registra
l'inferenza nel manifest e **segnalala come domanda aperta** nella PR (va confermata).

- `mode: text` → le fixture sono varianti sintetizzate da `schema-reference.yaml`,
  iniettate inline nel prompt.
- `mode: artifact` → servono anche i copioni dell'**utente simulato** (input scriptati)
  e la cattura di transcript+output. **Questo percorso è parte 2**: se incontri una
  skill artifact, abbozza solo la struttura e fermati dichiarando che l'esecuzione
  artifact non è ancora attiva.

## Passi

1. Leggi `SKILL.md` (e le references) della skill. Estrai le regole esplicite
   dell'algoritmo.
2. Per ogni regola, scrivi una **expectation annotata con la riga di SKILL.md** da
   cui deriva (tracciabilità = garanzia anti-invenzione).
3. Classifica ogni expectation:
   - **deterministica** → `programmatic_check` regex; se è un conteggio, aggiungi un
     `invariants: [{pattern, equals, label}]`.
   - **soggettiva** → marcala `manual/LLM grading` (la valuterà il grader).
4. Genera le **fixture** (text-mode) da `schema-reference.yaml`, una per edge case
   che le regole implicano. Mai dati reali.
5. **Casi di giudizio** (ambiguità la cui risposta è una scelta di design, es.
   conflitto CV-vs-preferenza): NON decidere. Marcali come **domande aperte** con le
   opzioni, da far risolvere all'umano.
6. Apri una **PR** `eval-set: <skill>` con: l'eval-set in bozza, le fixture, e la
   lista di domande aperte. Aggiorna `last_evaluated_sha` **solo** a validazione
   avvenuta (merge), non prima.

## Guardrail

- Mai dati reali, mai il profilo di produzione.
- Non decidere i casi di giudizio: abbozzi e chiedi.
- Mai auto-merge. La PR la valida l'umano.
- Se la skill è artifact-mode: fermati (parte 2), non fingere un eval-set eseguibile.
