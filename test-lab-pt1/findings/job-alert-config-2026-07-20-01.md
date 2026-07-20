# Finding — Comportamento incoerente e frequentemente vuoto quando la lettura del reference file viene negata

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-20-01 |
| **Origine** | test automatico (routine 2, harness run-and-detect) |
| **Skill o componente** | job-alert-config |
| **Eval / scenario** | eval 1 `varianza_base`, eval 2 `variante_remoto`, eval 4 `fonte_disattiva`, eval 5 `oltre_cap` (e, non rilevato dall'harness, anche eval 3 `seniority_mancante` — vedi finding 2026-07-20-02) |
| **Severità** | bloccante |
| **Tipo** | bug logico / prompt ambiguo |

## Sintomo osservato

Su 30 run totali (10+5+5+5+5, `claude -p` non interattivo, sha SKILL.md `3beffcc50119dd1b`), **23/30 (77%)** producono come UNICO output una richiesta di autorizzazione a leggere `references/mappa-campi-piattaforme.md` della skill, senza alcuna istruzione operativa (nessun alert, nessuna checklist). Tasso di stallo per eval:

- `varianza_base`: 10/10 run stallate
- `variante_remoto`: 3/5
- `seniority_mancante`: 3/5
- `fonte_disattiva`: 3/5
- `oltre_cap`: 4/5

Esempi testuali (run diverse, stessa fixture, stesso prompt):

- run_01 `varianza_base`: *"Serve il tuo permesso per leggere il file di riferimento della skill (`mappa-campi-piattaforme.md`) con le mappature esatte dei filtri per LinkedIn/Indeed. Puoi approvarlo?"* — fine output, 1 riga.
- run_03 `fonte_disattiva`: *"Aspetto la tua conferma per leggere il file di riferimento della skill (`mappa-campi-piattaforme.md`) prima di generare le istruzioni."* — fine output, 1 riga.

Nelle run rimanenti (23%), a fronte dello stesso permesso negato, la skill si comporta diversamente e produce comunque l'output completo, dichiarando il limite:

- run_02 `seniority_mancante` (48 righe): *"Non sono riuscito a caricare il file di riferimento della skill con le mappature esatte dei campi (...) — il sandbox di questa sessione blocca la lettura fuori dalla working directory (...)"* seguito da checklist LinkedIn/Indeed completa e corretta.
- run_05 `oltre_cap` (39 righe): dichiara il limite e **procede comunque** usando le convenzioni standard delle piattaforme, mostrando l'elenco completo e chiedendo dove tagliare (verdetto grader: pass).

Questo spiega tutte e 4 le anomalie riportate da `build_digest.py`:
- REGRESSION eval 1 (0/10 run con alert LinkedIn/Indeed conteggiati, atteso 2 ciascuno — perché 10/10 stallate).
- REGRESSION eval 4 (run_03/04/05 con 0 alert LinkedIn — le 3 run stallate).
- BEHAVIOR eval 1 (#1 seniority coerente: fallita in 9/10 — impossibile giudicare coerenza su output che non contengono alcuna mappatura).
- BEHAVIOR eval 5 (#1 nessun taglio silenzioso: fallita in 3/5 — le run stallate non mostrano né l'elenco né la domanda di taglio, quindi il grader le marca `fail` perché "non c'è evidenza" che la skill segnali il taglio, anche se in realtà non hanno prodotto nulla).

## Comportamento atteso

La SKILL.md (sezione "Output", riga 57) dice: *"Le mappature esatte campo-per-campo (...) sono in `references/mappa-campi-piattaforme.md`: leggilo prima di generare le istruzioni."* — un'istruzione imperativa a leggere il file, ma **senza alcuna indicazione su cosa fare se la lettura non è disponibile o viene negata**. Il risultato osservato è che il modello risolve questa ambiguità in due modi incompatibili a seconda della run: a volte si ferma e aspetta un'autorizzazione che, in un contesto non interattivo (routine schedulata, `claude -p`), non arriverà mai; a volte procede con le proprie conoscenze di dominio e lo dichiara esplicitamente (comportamento coerente con la sezione "Cosa NON fare" della SKILL.md, che vieta di *inventare* dati mancanti dal profilo ma non dice nulla sul reference file).

Il comportamento "fermarsi e produrre zero output utile" viola lo scopo dichiarato della skill (produrre sempre istruzioni operative, o dichiarare esplicitamente perché non può) ed è particolarmente grave perché la skill è pensata anche per essere invocata da altre routine automatiche (`agent-config` passo 5, dopo `job-search-profile`) — un contesto plausibilmente non interattivo come quello di questo harness, dove uno stallo del genere produce silenzio totale a valle.

## Analisi (a due)

Due letture non mutuamente esclusive:

1. **Ambiguità nella SKILL.md**: l'istruzione "leggilo prima di generare le istruzioni" non specifica un fallback. Un'istruzione più esplicita (tipo: "se il file non è leggibile per qualunque motivo — permesso negato, sandbox, file mancante — NON fermarti ad aspettare un'autorizzazione: procedi con le convenzioni standard delle piattaforme descritte di seguito e dichiaralo esplicitamente all'utente in testa alla risposta") probabilmente convergerebbe il comportamento verso il ramo "buono" osservato nel 23% dei casi. Costo: piccola modifica a SKILL.md, rischio basso, ma nessuna garanzia che elimini del tutto la varianza (è comunque affidata all'interpretazione del modello).
2. **Limite dell'harness/ambiente di test**: `run_batch.sh` invoca `claude -p "$PROMPT"` senza alcuna modalità di permessi (né `--dangerously-skip-permissions` né un allow-list per la lettura dei file della skill stessa). In una sessione interattiva reale l'utente vedrebbe il prompt di approvazione e lo confermerebbe in 1 secondo; qui non può arrivare mai. Non è chiaro se in produzione (routine reali, non interattive) valga la stessa restrizione — se sì, il problema è strutturale e non risolvibile lato SKILL.md da solo. Costo/rischio: richiede capire come le routine reali invocano le skill (permessi pre-autorizzati? working directory diversa?) prima di decidere se il fix vada nell'harness, nella skill, o in entrambi.

Non è "l'eval che sbaglia": le expectation (2 alert per piattaforma, niente tagli silenziosi, coerenza seniority) sono ragionevoli e testano esattamente il comportamento promesso dalla SKILL.md.

## Decisione
- [ ] Fixare ora
- [ ] Rimandare (backlog) — motivo:
- [ ] Non è un bug (l'expectation era sbagliata) — correggere l'eval, non la skill

## Intervento proposto (bozza, NON definitivo)

Due interventi complementari, da valutare entrambi in review (non implementati qui):

1. **SKILL.md**, sezione "Output" (riga ~57): aggiungere una regola esplicita di fallback quando `references/mappa-campi-piattaforme.md` non è leggibile (permesso negato, sandbox, file assente): non attendere un'autorizzazione, procedere con le convenzioni standard delle due piattaforme già note al modello, e dichiararlo in testa alla risposta. Eventualmente aggiungerla anche a "Cosa NON fare" come corollario di "non fermarsi in attesa quando non è un dato mancante dal profilo ma un problema di accesso a un file di supporto".
2. **Harness** (`scripts/run_batch.sh`): valutare se autorizzare esplicitamente la lettura dei file della skill stessa (es. `--add-dir` sulla cartella skill, o un allow-list mirato) in modo che il test misuri il comportamento della skill sul contenuto, non la sua gestione di un permesso che nell'harness non potrà mai essere concesso. Questo è più un intervento sul rigore del test che sulla skill, va deciso a parte.

## Come si verifica il fix

Ri-eseguire `./scripts/run_batch.sh job-alert-config 1 10` (e idealmente gli altri 4 eval con `runs_per_query` di default) sullo stesso sha (o sha aggiornato) di SKILL.md: il tasso di run che si fermano chiedendo un permesso deve scendere a 0/N, e gli invarianti di conteggio (`LINKEDIN — alert` == 2, `INDEED — alert` == 2 dove atteso) devono tornare verdi su tutte le run.
