# Claude Desktop: contesto 1M e marketplace ufficiali

Status: ricerca e implementazione completate
Data: 2026-11-27
Ultimo aggiornamento: 2026-12-11
Ambito: profilo gateway ModelGlot per Claude Desktop in modalità third-party (3P)

Panoramica del profilo ModelGlot e delle altre migliorie implementate:
[`claude-desktop-modelglot-profile.md`](claude-desktop-modelglot-profile.md).

## Sintesi

Il profilo gateway ModelGlot creato da ModelGlot ora abilita:

- `modelPrefer1mContext: true`, così Claude Desktop preferisce la variante da un milione
  di token per i modelli che la supportano;
- `allowedPluginMarketplaces`, con tutti i cinque marketplace mostrati da **Curated by
  Anthropic** registrati come disponibili: Claude Code, Cowork, Financial Services, Legal e
  Life Sciences;
- `ModelGlot Composio`, un connettore MCP gestito, come prima scelta per i nuovi profili e per
  la migrazione dei profili collegati che non contengono ancora `managedMcpServers`;
- il connettore **Microsoft 365 Remote** come alternativa specialistica selezionabile
  esplicitamente, non come secondo connettore Microsoft 365 abilitato per default.

I marketplace sono cataloghi resi disponibili: ModelGlot **non installa automaticamente i
singoli plugin**. Composio è invece un connettore MCP autonomo, registrato in
`managedMcpServers`, e non uno dei plugin contenuti nei cinque marketplace.

La configurazione è scritta nel profilo ModelGlot in
`src/modelglot/harnesses/claude_desktop_integration.py`. Il refresh del profilo
ripristina i cinque default ModelGlot e le scelte dei connector già registrate, ma conserva
eventuali marketplace aggiuntivi configurati dall'utente e le personalizzazioni dei marketplace
ufficiali già presenti.

## Ricerca

### Contesto da 1M token

Claude Desktop in modalità 3P non legge il routing del gateway da `ANTHROPIC_BASE_URL` o da
`~/.claude/settings.json`: usa il profilo di inferenza third-party. La chiave ufficiale per
la preferenza da 1M è:

```json
{
  "modelPrefer1mContext": true
}
```

La chiave è disponibile da Claude Desktop 1.28929.0. Ha effetto sui modelli che il client
riconosce come dotati di una finestra da 1M. Nella configurazione esplicita
`inferenceModels`, il modello deve avere `supports1m: true`; con il model discovery del
gateway, il client accetta anche `supports_1m: true` oppure `max_input_tokens` almeno
1.000.000.

Per rendere il segnale utile nel gateway ModelGlot, la vista Desktop di `GET /v1/models` espone
ora `supports_1m: true` per i modelli il cui catalogo provider dichiara una finestra di
almeno 1.000.000 token. La vista CLI resta invariata e continua a esporre le sole
metadati documentati per la discovery Claude Code.

La preferenza non aumenta la capacità del provider. Il modello a valle deve accettare la
richiesta e il percorso di traduzione deve inoltrare l'header beta `context-1m-2025-08-07`
quando richiesto dal client. ModelGlot conserva gli header `anthropic-beta` ricevuti nel percorso
Anthropic Messages, ma il provider finale deve supportare la beta e la sua finestra reale.

Il contesto 1M nel Claude Code CLI è un problema distinto: si seleziona un alias come
`sonnet[1m]` o `opus[1m]`, oppure si corregge la finestra di un ID custom con le impostazioni
previste dalla documentazione model-config. La modifica ModelGlot riguarda il profilo Desktop 3P.

Fonti:

- <https://claude.com/docs/third-party/claude-desktop/configuration#modelprefer1mcontext>
- <https://claude.com/docs/third-party/claude-desktop/gateway#context-window-and-compaction>
- <https://claude.com/docs/third-party/claude-desktop/models>
- <https://code.claude.com/docs/en/model-config>
- <https://code.claude.com/docs/en/llm-gateway-protocol#feature-pass-through>

### Marketplace ufficiali di plugin e skill

