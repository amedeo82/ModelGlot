# Indice dei piani di implementazione

Status: indice master attivo; allineamento statico aggiornato il 2026-12-14
Baseline: stato del repository nel commit che contiene questo documento; ultima release pubblicata `v8.0.2` (`9a1d74d1`)
Audience: maintainers and contributors

Questo documento è l'unico punto di ingresso per coordinare i piani di implementazione. I piani
collegati restano la fonte autorevole per criteri di accettazione, file coinvolti, test, rischi e
rollback; questo indice registra avanzamento, dipendenze, ordine di esecuzione e gate esterni.

La fotografia considera il contenuto di `HEAD`. Le modifiche non committed presenti nel working
tree non contano come lavoro completato o verificato. La revisione è statica: un'implementazione
presente nel codice non equivale a una validazione live, e i risultati storici dei test non sono
presentati come esecuzioni correnti.

## 1. Regole di lettura

- **Completato**: i criteri dello step sono supportati da codice, test e documentazione nel tree;
  gli eventuali gate live richiesti risultano registrati.
- **Parziale**: esiste una parte significativa, ma uno o più criteri di accettazione restano aperti.
- **Aperto**: il lavoro non soddisfa ancora i criteri del piano, anche quando esistono test o
  componenti riutilizzabili.
- **Gate live/manuale**: serve evidenza su un client o sistema reale; i soli test automatici non
  possono chiudere lo step.
- **Differito**: attività facoltativa o esclusa deliberatamente; non blocca il rilascio.
- **Proposto**: il piano è approvato come traccia di lavoro, ma l'implementazione non è iniziata o
  non ha ancora chiuso alcuno step.

## 2. Stato del portafoglio

