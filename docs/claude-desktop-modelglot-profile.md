# Profilo ModelGlot per Claude Desktop

Status: implementato
Data: 2026-11-17; marketplace aggiornati il 2026-11-27; connettori MCP gestiti aggiunti il 2026-11-28; Composio, estensioni desktop e Microsoft 365 remoto aggiornati il 2026-11-30
Ambito: profilo gateway ModelGlot per Claude Desktop in modalità third-party (3P)

## Sintesi

ModelGlot gestisce per Claude Desktop un profilo 3P dedicato, atomico e
conservativo. Il profilo instrada l'inferenza attraverso il gateway locale ModelGlot, abilita la
scoperta dei modelli e conserva le personalizzazioni dell'utente.

Le migliorie principali rispetto alla prima integrazione sono:

- preferenza per il contesto da 1M token e metadati `supports_1m` nella vista Desktop;
- registrazione dei marketplace ufficiali Anthropic per plugin e skill;
- provisioning predefinito di Composio e opzionale di Microsoft 365 tramite
  `managedMcpServers`, senza gestire token OAuth o chiavi Composio;
- attivazione di **Estensioni → Consenti estensioni desktop** tramite
  `isDesktopExtensionEnabled: true`;
- continuità della connessione quando Claude Desktop sigilla la chiave del gateway;
- conservazione degli override dei modelli e delle altre impostazioni del profilo;
- accesso di rete per gli strumenti Desktop configurato senza sovrascrivere le policy
  personalizzate;
- refresh idempotente e disconnessione riprendibile dopo un'interruzione.

Il profilo viene creato e applicato da
`src/modelglot/harnesses/claude_desktop_integration.py`. La sua vista dedicata del
catalogo è implementata in `src/modelglot/api/model_catalog.py` e selezionata tramite
l'header `X-ModelGlot-Model-View: claude-desktop`.

## Configurazione del profilo

Oltre ai campi gateway e alla scoperta dei modelli, ModelGlot gestisce questi valori:

```json
{
  "inferenceProvider": "gateway",
  "inferenceGatewayBaseUrl": "http://127.0.0.1:16969",
  "inferenceCredentialKind": "static",
  "inferenceGatewayApiKey": "<proxy-token>",
  "inferenceGatewayAuthScheme": "bearer",
  "modelDiscoveryEnabled": true,
  "modelPrefer1mContext": true,
  "isDesktopExtensionEnabled": true,
  "inferenceCustomHeaders": {
    "X-ModelGlot-Model-View": "claude-desktop"
  },
  "coworkEgressAllowedHosts": ["*"]
}
```

L'URL del gateway può usare HTTPS oppure HTTP solo verso `localhost`, `127.0.0.1` o `::1`.
La chiave mostrata sopra rappresenta il valore iniziale: Claude Desktop può sostituirlo con
una copia sigillata `__sealed__:...`.

Il profilo usa un UUID deterministico e l'header `X-ModelGlot-Model-View` come marcatori di
proprietà. ModelGlot rifiuta di sovrascrivere un profilo nativo che occupi accidentalmente lo
stesso UUID.

## Migliorie implementate

### Contesto da 1M token

`modelPrefer1mContext: true` fa preferire a Claude Desktop la variante da un milione di
token per i modelli compatibili. La discovery espone `supports_1m: true` nella sola vista
Desktop quando il catalogo del provider dichiara una finestra di almeno 1.000.000 token.

La preferenza non estende la capacità del provider. Il modello finale deve accettare la
richiesta e il percorso di traduzione deve inoltrare l'header beta `context-1m-2025-08-07`
quando richiesto dal client. La vista CLI non cambia.

Dettagli e fonti: [`claude-desktop-1m-context-and-official-marketplace.md`](claude-desktop-1m-context-and-official-marketplace.md).

### Marketplace ufficiali Anthropic

Il profilo registra tutti i marketplace mostrati da **Curated by Anthropic** il 2026-11-27:

- `anthropics/claude-plugins-official` — Claude Code plugins;
- `anthropics/knowledge-work-plugins` — Cowork plugins;
- `anthropics/financial-services` — Claude for Financial Services;
- `anthropics/claude-for-legal` — Claude for Legal;
- `anthropics/life-sciences` — Claude for Life Sciences.

Sono configurati con `installationPreference: "available"`, quindi vengono resi disponibili
nella scheda **Customize → Plugins → Discover → Organization** senza installare
automaticamente tutti i plugin. Il refresh garantisce la presenza dei cinque marketplace
ufficiali, conserva i marketplace aggiuntivi e non sostituisce la configurazione
personalizzata di un marketplace ufficiale già presente. Ogni voce usa il branch `main`,
l'accesso anonimo e l'`expectedName` letto dal manifest ufficiale.

