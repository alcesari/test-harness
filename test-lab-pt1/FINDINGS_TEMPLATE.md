# Finding — <titolo sintetico del problema>

Template di analisi funzionale del loop di fix. Un finding = un problema
identificato (dai test automatici, da un test manuale, o da una segnalazione
utente). Va compilato prima di decidere se e come intervenire.

| Campo | Valore |
|---|---|
| **ID / data** | AAAA-MM-GG-nn |
| **Origine** | test automatico / test manuale / segnalazione utente |
| **Skill o componente** | es. job-alert-config |
| **Eval / scenario** | es. eval 5 `oltre_cap`, oppure "N/A" |
| **Severità** | bloccante / alta / media / bassa |
| **Tipo** | bug logico / infra / prompt ambiguo / expectation sbagliata / regressione |

## Sintomo osservato
Cosa è successo, con evidenza concreta (frammento di output, run, conteggio). Non
interpretazioni: fatti.

## Comportamento atteso
Cosa avrebbe dovuto fare, e da quale regola dichiarata (riga della SKILL.md o
expectation dell'eval) discende l'attesa.

## Analisi (a due)
Ipotesi sulla causa. Se il fix non è ovvio, elencare le alternative con il loro
costo/rischio. Qui si decide **se** vale la pena fixare adesso.

## Decisione
- [ ] Fixare ora
- [ ] Rimandare (backlog) — motivo:
- [ ] Non è un bug (l'expectation era sbagliata) — correggere l'eval, non la skill

## Intervento proposto (bozza, NON definitivo)
Descrizione del cambiamento minimo. Se tocca una SKILL.md: quale sezione/regola.
Se tocca un eval: quale expectation e perché. La modifica vera si valuta in review
sulla PR — questo è solo il punto di partenza.

## Come si verifica il fix
Quale run/eval deve tornare verde per considerare chiuso il finding.
