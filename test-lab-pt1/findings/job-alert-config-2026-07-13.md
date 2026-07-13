# Finding — harness non garantisce il caricamento di SKILL.md nelle run di `claude -p`

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-13-01 |
| **Origine** | test automatico (routine 2, run-and-detect) |
| **Skill o componente** | `job-alert-config` — ma il problema è nell'harness (`run_batch.sh` + wiring skill), non nella `SKILL.md` |
| **Eval / scenario** | eval 1 `varianza_base` (3 run), eval 4 `fonte_disattiva` (1 run); campione di conferma su eval 2 `variante_remoto`, 3 `seniority_mancante`, 5 `oltre_cap` (1 run ciascuno) |
| **Severità** | alta — invalida la misura di varianza: il segnale che il digest produce non riflette il comportamento della skill |
| **Tipo** | infra |

## Sintomo osservato

`job-alert-config` **non è registrata in nessun percorso che Claude Code carica automaticamente** per una sessione `claude -p` in questo repo:

- nessuna `.claude/skills/` nel repo (né a livello progetto né altrove sotto `test-lab-pt1/`);
- nessuna `.claude/skills/job-alert-config` nell'home dell'utente che esegue l'harness (verificato: solo `session-start-hook` è presente globalmente).

Di conseguenza, `run_batch.sh` invoca `claude -p "<prompt con fixture>"` come sessione "nuda": la skill non viene caricata dal sistema, viene *eventualmente* trovata dal modello solo se il modello decide di propria iniziativa di esplorare il filesystem del repo (ha accesso agli strumenti perché gira dentro `test-lab-pt1/`).

Evidenza concreta su 3 run identiche dell'eval 1 (stesso prompt, stessa fixture `profile_base.yaml`):

```
run_01.txt: alert LinkedIn=0 (atteso 2)  alert Indeed=1 (atteso 2)
run_02.txt: alert LinkedIn=0 (atteso 2)  alert Indeed=0 (atteso 2)
run_03.txt: alert LinkedIn=0 (atteso 2)  alert Indeed=0 (atteso 2)
```

Nessuna delle 3 run usa l'heading richiesto (`LINKEDIN — alert N di M`); ognuna inventa un formato diverso (tabelle, `## Alert 1-2 — LinkedIn`, varianti "Alert A/B"...). Stesso pattern sull'eval 4 (`fonte_disattiva`, run_01: LinkedIn=0).

Il campione di conferma sugli altri 3 eval mostra il meccanismo esatto: nella run `seniority_mancante` il modello scrive esplicitamente *"Ho letto `skills/job-alert-config/SKILL.md` e la mappa campi piattaforme"* — in quella run, e solo in quella, l'output rispetta l'algoritmo e il formato dichiarati nella skill (vincoli critici in testa, gestione seniority mancante corretta, heading `LINKEDIN — alert 1 di 1`). Nelle altre run il modello non esplora il repo e risponde di sua iniziativa, in modo comunque ragionevole ma non conforme al contratto della skill.

`build_digest.py` classifica questo come `REGRESSION` (invariante di conteggio violato) perché non ha modo di distinguere "la skill ha sbagliato la logica" da "la skill non è mai stata caricata". `action = open_pr` è quindi tecnicamente corretto (c'è un'anomalia concreta), ma la causa non è nella logica di `job-alert-config`.

## Comportamento atteso

Ogni run dell'harness dovrebbe eseguire realmente la skill sotto test — cioè `SKILL.md` (+ `references/mappa-campi-piattaforme.md`) deve essere caricato in modo deterministico ad ogni invocazione, non a discrezione del modello. È la precondizione implicita di tutto il documento (`README.md`, sezione "Attivazione (prossimi passi)": punto 2, *"Un giro supervisionato in Claude Code per confermare l'auth di `claude -p`"* — l'auth risulta confermata, ma il caricamento della skill no) e del design dell'eval-set stesso (gli `invariants` assumono l'output nel formato esatto dichiarato in `SKILL.md`).

## Analisi (a due)

Ipotesi principale: il repo (`test-harness/test-lab-pt1`) non è ancora stato attivato secondo i passi descritti nel README (push sotto `job-hunter/test-harness/`, dove presumibilmente esiste già un `.claude/skills` con le skill del progetto Job Hunter registrate). In questo checkout standalone quella wiring non c'è, quindi la routine 2 è stata comunque schedulata/ingaggiata (condizione di ingaggio soddisfatta: eval-set validato, nessun `DIGEST.json` per lo sha corrente) prima che l'attivazione fosse completata.

Alternative per il fix (da valutare, costo/rischio):

1. **Registrare la skill dove Claude Code la carica automaticamente** — es. `.claude/skills/job-alert-config` (symlink o copia di `skills/job-alert-config`) nel repo o nell'ambiente che esegue `claude -p`. Costo basso, ma dipende da dove finirà davvero il repo (coerente col punto 1 del README "Attivazione").
2. **Rendere `run_batch.sh` esplicito**: invece di affidarsi al caricamento automatico, iniettare il contenuto di `SKILL.md` (+ reference) nel prompt stesso, come già si fa per la fixture (`{{FIXTURE_YAML}}`). Più portabile (non dipende da dove gira l'harness), ma allontana la run dal caso reale (in produzione la skill si carica per nome, non per testo incollato) — rischio di misurare un comportamento diverso da quello che l'utente vedrà davvero.
3. **Non correggere l'harness ma allentare gli invarianti**: scartato — nasconderebbe il problema reale invece di risolverlo, e gli invarianti sono lì apposta per intercettare deviazioni di formato.

Nessuna delle run ha comunque prodotto errori (`.err` sempre vuoti) e l'auth di `claude -p` funziona: non è quindi il problema INFRA "classico" previsto nella Sanità del runbook (auth/rate-limit), ma un gap di wiring dell'harness. Va comunque trattato con la stessa cautela: **non è un segnale sul comportamento della skill**, e i due "REGRESSION" di questo digest non vanno interpretati come bug di `job-alert-config`.

## Decisione

- [ ] Fixare ora
- [ ] Rimandare (backlog) — motivo:
- [ ] Non è un bug (l'expectation era sbagliata) — correggere l'eval, non la skill

_(lasciato all'umano — non è la routine 2 a decidere)_

## Intervento proposto (bozza, NON definitivo)

Opzione 1 sopra (wiring skill) sembra la più coerente col design dichiarato nel README ("Attivazione, punto 1"): completare l'attivazione prima di far girare altre sessioni di harness. Se il repo resterà standalone più a lungo, valutare l'opzione 2 come ripiego esplicito in `run_batch.sh`, documentando che si tratta di un'iniezione di contesto e non di un vero caricamento skill. In entrambi i casi, una volta corretto il wiring, questa sessione di run (11 run totali, eval 1/2/3/4/5) va rigettata e rieseguita da zero: i dati raccolti oggi non sono utilizzabili come baseline di varianza.

## Come si verifica il fix

Ri-eseguire `./scripts/run_batch.sh job-alert-config 1 10` (+ edge case) dopo il fix di wiring e controllare che **tutte** le run producano l'heading `LINKEDIN — alert` / `INDEED — alert` (conteggio coerente con l'invariante), indipendentemente dal fatto che il modello esplori o meno il repo di sua iniziativa. Solo a quel punto ha senso rivalutare se ci sono anomalie di comportamento reali.