ModelGlot registra tutti i marketplace raggruppati da Claude Desktop sotto **Curated by
Anthropic** nella schermata verificata il 2026-11-27:

| Voce Desktop | Repository | Nome `marketplace.json` |
| --- | --- | --- |
| Claude Code plugins | `anthropics/claude-plugins-official` | `claude-plugins-official` |
| Cowork plugins | `anthropics/knowledge-work-plugins` | `knowledge-work-plugins` |
| Claude for Financial Services | `anthropics/financial-services` | `claude-for-financial-services` |
| Claude for Legal | `anthropics/claude-for-legal` | `claude-for-legal` |
| Claude for Life Sciences | `anthropics/life-sciences` | `life-sciences` |

I repository sono pubblici, usano `.claude-plugin/marketplace.json` e sono stati verificati
con accesso anonimo sul branch `main`. In particolare, il nome del marketplace Financial
Services non coincide con il nome del repository: `expectedName` deve essere
`claude-for-financial-services`. I marketplace **From partners**, il marketplace separato
`anthropics/skills` e la directory Claude Marketplace su `claude.ai` non fanno parte di
questo default.

Claude Code CLI registra automaticamente `claude-plugins-official` alla prima sessione
terminale interattiva, salvo una policy managed. Claude Desktop 3P non aggiunge invece da solo
i marketplace Curated by Anthropic: usa la chiave `allowedPluginMarketplaces`. ModelGlot
registra quindi:

```json
{
  "allowedPluginMarketplaces": [
    {
      "source": "github",
      "repo": "anthropics/claude-plugins-official",
      "ref": "main",
      "expectedName": "claude-plugins-official",
      "installationPreference": "available",
      "credentialKind": "anonymous"
    },
    {
      "source": "github",
      "repo": "anthropics/knowledge-work-plugins",
      "ref": "main",
      "expectedName": "knowledge-work-plugins",
      "installationPreference": "available",
      "credentialKind": "anonymous"
    },
    {
      "source": "github",
      "repo": "anthropics/financial-services",
      "ref": "main",
      "expectedName": "claude-for-financial-services",
      "installationPreference": "available",
      "credentialKind": "anonymous"
    },
    {
      "source": "github",
      "repo": "anthropics/claude-for-legal",
      "ref": "main",
      "expectedName": "claude-for-legal",
      "installationPreference": "available",
      "credentialKind": "anonymous"
    },
    {
      "source": "github",
      "repo": "anthropics/life-sciences",
      "ref": "main",
      "expectedName": "life-sciences",
      "installationPreference": "available",
      "credentialKind": "anonymous"
    }
  ]
}
```

`installationPreference: "available"` registra i cataloghi senza installare
automaticamente tutti i plugin. L'utente può scegliere i plugin da **Customize → Plugins →
Discover → Organization**, sia in Cowork sia in Code. `available` consente di seguire il branch
`main`; le preferenze `auto_install` e `required` richiedono invece un commit SHA completo di
40 caratteri e una distribuzione governata con pin di revisione. Per questo il default
ModelGlot non installa automaticamente codice eseguibile e non blocca gli aggiornamenti su un
commit che richiederebbe manutenzione manuale.

Desktop 3P clona il repository del marketplace e sincronizza le voci il cui contenuto è
relativo al repository stesso. Un manifest può anche dichiarare una sorgente esterna con
`source.source` `git-subdir` o `url`: quel contenuto non viene clonato durante la sincronizzazione
del catalogo, ma la voce resta disponibile per l'installazione manuale e viene recuperata dal
proprio repository quando l'utente la installa. Per `auto_install` o `required`, una sorgente
esterna richiede un commit SHA completo; con `available` l'installazione manuale non richiede
questo pin. La registrazione abilita quindi i marketplace ufficiali senza trasformare le
sorgenti esterne in plugin già installati o sincronizzati dal solo catalogo.

I plugin possono eseguire hook, script, monitor e server MCP con i permessi dell'utente.
Anche un marketplace ufficiale richiede quindi che l'utente valuti il plugin prima di
installarlo. Per i marketplace Git il dispositivo deve avere Git installato e accesso di rete a
GitHub; il download del marketplace avviene sull'host e non dipende da
`coworkEgressAllowedHosts`.

