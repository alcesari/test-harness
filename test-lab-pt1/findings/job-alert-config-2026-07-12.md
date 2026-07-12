# Finding — job-alert-config, run 2026-07-12

Sessione harness: 30 run totali (eval 1 ×10, eval 2-5 ×5). Nessun run in errore
(INFRA pulita). `action = open_pr`, 4 anomalie su 5 eval. Digest completo in
`runs/job-alert-config/DIGEST.md`. Tre problemi distinti sono raggruppati qui
perché scoperti nella stessa sessione; ognuno ha la propria decisione.

---

## Finding 2026-07-12-01 — Heading letterale del template non seguito in modo affidabile

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-12-01 |
| **Origine** | test automatico |
| **Skill o componente** | job-alert-config |
| **Eval / scenario** | eval 1 `varianza_base` (9/10 run), eval 4 `fonte_disattiva` (5/5 run) |
| **Severità** | media |
| **Tipo** | prompt ambiguo / regressione (invariante troppo rigido — da decidere) |

### Sintomo osservato
Gli invarianti di conteggio (`count blocks matching 'LINKEDIN — alert'` /
`'INDEED — alert'`, atteso 2 per piattaforma quando attiva) falliscono quasi
sempre: eval 1 pass=1/10 su LinkedIn, pass=2/10 su Indeed; eval 4 pass=0/5 su
LinkedIn. Esempio (`run_01.txt`, eval 1): la skill produce `## 1. LinkedIn — Job
Alerts` come sezione unica con "ripeti due volte", non due blocchi `LINKEDIN —
alert 1 di 2` / `LINKEDIN — alert 2 di 2`. `fonte_disattiva/run_01.txt` usa
`## Alert LinkedIn — setup` (ordine parole invertito) pur avendo contenuto
corretto (2 alert, Milano+Torino, Indeed correttamente saltato e dichiarato).

### Comportamento atteso
`SKILL.md` sezione "Output (in chat, non file)" prescrive esplicitamente il
formato `LINKEDIN — alert 1 di N` come heading per singolo alert (un blocco per
combinazione ruolo×location), da cui discende il pattern usato dall'invariante.

### Analisi (a due)
Il contenuto sostanziale è quasi sempre corretto (location giuste, filtri
giusti, Indeed saltato quando disattivo) — il fallimento è quasi interamente
di **aderenza letterale al template di heading**, non di logica. Cause
plausibili: (a) `SKILL.md` mostra il template come singolo blocco d'esempio
senza dire esplicitamente "ripeti l'intero blocco per ogni location, non
aggregarle" — il modello a volte aggrega correttamente-nel-contenuto ma in un
formato diverso; (b) l'invariante che conta occorrenze letterali di
`'LINKEDIN — alert'` è fragile a varianti semanticamente equivalenti (case,
ordine parole, "Alert #1" vs "alert 1 di N"). È il caso già annotato nel
README (`varianza_base/run_03`) ma più esteso di quanto lì descritto: non solo
variante di heading, ma a volte struttura diversa (batch vs per-alert).