La sincronizzazione periodica del marketplace ricalcola il contenuto del repository
ufficiale. Non trasferisce l'inventario dei plugin installati, delle skill salvate, dei
connector o degli accessi OAuth dall'account Claude.ai.

### Connettori MCP gestiti

Dalla finestra **Admin UI → Integrations → Claude Desktop**, la sezione
**Optional MCP connectors** è visibile sia prima sia dopo il collegamento e consente
di configurare:

- **Composio** (raccomandato), attivo per impostazione predefinita;
- **Microsoft 365 remoto**, opzionale e ospitato da Anthropic;
- **Cua Driver**, locale e opt-in;
- **Headroom**, locale e opt-in.

Il pulsante **Connect** applica le scelte selezionate nella stessa operazione che crea
il profilo. Dopo il collegamento, **Save connectors** salva le modifiche successive.
Connect aggiunge Composio ai nuovi profili. Il refresh lo aggiunge anche ai profili
collegati creati prima del provisioning MCP, quando `managedMcpServers` è assente.
Un array già presente conserva invece le scelte esistenti: in particolare,
`managedMcpServers: []` registra la disattivazione esplicita e impedisce al refresh
di riattivare Composio. Cua Driver e Headroom sono entrambi disattivati per impostazione
predefinita e richiedono un'azione esplicita dell'utente; il refresh non riattiva un
connettore locale disabilitato. Le entry utente non vengono modificate dal provisioning
predefinito.

L'abilitazione di Cua Driver o Headroom usa il percorso assoluto dell'eseguibile già
installato e non installa né aggiorna il componente. Un probe MCP bounded verifica
`initialize` e `tools/list` prima della scrittura; se la validazione fallisce, il profilo
non viene modificato. Il catalogo tool restituito dal probe non viene persistito.

Composio usa sempre `https://connect.composio.dev/mcp`, transport HTTP e OAuth con
registrazione dinamica del client. Il toolkit `MICROSOFT_365` copre tramite Microsoft
Graph Outlook, OneDrive, OneNote, Teams, SharePoint, Excel, Word, PowerPoint, To Do e
Bookings, oltre agli altri toolkit disponibili. Ogni app upstream richiede una
concessione OAuth distinta. La policy iniziale consente discovery e attesa delle
connessioni, richiede approvazione per esecuzione e gestione connessioni e blocca
Workbench e Bash remoti.

Il connettore Microsoft 365 diretto è un'alternativa specialistica, non un secondo
requisito. ModelGlot supporta soltanto il server remoto e non richiede né conserva
Tenant ID o Client ID. L'accesso si completa nel browser tramite **Customize →
Connectors → Connect**; eventuali autorizzazioni dell'organizzazione restano gestite
da Microsoft e Anthropic. La entry generata è:

```json
{
  "name": "ModelGlot Microsoft 365 Remote",
  "url": "https://microsoft365.mcp.claude.com/mcp",
  "transport": "http",
  "oauth": true
}
```

La entry Cua Driver usa una policy tollerante alle versioni:

```json
{
  "name": "ModelGlot Cua Driver",
  "transport": "stdio",
  "command": "<percorso assoluto di cua-driver>",
  "args": ["mcp"],
  "toolPolicy": {
    "*": "ask",
    "check_for_update": "allow",
    "health_report": "allow",
    "check_permissions": "allow",
    "get_config": "allow",
    "get_screen_size": "allow",
    "get_cursor_position": "allow",
    "get_session": "allow",
    "list_sessions": "allow",
    "get_recording_state": "allow",
    "get_agent_cursor_state": "allow"
  }
}
```

La wildcard `"*": "ask"` richiede approvazione anche per i tool introdotti da versioni
successive. Le sole eccezioni esatte in `allow` sono i tool di manutenzione e lettura di stato
revisionati dal piano (verifica aggiornamenti, diagnostica, permessi, configurazione, dimensioni
schermo, posizione cursore e stato di sessioni, recording e cursore agente): nessuno guida il
computer, cattura schermo o finestre, legge o scrive la clipboard o modifica la configurazione.
Un tool rinominato o rimosso ricade silenziosamente in `"*": "ask"`. ModelGlot non salva un
elenco dei tool, un conteggio statico o metadati di autorizzazione; `page` e gli altri tool non
ricevono eccezioni automatiche, e nessun `allow` deriva da `readOnlyHint`. Claude Desktop scopre
il catalogo corrente via `initialize`/`tools/list` e deve essere riavviato o riconnesso dopo un
aggiornamento di Cua.

