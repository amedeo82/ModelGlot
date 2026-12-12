# Piano di implementazione: qualificazione dei limiti delle integrazioni desktop e CLI

Status: proposed; nessuno degli step di questo piano è implementato
Data: 2026-12-12
Indice: [`implementation-plan-index.md`](implementation-plan-index.md)
Piani collegati: [`chatgpt-desktop-codex-desktop-integration-implementation-plan.md`](chatgpt-desktop-codex-desktop-integration-implementation-plan.md), [`claude-desktop-gateway-login-implementation-plan.md`](claude-desktop-gateway-login-implementation-plan.md), [`claude-desktop-connectors-implementation-plan.md`](claude-desktop-connectors-implementation-plan.md)
Audience: maintainers and contributors

## Obiettivo

Chiudere in modo verificabile sei limiti reali emersi dal confronto tra le superfici ModelGlot e
l'upstream storico: qualificazione live di Codex/ChatGPT Desktop, lifecycle reversibile di Claude
Desktop, visibilità Admin e copertura smoke di Antigravity, semantica del catalogo Antigravity e
centralizzazione dei requisiti minimi di versione dei client.

Il piano non duplica i piani CODEX e GATEWAY: ne consolida le dipendenze, gli acceptance gate e la
sequenza. L'implementazione resta distribuita nei piani specialistici; questo documento impedisce
che un limite venga dichiarato risolto mentre il piano proprietario è ancora aperto.

## Limiti rilevati

| ID | Limite | Evidenza corrente | Stato | Piano proprietario |
| --- | --- | --- | --- | --- |
| G01 | Codex/ChatGPT Desktop non è formalmente qualificato live | S01, S05, S08 e S11 sono manuali o dipendenti dalla pubblicazione reale del catalogo | Aperto | CODEX S01/S05/S08/S11 |
| G02 | Il lifecycle Claude Desktop non è reversibile | Disconnect elimina il profilo ModelGlot e non ripristina un profilo nativo precedente | Parziale | GATEWAY S0–S4 |
| G03 | Antigravity è session-only e non ha una card Admin persistente | Il launcher usa settings temporanei e il client non espone route Admin Antigravity | Aperto | Questo piano, G3.1 |
| G04 | Antigravity non è presente nel feature inventory smoke | Esiste il test live `smoke/product/test_antigravity_cli_live.py`, ma manca una voce in `smoke/features.py` | Aperto | Questo piano, G3.2 |
| G05 | Antigravity usa l'etichetta catalogo `responses` mentre parla il protocollo Gemini | `agy.py` usa `catalog_view="responses"` e invia il traffico inference tramite l'ingresso Gemini | Aperto | Questo piano, G3.3 |
| G06 | I requisiti minimi di versione sono distribuiti tra launcher e smoke inventory | Pi, Cline, Hermes, DSH, Grok Build, Muse Code e Antigravity dichiarano soglie in punti diversi | Parziale | Questo piano, G4.1–G4.2 |

I limiti G03 e G05 sono ereditati dall'upstream, ma la responsabilità di correttezza e di
qualificazione resta di ModelGlot. L'upstream non è un'autorità per capability, versioni o
comportamenti non verificati.

## Regole di esecuzione

1. **Nessuna dichiarazione anticipata di supporto.** Un test deterministico, uno smoke test o uno
   script non rendono qualificato un client live.
2. **Un solo piano proprietario per ogni comportamento.** CODEX e GATEWAY restano le fonti
   autorevoli per i loro acceptance gate; questo piano traccia solo la dipendenza e la chiusura
   end-to-end.
3. **Qualificazione separata dalla codifica.** Ogni riga live registra client, versione, OS,
   risultato e confine di reload. Uno skip non è un pass.
4. **Nessuna credenziale negli artefatti.** Matrici, log e report non contengono token, cookie,
   header di autenticazione o configurazioni private.
5. **Nessuna credenziale persistente per Antigravity.** Il modello session-only deve preservare la
   privacy nativa e non viene trasformato in un'integrazione persistente senza una decisione
   esplicita e una sua verifica.
6. **Nessuna modifica ai provider o al request path.** Questo piano qualifica le superfici
   cliente; non modifica routing provider, traduzione protocollo o fallback.
7. **Le soglie di versione devono essere eseguibili.** Un requisito minimo deve avere una sola
   sorgente autorevole, un confronto corretto e un test di confine.
