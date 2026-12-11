Riprendo l'indagine sui connettori nello stato attuale di `main`

## Risposta

No, non è stato "spostato" qualcosa che si è rotto: **il piano con 4 connettori non è mai stato implementato/merged**. Quello che è finito in `main` è un modello diverso, più restrittivo.

### Stato reale oggi (`main@c77532c4`, dopo il PR #20)

| Connettore | Dove finisce | Icona usata |
|---|---|---|
| **Composio** | ✅ Connettore Desktop, "Recommended · enabled by default" (`api/admin_static/index.html:221`, `admin.js:2475-2476`), default-on per profili nuovi (`harnesses/claude_desktop_integration.py:402-409`) | ❌ PNG presente ma non referenziato |
| **Microsoft 365 remote** | ✅ Connettore Desktop, remote-only | ❌ idem |
| **Cua Driver** | ⚠️ Solo **componente installer** (`--cua-driver` / `-CuaDriver`, `README.md:175`), installato con `--no-connect --no-test` (`scripts/install.sh:1276-1283`, `scripts/install.ps1:1314-1318`) | ❌ |
| **Headroom** | ⚠️ Solo componente installer + registrazione nativa a installazione (`headroom mcp install --agent …`, `scripts/install.sh:1392`) e pannello report read-only Token Optimization | ❌ |
| **RTK** | ⚠️ Solo componente installer (`rtk init --global --auto-patch`, `scripts/install.sh:1243`) + report read-only | ❌ |

Le icone esistono (`src/modelglot/assets/connectors/{composio,cua-driver,headroom,microsoft-365}.png`, commit `11d5d91d`) ma **non sono referenziate da nessun codice**: grep su `src/`, `scripts/`, `docs/` non trova alcun uso.

### Perché è successo

1. **Il catalogo Desktop è stato ridotto volutamente** da `2ef7e385` *"major: Simplify Claude Desktop connectors to browser OAuth templates"*: la `managedMcpServers` di Claude Desktop 3P ora contiene **solo template HTTP con OAuth browser** (Composio, Microsoft 365 remote). I connettori locali STDIO (Cua Driver, Headroom) sono usciti dal contratto Desktop.
2. **Cua Driver/RTK/Headroom sono passati al lifecycle dei componenti** (`b81bb166` + `ea864e28`, `src/modelglot/cli/optimizers.py`): vengono installati e monitorati, **non iniettati** in Claude Code. L'installazione usa esplicitamente `--no-connect`: installare Cua Driver non registra nulla in Claude/Claude Code.
3. **Il piano con i 4 connettori viveva solo nei mockup** (`untracked/connector-mockups*.html`: Headroom → Recommended+Default, Cua Driver → Recommended+Setup required+Install & enable, Composio → Recommended+Default, Microsoft 365 → Official) e in un worktree separato `modelglot-managed-connectors` oggi non più presente. Anche in quel catalogo `cua` non compare in **nessun commit** di `claude_desktop_integration.py` (`git log --all -S"cua"` → vuoto).

### Sì, l'integrazione di Cua Driver è stata persa

- **Injection in Claude Code all'avvio**: non esiste. `src/modelglot/runtime/` non contiene alcun riferimento a `cua`; l'unico codice Cua è `cli/optimizers.py` (install/ownership/remove) e non scrive configurazione MCP.
- **Rilevamento all'avvio e proposta in setup**: esiste solo il prompt installer "Install recommended Cua Driver computer use? (recommended)" con default sì (`scripts/install.sh:793-797`) → installa, non connette.
- **Documentazione disallineata**: `docs/component-lifecycle-implementation-plan.md:79-80` dichiara *"Desktop connector stays opt-in in the Admin UI; no automatic connector default"*, ma nel codice quel connettore Desktop non esiste.

### Ripristino possibile (per ordine di priorità)

1. Reintrodurre i template **locali STDIO** in `ManagedMcpOptions` (Cua Driver via `cua-driver` stdio, Headroom) accanto a Composio/MS365 remote, con icone referenziate in `index.html`.
2. Aggiungere un **rilevamento all'avvio** in `runtime/` che inietti i connettori locali installati in `~/.claude.json` (Claude Code) e nel profilo 3P, con idempotenza e ownership.
3. Uniformare **RTK/Headroom** allo stesso contratto (installer propose → detect → inject → stato in Admin).
4. Correggere `docs/component-lifecycle-implementation-plan.md:79-80` e allineare `README.md:661-687`.

Nota: il working tree ha ~60 file modificati non committati (lavoro admin/lifecycle in corso): non li ho toccati. Dimmi quale dei 4 punti vuoi che implementi per primo e parto.

Ho ricostruito il quadro reale (stato `main`, contratti Desktop, CLI Cua, installer, asset) e ti propongo il piano da rivedere **prima** di toccare il codice. Nessun file modificato.

## 1. Che cosa è rimasto del piano originale

I mockup in `untracked/connector-mockups*.html` descrivevano 4 connettori con badge *Recommended/Default* e uno wizard (Headroom → Cua → Composio). Di tutto questo, oggi in `main` esiste solo:

- **Composio**: connettore Desktop, *Recommended · enabled by default* (`index.html:221`, `admin.js:2475`), default-on per profili nuovi (`claude_desktop_integration.py:402-409`).
- **Microsoft 365 remote**: connettore Desktop remote-only.
- Le icone PNG esistono (`src/modelglot/assets/connectors/*.png`) ma **non sono referenziate da nessun codice**.
- Cua Driver / RTK / Headroom sono **componenti installer**, non connettori: installati con `--no-connect` (`scripts/install.sh:1276-1283`), mai iniettati in Claude Code, mai rilevati all'avvio.

## 2. Modello proposto: un unico catalogo "connettori"

Un solo registro in `src/modelglot/config/connector_catalog.py` (o in `harnesses/`) con 5 voci, consumato da Desktop, Claude Code, installer e Admin:

