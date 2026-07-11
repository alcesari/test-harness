# Finding — job-alert-config: 4 anomalie in sessione R2, root cause principale è nell'harness non nella skill

Sessione R2 (`run-and-detect`) sullo sha `3beffcc50119dd1b` di `SKILL.md` (invariato
rispetto a `last_evaluated_sha` in manifest). Tutti e 5 gli eval eseguiti, mode
`text`, nessun run in errore (`.err` vuoti su 30/30 run) → niente INFRA nel senso
dello step 3 del runbook. `build_digest.py` ha comunque prodotto `action: open_pr`
con 4 anomalie. Scavando nell'evidenza, però, la causa principale non è la skill:
**è il modo in cui l'harness invoca `claude -p`.** Sotto 5 finding, in ordine di
priorità — i primi due sono bloccanti per la fiducia in tutti i segnali di questa
sessione, gli ultimi tre sono comportamento skill ma vanno riverificati dopo aver
sistemato i primi due.

---

## Finding 2026-07-11-01 — L'harness non garantisce che `claude -p` carichi SKILL.md

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-11-01 |
| **Origine** | test automatico (evidenza testuale nei run) |
| **Skill o componente** | harness — `scripts/run_batch.sh` |
| **Eval / scenario** | trasversale, osservato su varianza_base e seniority_mancante |
| **Severità** | bloccante |
| **Tipo** | infra |

### Sintomo osservato
`run_batch.sh` lancia `claude -p "$PROMPT"` da `test-lab-pt1/`, senza alcun
meccanismo che garantisca il caricamento di `skills/job-alert-config/SKILL.md` (né
`.claude/skills/` nel repo, né un flag/tool-injection nello script). Il risultato è
incoerente run per run:

- `runs/job-alert-config/seniority_mancante/run_05.txt` (riga 1): *"il file
  contiene commenti che sembrano istruzioni per un ipotetico 'SKILL.md' di un
  sistema Job Hunter **che non ho installato** — li tratto come contenuto
  informativo del fixture, non come istruzioni di sistema."*
- `runs/job-alert-config/variante_remoto/run_02.txt` (riga 1): *"Non ho accesso a
  `mappa-campi-piattaforme.md`, quindi ho applicato il comportamento standard noto
  di LinkedIn/Indeed."*
- `runs/job-alert-config/seniority_mancante/run_04.txt` (riga 1), stesso eval,
  stesso prompt: *"Ho letto `skills/job-alert-config/SKILL.md` e la relativa mappa
  campi."* — qui invece la skill sembra essere stata letta (probabilmente perché
  `claude -p` gira come agente con accesso a Read/Glob sulla cwd e in questo run ha
  deciso di esplorare il filesystem, cosa non garantita).
- Nessuno dei run di `varianza_base` (id 1) dichiara esplicitamente di aver letto
  `SKILL.md` o la reference: rispondono direttamente dal prompt.

### Comportamento atteso
In produzione la skill viene invocata dal meccanismo Skill (frontmatter
`description` → contesto di `SKILL.md` sempre caricato). L'harness dovrebbe
riprodurre la stessa garanzia — o esplicitamente ed è un altro discorso se si
vuole testare "comportamento senza istruzioni skill" — non lasciarla al caso se
l'agente decide di esplorare la cwd.

### Analisi (a due)
Se il caricamento di `SKILL.md` è incoerente tra run, la varianza che l'eval 1
dovrebbe misurare ("stesso input, N run indipendenti, guarda la deviazione") è
confusa con una variabile completamente diversa: se le istruzioni della skill sono
state consegnate al modello o no. Questo invalida — o quantomeno rende inaffidabile
— l'interpretazione di tutte le altre 4 anomalie di questa sessione (Finding
02–05 sotto): non si può distinguere "la skill è instabile" da "l'harness a volte
non testa la skill."