| ID | Piano | Stato e lavoro completato | Lavoro residuo | Prossima azione |
| --- | --- | --- | --- | --- |
| ARCH | [Architecture Analysis Backlog](implementation-plan.md) | Attivo: 5 step parziali; nessuno step chiuso secondo la Definition of Done | S0.1; S1.1–S1.5; S2.1–S2.7; S3.1–S3.5 | Avviare S1.1 (rischio Critical) e, in parallelo, la baseline S0.1 |
| ADMIN | [Admin Model Picker Enrichment](admin-model-picker-enrichment-implementation-plan.md) | 7 step completati; S1.2/S4.3/S4.4/S5.1 parziali per modalità e gate | Wave 6: S6.1–S6.5, inclusa la chiusura dei difetti modalità in S6.4 | S6.1: copertura provider esplicita e fixture hosted-partner |
| PROVIDERS | [Admin Provider Classification and Filters](admin-provider-classification-implementation-plan.md) | Proposed; classificazione economica e di ruolo, badge, ricerca e filtri non implementati | PC0.1–PC0.2, PC1.1–PC1.2, PC2.1–PC2.3, PC3.1–PC3.3 | Eseguire il baseline e l'audit della tassonomia prima di modificare il payload Admin |
| NAMES | [Descriptive Model Names](model-display-names-implementation-plan.md) | 10 step completati; S0.1/S3.3 parziali; proiezioni S5.2 già presenti ma incomplete | S5.1/S5.3/S5.4 aperti; completamento S5.2 e baseline S0.1 | Chiudere il boundary S5.1 dopo ADMIN S6.3; preparare S5.2/S5.3 in parallelo |
| TERMINAL | [Claude Code Terminal Model Discovery](claude-terminal-model-display-names-implementation-plan.md) | Titoli descrittivi condivisi già implementati; S3.2 completato, cinque step parziali | S0.1, S1.1–S1.2, S2.1–S2.4, S3.1, S4.1–S4.3 | Registrare S0.1, poi chiudere compatibilità credenziali S1.1/S1.2 |
| SUMMARY | [Model picker metadata research](model-picker-metadata-research.md) e [info enrichments](model-picker-info-enrichments.md) | Ricerca disponibile; sommario operativo Terminal/Desktop non implementato | Decisioni di prodotto, formatter P0, provenance/unknown, test e resa reale | Chiudere le decisioni §10 e incorporare il contratto in NAMES S5.2/S5.3, senza un resolver parallelo |
| CODEX | [ChatGPT Desktop e Codex Desktop](chatgpt-desktop-codex-desktop-integration-implementation-plan.md) | Solo S02 completato; integrazione di base e smoke CLI presenti | S01/S03–S08/S10 parziali; S09 opzionale e S11 aperti | Completare S03/S04/S06/S07/S10; eseguire S01/S05 live; sbloccare S08 con NAMES S5.1 |
| GATEWAY | [Reversible Claude Desktop Gateway](claude-desktop-gateway-login-implementation-plan.md) | Lifecycle reversibile non implementato; S0.1/S2.3/S3.3/S4.1 parziali; connector C2 completo | S0–S4 del lifecycle; connector C0/C1/C4 aperti o parziali, C3 condizionale | Chiudere baseline S0.1/S0.2, decidere S0.3 e completare la validazione C1 |
| CLAUDE-IMPORT | [Claude Desktop 1M e marketplace](claude-desktop-1m-context-and-official-marketplace.md) | 1M e marketplace implementati; import one-time progettato ma non attivato | Attivazione opzionale `claudeAiImport`, stato Admin, conservazione opt-out, rollback e test live | Decidere se attivare la capability; nessun default per export o import automatico |
| CONNECTORS | [Claude Desktop connector restoration](claude-desktop-connectors-implementation-plan.md) ([analysis](claude-desktop-connectors-analysis.md)) | S0.1 e S0.2 implementati su Windows; gate POSIX S0.2 aperto; S0.3 qualificato su Windows; S1.1–S1.3 e S2.1–S2.2 implementati con discovery MCP bounded e policy Cua version-tolerant (`"*": "ask"` con allowlist di sola lettura revisionata); S2.3 qualificato su Windows (percorso implementato 2026-12-14, GUI Desktop 2026-12-15) | Esecuzione POSIX S0.2/S0.3, S2.3 live macOS/Linux (percorso implementato e GUI Desktop qualificati su Windows), S3–S4 e matrice live Desktop 3P/Claude Code | Eseguire i gate POSIX e live, qualificare Enable → restart → tool call → Disable e completare il provisioning Claude Code Wave 3 |
| HARNESS-GAPS | [Desktop e CLI integration qualification gaps](desktop-client-integration-gaps-implementation-plan.md) | Proposed; sei limiti reali tracciati: qualificazione live CODEX, lifecycle reversibile Claude Desktop, card/inventory/semantica Antigravity e requisiti minimi di versione | G0.1–G0.2, G1.1–G1.2, G2.1–G2.2, G3.1–G3.3, G4.1–G4.2; i gate CODEX e GATEWAY restano nei piani proprietari | Eseguire G0.1–G0.2 e completare in parallelo i gate CODEX e GATEWAY |
| TOKEN | [Token Optimization and Usage](token-optimization-admin-implementation-plan.md) | S0–S4.2 e S4.4–S4.5 funzionalmente completi e verificati; S2.3 superato da SQLite | Gate S1.4; S5.1/S5.2/S5.4 parziali; S5.3/S5.5 aperti; S4.3 differito | Chiudere S1.4, poi S5.1 → S5.2; S5.5 solo dopo misurazioni |
| LIFECYCLE | [Ownership-aware component lifecycle](component-lifecycle-implementation-plan.md) | Phase 1–3 e documentazione implementate | Gate della sequenza CI locale completa e qualificazione smoke POSIX | Eseguire il gate completo e chiudere la qualificazione POSIX |
| NOTIFY | [Desktop Branded Notifications](desktop-branded-notifications-analysis.md) | Contratto semantico e backend nativi Windows/macOS implementati; acceptance live ancora parziale | Notifica ricevuta su macOS reale e test ICO completo | Eseguire l'acceptance macOS e chiudere il set completo ICO |

Il numero di step parziali non misura la percentuale di completamento: gli step hanno dimensioni e
dipendenze diverse. Le tabelle dei singoli piani restano il riferimento puntuale per le evidenze.

## 3. Sequenza coordinata

### 3.1 Sicurezza, baseline e qualità della piattaforma

1. **ARCH S1.1** ha priorità Critical: binding loopback, rifiuto dell'esposizione non autenticata,
   diagnostica e documentazione. È una modifica `major:` perché cambia il comportamento di avvio.
2. **ARCH S0.1 → S1.2**: misurare prima coverage e baseline; solo dopo introdurre il gate ratchet.
3. **ARCH S1.3, S1.4 e S1.5** possono procedere in parallelo con S0.1/S1.2 e con il filone catalogo,
   rispettando i file condivisi e la policy di rilascio.
4. **ARCH S2.1** precede S2.2–S2.4. **S2.5** precede S2.6; **S3.1** riusa la tassonomia di S2.5.
   S3.2–S3.5 restano attività successive e separatamente revisionabili.