### Inventario verificato dei plugin disponibili

Il termine **plugin di default** è ambiguo: i cinque repository sono marketplace registrati, non
insiemi di plugin installati. Il conteggio seguente è quello delle voci presenti nei manifest
pubblici sul branch `main` il 2026-12-11 e serve a descrivere il catalogo, non lo stato di
installazione sul dispositivo.

| Marketplace | Voci | Contenuto |
| --- | ---: | --- |
| Claude Code | 316 | Utility Anthropic, code review e sicurezza, plugin per linguaggi, framework cloud, database, monitoraggio e connettori mantenuti da partner o altri autori. |
| Cowork | 123 | Workflow di lavoro come Productivity, Sales, Finance, Data, Legal, Marketing, Customer Support, Product Management, Engineering, Human Resources, Design e Operations, più plugin partner e verticali. |
| Financial Services | 19 | Workflow e agenti per financial analysis, investment banking, equity research, private equity, fund administration, KYC, valuation, month-end close e statement audit, oltre a LSEG, S&P Global e l'installer per Claude for Microsoft 365. |
| Legal | 13 | Workflow legali per commercial, privacy, product, corporate, employment, regulatory, AI governance, litigation, law student, legal clinic, legal builder e IP, più CoCounsel. |
| Life Sciences | 4 | Clinical trial protocol, scientific problem selection, clinical trial forecast e binder gauntlet. |

I cinque manifest contengono complessivamente 475 voci ma 384 identificatori univoci: 91 nomi
compaiono in più di un marketplace, soprattutto tra Claude Code e Cowork. Inoltre, l'etichetta
**Curated by Anthropic** o **official** non implica che Anthropic mantenga ogni plugin. La
documentazione ufficiale precisa che nel marketplace generale prevalgono plugin di partner e
altri autori, accanto a un insieme più piccolo mantenuto da Anthropic.

I cataloghi possono cambiare frequentemente. L'inventario deve quindi essere consultato nei
manifest live o nella scheda **Discover**, non trattato come un elenco stabile incorporato nel
prodotto.

### MCP e connettori nei profili gateway 3P

La scheda **Code** di Claude Desktop incorpora Claude Code e traduce automaticamente la
configurazione 3P del profilo per il motore Claude Code. Non bisogna copiare questi valori in
`~/.claude/settings.json` o in `~/.claude.json`: quelle configurazioni appartengono al Claude
Code standalone o alle impostazioni utente e non sono il meccanismo con cui ModelGlot popola il
profilo Desktop.

La documentazione ufficiale distingue tre casi:

1. **Server MCP dichiarati da un plugin.** Dopo l'installazione del plugin, i server remoti del
   suo `.mcp.json` possono essere usati nelle sessioni Cowork, Chat e Code che caricano quel
   plugin. Non serve duplicarli in `managedMcpServers`. L'eventuale accesso OAuth resta
   separato tra Code e il resto di Desktop.
2. **Connettori gestiti autonomi.** Un server remoto HTTP/SSE o locale stdio che non appartiene
   a un plugin si distribuisce con `managedMcpServers`. Le voci esterne richiedono `name` e
   `transport`, oltre a `url` o `command`; il campo `type` usato dal `.mcp.json` di un plugin
   non sostituisce `transport`. ModelGlot non inventa endpoint, credenziali o connettori e
   lascia invariate eventuali voci già configurate dall'utente.
3. **Sostituzione o autenticazione di un server del plugin.** Una voce `managedMcpServers` con
   lo stesso nome può sostituire il server del plugin quando servono, per esempio, un headers
   helper o una configurazione OAuth gestita. Non è un requisito generale per rendere
   disponibili gli MCP dei marketplace.

Il profilo ModelGlot non imposta `allowedPluginMcpServers` o `deniedPluginMcpServers`: una
lista allowed vuota bloccherebbe tutti i server remoti dei plugin e, una volta impostata,
escluderebbe anche i server locali stdio dei plugin. Non imposta nemmeno
`isLocalDevMcpEnabled: false`, perché disabiliterebbe gli MCP locali dei plugin. I valori di
default documentati (`allowedPluginMcpServers` assente = nessun limite,
`isLocalDevMcpEnabled` assente = `true`) mantengono quindi utilizzabili gli MCP dei plugin
installati senza introdurre una allowlist di rete globale. Eventuali policy già presenti nel
profilo vengono conservate.