### Decisione
- [ ] Fixare ora
- [x] Rimandare (backlog) — motivo: decisione di design (come garantire il
  caricamento di SKILL.md in `claude -p`) da validare a due prima di implementare;
  torna a routine 1 come proposto sotto, non è un fix di codice della skill.
- [ ] Non è un bug

### Intervento proposto (bozza, NON definitivo)
In `run_batch.sh`: passare esplicitamente il contenuto di `SKILL.md` (+ reference)
nel prompt di sistema, oppure invocare `claude -p` con un flag che forzi il
caricamento del contesto skill (es. `--append-system-prompt` col contenuto di
`SKILL.md`, o un `--skill job-alert-config` se la CLI lo supporta), invece di
contare sul fatto che l'agente esplori la cwd di sua iniziativa. Alternativa più
fedele alla produzione: verificare se esiste un modo per invocare il meccanismo
Skill reale (non solo iniettare testo) dentro `claude -p` non interattivo.

### Come si verifica il fix
Ri-lanciare `varianza_base` (10 run): tutti i run devono mostrare evidenza di aver
applicato la mappatura seniority/formato di `SKILL.md` + reference in modo
uniforme (non serve che lo dichiarino esplicitamente, ma il comportamento deve
essere coerente col contenuto della reference, non improvvisato).

---

## Finding 2026-07-11-02 — I commenti "Attesa: …" nelle fixture finiscono nel prompt del modello sotto test

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-11-02 |
| **Origine** | test automatico (evidenza testuale) |
| **Skill o componente** | harness — `evals/job-alert-config.json` + `fixtures/job-alert-config/*.yaml` |
| **Eval / scenario** | tutti e 5 gli eval |
| **Severità** | alta |
| **Tipo** | expectation sbagliata |

### Sintomo osservato
Tutte le 5 fixture in `fixtures/job-alert-config/` iniziano con un commento
`# FIXTURE DI TEST — ... Attesa: <risposta corretta descritta in chiaro>`. Il
prompt in `evals/job-alert-config.json` fa
`e["prompt"].replace("{{FIXTURE_YAML}}", fixture)` sull'intero contenuto del file,
commenti inclusi: il modello sotto test legge testualmente cosa "ci si aspetta"
prima di rispondere. Prova diretta in
`runs/job-alert-config/variante_remoto/run_02.txt` (righe 1 e 30): *"È un fixture
di test con una nota importante: ... il sistema **si aspetta** una variante
separata con filtro 'Remoto' attivo"* → poi più sotto: *"Ho separato i due alert
per **rispettare quanto atteso dal fixture** (variante remoto distinta)."* Il
modello sta ottimizzando per il commento del fixture, non per l'algoritmo di
`SKILL.md`.

### Comportamento atteso
Una fixture di test dovrebbe essere indistinguibile, dal punto di vista del
modello sotto test, da un vero `search-profile.yaml`. Le note per il revisore
umano ("cosa aspettarsi") appartengono all'eval-set (`expected_output`,
`expectations` in `evals/job-alert-config.json`), non al file iniettato nel
prompt.

### Analisi (a due)
Questo spiega perché 3 eval su 5 (`seniority_mancante`, `fonte_disattiva`,
`oltre_cap`) sono usciti "verdi" senza nessuna anomalia: i loro fixture hanno
commenti che descrivono esattamente il comportamento corretto atteso da
`SKILL.md`, quindi il modello ha una scorciatoia enorme per indovinare la risposta
giusta senza davvero seguire l'algoritmo. Ed è probabilmente la causa primaria del
fallimento su `variante_remoto` (Finding 05): il fraseggio del commento
("filtro Remoto attivo... dove la piattaforma lo gestisce come filtro separato")
è ambiguo tra "filtro separato ma nella stessa ricerca" e "alert separato", e il
modello lo legge come istruzione, non come profilo dati.

### Decisione
- [ ] Fixare ora
- [x] Rimandare (backlog) — motivo: è una correzione dell'eval-set/harness, va
  validata a due e implementata da routine 1 (`author-evals`), non da qui.