5. **TOKEN**: chiudere il gate S1.4 senza duplicare la telemetria esistente; poi S5.1 → S5.2,
   quindi S5.3/S5.4. S4.5 è verificato. S5.5 inizia con una misurazione del limite da 50.000 righe,
   non con un rollup preventivo. S4.3 resta differito.
6. **LIFECYCLE**: i passi 1.1–3.6 sono implementati; restano la sequenza CI locale completa e la
   qualificazione della suite smoke POSIX.
7. **CONNECTORS**: S0.1 ha corretto la privacy del collector; S0.2 ha aggiornato i pin su Windows e
   richiede ancora l'esecuzione POSIX; S0.3 dimostra STDIO/rollback; S1.1 ha introdotto il catalogo
   tipizzato, S1.2 la detection runtime read-only e S1.3 l'inventario Admin read-only con icone
   allowlistate. S2.1 ha implementato i template STDIO locali e il merge ownership-safe nel profilo
   Desktop 3P. S2.2 usa il discovery MCP live del client/agent e una policy Cua
   version-tolerant con default `ask`, senza persistere l'elenco dei tool o un conteggio fisso; un
   tool futuro resta visibile e soggetto ad approvazione. S2.2 precede il provisioning Claude
   Code Wave 3, che precede i controlli lifecycle Wave 4. I gate POSIX e live restano separati;
   Playwright resta fuori dal perimetro.

### 3.2 Correttezza del catalogo e pubblicazione cross-harness

1. **ADMIN S6.1 → S6.2 → S6.3** è il percorso critico: identità/provider scope, isolamento della
   cache per sorgente e fencing delle risposte asincrone devono essere risolti insieme concettualmente,
   ma in PR separate e revertibili. Il caso `modalities or None` e la soppressione dei badge esclusi
   dal runtime restano aperti in S6.4 e chiudono anche i residui S1.2/S4.3/S4.4.
2. **ADMIN S6.4** può essere sviluppato dopo S6.1 in parallelo con S6.2/S6.3, purché non introduca
   una seconda pipeline di risoluzione.
3. **NAMES S5.2 e S5.3** possono essere preparati in parallelo; il merge deve allinearsi al contratto
   dello snapshot completo. **NAMES S5.1** dipende da ADMIN S6.3 e chiude anche il residuo S3.3:
   oggi il publisher reale riceve `_ProviderGeneration.snapshot()` senza titoli/metadati.
4. **SUMMARY** deve riusare `CatalogModel` e la stessa authority chain di ADMIN/NAMES. Le decisioni
   su contenuto, lunghezza e provenance precedono il formatter P0; i fatti operativi mancanti restano
   omessi e prezzi/lifecycle/dettagli avanzati restano una fase separata.
5. **ADMIN S6.5 + NAMES S5.4** costituiscono un unico gate integrato: nessuna delle due Wave va
   marcata implementata finché test deterministici e qualificazione dei client richiesti non sono verdi.

### 3.3 Client e integrazioni desktop

- **TERMINAL**: S0.1 e la compatibilità credenziali S1.1/S1.2 possono procedere senza attendere il
  catalogo. Il test reale S2.3 deve riusare le fixture condivise; la chiusura S4.3 si allinea al gate
  NAMES S5.4.
- **CODEX**: S01 e S05 richiedono client reali e possono essere eseguiti in parallelo con il lavoro
  deterministico. S08 dipende da S07 e dalla pubblicazione reale NAMES S5.1; S09 è opzionale e non
  blocca S11. S11 chiude solo dopo S01–S08 e S10, con la matrice live registrata.
- **GATEWAY**: S0.3 è un decision gate. Dopo baseline e policy, il journal e la cattura dello stato
  (S1.1–S1.3) precedono il lifecycle S2.x; UI/documentazione S3.x e qualificazione S4.x seguono il
  comportamento implementato. Le modifiche Desktop devono restare isolate dagli altri interventi sul
  medesimo harness. Per i connector, C0 è una validazione live indipendente, C2 è completo, C1/C4
  devono chiudere gli shape malformed e la matrice, mentre C3 resta condizionale al fallback con
  consumer key. Composio è selezionato di default per i nuovi profili e può essere disabilitato
  esplicitamente; un array `managedMcpServers` vuoto conserva questa scelta. C0 resta un gate live.
- **CLAUDE-IMPORT**: facoltativo e separato dai marketplace già completati. Richiede una versione
  Desktop supportata, nessun token OAuth in ModelGlot e la conservazione dell'opt-out ai refresh.