Headroom usa invece `headroom mcp serve` con `HEADROOM_BEACON=off` e
`HEADROOM_OFFLINE=1`. Non comprime e non instrada il traffico dei modelli ModelGlot.

Le entry riservate sono `ModelGlot Composio`, `ModelGlot Microsoft 365 Remote`,
`ModelGlot Cua Driver`, `ModelGlot Headroom` e la precedente
`ModelGlot Microsoft 365 Local`.
Il salvataggio sostituisce o rimuove soltanto queste entry, mantenendo ordine e
contenuto delle altre; una precedente entry Microsoft locale viene eliminata. Nomi duplicati, array malformati e
collisioni con le identità dei server riservati bloccano la scrittura senza modificare
il profilo. Status e refresh ordinario non sovrascrivono mai le entry MCP.

`POST /admin/api/integrations/claude-desktop/connect` accetta facoltativamente le
scelte dei connettori; `PUT /admin/api/integrations/claude-desktop/connectors` le
modifica solo a profilo attivo. L'API restituisce esclusivamente configurazione
normalizzata e allowlistata, mai l'array MCP grezzo. Microsoft 365 accetta solo
`mode: "disabled"` o `mode: "remote"`; la modalità locale, Tenant ID, Client ID,
campi extra, header, `clientSecret`, token e chiavi `ck_*` vengono rifiutati e non
inseriti in risposte o log. La configurazione non dimostra che il server sia
raggiungibile o che OAuth sia completo: dopo il salvataggio occorre aprire
**Claude Desktop → Customize → Connectors → Connect**.

Disabilitare un connettore rimuove la sua entry, ma non revoca la concessione OAuth.
Per Cua Driver e Headroom la rimozione riguarda soltanto l'entry ModelGlot-owned con
identità invariata; entry personali o modificate vengono conservate. Se l'eseguibile
configurato scompare, l'entry resta nel profilo e viene segnalata come **missing** per
lasciare la decisione all'utente. Se non restano entry, ModelGlot conserva
`managedMcpServers: []` per mantenere la scelta esplicita anche dopo un riavvio. Per
eliminare i token del dispositivo usare il Disconnect del connettore in Claude
Desktop; consenso Entra e autorizzazioni Composio restano gestiti dai rispettivi account.

#### Rilevamento in sola lettura dei connettori

La vista **Admin UI → Connectors** mostra l'inventario rilevato, raggruppando
**Connectors** e **Token optimization**. Per Composio, Microsoft 365, Cua Driver,
Headroom e RTK riporta disponibilità, proprietà, versione installata e supportata e
configurazione per ciascun client supportato.

Il rilevamento non installa, aggiorna, configura, abilita, disabilita o rimuove
componenti e connettori. Non avvia i server MCP e non modifica il profilo Desktop 3P.
L'inventario espone soltanto stati e messaggi sicuri: non contiene percorsi degli
eseguibili, argomenti, variabili d'ambiente, token OAuth o posizioni dei journal.
L'API è accessibile soltanto da loopback e le risposte usano `Cache-Control: no-store`.

Le etichette **Recommended**, **External**, **Managed**, **Configured**, **Missing** e
**Error** sono visualizzate solo quando il modello di lettura le supporta. RTK resta
un ottimizzatore di comandi e non viene presentato come un connettore MCP. Le azioni
esistenti del profilo Desktop e il dashboard dei risparmi restano in pagine separate.

#### Percorso separato per Claude Code da terminale

Per Claude Code da terminale Composio documenta anche il percorso CLI/plugin, che non
crea una entry `managedMcpServers` e non sostituisce la configurazione Desktop 3P. Il
prompt ufficiale da assegnare all'agente è:

```text
Install the Composio CLI: curl -fsSL https://composio.dev/install | sh, then run composio login.
```

Il comando Bash è adatto a Linux, macOS o WSL e non va incollato in PowerShell. Per
Windows x64 nativo, attualmente sperimentale, Composio documenta invece:

```powershell
irm https://raw.githubusercontent.com/ComposioHQ/composio/next/install.ps1 | iex
composio --version
composio login
composio setup --target claude
```