### Decisione
- [ ] Fixare ora
- [ ] Rimandare (backlog) — motivo:
- [ ] Non è un bug (l'expectation era sbagliata) — correggere l'eval, non la skill

*(lasciato aperto per validazione umana — vedi nota sotto)*

### Intervento proposto (bozza, NON definitivo)
Doppio intervento possibile, da scegliere/combinare in review:
1. **Lato skill**: rendere il template in `SKILL.md` più prescrittivo — es.
   "genera SEMPRE un blocco separato per ogni singola combinazione
   ruolo×location, ripetendo l'intero heading `LINKEDIN — alert N di TOT`,
   anche quando i passi sono identici tra location — non aggregare in un'unica
   sezione narrativa."
2. **Lato eval**: rendere l'invariante tollerante a varianti equivalenti
   (regex case/ordine-insensibile più ampia, o check semantico via grading LLM
   invece di conteggio letterale).

### Come si verifica il fix
Ri-eseguire eval 1 (10 run) ed eval 4 (5 run): invarianti `pass=10/10` e
`pass=5/5` rispettivamente, senza introdurre nuovi fallimenti sulle
expectation soggettive già verdi.

---

## Finding 2026-07-12-02 — Expectation eval 2 contraddittoria su "alert Remoto separato"

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-12-02 |
| **Origine** | test automatico |
| **Skill o componente** | job-alert-config (eval-set) |
| **Eval / scenario** | eval 2 `variante_remoto` |
| **Severità** | alta (blocca la validità dell'eval, non della skill) |
| **Tipo** | expectation sbagliata |

### Sintomo osservato
Grading LLM: expectation soggettiva #2 ("Non viene creato un alert duplicato
separato solo per 'remoto' scollegato dalla location — resta un filtro sulla
stessa ricerca") fallisce in 5/5 run. Ma leggendo i run falliti, 3 su 5
(`run_02`, `run_04`, `run_05`) creano un secondo alert Indeed/LinkedIn per
"Remoto" **esplicitamente motivandolo con la regola di `SKILL.md`** ("le due
piattaforme gestiscono il 'remoto' in modo diverso... LinkedIn/Indeed trattano
Remoto come filtro separato dalla località").

### Comportamento atteso
Qui le fonti di verità si contraddicono:
- `evals/job-alert-config.json`, campo `expected_output` dell'eval: "...compare
  l'indicazione di attivare anche il filtro Remoto **dove la piattaforma lo
  gestisce come filtro separato**" — implica che su alcune piattaforme un
  alert/filtro a parte è legittimo.
- La `expectations[1].text` dello stesso eval vieta esplicitamente un "alert
  duplicato separato... scollegato dalla location".
- `SKILL.md` (sezione "Derivazione degli alert", punto 2) usa la stessa
  formulazione ambigua: "generano anche la variante con filtro 'Remoto' attivo
  dove la piattaforma la gestisce come filtro separato" — non specifica se
  "variante" = stesso alert con un filtro in più, o un alert a sé.
- `references/mappa-campi-piattaforme.md` per Indeed descrive "Remoto" come
  valore testuale nel campo "Dove" (che è mutuamente esclusivo con una città),
  il che tecnicamente RICHIEDE un secondo alert su quella piattaforma per
  coprire sia "Milano" sia "Remoto" — mentre su LinkedIn è un checkbox
  cumulabile nello stesso alert. Il comportamento corretto quindi
  **probabilmente varia per piattaforma**, ma né `SKILL.md` né l'eval lo
  dicono in modo inequivocabile.

### Analisi (a due)
Non è la skill a sbagliare: sta interpretando in modo plausibile un'istruzione
ambigua sia in `SKILL.md` sia nell'eval stesso, e i due campi dell'eval
(`expected_output` vs `expectations`) si contraddicono tra loro. Nota
aggiuntiva sulla fixture: `fixtures/job-alert-config/profile_remoto.yaml` ha in
testa un commento "Attesa: ... filtro Remoto attivo (dove la piattaforma lo
gestisce come filtro separato...)" che è iniettato **verbatim nel prompt**
({{FIXTURE_YAML}}) — non introduce informazione nuova rispetto a `SKILL.md` (è
quasi una citazione), ma è un pattern rischioso: un commento redazionale
dell'autore dell'eval dentro un file che dovrebbe simulare dati reali. Vale per
tutte e 5 le fixture, non solo questa — segnalato qui perché qui l'ambiguità
di fondo lo rende più visibile, ma è un problema di processo che riguarda tutto
l'eval-set.

### Decisione
- [ ] Fixare ora
- [ ] Rimandare (backlog) — motivo:
- [x] Non è un bug (l'expectation era sbagliata) — correggere l'eval, non la skill

*(proposta: torna a routine 1 per chiarire la regola prima; il "non è un bug"
è la lettura di chi scrive, va confermata dall'umano)*

### Intervento proposto (bozza, NON definitivo)
Per routine 1, non per un fix di codice:
1. Decidere esplicitamente, per piattaforma, se "Remoto" è un filtro cumulabile
   nello stesso alert (LinkedIn, via checkbox) o richiede un secondo alert
   (Indeed, se "Dove" non accetta "Milano + Remoto" insieme) — congelarlo come
   ground truth in `references/mappa-campi-piattaforme.md`.
2. Riscrivere `expected_output` ed `expectations` dell'eval 2 per riflettere
   la regola per-piattaforma invece di una regola unica "mai un secondo
   alert".
3. Rivedere le fixture: spostare le note "Attesa: ..." fuori dal contenuto
   YAML iniettato nel prompt (es. campo `note_interna` nell'eval-set, non nel
   file fixture), per evitare che testo redazionale dell'autore dell'eval
   finisca nel materiale che il modello legge come dato di input.

### Come si verifica il fix
Nuovo eval 2 con expectation coerenti; ri-eseguire 5 run; grading soggettivo
allineato alla regola congelata (pass atteso su tutti i run che seguono la
regola corretta, non più un fail forzato dalla contraddizione).

---

## Finding 2026-07-12-03 — Mappatura seniority "medio" incoerente tra LinkedIn e Indeed

| Campo | Valore |
|---|---|
| **ID / data** | 2026-07-12-03 |
| **Origine** | test automatico |
| **Skill o componente** | job-alert-config |
| **Eval / scenario** | eval 1 `varianza_base` (2/10 run, grading LLM) |
| **Severità** | bassa |
| **Tipo** | bug logico |

### Sintomo osservato
Expectation soggettiva #1 ("seniority 'medio' mappato coerentemente su
entrambe le piattaforme secondo la stessa logica") fallisce in 2/10 run.
`run_01.txt`: su Indeed la skill esclude esplicitamente `-Junior -Senior
-Stage` via keyword, mentre su LinkedIn seleziona "Livello medio-alto /
Associate" — criteri diversi (uno escludente, uno inclusivo-verso-l'alto) per
lo stesso valore di input.

### Comportamento atteso
`references/mappa-campi-piattaforme.md`, riga Indeed/seniority: "Indeed non ha
un filtro seniority affidabile a livello alert: **NON promettere il filtro**,
la routine rifiltra a valle." La skill dovrebbe omettere il filtro su Indeed,
non inventare un workaround via keyword-exclusion.

### Analisi (a due)
Variazione minore (2/10), ma la causa è individuabile: il modello a volte non
segue la riga esplicita del reference doc che dice di NON impostare alcun
filtro seniority su Indeed, e improvvisa un proxy. Rischio basso (non rompe
conteggi né porta a alert mancanti) ma è un caso di non conformità al
reference doc citato da `SKILL.md` stesso ("leggilo prima di generare le
istruzioni").

### Decisione
- [ ] Fixare ora
- [ ] Rimandare (backlog) — motivo:
- [ ] Non è un bug (l'expectation era sbagliata) — correggere l'eval, non la skill

*(bassa severità — proposta: rimandare, non blocca la validità funzionale)*

### Intervento proposto (bozza, NON definitivo)
Se si decide di fixare: rendere più esplicito in `SKILL.md` (non solo nel
reference doc) che il filtro seniority va omesso su Indeed, non sostituito con
un proxy improvvisato — es. aggiungere una riga nella sezione "Cosa NON fare".

### Come si verifica il fix
Ri-eseguire eval 1 (10 run), grading LLM su expectation #1: pass atteso
10/10 (o comunque nessun fail dovuto a workaround Indeed).