- **NOTIFY**: il backend nativo macOS `UNUserNotificationCenter` e il suo flusso di autorizzazione
  sono implementati. Il piano non va considerato chiuso senza una notifica ricevuta su macOS reale;
  resta inoltre da completare il test ICO sull'intero set 16–256 px.
- **HARNESS-GAPS**: consolida sei limiti senza duplicare i piani proprietari. CODEX S01/S05/S08/S11 e
  GATEWAY S0.2–S4.3 restano i gate authoritative; i nuovi interventi riguardano la card Admin
  Antigravity, la sua voce nel feature inventory smoke, la separazione tra proiezione del catalogo e
  protocollo wire e la registry unica dei requisiti minimi di versione.

### 3.4 Classificazione e filtri dei provider Admin

- **PROVIDERS** può procedere in parallelo ai piani ADMIN e NAMES. PC0.1–PC0.2 definiscono il
  contratto e verificano la classificazione di tutti i provider prima che il payload Admin venga
  modificato.
- PC1.1–PC1.2 aggiungono soltanto metadati di presentazione e campi additivi a
  `provider_status`; non modificano routing, modelli, fallback o wire protocol.
- PC2.1–PC2.3 possono essere sviluppati dopo il contratto senza dipendere dal model picker.
  PC3.1–PC3.3 chiudono la copertura del catalogo, l'accessibilità, la documentazione e la quality
  gate locale.
- Il piano non introduce prezzi, costi per token o gate live. La classificazione commerciale
  descrive le opzioni documentate dal provider, non il piano o il saldo dell'utente.

## 4. Gate live e manuali centralizzati

| Gate | Dipendenza | Evidenza richiesta | Effetto se assente |
| --- | --- | --- | --- |
| CODEX S01 | Nessuna | Matrice versione/OS/client con esiti riproducibili e log senza segreti | Integrazione desktop non qualificata |
| CODEX S05 | S03, S04 | Richiesta Responses e tool loop su client reale | S11 resta aperto |
| CODEX S08 | NAMES S5.1 | Catalogo generato dal manager reale, validazione per versione e reload | Compatibilità version-aware non dimostrata |
| CODEX S11 | S01–S08, S10 | Release qualification completa; S09 solo se disponibile | Nessuna chiusura del piano |
| TERMINAL S2.3 | S1.1/S1.2 e fixture condivise | Cache isolata di Claude Code reale, discovery e reload documentato | Copertura client insufficiente |
| TERMINAL S4.2/S4.3 | Step S0–S3 e gate integrato | Quality gate effettivo e contratto pubblicato | Piano non chiudibile |
| GATEWAY S0.2/S4.3 | Baseline, poi lifecycle S2.x | Matrice Claude Desktop per versione e lifecycle reversibile | Compatibilità e ripristino non dimostrati |
| GATEWAY C0/C4 | Template e UI già presenti | `initialize`, `tools/list`, OAuth e workflow Microsoft 365 reali, più matrice §7.6 | Connector non qualificati; C4 resta parziale |
| CONNECTORS S0.2/S0.3/S2.3/S3.3 | Pin e catalogo/provisioning per target | Esecuzione POSIX S0.2; STDIO, tool call, restart, opt-out, rollback selettivo e policy organizzative su Desktop/Claude Code; rediscovery del tool set Cua dopo update/reconnect e tool futuro approval-gated senza catalogo statico | Wave interessata non qualificata; nessuna chiusura cross-platform |
| HARNESS-GAPS G0.2/G1/G2/G4.2 | Baseline client, CODEX/GATEWAY, registry versioni | Matrici live riproducibili per Codex/ChatGPT Desktop e Claude Desktop; versione minima e versione qualificata distinte per Antigravity | Limiti G01, G02 e G06 restano aperti; Antigravity non può essere dichiarato qualificato |
| ADMIN S6.5 / NAMES S5.4 | S6.1–S6.4 e S5.1–S5.3 | Matrice live finita, versioni e reload boundary per ogni harness | Wave 5 e Wave 6 restano non qualificate |
| TOKEN S1.4 | Funzionalità e verifica S4.5 già presenti | Full gate corrente unitario e browser | Final Acceptance non dimostrato |
| SUMMARY | Decisioni §10, NAMES S5.2/S5.3 | Leggibilità e troncamento nei picker Terminal/Desktop reali; nessuna capability inventata | Formatter non qualificato sui client |
| NOTIFY Windows/macOS | Backend nativi Windows/macOS implementati | Toast/balloon e policy Windows; autorizzazione, branding e consegna nel bundle macOS | Stato del documento resta parziale |