Analogamente ModelGlot non imposta `userPluginMarketplacesEnabled: false`: quel valore
nasconderebbe i marketplace aggiunti dall'utente, in conflitto con il contratto di
conservazione del profilo. I cinque marketplace gestiti sono quindi garantiti, senza trasformare
questa modifica in una restrizione delle personalizzazioni esistenti. Le policy Claude Code
managed esterne possono avere precedenza; per combinarle con quelle generate da Desktop la
documentazione richiede `parentSettingsBehavior: "merge"` nella policy Claude Code, non nel
profilo ModelGlot.

### Marketplace Anthropic e Composio: sovrapposizioni e uso complementare

Composio Connect non è un plugin marketplace. Nel profilo Desktop 3P è un server MCP gestito
separato, dichiarato in `managedMcpServers`, che espone sette meta-tool per cercare gli schemi,
collegare app, eseguire azioni e gestire connessioni. Il plugin nativo Composio per Claude Code
e il CLI seguono invece un percorso di installazione diverso e non sono provisionati da
ModelGlot; non vanno aggiunti accanto al connettore Connect per lo stesso scopo.

Al 2026-12-11 l'indice pubblico Composio elenca 2.183 toolkit e dichiara più di 20.000 tool
operativi; 158 toolkit risultano con app OAuth gestita da Composio. Il toolkit
`MICROSOFT_365` comprende 1.208 operazioni Microsoft Graph per Outlook, OneDrive, OneNote,
Teams, SharePoint, Excel, Word, PowerPoint, To Do e Bookings. La copertura numerica non è però
direttamente confrontabile con i 384 plugin Anthropic: un toolkit Composio corrisponde a un
insieme di operazioni API, mentre un plugin può contenere un server MCP, skill, agenti, comandi,
hook e workflow di dominio.

Il confronto dei 384 identificatori Anthropic con gli slug Composio ha trovato 70 collisioni
nominali esatte. Queste collisioni sono candidati, non una misura automatica di doppioni
funzionali: due implementazioni possono avere azioni, permessi o livelli di servizio diversi.

<details>
<summary>Elenco completo delle 70 collisioni nominali al 2026-12-11</summary>

`activecampaign`, `aikido`, `airtable`, `amplitude`, `apollo`, `asana`, `auth0`, `box`,
`browser-use`, `buildkite`, `canva`, `clay`, `clickhouse`, `cloudflare`, `cloudinary`,
`databricks`, `datadog`, `discord`, `dropbox`, `dynatrace`, `exa`, `figma`, `firebase`,
`firecrawl`, `fullstory`, `github`, `gitlab`, `grafana-cloud-mcp`, `hostinger`, `hunter`,
`incident-io`, `intercom`, `langfuse`, `leadfeeder`, `linear`, `lusha`, `mapbox`, `mintlify`,
`miro`, `mongodb`, `neon`, `newrelic`, `notion`, `pagerduty`, `paypal`, `pigment`, `pinecone`,
`planetscale`, `posthog`, `postman`, `prisma`, `railway`, `render`, `resend`, `rootly`, `sanity`,
`sentry`, `shippo`, `slack`, `sourcegraph`, `stripe`, `supabase`, `tavily`, `telegram`,
`tinyfish`, `vercel`, `windsor-ai`, `wix`, `workos`, `zoominfo`.

</details>

Esistono anche collisioni semantiche che non coincidono letteralmente nei nomi. Le principali
sono Microsoft 365, Atlassian con Jira e Confluence, Google Workspace, QuickBooks, Zoom,
Monday e Salesforce. La voce `claude-for-msft-365-install` del marketplace Financial Services
non è un connettore Microsoft 365 generale: installa il connettore per l'add-in Microsoft 365 e
non sostituisce il toolkit `MICROSOFT_365` di Composio né il connettore Microsoft 365 diretto.