8. **Il rollback deve preservare il client nativo.** Le modifiche non devono sostituire o
   cancellare configurazioni native non possedute da ModelGlot.

## Wave 0 — Baseline e decisioni

### G0.1 — Riconciliare piano, indice ed evidenze

**Stato:** aperto.

**Attività:**

1. Registrare in questo piano gli step CODEX S01/S05/S08/S11 e GATEWAY S0.2/S1.1–S4.3 che
   contribuiscono alla chiusura dei limiti G01 e G02.
2. Correggere l'indice perché non presenti questi gate come già superati.
3. Separare nell'indice `implementato`, `parziale`, `qualificato live` e `aperto`.
4. Conservare i riferimenti alle evidenze esistenti senza duplicarne il contenuto.

**Acceptance:** ogni gap ha un solo piano proprietario, uno stato e un acceptance gate verificabile.

### G0.2 — Baseline reale di Antigravity

**Stato:** aperto; gate manuale.

**Attività:**

1. Registrare le versioni Windows, macOS e Linux di Antigravity CLI effettivamente disponibili.
2. Verificare il formato dell'output `--version` e il comportamento della soglia 1.5.9.
3. Verificare quali richieste di catalogo e quali wire protocol usa Antigravity 1.5.9+ per
   discovery, testo, tool call e tool output.
4. Verificare se `/v1/models?view=responses` filtra modelli o capability in modo diverso da
   `/v1/models?view=messages` e dall'eventuale vista Gemini.
5. Definire il ruolo della card Admin: stato/installazione/versione, istruzione di avvio e refresh
   del catalogo. Non sono ammesse azioni che scrivano persistentemente credenziali native.
6. Conservare il comportamento session-only come baseline; un'eventuale configurazione persistente
   richiede un piano separato.

**Acceptance:** la matrice distingue protocollo inference, proiezione del catalogo e persistenza
della configurazione, con risultati riproducibili e senza segreti.

## Wave 1 — Codex e ChatGPT Desktop live

### G1.1 — Matrice client e reload

**Stato:** aperto; implementato nel piano CODEX come S01.

**Attività:** eseguire CODEX S01 su almeno una versione reale della ChatGPT desktop app e del
Codex client legacy, registrando Connect, Refresh, Disconnect, riavvio e tool loop. Questo piano non
introduce un secondo protocollo di test.

**Acceptance:** la matrice CODEX S01 soddisfa i propri criteri e distingue CLI, IDE e desktop.

### G1.2 — Tool loop e catalogo version-aware

**Stato:** aperto; implementato nel piano CODEX come S05, S08 e S11.

**Attività:**

1. eseguire CODEX S05 sul tool loop Responses;
2. sbloccare CODEX S08 dopo NAMES S5.1 e validare il catalogo per versione client;
3. chiudere CODEX S11 solo quando S01–S08 e S10 sono completati; S09 resta opzionale.

**Acceptance:** un client desktop reale completa testo e tool loop, scopre il catalogo pubblicato e
ricarica correttamente dopo refresh e riavvio.

## Wave 2 — Lifecycle reversibile di Claude Desktop

### G2.1 — Journal e ripristino nativo

**Stato:** aperto; implementato nel piano GATEWAY come S0.2–S2.4.

**Attività:** eseguire il piano GATEWAY per catturare lo stato nativo, scrivere il journal prima delle
mutazioni, preservare `hybridPointer` e `deploymentMode`, e ripristinare il profilo nativo su
Disconnect. Un Disconnect distruttivo non può chiudere G02.

**Acceptance:** Connect → profilo nativo → Disconnect ripristina il profilo, il pointer e la modalità
precedenti, con cleanup interruptibile e verificato.

### G2.2 — UI, documentazione e qualificazione

**Stato:** aperto; implementato nel piano GATEWAY come S3.1–S4.4.

**Attività:** aggiornare stato Admin, copy, README e runbook; eseguire la matrice live del lifecycle
su ogni versione Desktop supportata. La qualificazione connector S2.3 dei piani CONNECTORS resta
un gate distinto e non chiude il lifecycle gateway.

**Acceptance:** UI e documentazione descrivono il comportamento effettivo e ogni riga live è
riproducibile.

## Wave 3 — Antigravity

### G3.1 — Card Admin persistente e onesta

**Stato:** aperto.

**Outcome:** Antigravity è visibile nell'Admin come integrazione session-only. La card mostra
installazione, versione, readiness del catalogo e istruzioni di avvio/refresh senza dichiarare una
connessione persistente che non esiste.