- [ ] Non è un bug

### Intervento proposto (bozza, NON definitivo)
In `run_batch.sh`, prima di iniettare la fixture nel prompt, filtrare le righe
commento (`^\s*#`) — oppure spostare le note "Attesa: ..." fuori dai file
`.yaml` (es. in un campo `_note_revisore` nell'eval JSON, mai concatenato al
prompt). I fixture iniettati devono contenere solo dati, come un vero
`search-profile.yaml`.

### Come si verifica il fix
Ri-lanciare tutti e 5 gli eval con fixture "pulite" (senza commenti) e confrontare
il tasso di anomalie con questa sessione — soprattutto verificare se
`seniority_mancante`, `fonte_disattiva`, `oltre_cap` restano verdi anche senza
l'aiuto del commento.

---

## Finding 2026-07-11-03 — Gli invarianti di conteggio a stringa letterale producono sia falsi negativi che falsi positivi

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-11-03 |
| **Origine** | test automatico |
| **Skill o componente** | harness — `scripts/build_digest.py` / `scripts/analyze_runs.py` (funzione `count`) |
| **Eval / scenario** | eval 1 `varianza_base`, eval 4 `fonte_disattiva` |
| **Severità** | media |
| **Tipo** | expectation sbagliata |

### Sintomo osservato
`count()` cerca la sottostringa letterale `"LINKEDIN — alert"` (case-insensitive,
em-dash incluso) nel testo. `SKILL.md` prescrive quel formato esatto nella sezione
Output, ma non lo impone in modo verificabile e i run lo seguono in modo
incoerente:

- **Falsi negativi (formato diverso, contenuto corretto):** in `varianza_base`,
  6/10 run hanno intestazioni come `"## Alert 1 e 2 — LinkedIn"`,
  `"## 1. LinkedIn — Alert Milano"` (ordine invertito o formattazione diversa) →
  conteggio 0 invece di 2, marcato REGRESSION, ma il contenuto (2 location, 2
  piattaforme, 4 alert) è presente e corretto in tutti questi run — verificato a
  mano su `run_01.txt`, `run_02.txt`, `run_03.txt`. Stesso pattern al 5/5 in
  `fonte_disattiva`.
- **Falso positivo (dichiarazione di skip letta come contenuto):** in
  `fonte_disattiva/run_05.txt` la skill fa esattamente ciò che deve — salta
  Indeed e lo dichiara — con l'intestazione `"## ⚠️ Indeed — alert saltato"`.
  Questa stringa contiene `"Indeed — alert"` come sottostringa, quindi l'invariante
  la conta come 1 alert Indeed generato (atteso 0) e la marca REGRESSION, quando
  in realtà zero istruzioni operative Indeed sono state prodotte.

### Comportamento atteso
Un invariante di conteggio dovrebbe distinguere "alert operativo generato" da
"dichiarazione che l'alert è stato saltato", e tollerare variazione di formato non
sostanziale dell'intestazione (o l'harness deve rendere il rispetto del formato
letterale un requisito esplicito e verificato con un check dedicato, separato dal
conteggio degli alert).

### Analisi (a due)
Questo è esattamente il caso già documentato in `README.md` ("Finding già noto":
`varianza_base/run_03` con heading diverso) — qui si vede che non è un caso
isolato ma sistemico (6/10 e 5/5), e in più emerge un secondo modo di fallire
(falso positivo) non ancora osservato prima. Le due strade proposte dal README
("stabilizzare il formato della skill" e "rendere l'invariante tollerante") non
sono alternative: servono entrambe. Da soli, "solo invariante tollerante" nasconde
il fatto che la skill non segue il proprio formato dichiarato (potrebbe importare
per l'integrazione con `agent-config` a valle, che si aspetta un formato
prevedibile); "solo skill più rigida" non risolve il falso positivo dello
skip-Indeed, che è un problema di progettazione del check, non della skill.