La regola anti-doppioni raccomandata è:

1. **Una sola porta per la stessa app.** Se un plugin Anthropic installato copre le operazioni
   richieste, non si usa anche il toolkit Composio della stessa app. Esempi tipici sono GitHub,
   Slack, Notion, Linear, Asana, Atlassian/Jira, Figma, Stripe, Airtable, Canva, Dropbox,
   HubSpot e Zapier.
2. **Composio per la coda lunga.** Si usa Composio quando l'app non è presente nel marketplace,
   quando un plugin fisso non è necessario, oppure quando l'azione richiesta manca nel plugin
   ufficiale. Ogni app richiede comunque una autorizzazione OAuth separata al primo utilizzo.
3. **Microsoft 365: una sola scelta.** Il default ModelGlot è Composio. Il connettore diretto
   Anthropic va preferito solo per requisiti specialistici di Graph, tenant e consent, data path
   o Conditional Access. Composio e Microsoft 365 diretto non devono essere abilitati insieme se
   la sovrapposizione non è intenzionale.
4. **I plugin di dominio restano complementari.** Financial Services, Legal, Life Sciences,
   Sales, Finance, Marketing, Design, Engineering, code review e i plugin per linguaggi non
   sono sostituiti da Composio.
5. **Un solo aggregatore predefinito.** Composio e il plugin Zapier hanno insiemi di app molto
   ampi e sovrapposti: si sceglie il percorso principale in base alle operazioni richieste, alle
   policy e al percorso dei dati.

### Criteri di attuazione e conservazione

1. Estendere `_OFFICIAL_MARKETPLACES` con i tre repository e i nomi manifest verificati,
   mantenendo l'ordine mostrato da Desktop.
2. Continuare a generare ogni voce con `source: "github"`, `ref: "main"`,
   `installationPreference: "available"` e `credentialKind: "anonymous"`.
3. Riutilizzare il merge esistente: Connect/Reconnect/Refresh aggiungono solo le voci mancanti,
   senza sovrascrivere una configurazione ufficiale personalizzata né rimuovere marketplace
   aggiuntivi.
4. Non duplicare in `managedMcpServers` i server MCP dichiarati dai plugin. I connector autonomi
   sono gestiti separatamente tramite i template Composio e Microsoft 365; le allow/deny list
   MCP e la capability degli MCP locali restano invariate.
5. Estendere i test del profilo fresco e del refresh a tutti i cinque marketplace e aggiungere
   un regression test per la conservazione delle configurazioni MCP.
6. Aggiornare questo documento, la guida del profilo e il README nello stesso cambiamento.

Criteri di accettazione: il JSON del profilo contiene esattamente i cinque marketplace
predefiniti nell'ordine previsto, un secondo refresh è idempotente, un profilo esistente riceve
soltanto i default mancanti e le scelte dei connector già registrate. Il refresh non crea o
cancella connettori estranei a ModelGlot e non modifica le policy MCP dell'utente. La verifica
manuale successiva consiste nel riavviare Desktop, attendere la sincronizzazione e controllare le
cinque sotto-schede Organization; l'installazione dei singoli plugin resta una scelta esplicita.

Fonti:

- <https://code.claude.com/docs/en/plugins/anthropic-marketplaces>
- <https://code.claude.com/docs/en/plugins/overview>
- <https://github.com/anthropics/claude-plugins-official>
- <https://github.com/anthropics/knowledge-work-plugins>
- <https://github.com/anthropics/financial-services>
- <https://github.com/anthropics/claude-for-legal>
- <https://github.com/anthropics/life-sciences>
- <https://claude.com/docs/third-party/claude-desktop/admin-console#plugin-marketplaces>
- <https://claude.com/docs/third-party/claude-desktop/extensions#plugin-marketplaces-admin>
- <https://claude.com/docs/third-party/claude-desktop/extensions#remote-mcp-servers-in-plugins>
- <https://claude.com/docs/third-party/claude-desktop/code>
- <https://claude.com/docs/third-party/claude-desktop/configuration#allowedpluginmarketplaces>
- <https://claude.com/docs/third-party/claude-desktop/configuration#managedmcpservers>
- <https://claude.com/docs/third-party/claude-desktop/configuration#allowedpluginmcpservers>
- <https://claude.com/docs/third-party/claude-desktop/configuration#islocaldevmcpenabled>
- <https://code.claude.com/docs/en/plugins/security>
- <https://docs.composio.dev/toolkits>
- <https://docs.composio.dev/docs/composio-connect>
- <https://docs.composio.dev/toolkits/microsoft_365>