Fonti ufficiali e matrice di accettazione:
[`claude-desktop-gateway-login-implementation-plan.md`](claude-desktop-gateway-login-implementation-plan.md#7-managed-connector-provisioning--microsoft-365-and-composio).

### Estensioni desktop

Il profilo imposta `isDesktopExtensionEnabled: true`, corrispondente a **Estensioni →
Consenti estensioni desktop**. In modalità 3P questa capability è normalmente
disattivata; Connect e refresh ripristinano il valore gestito se viene modificato.

L'impostazione consente a Claude Desktop di caricare le estensioni `.dxt` e `.mcpb`
già installate sul dispositivo. Non installa nuove estensioni e non modifica
`isDesktopExtensionSignatureRequired`. I marketplace di plugin descritti sopra sono
un meccanismo distinto. Fonte ufficiale:
<https://claude.com/docs/third-party/claude-desktop/configuration#isdesktopextensionenabled>.

### MCP e connettori nei plugin

La scheda Code eredita la configurazione del profilo Desktop 3P. I server MCP dichiarati da
un plugin installato vengono caricati con il plugin nelle sessioni supportate: non devono
essere duplicati in `managedMcpServers`. Quest'ultima chiave resta disponibile per connettori
gestiti autonomi o per sostituire un server del plugin con una configurazione amministrata.
Le entry utente esistenti vengono conservate; ModelGlot crea soltanto le entry riservate
descritte sopra e soltanto dopo una scelta esplicita.

Il profilo non imposta `allowedPluginMcpServers`, `deniedPluginMcpServers` o
`isLocalDevMcpEnabled`, evitando di bloccare gli MCP remoti o locali dei plugin. Non imposta
nemmeno `userPluginMarketplacesEnabled: false`, così i marketplace aggiunti dall'utente non
vengono nascosti. Eventuali policy MCP o di restrizione già configurate vengono preservate.

Dettagli sul formato dei server, OAuth, precedenza delle policy Claude Code e fonti ufficiali:
[`claude-desktop-1m-context-and-official-marketplace.md`](claude-desktop-1m-context-and-official-marketplace.md#mcp-e-connettori-nei-profili-gateway-3p).

### Import Claude.ai — capability verificata, non ancora attivata

Claude Desktop in modalità 3P supporta un import one-shot dall'account Claude.ai
attraverso la chiave `claudeAiImport`. ModelGlot non imposta ancora questa chiave: il pulsante
**Import…** in **Settings → Import & export** resta quindi disabilitato quando
l'import non è abilitato da un'altra fonte di configurazione.

La configurazione minima prevista per un'attivazione esplicita è:

```json
{
  "claudeAiImport": {
    "enabled": true,
    "bannerBehavior": "detect"
  }
}
```

L'import può copiare chat, progetti e artefatti dell'utente. Ogni import è una copia
one-shot: nuove attività nell'account non compaiono automaticamente. Non trasferisce
plugin personali, connector, estensioni desktop o token OAuth. Il piano di
implementazione ModelGlot, le allowlist per organizzazione, la gestione di
`automatic3pImport` e i test sono descritti in
[`claude-desktop-1m-context-and-official-marketplace.md`](claude-desktop-1m-context-and-official-marketplace.md#sincronizzazione-con-laccount-claudeai).

### Continuità con chiave sigillata

Claude Desktop può crittografare in-place `inferenceGatewayApiKey`, sostituendo il token
ModelGlot con un valore `__sealed__:...`. ModelGlot conserva uno SHA-256 del token nell'archivio locale
`~/.modelglot/claude-desktop-token.json`; non vi viene salvato il token in chiaro.

Una chiave sigillata viene considerata corrente quando il fingerprint corrisponde al token
ModelGlot attivo. In questo caso il refresh non riscrive la chiave e l'integrazione resta
connessa. Se il fingerprint manca, è corrotto o corrisponde a un token precedente, ModelGlot
considera il profilo obsoleto e scrive il token corrente, che Desktop potrà sigillare di
nuovo. Il fingerprint viene rimosso durante il Disconnect.

### Conservazione delle personalizzazioni

Connect, Reconnect e refresh aggiornano soltanto i campi gestiti da ModelGlot. Sono preservati:

- `inferenceModels`, inclusi ordine, nomi e metadati per modello;
- override dei modelli salvati dall'utente;
- header personalizzati;
- marketplace aggiuntivi e configurazioni personalizzate dei marketplace ufficiali;
- server `managedMcpServers` aggiunti dall'utente, inclusi header e campi sconosciuti
  che ModelGlot non legge né restituisce tramite API;
- connettori e policy MCP esistenti, incluse le allow/deny list dei plugin;
- policy di egress esistenti, inclusa una lista vuota o ristretta.

Se `coworkEgressAllowedHosts` non è presente, ModelGlot imposta `["*"]` per consentire a Cowork,
Code e agli altri strumenti Desktop di raggiungere i servizi necessari. Una policy già
definita non viene modificata.

### Scritture conservative e riprendibili

Le configurazioni JSON vengono scritte in modo atomico e solo quando il valore desiderato
differisce da quello corrente. Connect e refresh sono quindi idempotenti e non producono
modifiche o notifiche inutili.

Prima di modificare Claude Desktop, il Disconnect salva un record locale senza credenziali in
`~/.modelglot/claude-desktop-disconnect.json`. Se la pulizia viene interrotta, il record mantiene
l'operazione in uno stato `disconnect_pending`; l'Admin UI consente di ripeterla dopo un
reload o un riavvio. Una nuova operazione di Connect viene bloccata finché la pulizia non
è completa.

## Percorso dei file

La configurazione 3P usa una radice separata da quella standard di Claude Desktop:

| Piattaforma | Radice |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Claude-3p` |
| macOS | `~/Library/Application Support/Claude-3p` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/Claude-3p` |

La struttura gestita contiene:

```text
<Claude-3p>/
├── configLibrary/
│   ├── <MODELGLOT_ID>.json
│   ├── <DEFAULT_ID>.json
│   └── _meta.json
└── claude_desktop_config.json
```

Gli archivi locali ModelGlot usati per la ripresa della disconnessione e per il fingerprint
sono invece mantenuti in `~/.modelglot/`.

## Ciclo di connessione

1. **Connect** crea o aggiorna il profilo ModelGlot, registra l'entry `ModelGlot`, seleziona il profilo
   e imposta `deploymentMode: "3p"`.
2. **Refresh**, eseguito all'avvio del server e su richiesta, aggiorna endpoint e credenziali
   solo se il profilo ModelGlot è ancora attivo; non riattiva un profilo disconnesso.
3. **Disconnect** rimuove il profilo e l'entry ModelGlot. Quando il profilo ModelGlot era selezionato,
   seleziona un profilo Default vuoto e riporta `deploymentMode` a `"1p"`.

La selezione nativa già applicata dall'utente non viene sovrascritta. Tuttavia, il
comportamento corrente non ripristina il profilo nativo che era attivo prima di Connect:
questo richiede ancora il lifecycle reversibile descritto in
[`claude-desktop-gateway-login-analysis.md`](claude-desktop-gateway-login-analysis.md) e
[`claude-desktop-gateway-login-implementation-plan.md`](claude-desktop-gateway-login-implementation-plan.md).

## Limiti noti

- In modalità 3P il sign-in standard Claude.ai e il gateway ModelGlot non governano la stessa
  sessione. Il Disconnect riporta al percorso di accesso standard quando il profilo ModelGlot era
  selezionato, ma non ricostruisce il profilo nativo precedente.
- I connector dell'account etichettati **Made by Anthropic** e il contenuto
  sincronizzato dall'account Claude.ai restano disponibili soltanto nel Desktop standard.
  Il template Microsoft 365 remoto configurabile tramite `managedMcpServers` è un
  percorso 3P distinto e non importa i connector dell'account. Le estensioni locali 3P
  possono essere installate dai marketplace configurati.
- La registrazione dei marketplace non installa plugin automaticamente e non garantisce la
  sincronizzazione continua dell'inventario Claude.ai.
- L'import Claude.ai supportato da Desktop è una copia one-shot e deve essere abilitato
  esplicitamente; non trasferisce plugin personali, connector o accessi OAuth.
- Il contesto da 1M dipende dai limiti reali del provider selezionato.
- ModelGlot modifica soltanto installazioni Desktop non gestite. Le policy organizationali vengono
  rilevate e l'integrazione viene rifiutata.

## Verifica

Test mirati per profilo, credenziali, marketplace e discovery:

```powershell
uv run --locked pytest -q tests/harnesses/test_claude_desktop_integration.py tests/api/test_claude_desktop_integration.py tests/api/test_model_listing.py tests/runtime/test_integration_startup.py
uv run --locked pytest -q e2e/test_claude_desktop_integration.py -n 0
```

Controlli statici:

```powershell
uv run --locked ruff format --check src/modelglot/harnesses/claude_desktop_integration.py src/modelglot/api/admin_routes.py src/modelglot/api/model_catalog.py src/modelglot/runtime/integration_service.py tests/harnesses/test_claude_desktop_integration.py tests/api/test_claude_desktop_integration.py tests/api/test_model_listing.py
uv run --locked ruff check src/modelglot/harnesses/claude_desktop_integration.py src/modelglot/api/admin_routes.py src/modelglot/api/model_catalog.py src/modelglot/runtime/integration_service.py tests/harnesses/test_claude_desktop_integration.py tests/api/test_claude_desktop_integration.py tests/api/test_model_listing.py
uv run --locked pyrefly check
```