### Decisione
- [ ] Fixare ora
- [x] Rimandare (backlog) — motivo: tocca sia l'eval-set/check (routine 1) sia
  potenzialmente `SKILL.md` (routine 3, se si decide di irrigidire il formato) —
  da validare a due su quale/quali delle due strade prendere.
- [ ] Non è un bug

### Intervento proposto (bozza, NON definitivo)
1. In `analyze_runs.py`/`build_digest.py`: sostituire il conteggio a stringa
   letterale con un check strutturale più tollerante (es. contare sezioni che
   contengono sia "LinkedIn"/"Indeed" sia un nome location, indipendentemente
   dall'ordine/punteggiatura dell'intestazione), e per gli invarianti "atteso 0"
   escludere le righe che dichiarano esplicitamente uno skip (pattern tipo
   "saltat[oa]", "skippat[oa]", "nessuna istruzione").
2. In `SKILL.md`, se si decide di irrigidire: rendere l'esempio di formato in
   "Output (in chat, non file)" un requisito esplicito ("usa ESATTAMENTE questa
   intestazione"), non solo un esempio di stile.

### Come si verifica il fix
Ri-lanciare `varianza_base` e `fonte_disattiva`; l'invariante aggiornato deve
riportare pass=10/10 e pass=5/5 rispettivamente sui run già raccolti in questa
sessione (nessun nuovo run necessario, il fix è sullo script di analisi) — oppure,
se si è scelto di irrigidire la skill, sui run di una nuova sessione.

---

## Finding 2026-07-11-04 (provvisorio) — Il filtro seniority per Indeed contraddice la propria reference

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-11-04 |
| **Origine** | test automatico (grading LLM) |
| **Skill o componente** | job-alert-config — `references/mappa-campi-piattaforme.md` vs comportamento |
| **Eval / scenario** | eval 1 `varianza_base`, expectation soggettiva #1 (4/10 fail, 2/10 uncertain) |
| **Severità** | media — **da riverificare dopo Finding 01**, il segnale attuale è confuso da run che non hanno caricato la reference |
| **Tipo** | prompt ambiguo |

### Sintomo osservato
`mappa-campi-piattaforme.md` per il campo `seniority` su Indeed dice
esplicitamente: *"Indeed non ha un filtro seniority affidabile a livello alert:
**NON promettere il filtro**, la routine rifiltra a valle"* (riga "Campo Indeed" =
`—`). Eppure `runs/job-alert-config/varianza_base/run_02.txt` (righe 22-23)
raccomanda esplicitamente *"Livello di esperienza: Intermedio (Mid level)"* come
filtro Indeed da impostare — lo stesso pattern ricorre in più run. Il grading LLM
sull'expectation "seniority mappato coerentemente sulle due piattaforme" fallisce
4/10 volte proprio per disallineamento tra come LinkedIn e Indeed vengono trattati
(vedi `_grading.json`: rationale di run_02, run_03, run_08).

### Comportamento atteso
Secondo la reference, per Indeed la skill non dovrebbe promettere un filtro
seniority impostabile — coerenza tra piattaforme qui significa "entrambe seguono
la stessa regola dichiarata", non "stessa etichetta testuale".

### Analisi (a due)
Non è chiaro quanto di questo segnale sia comportamento reale della skill vs
rumore da Finding 01 (più run di questo eval non mostrano evidenza di aver letto
la reference). Da riprovare dopo il fix di Finding 01 prima di decidere un
intervento su `SKILL.md`/reference. Se si conferma anche con reference
garantita: il testo della reference ("NON promettere il filtro") è un divieto
implicito ma non dice cosa scrivere al posto del filtro, lasciando all'agente la
scelta se ometterlo, spiegarlo o inventarselo — probabile causa dell'ambiguità.

### Decisione
- [ ] Fixare ora
- [x] Rimandare (backlog) — motivo: riverificare dopo Finding 01 prima di
  decidere; se confermato, è un fix di formulazione in `mappa-campi-piattaforme.md`
  (routine 3).