## Sincronizzazione con l'account Claude.ai

### Risultato della verifica

Claude Desktop in modalità 3P non offre una sincronizzazione continua dell'inventario
personale Claude.ai. Il marketplace `allowedPluginMarketplaces` sincronizza il contenuto
del repository che l'amministratore ha configurato, non i plugin installati, le skill
salvate, i connector o i relativi accessi OAuth dell'utente.

Anthropic distingue tre meccanismi:

| Meccanismo | Contenuto | Frequenza | Account Claude.ai |
| --- | --- | --- | --- |
| Marketplace gestito | Plugin e skill del repository configurato | Ricalcolo periodico, in genere circa ogni 10 minuti | No, salvo credenziali del marketplace |
| Import Claude.ai | Chat, progetti e artefatti dell'utente | Copia one-shot | Sì, con autorizzazione nel wizard |
| Import da un altro Desktop | Sessioni e dati locali selezionati, inclusi plugin caricati e skill salvate | Copia one-shot | Indiretta, tramite export del dispositivo |

L'import diretto dall'account Claude.ai non trasferisce l'inventario dei plugin, dei
connector, delle estensioni desktop o dei token OAuth. Un export creato da un altro
Claude Desktop può contenere plugin caricati e skill salvate, ma questi arrivano
disattivati e non include accessi ai connector, estensioni desktop, marketplace o
impostazioni dei plugin.

La documentazione ufficiale afferma esplicitamente che ogni import da Claude.ai è una
copia one-shot: l'attività successiva nel account non compare in Desktop finché l'utente
non esegue un nuovo import. Non esiste inoltre un'API pubblica documentata che enumeri i
plugin personali o i connector dell'account e li installi in un profilo 3P.

### Import Claude.ai supportato da Desktop

Claude Desktop espone la chiave `claudeAiImport`, disponibile dalla versione
`1.10628.0`. La forma minima per abilitare il wizard **Settings → Import & export** è:

```json
{
  "claudeAiImport": {
    "enabled": true,
    "bannerBehavior": "detect"
  }
}
```

I campi disponibili hanno semantica distinta:

| Campo | Semantica |
| --- | --- |
| `enabled` | Abilita il wizard; il valore predefinito è `false`. |
| `allowedOrganizationUuids` | Consente il sign-in solo per gli UUID Claude.ai indicati. Una lista vuota non consente alcuna importazione; un account personale viene rifiutato quando la lista è presente. |
| `automatic3pImport` | Copia una volta dati 3P precedenti presenti sul computer. Non importa l'account Claude.ai e non è controllato da `enabled`. |
| `exportEnabled` | Consente di esportare i dati locali per un altro dispositivo; richiede anche `enabled`. |
| `bannerBehavior` | Controlla il prompt `off`, `detect` o `show`. |

L'import con sign-in concede a Claude Desktop il permesso di richiedere una copia one-shot
dei dati dell'utente. ModelGlot non deve ricevere, copiare o memorizzare il token OAuth
Claude.ai: autenticazione, download dell'export e import devono restare nel processo
Desktop. Un export scaricato può contenere dati sensibili e non è cifrato.

Per le organizzazioni Team ed Enterprise, il workspace owner deve abilitare
**Allow members to export their own data**. Il flag non può essere attivato in
organizzazioni HIPAA-ready. `allowedOrganizationUuids` consente di limitare il wizard a
organizzazioni approvate, ma ModelGlot non deve indovinare o deduplicare tale UUID.

### Piano di implementazione ModelGlot raccomandato

L'attivazione dovrebbe essere un'azione esplicita e reversibile, non una conseguenza
silenziosa di Connect:

1. Aggiungere a
   `src/modelglot/harnesses/claude_desktop_integration.py` un'opzione separata
   per l'import Claude.ai. Non accorpare l'opzione a `modelPrefer1mContext` o ai
   marketplace, perché attiva un flusso OAuth e trasferisce dati dell'utente.
2. Quando l'opzione è attiva, scrivere soltanto
   `claudeAiImport.enabled: true` nel profilo ModelGlot e preservare gli altri campi
   `claudeAiImport` scelti dall'utente. Il refresh non deve riattivare un import
   disabilitato manualmente, a meno che ModelGlot non mantenga esplicitamente la policy.
3. Esporre lo stato nell'Admin API e nella card **Integrations**, indicando che
   l'import è one-shot e non una sincronizzazione continua.
4. Accettare `allowedOrganizationUuids` solo come allowlist esplicita fornita
   dall'amministratore. Non usare una lista vuota, perché disabiliterebbe l'import.
5. Non attivare `automatic3pImport` per impostazione predefinita: copia in background
   memoria, istruzioni, cartelle, task e plugin eseguibili senza una revisione
   granulare del contenuto importato.
6. Non attivare `exportEnabled` salvo richiesta esplicita, poiché produce un archivio ZIP
   non cifrato che può contenere password o chiavi API presenti nei plugin.
7. Per importare plugin caricati e skill salvate da un export di un altro Desktop,
   richiedere all'utente di abilitare anche `userPluginUploadsEnabled`,
   `skillCreationEnabled`, `scheduledTasksEnabled` e, per i server MCP locali,
   `isLocalDevMcpEnabled`. I plugin e le skill importate devono comunque essere
   riattivati manualmente.
8. Aggiungere test unitari per idempotenza, conservazione della allowlist, disattivazione
   tramite refresh, assenza di token nell'API e rollback; aggiungere un test manuale con
   una release Desktop supportata che verifichi il pulsante **Import…** e la copia
   one-shot senza scrivere sull'account remoto.

### Alternative per plugin e connector

Per avere plugin sempre aggiornati in 3P, la soluzione supportata è un marketplace
controllato dall'amministratore, erogato tramite `allowedPluginMarketplaces` con una
revisione Git o HTTPS pinnata. Il contenuto viene ricalcolato periodicamente dal
repository, ma questo non crea un ponte con l'inventario personale Claude.ai.

Per i connector, la soluzione supportata è `managedMcpServers`, con OAuth configurato per
il server remoto. I connector etichettati **Made by Anthropic** sono ospitati
sull'infrastruttura Anthropic e restano disponibili soltanto nel Desktop standard. Le
estensioni desktop locali sono caricate in 3P quando
`isDesktopExtensionEnabled` è attivo, ma la documentazione non offre una sincronizzazione
dell'inventario installato sull'account.

La strategia raccomandata è **Composio Connect come connettore predefinito per la coda lunga
di app**: il suo toolkit `MICROSOFT_365` copre tramite Microsoft Graph Outlook, OneDrive,
OneNote, Teams, SharePoint, Excel, Word, PowerPoint, To Do e Bookings, oltre agli altri
servizi disponibili tramite la stessa connessione MCP. Ogni app upstream richiede comunque una
concessione OAuth distinta. Composio è selezionato per default sui nuovi profili e viene migrato
nei profili collegati che non hanno ancora un campo `managedMcpServers`; un array vuoto registra
invece la disattivazione esplicita e impedisce al refresh di riabilitarlo.

Il connettore **Microsoft 365 remoto** (il template mostrato nella finestra 3P) resta un'opzione
specialistica per esigenze specifiche di Graph, consent, data path o Conditional Access.
L'alternativa **locale built-in** esiste in Claude Desktop, ma ModelGlot non la offre nel
proprio flusso di provisioning. Il connettore diretto non è una terza sorgente da affiancare
indiscriminatamente a Composio: le due coperture Microsoft 365 non vanno attivate insieme per
impostazione predefinita.