**Attività:**

1. Aggiungere un modello runtime read-only per lo stato Antigravity, riusando il resolver del
   launcher e senza duplicare il catalogo provider.
2. Aggiungere una card Admin persistente e un'azione allowlisted di refresh/validazione, se il
   baseline G0.2 conferma che è utile e sicura.
3. Non offrire Connect/Disconnect persistente per Antigravity finché il piano non implementa un
   journal e un rollback nativo.
4. Mostrare in modo esplicito che le impostazioni native e la cronologia sopravvivono alla sessione.
5. Sanitizzare path, stderr, env e contenuti della configurazione nativa.

**Test:** API read-only, rendering degli stati, assenza di segreti, azioni non allowlisted respinte,
browser responsive e regressione delle route Antigravity esistenti.

**Acceptance:** la card è persistente e informativa, ma non trasforma Antigravity in un'integrazione
persistente e non espone operazioni arbitrarie.

### G3.2 — Feature inventory smoke

**Stato:** aperto.

**Attività:**

1. Aggiungere `antigravity_cli_integration` a `smoke/features.py`.
2. Associare i test deterministici esistenti, il test live Antigravity e il target smoke `clients`.
3. Dichiarare il requisito Antigravity 1.5.9+ usando la sorgente versione centralizzata da G4.1.
4. Correggere i test di inventario che validano esclusività, completezza e percorsi esistenti.

**Acceptance:** la feature inventory dichiara Antigravity, il suo contratto, il suo percorso live e la
sua soglia minima senza duplicare la versione in una costante locale.

### G3.3 — Separare proiezione catalogo e protocollo wire

**Stato:** aperto.

**Attività:**

1. Correggere il nome del concetto `catalog_view`: deve descrivere la proiezione del catalogo, non il
   protocollo inference del client.
2. Determinare dai fixture e dalla matrice G0.2 se Antigravity richiede davvero la vista
   `responses`, una vista Gemini o una vista indipendente dal protocollo.
3. Aggiungere la vista necessaria al contratto `/v1/models` solo se il server la supporta già o se
   viene implementata con test; non inventare una vista che filtra silenziosamente modelli.
4. Coprire separatamente: forma del catalogo, selezione del modello, richiesta Gemini, tool call e
   tool output.
5. Aggiornare nomi, tipi, test e documentazione senza alterare il wire protocol Gemini.

**Acceptance:** il contratto non usa più `responses` per descrivere un client Gemini; il runtime
continua a parlare Gemini e il catalogo mostra esattamente i modelli che Antigravity può usare.

## Wave 4 — Requisiti minimi di versione

### G4.1 — Registry unico dei requisiti minimi

**Stato:** aperto.

**Requisiti minimi in scope:**

| Client | Versione minima | Fonte corrente |
| --- | --- | --- |
| Pi | 0.80.4 | `src/modelglot/cli/launchers/pi.py` |
| Cline | 3.0.55 | `src/modelglot/cli/launchers/cline.py` |
| Hermes | 0.20.4 | `src/modelglot/cli/launchers/hermes.py` |
| DeepSeek Harness | 0.2.0-rc.2 | `src/modelglot/cli/launchers/dsh.py` |
| Grok Build | 1.0.5 | `src/modelglot/cli/launchers/grok.py` |
| Muse Code | 0.2.1 | `src/modelglot/cli/launchers/muse.py` |
| Antigravity | 1.5.9 | `src/modelglot/cli/launchers/agy.py` |

**Attività:**

1. Introdurre un registry tipizzato e versionato per i requisiti minimi dei client in scope.
2. Far consumare launcher, feature inventory e documentazione la stessa sorgente autorevole.
3. Gestire correttamente segmenti prerelease come DSH `0.2.0-rc.2`; una confronto puramente lessicale
   non è accettabile.
4. Mostrare un messaggio uniforme con versione richiesta, versione rilevata e comando di upgrade
   supportato, senza path locali o segreti.
5. Aggiungere test al limite inferiore, al limite superiore e per versioni non riconosciute.

**Acceptance:** ogni launcher e ogni voce smoke in scope proviene dalla stessa registry e non esiste
una seconda soglia hard-coded.

### G4.2 — Matrice documentata e qualificazione finale

**Stato:** aperto.

**Attività:**