Un prerequisito mancante, un client non installato o uno skip non equivalgono a un superamento del
gate. Il report deve distinguere errore di ambiente, errore del prodotto e scenario non eseguito.

## 5. Funzionalità completate, attività differite e documenti di riferimento

- **TOKEN S0–S4.2 e S4.4–S4.5**: funzionalità completata e S4.5 verificato; il piano resta attivo
  per il gate S1.4 e la Wave 5. S4.3 resta deliberatamente disabilitato e S2.3 è superato in
  produzione da SQLite.
- **LIFECYCLE**: ownership, aggiornamento e rimozione dei componenti RTK, Headroom, Cua Driver e
  degli artefatti di installazione sono implementati; il piano resta in corso solo per il gate CI
  completo e la qualificazione smoke POSIX.
- [Admin Provider Classification and Filters](admin-provider-classification-implementation-plan.md):
  piano proposed che introduce tassonomia, badge, ricerca e filtri per i provider dell'Admin senza
  mostrare prezzi o modificare routing, modelli e configurazione runtime.
- **Desktop shell**: tray e notifiche branded, icone persistenti, finestra Admin riutilizzata e
  massimizzata, UI terminale branded e uninstaller reversibile sono implementati; restano i gate
  live sui sistemi reali dichiarati nei documenti specialistici.
- **ADMIN Waves 0–5** e **NAMES Waves 0–4**: funzionalità shipped, ma non piena accettazione formale.
  ADMIN conserva quattro step parziali (modalità e gate); NAMES conserva S0.1/S3.3 parziali. I dieci
  step NAMES completati e i sette ADMIN completati non richiedono nuova implementazione.
- [Windows Launcher Interrupt Cleanup](windows-launcher-interrupt-cleanup.md): risolto, con regression
  coverage in `tests/cli/test_launcher_resources.py` e `tests/cli/test_process_registry.py`.
- [Claude Desktop 1M context e marketplace](claude-desktop-1m-context-and-official-marketplace.md) e
  [profilo ModelGlot](claude-desktop-modelglot-profile.md): 1M e marketplace implementati. L'import
  one-time Claude.ai resta una proposta opzionale tracciata come CLAUDE-IMPORT. La guida del profilo
  documenta Composio selezionato di default nei nuovi profili e la conservazione della disabilitazione
  esplicita; la qualificazione live dei connector resta coperta dal gate GATEWAY C0.
- [Code Sessions](code-sessions.md) e [Web Tools](web-tools.md): implementati; le limitazioni note non
  diventano automaticamente nuovi task senza una proposta esplicita.
- [Desktop e CLI integration qualification gaps](desktop-client-integration-gaps-implementation-plan.md):
  piano proposed che tiene insieme i sei limiti reali già identificati, riusa i gate CODEX e GATEWAY e
  traccia i futuri interventi Antigravity e versioni senza duplicare i piani specialistici.
- [Model picker metadata research](model-picker-metadata-research.md) e
  [Model picker info enrichments](model-picker-info-enrichments.md): la ricerca è valida, ma il sommario
  P0 Terminal/Desktop resta aperto come SUMMARY. Il contratto va incorporato in ADMIN/NAMES/TERMINAL e
  non in una pipeline di risoluzione indipendente.

## 6. Protocollo di aggiornamento

1. Selezionare uno step dal piano dettagliato e verificarne le dipendenze in questo indice.
2. Mantenere una PR per focus, con test e documentazione nello stesso cambiamento; applicare i prefix
   `patch:`, `minor:` o `major:` solo secondo `CONTRIBUTING.md`.
3. Dopo l'implementazione aggiornare **sia il piano dettagliato sia questo indice**, riportando commit,
   evidenze e comandi realmente eseguiti.
4. Non promuovere uno step da parziale a completato senza tutti i suoi criteri di accettazione. Non
   usare risultati storici come sostituto della quality gate corrente.
5. Registrare i gate live con versione del client, OS, esito e reload boundary; mantenere separati i
   risultati automatici da quelli manuali.
6. Quando nasce un nuovo piano, collegarlo da `CONTRIBUTING.md` e aggiungerlo alla tabella del
   portafoglio prima di iniziare il lavoro. Quando un piano è chiuso, spostarlo tra le aree completate
   senza cancellare lo storico.
