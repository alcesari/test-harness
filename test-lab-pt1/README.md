# test-lab-pt1 — harness di test per le skill Job Hunter (parte 1)

Repo self-contained per il sistema di test delle skill Job Hunter. Misura la
stabilità di una skill con N run indipendenti, giudica in automatico i punti
soggettivi, e struttura il lavoro in **tre routine** con un gate umano per stadio.
Skill sotto test in questa tornata: **`job-alert-config`** (output di solo testo →
`mode: text`).

## Architettura: 3 routine, 3 condizioni di ingaggio, 1 gate per stadio

Ogni routine è un system-prompt schedulato (in `routines/`) che **prima verifica la
propria condizione di ingaggio**, poi agisce. Le prime due leggono a monte
l'**interruttore modalità** (`mode` nel manifest), che cambia quali fixture/azioni
servono.

| # | Routine | Ingaggia quando… | Legge mode | Produce |
|---|---|---|---|---|
| 1 | `author-evals` | skill nuova o `SKILL.md` cambiata | sì | PR **eval-set** (con domande aperte) |
| 2 | `run-and-detect` | eval-set validato | sì | PR **finding** (diagnosi + fix proposto) |
| 3 | `fix-apply` | finding validato | no | PR **fix** (diff + eval verde) |

Il flusso: skill cambia → R1 abbozza gli eval → **tu validi** → R2 esegue e, se
trova un'anomalia, apre un finding → **tu decidi** → R3 implementa la fix e la prova
verde → **tu mergi**. La macchina esegue e giudica; l'umano valida a ogni stadio.
Mai auto-merge.

## Interruttore modalità

- **`text`** — la skill produce solo testo. Fixture sintetizzate da
  `schema-reference.yaml` e iniettate inline. Grader sul testo. **Attivo qui.**
- **`artifact`** — la skill produce file / chiama tool. Servono utente simulato
  (input scriptati) e grading su transcript+output. **Parte 2** (per `agent-config`):
  dichiarato nel manifest e stubbato negli script (`run_batch.sh` esce con codice 2).

## Riuso vs pezzo nuovo

Authoring degli eval e grader sono in **riuso da skill-creator** (`grader.md` critica
anche gli eval stessi). L'unico pezzo nuovo qui è la **misura di varianza a config
fissa**, che skill-creator non fa.

## Struttura

```
test-lab-pt1/
├── skills-manifest.json       fonte di verità: per skill → mode, path, eval_set, sha, stato
├── schema-reference.yaml      schema ANONIMO da cui si sintetizzano le fixture (mai dati reali)
├── FINDINGS_TEMPLATE.md       template di analisi funzionale di ogni problema
├── routines/
│   ├── 1-author-evals.md      system prompt routine 1
│   ├── 2-run-and-detect.md    system prompt routine 2
│   └── 3-fix-apply.md         system prompt routine 3
├── evals/job-alert-config.json  eval-set (expectations + invarianti di conteggio)
├── fixtures/job-alert-config/   5 fixture sintetiche
├── prompts/grader.md            rubrica del grader LLM (soggettive)
├── scripts/
│   ├── harness_lib.py         manifest, path, mode, sha — usato da tutti
│   ├── run_batch.sh           ./run_batch.sh <skill> <eval_id> [n]  — IN CLAUDE CODE
│   ├── analyze_runs.py        check deterministici (invarianti) — generico
│   ├── grade_runs.py          grading LLM soggettive (--mock per dry-run)
│   └── build_digest.py        digest + action ok|open_pr, per skill
├── skills/job-alert-config/   la skill sotto test
└── runs/<skill>/<eval>/       output delle run (git-ignored)
```

## Come si esegue (in Claude Code)

Tutti gli script prendono `<skill>` come primo argomento e leggono i path dal
manifest: nessun percorso hardcoded.

```bash
./scripts/run_batch.sh job-alert-config 1 10     # varianza, 10 run
./scripts/run_batch.sh job-alert-config 2 5      # edge case (2..5)
python3 scripts/build_digest.py job-alert-config          # digest completo
python3 scripts/build_digest.py job-alert-config --mock   # dry-run senza LLM
```

`build_digest` scrive `runs/<skill>/DIGEST.md` e `DIGEST.json`. `action = open_pr`
se: un run in errore (INFRA), una expectation soggettiva fallita (BEHAVIOR), o un
invariante di conteggio violato (REGRESSION).

## Cosa NON c'è, di proposito

- **Nessun dato reale**: `master-profile`/`search-profile` di Alberto esclusi;
  fixture sintetizzate da `schema-reference.yaml`.
- **Niente lettura da Google Drive** (variante "fedele"): era un'eccezione
  esplorativa, qui il processo standard passa gli input inline.
- **Artifact-mode non attivo**: dichiarato ma stubbato → parte 2.

## Confine di delega

Le routine abbozzano quasi tutto (input, expectation deterministiche, scoperta di
edge case). **Non** decidono la verità sui casi di giudizio: quella è una scelta di
design, marcata come domanda aperta nella PR. L'umano risponde una volta e la
risposta si **congela** come ground truth. Da lì il loop gira non supervisionato,
finché il design della skill non cambia.

## Finding già noto

`varianza_base/run_03` produce il contenuto giusto ma con heading diverso
(`## LINKEDIN — 2 alert`), che l'invariante di conteggio non intercetta → segnalato
come anomalia. Da decidere a due: stabilizzare il formato della skill, rendere
l'invariante tollerante, o entrambi. Caso-scuola del gate umano.

## Attivazione (prossimi passi)

1. Push in `albices/job-hunter` sotto `test-harness/` (elimina a mano il puntatore
   `ROUTINE.md`).
2. Un giro supervisionato in Claude Code per confermare l'auth di `claude -p`.
3. Crea **tre task schedulati**, uno per runbook in `routines/`.
4. Parte 2: attiva artifact-mode + utente simulato per `agent-config`.