| id | Superfici | Trasporto | Default | Note |
|---|---|---|---|---|
| `composio` | Desktop 3P | HTTP + OAuth | **on** (già oggi) | invariato |
| `microsoft365` | Desktop 3P | HTTP + OAuth | off | invariato |
| `cua-driver` | Desktop 3P (stdio) + Claude Code (user scope) | stdio | **off**, proposto | richiede binario presente |
| `headroom` | Claude Code (user scope) | stdio | **off**, proposto | oggi registrato solo dall'installer |
| `rtk` | — | — | — | **non è un MCP server** (vedi §5) |

**Ciclo di vita unico** (proposto → detect → inject → stato → disable):
1. **Setup** propone (default sì) Cua Driver e bundle RTK+Headroom.
2. **Rilevamento all'avvio** in `runtime/`: legge il catalogo, verifica il binario su PATH/ownership (`cli/optimizers.py` ha già il manifest con ownership e versioni → riuso, nessun doppio sistema).
3. **Inject**:
   - Desktop 3P → entry `managedMcpServers` con `name` + `transport: stdio` + `command`/`args` (il formato è supportato: `docs/claude-desktop-1m-context-and-official-marketplace.md:174-176`).
   - Claude Code → scope utente in `~/.claude.json` → `mcpServers` (ModelGlot già scrive quel file per l'onboarding: `harnesses/claude_onboarding.py:14-41`), oppure delega a `cua-driver connect --client claude` (comando ufficiale idempotente, oggi escluso da `--no-connect`).
4. **Stato** nell'Admin → connettori con icona, badge *Recommended/Default/Detected/Not installed*.
5. **Disable** → rimuove solo l'entry ModelGlot-owned, idempotente, rollback del backup.

## 3. Onde di lavoro (PR separate, nessuno squash)

| # | PR | Contenuto | Release intent |
|---|---|---|---|
| 1 | `minor: Add connector catalog and detection service` | catalogo + detection + stato Admin read-only + icone referenziate | minor |
| 2 | `minor: Provision local connectors in Claude Desktop` | template stdio in `managedMcpServers`, ownership, rollback | minor |
| 3 | `minor: Inject local connectors into Claude Code` | scrittura scope utente `~/.claude.json`, idempotenza, `--no-connect` rimosso per i connettori | minor |
| 4 | `minor: Redesign the integrations panel with connector icons` | UI a card con icone, badge, wizard di primo avvio | minor |
| 5 | `docs: Align connector plans and lifecycle documentation` | fix `docs/component-lifecycle-implementation-plan.md:79-80`, `README.md:661-687`, nuovo piano | nessuno |

Verifica per ogni PR: `uv run --locked pytest` mirati + `tests/contracts/test_import_boundaries.py` + suite release (`test_version_policy.py`, `test_release_workflow.py`, `test_publish_release.py`, `test_release_package.py`) perché si toccano `src/` e `scripts/`.

## 4. Rischi da mettere nel piano

- **Policy Desktop 3P**: `managedMcpServers` stdio potrebbe essere soggetto a allow/deny list MCP organizzative → va verificato in matrice live (Wave 0), non supposto.
- **Sovrapposizione**: Cua Driver ha tool `computer-use` riservati in Claude Code (`computer-use` è nome riservato) → il nome server deve essere `cua-driver`, non `computer-use`.
- **Ownership**: `~/.claude.json` è condiviso con l'utente → entry marcate e limitate a chiavi note, mai sovrascritture.
- **Cua `--no-connect`**: va rimosso **solo** per la fase di injection controllata da ModelGlot, non per l'installazione non interattiva.

## 5. Il punto che va deciso prima di tutto: RTK

**RTK non è un connettore MCP**: è un wrapper/patcher del prompt (`rtk init --global --auto-patch`, `scripts/install.sh:1243`). Non esiste `rtk mcp serve`. Quindi "RTK con lo stesso comportamento di Cua Driver" non è implementabile alla lettera. Le opzioni reali:

- **(A)** RTK resta nel lifecycle dei componenti (installer + `modelglot-optimizers` + report in Token Optimization) e **non** appare tra i connettori;
- **(B)** RTK appare in Admin come "componente ottimizzatore" con badge *Recommended/Default*, nella stessa area dei connettori ma con azioni diverse (update/adopt/remove invece di inject);
- **(C)** si espone `rtk` come pseudo-connettore solo come UI, senza config MCP — sconsigliata perché confonde il modello.

Tre decisioni da prendere adesso, poi scrivo il piano definitivo nel repo e parto dalla PR 1.

Ho applicato le tue tre decisioni. Ecco il piano consolidato, ancora **non scritto nel repo e non implementato**.

## Decisioni congelate

| Tema | Scelta |
|---|---|
| Headroom | entra nel catalogo connettori, stesso ciclo di Cua Driver |
| RTK | resta nel lifecycle componenti (installer + `modelglot-optimizers` + report), badge *Recommended* in Admin ma **senza** inject MCP |
| Config Claude Code | ModelGlot scrive `~/.claude.json` (user scope, `mcpServers`) |
| Default locali | **default-on se il binario è presente** (Composio resta l'unico default-on remoto) |

## 1. Catalogo unico (nuovo `src/modelglot/config/connector_catalog.py`)

| id | Superfici | Comando | Default | Icona |
|---|---|---|---|---|
| `composio` | Desktop 3P | HTTP `connect.composio.dev/mcp` | on (invariato) | `connectors/composio.png` |
| `microsoft365` | Desktop 3P | HTTP `microsoft365.mcp.claude.com/mcp` | off | `connectors/microsoft-365.png` |
| `cua-driver` | Desktop 3P + Claude Code | stdio `cua-driver mcp` | on se su PATH | `connectors/cua-driver.png` |
| `headroom` | Claude Code (Desktop solo se stdio supportato) | stdio `headroom mcp serve` | on se su PATH | `connectors/headroom.png` |

Icone servono via `/admin/assets/{version}/…`: oggi `_ADMIN_ASSET_FILENAMES` (`admin_routes.py:67-87`) ammette solo file singoli → va esteso a un allowlist con prefisso `connectors/` e `_asset_path` (`admin_routes.py:125-130`) va fatto risolvere in `PACKAGE_ASSETS_DIR` per quel prefisso, con attenzione al path traversal.

## 2. Semantica esatta di "default-on se installati"

Per non creare sorprese, la traduzione è:

1. **Rilevamento** (avvio runtime): il binario è su PATH **o** è registrato nel manifest di `modelglot-optimizers` (ownership ModelGlot) → stato `detected`.
2. **Abilitazione automatica** solo in un momento esplicito e reversibile: **primo collegamento del profilo Claude Desktop** e **prima configurazione di Claude Code da ModelGlot**. Nella stessa operazione l'utente vede la lista dei connettori autoabilitati.
3. `~/.claude.json` non viene mai scritto al semplice avvio del server: la scrittura avviene solo dentro Connect/Refresh, con backup e rollback, e ogni entry porta un marcatore di ownership.
4. **Opt-out permanente**: se l'utente disabilita un connettore, la scelta viene rememberata in config ModelGlot (`config/admin/...`) e non viene più riabilitato — esattamente come la semantica di `managedMcpServers` vuoto che già esiste (`claude_desktop_integration.py:402-409`).
5. **Riconoscimento**: se il binario sparisce, l'entry non viene rimossa di nascosto; lo stato diventa `missing` e l'utente decide.

Da discutere: se il default automatico deve valere **solo** per Cua Driver (computer use è la superficie più sensibile) o anche per Headroom. La mia proposta: **Cua Driver sì, Headroom no** → Headroom resta default-off ma con badge *Recommended* e proposta nel setup, coerente con la tua scelta "Headroom sì, RTK no" che non implicava il default-on.

## 3. Dove scriviamo

**Claude Desktop 3P** → `managedMcpServers` con entry stdio (`name`, `transport`, `command`, `args`), formato già ammesso (`docs/claude-desktop-1m-context-and-official-marketplace.md:174-176`). Entry ModelGlot-owned con nome riservato (`ModelGlot Cua Driver`, `ModelGlot Headroom`) per non collidere con `cua-driver` di `cua-driver connect`.

**Claude Code** → `~/.claude.json` → `mcpServers`, scope utente, shape `{"type":"stdio","command":…,"args":[…]}`. Scrittura tramite `harnesses/config_file.atomic_write_text` (già usata da `claude_onboarding.py:14-41`), preservando tutto il resto del documento. Nome server `cua-driver` (non `computer-use`: nome riservato in Claude Code).

## 4. Wave di implementazione

| # | PR | File principali | Intent |
|---|---|---|---|
| 1 | `minor: Add connector catalog and detection service` | nuovo `config/connector_catalog.py`, `runtime/connector_service.py`, `api/ports.py`, `admin_routes.py` (status), `api/admin_static/admin.js` | minor |
| 2 | `minor: Serve connector icons in the admin assets` | `admin_routes.py` allowlist, `index.html`, `admin.css` (badge/compact row) | minor |
| 3 | `minor: Provision local connectors in Claude Desktop` | `harnesses/claude_desktop_integration.py` (`ManagedMcpOptions` + template stdio + ownership + rollback), test harness | minor |
| 4 | `minor: Inject local connectors into Claude Code` | nuovo `harnesses/claude_code_connectors.py` (`~/.claude.json` user scope), `runtime/integration_service.py`, test | minor |
| 5 | `minor: Detect installed connectors at startup` | `runtime/application.py`/bootstrap, riuso manifest `cli/optimizers.py`, stato in Admin | minor |
| 6 | `minor: Redesign the integrations panel with connector icons` | `index.html`, `admin.js`, `admin.css`, wizard primo avvio, E2E | minor |
| 7 | `docs: Align connector plans and lifecycle documentation` | fix `docs/component-lifecycle-implementation-plan.md:79-80` (dichiara un connettore Desktop inesistente), `README.md:661-687`, nuovo piano + indice | nessuno |

Ordine: 1 → 2 → 3 → 4 → 5 → 6 → 7. Ogni PR chiude con `uv run --locked pytest` mirati, `tests/contracts/test_import_boundaries.py` e la suite release (i file toccati stanno in `src/` e `scripts/`).

## 5. Gate live (non chiudibili con test automatici)

- `initialize` + `tools/list` di Cua Driver in Claude Desktop 3P e in Claude Code.
- Verifica policy Desktop 3P: gli entry stdio in `managedMcpServers` sopravvivono a un riavvio di Desktop e non vengono bloccati da allow/deny list MCP.
- Round-trip: connect → disconnect → connect, con verifica che `~/.claude.json` torni allo stato precedente e che l'entry non ModelGlot resti intatta.
- Conflitto con `cua-driver connect --client claude`: entrambi scrivono lo stesso server → da qualificare e documentare.

## 6. Rischi principali

- **Scrittura in `~/.claude.json`**: file condiviso con l'utente → mai sovrascrivere chiavi sconosciute, mai riordinare il documento, backup prima della scrittura.
- **Doppia registrazione Cua Driver**: `cua-driver connect` e ModelGlot scrivono lo stesso server; va scelto un owner unico (proposta: ModelGlot per il percorso Desktop, CLI Cua per il percorso Claude Code → quindi in Claude Code iniettiamo **l'entry generata da `cua-driver mcp-config --client claude`**, non una entry hand-made, per non divergere).
- **`managedMcpServers` stdio**: da verificare che Desktop 3P accetti davvero `command`/`args` in questo array (Wave 0, prima della PR 3).
- **Icone PNG**: nessuna verifica visiva; servono peso e contrasto coerenti con il design Admin.

## 7. Cosa serve da te prima di partire

1. **Default automatico**: Cua Driver default-on se installato, Headroom default-off (mia proposta) — conferma o allineamento.
2. **Owner Claude Code**: usare l'output di `cua-driver mcp-config --client claude` (ufficiale, ma richiede il binario e la sua presenza nella configurazione) o scrivere l'entry a mano in `~/.claude.json` (controllo totale, ma divergenza possibile da aggiornamenti Cua)?
3. **Ordine**: parto dalla PR 1 (catalogo + detection) che è la base di tutto, o preferisci vedere prima la PR 6 (UI con icone) per giudicare il risultato finale?

Appena confermi questi tre punti scrivo il piano in `docs/claude-desktop-connectors-implementation-plan.md`, lo collego da `docs/implementation-plan-index.md` e `CONTRIBUTING.md`, e parto dalla PR 1.

Ho verificato tutto. Il tuo ricordo è corretto, e la verifica cambia due cose del piano.

## 1. Come RTK e Headroom sono gestiti oggi

**Proposti durante l'installazione** — con default diversi:
- `scripts/install.sh:787-791` / `install.ps1:774-778`: "Enable RTK + Headroom token optimization? (recommended)" → **default no** (`prompt_yes_no … no`, `-DefaultYes $false`).
- `scripts/install.sh:793-797` / `install.ps1:780-784`: "Install recommended Cua Driver computer use? (recommended)" → **default sì**.
- Almeno un coding agent è obbligatorio (`install.ps1:767-771`, `install.sh:784`).

**Iniettati per agent, delegando ai CLI upstream** (ModelGlot non scrive mai le config):
- RTK → `rtk init --global --auto-patch` (Claude), `--codex`, `--agent pi` (`install.sh:1302-1321`; in `install.ps1:1239-1259` c'è anche la migrazione del plugin RTK OpenCode).
- Headroom → `headroom mcp install --agent claude|codex|grok` (`install.sh:1446-1461`).

**Ownership e rollback esistono già**: `modelglot-optimizers register --config <agenti>` (`install.sh:1414-1437`) e la rimozione reverses esattamente (`cli/optimizers.py:807-824`: `rtk init --global --uninstall`, `headroom mcp uninstall --agent X`).

**Correzione sul README**: `README.md:133-135` dice *"choose at least one coding agent and optionally enable RTK + Headroom token optimization for supported agents"* — non dice letteralmente "iniettati in Claude terminal e Claude Code Desktop". La tua memoria è corretta sul comportamento, la formulazione nel README è più generica.

## 2. Cosa provano gli screenshot in `untracked/`

Sono l'implementazione **del worktree abbandonato** (`modelglot-managed-connectors`), mai mergiata: `git log --all -S"ModelGlot Cua Driver"` → **vuoto**. Ma sono prove preziose:

- `headroom-desktop-restarted.png` → Claude Desktop 3P → Connettori: **`ModelGlot Headroom`** (Desktop, *Locale gestito*, ✓) + **`ModelGlot Composio`** (Web, *Personalizzato*, "Collega"). ⇒ **La 3P managed profile accettava connettori locali stdio**, con naming `ModelGlot <Nome>` (convenzione già in uso in `claude_desktop_integration.py:33-35`).
- `headroom-desktop-success.png` → pannello connettori in chat: **`ModelGlot Cua Driver`** + **`ModelGlot Headroom`**, con Headroom che comprime davvero (2.830 → 1.713 token, **39,5% risparmiati**) e trasformazioni `rtk:mixed 0.46` ⇒ **RTK era attivo anche dentro Claude Desktop** via hook.
- `headroom-claude-prompt.png` → Headroom compression worker attivo in Claude Desktop.

## 3. Stato reale su questa macchina

- `~/.claude.json:43-59` (user scope): `headroom` → `type stdio`, `headroom.EXE mcp serve`; `cua-driver` → `cua-driver.exe mcp`.
- `~/.claude/settings.json:3-15`: hook `PreToolUse` → **`rtk hook claude`** (è RTK, non un MCP server).
- `~/.claude/skills/cua-driver` → junction alla skill pack Cua.

Quindi: **l'iniezione esiste ed è corretta**, ma l'ha fatta l'utente/coi CLI upstream, **non ModelGlot**. L'installer ModelGlot oggi non inietterebbe nulla di tutto questo in un fresh setup: Cua entra con `--no-connect` (`install.sh:1343-1350`), RTK/Headroom si auto-registrano solo per gli agenti scelti **al momento dell'installazione**, e non li ri-attiva a runtime.

## 4. Cosa cambia nel piano

1. **Confermato**: Headroom è un vero connettore MCP stdio → entra nel catalogo. **RTK non lo è** (è un hook) → resta componente, ma il suo stato va mostrato in Admin ("installato/configurato per claude|codex|pi") accanto ai connettori.
2. **Rivedo la tua scelta su `~/.claude.json`**: l'evidenza mostra che quel file è *già* il target dei CLI upstream, con lo shape esatto (`type stdio`, `command` assoluto, `args`). Scrivere a mano da ModelGlot crea un **secondo writer** sullo stesso file e duplica il rollback che già esiste in `optimizers.py`. **Proposta rivista: ModelGlot delega** (`cua-driver connect --client claude`, `headroom mcp install --agent claude`, `rtk init --global --auto-patch`) e registra l'agente nel record `configured` → rollback unico, skill pack Cua inclusa, formato sempre allineato all'upstream.
3. **Desktop 3P**: reintrodurre i connettori locali gestiti nel profilo con naming `ModelGlot <Nome>` (confermato funzionante dagli screenshot) — è la parte che oggi manca ed è l'unica che non può essere delegata (nessun CLI upstream per la 3P profile).

## 5. Le decisioni aperte da prendere ora

1. **Writer**: delega ai CLI upstream (mia raccomandazione, ora supportata dall'evidenza) vs scrittura diretta in `~/.claude.json` (la tua scelta precedente)?
2. **Default-on se installati**: confermo per **Cua Driver** (computer use è la superficie più sensibile: con default-on + "Detected on PATH" l'utente potrebbe non accettare che il desktop venga controllato)? Propongo **Cua default-on se installato, Headroom default-on se installato** (è context compression, non azioni), entrambi annunciati nella prima apertura e revocabili.
3. **Desktop 3P**: i connettori locali entrano **nella gestione del profilo 3P** (quindi spariscono quando l'utente disconnette il profilo, come Composio oggi) oppure in una **sezione separata e persistente**?

Rispondimi su questi tre punti e scrivo il piano definitivo in `docs/claude-desktop-connectors-implementation-plan.md` (collegato da `CONTRIBUTING.md` e `docs/implementation-plan-index.md`) partendo dalla PR 1: catalogo + detection + stato Admin read-only.

Ho verificato Playwright a fondo. Il mio parere è **sì alla capacità, ma non "come Composio"** — e c'è un conflitto concreto che va gestito.

## Perché "come Composio" non è il modello giusto

Composio nel profilo 3P è un connettore **remoto HTTP con OAuth browser** (`https://connect.composio.dev/mcp`, `claude_desktop_integration.py:39,345-346`): zero dipendenze locali, l'utente autorizza in Desktop → Customize → Connectors → Connect (`README.md:706-710`). Il modello "remoto" funziona solo perché l'endpoint è **un URL fisso e vendor-agnostic**.

Playwright non ha un endpoint remoto condiviso:
- **Locale stdio** (modo reale): `npx @playwright/mcp` → serve Node ≥ 20 (`engines.node >= 20` in `@playwright/mcp@0.0.86`), download browser al primo uso, versione **0.0.x con breaking change** (le flag sono cambiate, i tool sono ora sotto `--caps`).
- **Remoto**: esiste solo **Playwright Workspaces remote MCP** (Azure), che è **in preview, senza SLA**, con URL per-workspace (`https://<region>.mcp.playwright.microsoft.com/playwrightworkspaces/<workspace-id>/mcp`) e auth Entra ID + RBAC Azure. ModelGlot non può scegliere quell'endpoint: servirebbe far incollare all'utente region + workspace id, e il progetto vieta esplicitamente di inventare endpoint/credenziali (`docs/claude-desktop-1m-context-and-official-marketplace.md:178`).

## Il conflitto che non avevo considerato

Il marketplace ufficiale `anthropics/claude-plugins-official` **contiene già il plugin `playwright`** ("Browser automation and end-to-end testing MCP server by Microsoft", `marketplace.json` riga 2899) e ModelGlot **lo registra già** nel profilo 3P (`claude_desktop_integration.py:26-28`, `_ensure_official_marketplaces` :536-552). Quindi oggi l'utente ha già Playwright a un click in Claude Marketplace, e i server MCP dichiarati da un plugin sono usabili senza duplicarli in `managedMcpServers` (`docs/…marketplace.md:170-173`).

Se ModelGlot aggiungesse un `managedMcpServers` stdio chiamato Playwright, Desktop avrebbe **due server Playwright attivi** (plugin + entry ModelGlot) → tool duplicati e rumore. Serve o un nome distinto con toggle esplicito, o una disattivazione coordinata.

## La mia raccomandazione

**Playwright sì, ma come connettore *locale* della famiglia Cua/Headroom**, non come remote:

| | Composio / MS365 | Cua / Headroom | **Playwright** |
|---|---|---|---|
| Superficie | 3P + Claude Code | 3P + Claude Code | **3P + Claude Code** |
| Trasporto | HTTP OAuth | stdio | **stdio** |
| Distribuzione | URL vendor | componente installer | **componente installer** |
| Lifecycle | profilo 3P | `modelglot-optimizers` | **`modelglot-optimizers`** |

Concreto:
1. **Playwright diventa un quarto componente gestito** (installer con pin di `@playwright/mcp`, integrità sha512 dal registry, requirement Node ≥ 20, `playwright install chromium`), registrato come ownership → update/adopt/remove coerenti con RTK/Cua. Non entra in `managedMcpServers` finché non è installato.
2. **Default-on "se installato" solo per uno dei due piani di controllo**: Cua e Playwright non possono essere entrambi default-on (Cua guida il desktop, Playwright il browser). Proposta: **Cua default-on se installato, Playwright default-off ma *Recommended*** e attivabile da Admin; in alternativa Playwright default-on e Cua default-off (Playwright è più deterministico e meno invasivo: legge l'accessibility tree, non i pixel).
3. **Rilevamento del plugin ufficiale**: se l'utente ha installato il plugin `playwright` da Claude Marketplace, ModelGlot deve segnalarlo e **non** offrire un secondo Playwright (o offrirlo come "sostituzione ModelGlot", scegliendo un owner solo).
4. **Variante remota** (workspaces Azure) entra come endpoint **fornito dall'utente**, non connettore default: campo URL opzionale, zero default, documentato come preview.

## Decisioni per te

1. **Default**: Playwright default-off *Recommended* ( mia proposta) o default-on al posto di Cua?
2. **Owner unico**: ModelGlot rinuncia a Playwright se il plugin ufficiale è installato, oppure lo sostituisce (rimuove/coordina il plugin)?
3. **Versione**: Playwright lo pinniamo a una versione specifica con `npm install` gestito (richiede Node ≥ 20 nell'ambiente, quindi diventa un requisito del setup), oppure lo proponiamo solo se Node è già presente?

Rispondimi su questi tre punti, chiudo il piano definitivo (catalogo a 5 connettori + Playwright, con il vincolo anti-duplicazione verso il plugin ufficiale) e parto dalla PR 1.

Ho analizzato i tre documenti Playwright e tutto il resto. Ecco la mia proposta.

## 1. Cosa dicono i doc Playwright (fatti, non opinioni)

| Doc | Fatto | Implicazione per ModelGlot |
|---|---|---|
| [installation](https://playwright.dev/mcp/installation) | Node.js **≥ 20**; entry = `{"command":"npx","args":["@playwright/mcp@latest"]}`; **browser scarica automaticamente al primo uso**; **headed by default** | `npx @latest` a ogni avvio = fetch di rete non pinnato → inaccettabile per un prodotto gestito. Serve installazione **pinnata** con path assoluto |
| [clients/claude-code](https://playwright.dev/mcp/clients/claude-code) | `claude mcp add playwright npx @playwright/mcp@latest`; da `-s user` per lo scope utente | Il path CLI coincide con `~/.claude.json` → è già il target che hai scelto per Cua/Headroom |
| [clients/claude-desktop](https://playwright.dev/mcp/clients/claude-desktop) | entry in `claude_desktop_config.json` | **Non è il profilo 3P.** ModelGlot non scrive quel file: il profilo 3P (`configLibrary/<MODELGLOT_ID>.json`) ha invece `managedMcpServers`, che accetta stdio con `name`+`transport`+`command`/`args` (`docs/claude-desktop-1m-context-and-official-marketplace.md:174-176`) — confermato dagli screenshot (`ModelGlot Headroom`, *Locale gestito*) |
| [capabilities](https://playwright.dev/mcp/capabilities) | `--caps=core,network,storage,testing,vision,pdf,devtools,config`; **core sempre attivo** e include `browser_run_code_unsafe`, `browser_evaluate` | Le capability vanno scelte per preset, e il core contiene esecuzione di codice arbitrario → stessa classe di rischio di Cua, va governata esplicitamente |

## 2. Architettura: un catalogo, tre tipologie, due superfici

Il cuore del piano: **un solo catalogo** (`src/modelglot/config/connector_catalog.py`) con facet ortogonali, e **due target di provisioning** distinti:

- **Superficie A — profilo Claude Desktop 3P** (`managedMcpServers`): copre Chat + Code tab Desktop. Il Code tab traduce il profilo 3P per il motore Claude Code (`docs/…marketplace.md:162-166`) ⇒ una sola scrittura, due superfici.
- **Superficie B — Claude Code standalone** (`~/.claude.json` user scope): copre il terminale CLI.
- **Superficie C — componenti locali** (RTK/Headroom/Cua/Playwright): installati via installer, iniettati con i **CLI ufficiali** (`cua-driver connect --client claude`, `headroom mcp install --agent claude`, `rtk init --global --auto-patch`, `npm exec` pinned) ⇒ rollback unico e già esistente in `cli/optimizers.py:807-824`.

## 3. Tassonomia (facet) e catalogo

**Tipologie**: `service` (OAuth verso servizi) · `automation` (computer-use) · `web` (browser + test) · `optimization` (token saving) · `marketplace` (plugin Anthropic).

**Badge**: `Recommended` · `Official` · `Advanced` · `Detected` · `Installed`.

**Default**: `on` · `on-if-installed` · `proposed` (proposto nel setup, default-off).

| id | Tipo | Consegna | Superfici | Default | Badge | Requisiti | Owner/update |
|---|---|---|---|---|---|---|---|
| `composio` | service | remote HTTP + OAuth | 3P + CLI | **on** (già oggi, `claude_desktop_integration.py:402-409`) | Recommended, Official | account Composio | vendor |
| `microsoft365` | service | remote HTTP + OAuth | 3P + CLI | proposed | Official | account MS | vendor |
| `marketplace` | marketplace | plugin Anthropic | 3P (già registrati: `claude_desktop_integration.py:26-28`) | **on** | Official | — | vendor |
| `cua-driver` | automation | stdio locale | 3P + CLI | **on-if-installed** | Recommended | binario Cua | `modelglot-optimizers` |
| `playwright` | web | stdio locale | 3P + CLI | **on-if-installed** | Recommended, Official | Node ≥ 20 + browser | `modelglot-optimizers` (nuovo) |
| `headroom` | optimization | stdio locale | CLI (+3P se compatibile) | **on-if-installed** | Recommended | binario Headroom | `modelglot-optimizers` |
| `rtk` | optimization | hook prompt | CLI + Desktop | **proposed** | Recommended | binario RTK | `modelglot-optimizers` |

### I 3 pilastri della "parità con il piano a pagamento"

1. **Servizi** → Composio (un OAuth per l'intero catalogo) **+** i marketplace Anthropic già registrati: non serve reimplementare centinaia di connettori, basta esporli in Admin come voce `marketplace` con installazione one-click.
2. **Computer use** → Cua Driver, iniettato con `cua-driver connect --client claude` (skill pack inclusa: `~/.claude/skills/cua-driver` esiste già su questa macchina).
3. **Sviluppo web + test** → Playwright MCP con preset `--caps=testing,storage,devtools` (assertions, auth state, tracing/video). Bonus: ModelGlot ha già `pytest-playwright` (`pyproject.toml:119`) → lo stesso stack per E2E del progetto e per l'agente.

## 4. Gestione degli update (il punto che manca oggi)

Oggi `modelglot-optimizers` ha `init/status/update/adopt/register/remove` con manifest `~/.modelglot/optimizers.json` e ownership (`cli/optimizers.py:495-710`), ma **non è esposto in Admin** (grep `optimizer` in `admin_routes.py` → 0 match) e il pannello Token Optimization è read-only (`index.html:276`).

Propongo:
1. **Playwright entra in `modelglot-optimizers`** come quarto tool: `npm install` **pinnato** (versione + `integrity` sha512 dal registry), `playwright install chromium` con path browser cache sotto `~/.modelglot`, `status` (versione server + versione browser), `update` (bump pin + browser), `remove` (npm uninstall + cache + entry), `adopt` (rileva installazione `npx`/globale esistente).
2. **Nuova pagina Admin "Components"**: per ogni componente → stato (Installed / Detected / Outdated / Missing), versione installata, ultima disponibile, azioni **Install / Update / Adopt / Remove**, e per-surface lo stato di connessione (3P profile ↔ Claude Code). RTK/Headroom passano da read-only a gestibili.
3. **Aggiornamento remoto** (Composio/MS365/marketplace) = responsabilità del vendor: nell'Admin mostro "gestito dal vendor", non un bottone Update fuorviante.
4. **Politica di versione**: pin espliciti in un manifest versionato (`scripts/components.json`), update solo manuale o "apply available updates" esplicito — niente aggiornamenti silenziosi, coerente con `RTK` pinnato a SHA256 (`scripts/install.sh:1204-1259`).

## 5. Playwright: le 4 decisioni tecniche

1. **Node**: `@playwright/mcp` richiede Node ≥ 20. ModelGlot oggi non garantisce Node (richiede npm solo per pi/cline/dsh, `install.sh:48`). Proposta: **Node gestito da ModelGlot** in `~/.modelglot/node` (come fa pi in `~/.local/share/pi-node`), usato solo per Playwright → zero prerequisiti per l'utente.
2. **Version pin**: `@playwright/mcp@0.0.86` è pre-1.0 con breaking change frequenti (flag `--caps` introdotti di recente) → pin esplicito + update manuale, niente `@latest`.
3. **Conflitto con il plugin ufficiale**: il marketplace Anthropic contiene già il plugin `playwright` (`marketplace.json` riga 2899) e ModelGlot lo registra già nel profilo 3P → **un solo owner**: se il plugin è installato, ModelGlot non aggiunge il proprio entry stdio e mostra "available via official plugin"; se l'utente sceglie ModelGlot, il plugin viene disattivato.
4. **Preset capability**: default `core,testing,storage` (test web + auth state), `devtools` opzionale, `vision` disattivata di default (richiede modello vision + coordinate).

## 6. Onde di implementazione (PR)

| # | PR | Contenuto | Intent |
|---|---|---|---|
| 1 | `minor: Add connector catalog and detection service` | catalogo + facet + detection + stato Admin read-only | minor |
| 2 | `minor: Serve connector icons in the admin assets` | allowlist `connectors/` in `admin_routes.py:67-87,125-130` + badge UI | minor |
| 3 | `minor: Provision local connectors in Claude Desktop` | entry stdio in `managedMcpServers`, naming `ModelGlot <Nome>`, ownership, rollback | minor |
| 4 | `minor: Inject local connectors into Claude Code` | `~/.claude.json` user scope via CLI ufficiali, idempotente | minor |
| 5 | `minor: Manage Playwright as a modelglot component` | pin npm, Node gestito, browser, update/remove/adopt | minor |
| 6 | `minor: Add the Admin components page` | Install/Update/Adopt/Remove per RTK/Headroom/Cua/Playwright | minor |
| 7 | `minor: Redesign the integrations panel with connector icons` | card per tipologia, badge, wizard primo avvio | minor |
| 8 | `docs: Align connector plans and lifecycle documentation` | fix `docs/component-lifecycle-implementation-plan.md:79-80`, `README.md:133-135,661-687`, piano + indice | nessuno |

## 7. Decisioni che ti chiedo (con la mia raccomandazione)

1. **Node per Playwright**: Node gestito da ModelGlot in `~/.modelglot/node` **(mia)** vs prerequisito utente.
2. **Cua vs Playwright default**: mia proposta **Cua on-if-installed** e **Playwright on-if-installed** (sono complementari: desktop vs browser), con l'attenzione che `browser_run_code_unsafe` core + computer-use = due superfici sensibili attive insieme. Confermi, oppure Playwright default-off *Recommended*?
3. **RTK**: resta `proposed` (default-off, hook che riscrive i prompt) **(mia)** o `on-if-installed` come gli altri?
4. **Marketplace**: ModelGlot espone in Admin la voce `marketplace` con installazione one-click dei plugin Anthropic **(mia: sì)** — copre "connettori per interfacciarsi ai servizi" senza reimplementare nulla.

Confermi questi 4 punti (o li modifichi) scrivo `docs/claude-desktop-connectors-implementation-plan.md`, lo collego da `CONTRIBUTING.md` e `docs/implementation-plan-index.md`, e parto dalla PR 1.

Analizzata. **Sì, è meglio** — con tre caveat che vanno messi nel piano, non nascosti.

## Perché il plugin ufficiale è la scelta migliore

| Evidenza | Conseguenza |
|---|---|
| Il plugin contiene **solo** `.mcp.json` (`{"playwright":{"command":"npx","args":["@playwright/mcp@latest"]}}`) + `plugin.json` | È la stessa entry MCP, ma **distribuita e aggiornata da Anthropic/Microsoft**, non da noi |
| ModelGlot **già registra** `anthropics/claude-plugins-official` nel profilo 3P (`claude_desktop_integration.py:26-28`, `_ensure_official_marketplaces` :536-552) | Playwright è **già disponibile** in Desktop → Discover, senza codice nuovo |
| Il marketplace `claude-plugins-official` **è anche il paragone del piano a pagamento**: Google Drive, GitHub, Slack, Atlassian, Figma… sono *plugin del catalogo ufficiale* | La parità "servizi" si ottiene **esponendo il catalogo**, non reimplementando 2000 connettori |
| Claude Code CLI registra da solo `claude-plugins-official` alla prima sessione; il plugin si abilita con `enabledPlugins` in `~/.claude/settings.json` (scope utente) o `/plugin install playwright@claude-plugins-official` | Stessa UX su terminal e Desktop, **stessi settings file** |
| Un `managedMcpServers` con **lo stesso nome** può sostituire il server del plugin (`docs/claude-desktop-1m-context-and-official-marketplace.md:179-182`) | C'è un override **ufficialmente previsto** per i preset capability |

Un solo owner, zero server Playwright duplicati, zero manutenzione del `.mcp.json`.

## I tre caveat (reali, non marginali)

1. **Node ≥ 20 resta un prerequisito.** Il plugin usa `npx @playwright/mcp@latest` → serve Node e il browser si scarica al primo uso ([installation](https://playwright.dev/mcp/installation)). Il plugin non elimina il prerequisito, sposta solo chi gestisce il pinning.
2. **Niente capability preset.** Il `.mcp.json` del plugin non passa `--caps` → solo tool *core*. Per "sviluppo web **con i test**" servono `--caps=testing` (assertions, `browser_generate_locator`), `storage` (auth state), `devtools` (trace/video) ([capabilities](https://playwright.dev/mcp/capabilities)). Mitigazione officially-supported: entry `managedMcpServers` **con lo stesso nome `playwright`** che sostituisce il server del plugin con `npx @playwright/mcp@latest --caps=testing,storage,devtools`.
3. **Il controllo degli update non è più nostro.** `@latest` dentro il plugin = versione non pinnata, aggiornata dal marketplace, non da ModelGlot. Se vuoi versioni pinnate + integrità + update/adopt/remove (che è ciò che chiedi: "gestire gli update di questi componenti"), serve una **modalità gestita** alternativa.

## Proposta: Playwright in due modalità, un solo owner per superficie

| Modalità | Chi installa | Versione | Capability | Update | Quando |
|---|---|---|---|---|---|
| **Marketplace (default)** | plugin `playwright@claude-plugins-official` | `@latest` (Anthropic) | core | marketplace | utente |
| **Managed (advanced)** | ModelGlot (`npm` pin + integrity) | pin ModelGlot | `testing,storage,devtools` | **ModelGlot** (update/adopt/remove) | opt-in utente |

Regola anti-conflitto: **una sola entry Playwright attiva per superficie**. Se il plugin è installato/abilitato → ModelGlot non scrive entry proprie; se l'utente sceglie Managed → ModelGlot scrive l'entry con lo stesso nome (sostituzione consentita) e lo stato del plugin diventa "replaced". Nessuna doppia registrazione, mai.

## Architettura rivista: la parità con il piano a pagamento

| Bisogno | Risposta ModelGlot | Chi gestisce |
|---|---|---|
| **Connettori ai servizi** (Drive, GitHub, Slack, Atlassian, Figma…) | catalogo `marketplace` (plugin Anthropic) + **Composio** per connettori self-hosted | Anthropic / Composio |
| **Computer use** | **Cua Driver** | ModelGlot (componente) |
| **Sviluppo web + test** | **Playwright** (plugin officiale, override caps opzionale) | Anthropic / ModelGlot |
| **Risparmio token** | **RTK + Headroom** | ModelGlot (componenti) |

Il punto architetturale che cambia rispetto a prima: **ModelGlot non deve implementare i connettori di servizio uno per uno** — deve *esporre* il catalogo ufficiale (che già registra), fare daEquality UI di installazione/abilitazione, e aggiungere solo ciò che il marketplace non copre (Composio per self-hosted, Cua per computer-use, RTK/Headroom per token).

## Cosa può fare ModelGlot sui plugin (e cosa no)

| Azione | CLI (terminale) | Desktop 3P |
|---|---|---|
| Registrare il marketplace | già automatico | già fatto (`allowedPluginMarketplaces`) |
| Installare il plugin | `claude plugin install playwright@claude-plugins-official` (richiede CLI ≥ 2.1.339 per scope utente senza prompt) | **verifica Wave 0**: dove il profilo 3P registra i plugin installati (Marketplace → Discover → Organization) |
| Abilitare | `enabledPlugins` in `~/.claude/settings.json` | da verificare |
| Rilevare stato | `~/.claude/plugins/known_marketplaces.json`, `~/.claude/plugins/store/*.json`, `enabledPlugins` | da verificare (stato nel profilo) |
| Aggiornare | marketplace | marketplace |
| Sostituire il server con caps | `managedMcpServers` / `.claude.json` | `managedMcpServers` (override consentito, doc :179-182) |

Il detection su Desktop è l'unico buco reale: senza sapere come il profilo 3P registra l'installazione, l'Admin può mostrare "Available" ma non "Installed". Wave 0 lo sblocca.

## Onde riviste

| # | PR | Note |
|---|---|---|
| 1 | `minor: Add connector catalog and detection service` | catalogo a 5 tipologie (`service`, `automation`, `web`, `optimization`, `marketplace`), facet badge/default, detection (componenti + marketplace + plugin) |
| 2 | `minor: Serve connector icons in the admin assets` | allowlist `connectors/` (`admin_routes.py:67-87,125-130`) + badge UI |
| 3 | `minor: Provision local connectors in Claude Desktop` | entry stdio `ModelGlot <Nome>` per Cua/Headroom/Playwright-managed + ownership + rollback |
| 4 | `minor: Inject local connectors into Claude Code` | `~/.claude.json` user scope via CLI ufficiali |
| 5 | `minor: Manage Playwright as a modelglot component` | **modalità Managed**: pin npm + integrity + Node gestito + browser + update/remove/adopt + override caps |
| 6 | `minor: Add the Admin components page` | Install/Update/Adopt/Remove per RTK/Headroom/Cua/Playwright-managed |
| 7 | `minor: Redesign the integrations panel with connector icons` | card per tipologia, badge *Official/Recommended/Advanced/Detected*, azione "Install from marketplace" |
| 8 | `docs: Align connector plans and lifecycle documentation` | fix `docs/component-lifecycle-implementation-plan.md:79-80`, `README.md:133-135,661-687`, piano + indice |

## Decisioni finali

1. **Playwright**: default = plugin ufficiale; modalità Managed solo come *Advanced* con pin + caps `testing,storage,devtools` **(mia)** — oppure Managed default e plugin solo fallback.
2. **Node**: se l'utente sceglie Managed, ModelGlot gestisce Node ≥ 20 in `~/.modelglot/node` **(mia)**; nella modalità marketplace Node resta prerequisito → l'Admin mostra un avviso "Node ≥ 20 richiesto".
3. **RTK**: resta `proposed` (default-off, hook che riscrive i prompt) **(mia)**.
4. **Marketplace**: l'Admin espone il catalogo ufficiale con azione di installazione/abilitazione per superficie **(mia: sì)** — è il modo più economico per la parità "servizi".

Confermi (o modifichi) questi 4 punti: scrivo `docs/claude-desktop-connectors-implementation-plan.md` con la tassonomia completa, lo collego da `CONTRIBUTING.md` e `docs/implementation-plan-index.md`, e parto dalla PR 1.