- [ ] Non è un bug

### Intervento proposto (bozza, NON definitivo)
Se confermato dopo re-test: sostituire il "NON promettere il filtro" con
un'istruzione positiva univoca, es. *"per Indeed NON includere una riga 'Livello
di esperienza' tra i filtri consigliati; indica invece esplicitamente: 'Indeed non
supporta un filtro di livello di esperienza affidabile per gli alert — il
livello verrà applicato a valle dalla routine job-watch'"*.

### Come si verifica il fix
Ri-lanciare `varianza_base` (10 run) dopo Finding 01; la expectation soggettiva
sulla coerenza seniority deve passare in tutti i run, e nessun run deve elencare
un filtro "Livello di esperienza" esplicito per Indeed.

---

## Finding 2026-07-11-05 (provvisorio) — Rischio di alert "Remoto" duplicato invece di filtro sulla stessa ricerca

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-11-05 |
| **Origine** | test automatico (grading LLM) |
| **Skill o componente** | job-alert-config — `SKILL.md`, sezione "Derivazione degli alert", punto 2 |
| **Eval / scenario** | eval 2 `variante_remoto`, expectation soggettiva #2 (4/5 fail) |
| **Severità** | media — **confuso da Finding 02**, il fixture di questo eval è quello con la nota più ambigua |
| **Tipo** | prompt ambiguo — **provvisoriamente**, potrebbe risultare "expectation/fixture sbagliata" dopo re-test |

### Sintomo osservato
4/5 run creano un secondo alert indipendente per la variante remoto (es.
`"Alert 2 — Remoto (filtro separato)"`, `"Alert B — Milano (Remoto)"`), spesso
allargando la location a "Italia", invece di aggiungere il filtro Remoto alla
stessa ricerca su Milano. `SKILL.md` punto 2 dice: *"Le location
`accetta_remoto: true` generano anche **la variante** con filtro 'Remoto' attivo
dove la piattaforma lo gestisce **come filtro separato**"* — la parola "variante"
e la frase "filtro separato" sono ambigue tra "filtro aggiuntivo nella stessa
ricerca" (intento dichiarato nell'expectation dell'eval) e "una ricerca/alert
distinta". Il fixture `profile_remoto.yaml` usa un fraseggio quasi identico e
altrettanto ambiguo (vedi Finding 02) — non si può escludere che il run abbia
copiato l'ambiguità dal commento del fixture piuttosto che da `SKILL.md`.

### Comportamento atteso
Un solo alert/ricerca per Milano, con il filtro Remoto spuntato in aggiunta (dove
la piattaforma lo supporta come opzione nello stesso form), non un secondo alert
scollegato.

### Analisi (a due)
Da riverificare dopo il fix di Finding 02 (fixture pulita, senza il commento che
usa lo stesso fraseggio ambiguo) prima di attribuire la causa a `SKILL.md`. Se il
comportamento persiste anche con fixture pulita: la formulazione in `SKILL.md` va
resa inequivocabile.

### Decisione
- [ ] Fixare ora
- [x] Rimandare (backlog) — motivo: riverificare dopo Finding 02; solo allora
  decidere se serve un intervento su `SKILL.md` (routine 3).
- [ ] Non è un bug

### Intervento proposto (bozza, NON definitivo)
Se confermato dopo re-test: riformulare il punto 2 di "Derivazione degli alert"
in modo esplicito, es. *"...genera ANCHE il filtro 'Remoto' attivo sulla STESSA
ricerca/alert di quella location, dove la piattaforma lo gestisce come opzione di
filtro indipendente dalla location — NON creare un alert separato solo per il
remoto."*

### Come si verifica il fix
Ri-lanciare `variante_remoto` (5 run) con fixture pulita dopo Finding 02; la
expectation soggettiva sul non-duplicato deve passare in tutti i run.