La scelta Composio non impone l'installazione di tutti i plugin Anthropic. Per evitare doppioni,
ogni app deve avere un solo percorso primario: un plugin marketplace installato e sufficiente
per l'uso previsto ha priorità sul toolkit Composio della stessa app; Composio copre le app non
presenti nei cataloghi e le operazioni non disponibili nel plugin prescelto. Il plugin Zapier
richiede la stessa disciplina, perché anche il suo catalogo è ampio e sovrapposto.

Il [piano di provisioning dei connettori gestiti](claude-desktop-gateway-login-implementation-plan.md#7-managed-connector-provisioning--microsoft-365-and-composio)
contiene prerequisiti Entra/OAuth, frammenti JSON, egress, policy iniziali, il percorso CLI
separato per Claude Code e i test di accettazione. Le voci inserite manualmente nel profilo
ModelGlot sono conservate dal refresh; i template e i controlli Admin applicano solo i
connector selezionati dall'utente o il default Composio previsto per i nuovi profili.

La Plugins API beta per organizzazioni Enterprise può essere valutata come pipeline di
inventario e ripubblicazione controllata: elencare plugin organizzativi, revisionarli e
pubblicarli in un marketplace governato. Non è un'API di sincronizzazione del profilo
Desktop 3P, non è disponibile per organizzazioni HIPAA-ready e non risolve il caso dei
plugin installati su un account personale.

Fonti:

- <https://claude.com/docs/third-party/claude-desktop/import>
- <https://claude.com/docs/third-party/claude-desktop/configuration#claudeaiimport>
- <https://claude.com/docs/third-party/claude-desktop/data-storage>
- <https://claude.com/docs/third-party/claude-desktop/extensions>
- <https://claude.com/docs/third-party/claude-desktop/overview>
- <https://platform.claude.com/docs/en/manage-claude/plugins-api>

## Comportamento implementato

- Connect e Reconnect creano o aggiornano il profilo ModelGlot con
  `modelPrefer1mContext: true`.
- Connect e Reconnect garantiscono la presenza dei cinque marketplace Curated by Anthropic
  elencati sopra, senza installare automaticamente i singoli plugin.
- I nuovi profili ricevono per default il connettore gestito `ModelGlot Composio`; i profili
  collegati che non contengono ancora `managedMcpServers` vengono migrati con la stessa scelta.
  Un `managedMcpServers` vuoto o un connettore Composio disabilitato preserva la scelta
  esplicita dell'utente durante i refresh successivi.
- Microsoft 365 Remote è un connettore alternativo selezionabile esplicitamente; non viene
  aggiunto insieme a Composio per default.
- Refresh ripristina `modelPrefer1mContext: true` se il profilo è stato modificato.
- Refresh conserva marketplace aggiuntivi, le configurazioni personalizzate dei marketplace
  ufficiali già presenti, i connector già scelti e tutte le altre configurazioni MCP.
- Il profilo non limita gli MCP remoti o locali dei plugin e non ne duplica i server dichiarati
  nei manifest in `managedMcpServers`.
- La discovery Desktop marca con `supports_1m: true` soltanto i modelli con una finestra
  provider nota e almeno 1.000.000 token.
- La discovery CLI non cambia.
- L'import Claude.ai e `automatic3pImport` non sono ancora configurati dal profilo ModelGlot.
  Il piano per un'attivazione esplicita e one-shot è documentato sopra; non esiste una
  sincronizzazione continua dell'account.

## Verifica

Test mirati:

```powershell
uv run --locked pytest -q tests/harnesses/test_claude_desktop_integration.py tests/api/test_model_listing.py
```

Controlli statici:

```powershell
uv run --locked ruff format --check src/modelglot/harnesses/claude_desktop_integration.py src/modelglot/api/model_catalog.py tests/harnesses/test_claude_desktop_integration.py tests/api/test_model_listing.py
uv run --locked ruff check src/modelglot/harnesses/claude_desktop_integration.py src/modelglot/api/model_catalog.py tests/harnesses/test_claude_desktop_integration.py tests/api/test_model_listing.py
uv run --locked pyrefly check src/modelglot/harnesses/claude_desktop_integration.py src/modelglot/api/model_catalog.py
```