1. Pubblicare la matrice client, versione minima, versione qualificata, OS e confine di reload.
2. Distinguere la versione minima accettata dalla versione realmente qualificata live.
3. Aggiornare README e runbook con le versioni supportate e il comportamento di rifiuto esplicito.
4. Rieseguire i test di launcher, feature inventory, installer e smoke per i client interessati.
5. Registrare la qualificazione live senza trasformare una versione minima in una promessa di
   supporto completo.

**Acceptance:** la documentazione e il registry riportano gli stessi valori e la matrice live
dimostra il confine minimo/qualificato.

## Criteri di accettazione finali

Il piano può essere chiuso solo quando:

- CODEX S01/S05/S08/S11 sono completati nei rispettivi piani;
- il lifecycle GATEWAY è reversibile e qualificato live;
- Antigravity ha una card Admin persistente che dichiara il limite session-only;
- Antigravity è tracciato nel feature inventory smoke;
- la semantica del catalogo Antigravity non confonde più proiezione e protocollo wire;
- i requisiti minimi in scope derivano da una registry unica e sono documentati;
- ogni client dichiarato qualificato ha una riga live riproducibile.

## File coinvolti

- `docs/implementation-plan-index.md`: stato e dipendenze.
- `docs/chatgpt-desktop-codex-desktop-integration-implementation-plan.md`: S01/S05/S08/S11.
- `docs/claude-desktop-gateway-login-implementation-plan.md`: journal, restore e qualificazione.
- `src/modelglot/cli/launchers/agy.py`: session-only, versione e vista catalogo.
- `src/modelglot/harnesses/antigravity.py`: settings e cleanup session-only.
- `src/modelglot/api/ports.py`, `src/modelglot/api/admin_routes.py`, `src/modelglot/api/admin_static/`: card
  Antigravity.
- `src/modelglot/cli/launchers/`: registry e confronti di versione.
- `smoke/features.py`, `smoke/product/test_antigravity_cli_live.py`: inventario e qualificazione.
- `tests/cli/`, `tests/api/`, `e2e/`, `smoke/`: copertura deterministica e live.
- `README.md`: limiti, versioni e istruzioni.

## Sequenza di consegna

| Ordine | Step | Esito | Dipendenze |
| --- | --- | --- | --- |
| 1 | G0.1–G0.2 | Tracciabilità e baseline reale | — |
| 2 | G1.1–G1.2 | Codex live qualificato | CODEX, NAMES S5.1 |
| 3 | G2.1–G2.2 | Claude Desktop reversibile e qualificato | GATEWAY |
| 4 | G3.3 | Catalogo Antigravity semanticamente corretto | G0.2 |
| 5 | G3.1 | Card Admin Antigravity | G0.2, G3.3 |
| 6 | G4.1 | Registry unica delle versioni | — |
| 7 | G3.2, G4.2 | Inventory, matrice e qualificazione finale | G3.1, G4.1 |

G1 e G2 possono procedere in parallelo dopo G0.1. Le modifiche Antigravity devono restare isolate
dal lifecycle Claude Desktop perché modificano superfici e ownership diversi.

## Verifica richiesta

Per step runtime:

```powershell
uv run --locked pytest -n 0 <test-focused>
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyrefly check
```

Prima della consegna finale:

```powershell
uv run --locked pytest -n 4
.\scripts\ci.ps1
```

I test live Antigravity e le matrici client sono gate manuali; la suite automatica non può sostituirli.
Su Windows, un fallimento parallelo sospetto va rieseguito con `-n 0` prima di classificarlo come
regressione.

## Rollback

- CODEX e GATEWAY effettuano il rollback nei rispettivi piani.
- La card Antigravity è additiva e può essere rimossa senza modificare il launcher.
- Il registry delle versioni deve avere una migrazione o un fallback esplicito; non può rendere
  illegale l'avvio di un client supportato.
- La correzione della vista catalogo deve ripristinare il comportamento precedente solo dopo aver
  dimostrato che la nuova vista non filtra i modelli richiesti.
- Nessun rollback può cancellare configurazione o cronologia nativa Antigravity.

## Non-goal

- Non qualificare ChatGPT standard, Codex Cloud, ChatGPT Work cloud o Work Cloud.
- Non trasformare Antigravity in un'integrazione persistente senza un piano separato.
- Non aggiungere un protocollo provider, un resolver di modelli o una pipeline Admin parallela.
- Non dichiarare supporto per una versione client non eseguita realmente.
- Non pubblicare release, tag o artefatti come parte di questo piano.
