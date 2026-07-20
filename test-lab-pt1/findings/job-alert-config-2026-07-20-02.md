# Finding — eval 3 `seniority_mancante` non ha nessun check automatico e ha nascosto lo stesso bug del finding 01

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-20-02 |
| **Origine** | test automatico (routine 2, harness run-and-detect) — osservazione manuale sui run grezzi, non dal digest |
| **Skill o componente** | eval-set `evals/job-alert-config.json` (non la skill) |
| **Eval / scenario** | eval 3 `seniority_mancante`; pattern simile (non verificato in dettaglio qui) sulle expectation `[det]` di eval 2 e eval 5 non coperte da un invariante |
| **Severità** | media |
| **Tipo** | expectation sbagliata (gap di copertura nell'eval-set) |

## Sintomo osservato

`build_digest.py` riporta eval 3 come `status: "ok"`, `anomalies: []`. Ispezionando i run grezzi, però, **3 run su 5 (`run_01`, `run_03`, `run_04`) sono identiche al fallimento del finding 2026-07-20-01**: contengono solo una richiesta di permesso per leggere il reference file, zero righe di istruzioni, zero dichiarazione sull'assenza di seniority. Solo 2/5 run (`run_02`, `run_05`) producono l'output atteso.

Questo non viene rilevato perché:
- l'eval 3 non ha un campo `invariants` (nessun conteggio automatico tipo `LINKEDIN — alert`);
- nessuna delle due `expectations` di eval 3 ha `programmatic_check` contenente le parole "manual"/"llm", quindi `grade_runs.py` non le manda al grader LLM (`subjective_expectations()` le esclude);
- `analyze_runs.py` le etichetta `[det]` (deterministiche) ma non esiste, nel codice, un check deterministico generico per pattern diversi dal conteggio-per-equals di `invariants` — quindi restano solo elencate come testo, mai effettivamente valutate.

Il risultato è che un'expectation scritta con l'intenzione di essere verificabile ("absence of seniority level keywords", "presence of explicit statement about missing seniority") non viene verificata da nessuna parte della pipeline, e un fallimento del 60% delle run passa per "verde".

## Comportamento atteso

Ogni expectation con un `programmatic_check` che non è esplicitamente "manual/LLM grading" dovrebbe risultare in un controllo automatico reale (un `invariants` corrispondente, o un'estensione del meccanismo di check) oppure, se non è meccanicamente esprimibile come conteggio, dovrebbe essere instradata comunque al grader LLM invece di restare non verificata in silenzio.

## Analisi (a due)

Non è un problema della skill job-alert-config: la skill può benissimo comportarsi in modo identico su eval 1/4/5 (dove il gap è coperto da invarianti/LLM) e su eval 3 (dove non lo è) — il sintomo qui è identico al finding 01 (stallo su permesso negato), semplicemente non misurato. Due strade:

1. **Arricchire l'eval-set** (routine 1): aggiungere a eval 3 un `invariants` minimo che verifichi almeno che l'output non sia banalmente vuoto/troppo corto (es. un pattern presente nel formato atteso, tipo `"LINKEDIN — alert"` con `equals: 1`, dato che qui c'è 1 sola combinazione ruolo×location), e/o marcare esplicitamente le due expectation come richiedenti grading LLM (aggiungendo "manual/LLM grading" al `programmatic_check`) così da non lasciarle scoperte.
2. **Rete di sicurezza nel harness**: fare in modo che qualunque run "troppo corta" (es. sotto una soglia di righe, o priva di uno qualunque dei pattern `LINKEDIN — alert` / `INDEED — alert` attesi in base a `fonti`) venga segnalata come anomalia indipendentemente da cosa dichiara l'eval — più robusto ma è una modifica di codice all'harness (`build_digest.py`/`analyze_runs.py`), non solo ai dati dell'eval-set. Da valutare costo/beneficio vs. il rischio di falsi positivi su eval legittimamente brevi.

Segnalo qui perché il guardrail della routine 2 impone di non aggirare un'expectation sospetta ma di riportarla: qui l'expectation in sé non è sbagliata nel contenuto, ma il collegamento tra expectation dichiarata e verifica effettiva manca — competenza di routine 1 (autoring eval-set), eventualmente con una nota per chi tocca gli script dell'harness.

## Decisione
- [ ] Fixare ora
- [ ] Rimandare (backlog) — motivo:
- [ ] Non è un bug (l'expectation era sbagliata) — correggere l'eval, non la skill

## Intervento proposto (bozza, NON definitivo)

In `evals/job-alert-config.json`, eval 3 (`seniority_mancante`): aggiungere un `invariants` minimo (es. `{"pattern": "LINKEDIN — alert", "equals": 1, "label": "alert LinkedIn"}`, dato che la fixture ha 1 sola combinazione ruolo×location) così un run "vuoto" (permesso negato, stallo) venga rilevato come REGRESSION invece di passare inosservato. Verificare se lo stesso gap esiste su altre expectation `[det]` non coperte da invarianti negli altri eval (es. eval 2 expectation #1, eval 4 expectation #2, eval 5 expectation #2/#3) e chiudere anche quelle in un secondo passaggio.

## Come si verifica il fix

Con l'invariante aggiunto, ri-eseguire `python3 scripts/build_digest.py job-alert-config` sugli stessi run già raccolti in questa sessione (`runs/job-alert-config/seniority_mancante/`): l'eval 3 deve risultare `status: "anomaly"` con un conteggio 0/1 per `run_01`, `run_03`, `run_04` — non più `"ok"`.
