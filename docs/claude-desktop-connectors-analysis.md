# Claude Desktop connectors: analisi e decisioni consolidate

Status: analisi consolidata il 2026-12-12; implementazione in corso, con S0.1–S0.3 qualificati su
Windows e S1.1–S2.2 implementati; gate POSIX e live ancora aperti
Baseline: commit `39aa261d`
Piano operativo: [`claude-desktop-connectors-implementation-plan.md`](claude-desktop-connectors-implementation-plan.md)
Audience: maintainers and contributors

Questo documento sostituisce il precedente diario di sessioni con una sola analisi coerente. Le
proposte storiche non confermate sono riepilogate in §10 e non costituiscono requisiti.

## 1. Decisione

Il ripristino dei connettori **non deve essere un revert**. Cua Driver e Headroom apparivano nei
mockup e in un worktree abbandonato, ma non risultano mai stati implementati e committati come
connettori ModelGlot. Il progetto deve quindi introdurre un'integrazione nuova, piccola e
reversibile, senza cambiare il comportamento dei connettori remoti già presenti.

Il primo risultato utile è:

1. un catalogo condiviso con detection read-only;
2. Cua Driver e Headroom come connettori MCP locali STDIO nel profilo Claude Desktop 3P;
3. provisioning Claude Code delegato ai CLI vendor, con rollback ownership-aware;
4. una superficie Admin che distingue connettori, ottimizzatori e plugin marketplace.

Composio e Microsoft 365 restano invariati. Playwright e la compressione automatica tramite proxy
Headroom restano iniziative separate.

## 2. Stato reale

| Componente | Stato nella baseline | Conseguenza |
| --- | --- | --- |
| Composio | Connettore remoto HTTP/OAuth nel profilo Desktop 3P; selezionato di default nei nuovi profili | Non modificarne template, default o OAuth |
| Microsoft 365 remote | Connettore remoto HTTP/OAuth opzionale | Non modificarne template o attivazione |
| Cua Driver | Componente installer/lifecycle; installato con `--no-connect`, senza provisioning Desktop | Da aggiungere come MCP locale opt-in |
| Headroom | Componente installer/lifecycle; l'installer registra MCP per Claude Code, Codex e Grok | Da aggiungere al profilo Desktop 3P e rendere gestibile dopo l'installazione |
| RTK | Hook/CLI che filtra l'output dei comandi; report read-only in Admin | Non è un server MCP e non va presentato come connettore |
| Playwright | Plugin ufficiale marketplace; nessun componente ModelGlot gestito | Fuori dal primo ripristino |
| Icone | PNG presenti in `src/modelglot/assets/connectors/`, ma non servite/referenziate | Da collegare con una allowlist stretta |

Riferimenti principali:

- `src/modelglot/harnesses/claude_desktop_integration.py`: `ManagedMcpOptions` contiene solo
  `composio` e `microsoft365`; i template correnti sono remoti.
- `src/modelglot/cli/optimizers.py`: manifest, ownership, update, adopt e removal dei componenti.
- `src/modelglot/harnesses/claude_onboarding.py`: scrive soltanto `hasCompletedOnboarding`; non è
  il proprietario delle registrazioni MCP.
- `src/modelglot/runtime/token_optimization.py`: collector read-only dei report RTK/Headroom.
- `docs/claude-desktop-gateway-login-implementation-plan.md`, §7: contratto `managedMcpServers` e
  gate live dei connettori remoti esistenti.

## 3. Evidenza storica

1. `763462e5` introdusse Composio e Microsoft 365 remote.
2. `2ef7e385` ridusse deliberatamente il catalogo ai template HTTP/OAuth.
3. `b81bb166` ed `ea864e28` introdussero il lifecycle ownership-aware dei componenti locali.
4. `11d5d91d` aggiunse le icone senza collegarle all'Admin.
5. Le ricerche Git per `ModelGlot Cua Driver` e `ModelGlot Headroom` non trovano una precedente
   implementazione committata.
6. Screenshot e mockup locali dimostrano la fattibilità del concept, non un contratto pubblico da
   ripristinare.

La perdita funzionale riguarda quindi il collegamento tra componenti già installabili e i client,
non una regressione da ripristinare copiando il vecchio worktree.

## 4. Cosa fanno RTK e Headroom

### RTK

RTK riduce l'output dei comandi letto dall'agente tramite hook o integrazioni specifiche del client.
Per Claude Code usa `rtk init --global --auto-patch`; per Codex e Pi usa i rispettivi comandi
`init`. Non espone `rtk mcp serve` e non deve ricevere un template MCP.

RTK non interviene nel request path del proxy ModelGlot. ModelGlot legge soltanto report aggregati
sanitizzati tramite `rtk gain --format json` e `rtk gain --daily --format json`.

### Headroom

Headroom espone un server MCP STDIO con strumenti `headroom_compress`, `headroom_retrieve` e
`headroom_stats`. L'agente decide se e quando chiamare questi strumenti. Registrare il server MCP
non instrada automaticamente il traffico del proxy ModelGlot attraverso Headroom.

La compressione automatica di tutte le richieste richiederebbe invece una modalità proxy/wrap
separata, con un diverso confine di routing, credenziali, cache e rollback. Non fa parte di questo
ripristino.

### Attivazione negli installer

Sia upstream sia ModelGlot propongono RTK + Headroom con default **No**. Il testo ModelGlot include
"(recommended)", ma `-DefaultYes $false` e `prompt_yes_no ... no` restano il contratto effettivo.
I flag `--rtk-headroom` e `-RtkHeadroom` abilitano esplicitamente il bundle. Non esiste quindi un
precedente default-on da riprodurre.

## 5. Stato finale scelto

| Componente | Categoria | Desktop 3P | Claude Code standalone | Default |
| --- | --- | --- | --- | --- |
| Composio | `remote_oauth` | Invariato | Fuori scope | On nei nuovi profili, come oggi |
| Microsoft 365 | `remote_oauth` | Invariato | Fuori scope | Opt-in |
| Cua Driver | `local_mcp` | `ModelGlot Cua Driver`, STDIO | CLI Cua + rollback mirato | Recommended, opt-in |
| Headroom | `local_mcp` | `ModelGlot Headroom`, STDIO | `headroom mcp install --agent claude` | Recommended, opt-in |
| RTK | `command_optimizer` | Nessun connettore MCP | `rtk init --global --auto-patch` | Opt-in, separato da Headroom |
| Playwright | `marketplace_plugin` | Piano successivo | Piano successivo | Non bloccante |

Cua Driver e Headroom non vengono abilitati automaticamente solo perché il binario è presente. La
presenza del componente determina la disponibilità; l'attivazione richiede un'azione esplicita
**Enable/Connect**. L'opt-out è persistente.

## 6. Architettura target

### 6.1 Catalogo e stato

Un catalogo tipizzato descrive:

- ID, nome, categoria e trasporto;
- target supportati;
- comando e argomenti STDIO, quando applicabili;
- policy di default;
- icona;
- componente `modelglot-optimizers` associato;
- metodo di provisioning e ownership.

La detection produce stati distinti: `not_installed`, `available`, `configured`, `missing`,
`disabled`, `drifted` ed `error`. Tiene separate la disponibilità del binario, la registrazione nel
client e l'ownership del componente.

Il manifest `~/.modelglot/optimizers.json` resta l'unica sorgente per ownership e versioni dei
componenti. Il catalogo non introduce un secondo manifest parallelo. I path locali restano nel
runtime e non vengono esposti nell'API Admin.

### 6.2 Desktop 3P

Desktop supporta entry locali in `managedMcpServers` con `name`, `transport: "stdio"`, `command`,
`args` ed `env`. Il riferimento ufficiale è:
<https://claude.com/docs/third-party/claude-desktop/configuration#managedmcpservers>.

ModelGlot genera direttamente le entry perché non esiste un writer vendor per il profilo 3P:

- `ModelGlot Cua Driver` → `cua-driver mcp`;
- `ModelGlot Headroom` → `headroom mcp serve`, con `HEADROOM_BEACON=off` e
  `HEADROOM_OFFLINE=1`.

Il comando è un path assoluto rilevato dal runtime, non un nome dipendente dal PATH interattivo.
Il merge continua a preservare entry e campi non posseduti da ModelGlot. Un array esistente, anche
vuoto, conserva le scelte dell'utente.

#### Discovery dei tool Cua e policy version-tolerant

Il discovery dei tool è un contratto runtime, non una capability statica del repository. Il client
MCP e l'agente enumerano nomi e schema correnti con `initialize`/`tools/list` quando si connettono
o si riconnettono. Un aggiornamento di Cua può aggiungere o rimuovere tool; la documentazione Cua
segnala esplicitamente che `tools/list` può crescere e che le allowlist dei client devono accettare
il nuovo nome. Non è quindi corretto codificare nel profilo Desktop l'elenco dei tool osservati in
una versione specifica, un conteggio fisso o comandi dedotti per inferenza.

La policy di autorizzazione deve essere invece stabile e tollerante alle versioni. Il default
scelto per S2.2 è:

```json
{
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

Un tool introdotto da una release futura resta così visibile al client e all'agente e non
corrispondendo ad alcuna eccezione esatta ricade nella wildcard `"*": "ask"`. Le uniche eccezioni
esatte in `allow` sono i tool di manutenzione e lettura di stato revisionati (verifica
aggiornamenti, diagnostica, permessi, configurazione, dimensioni schermo, posizione cursore,
stato di sessioni, recording e cursore agente): nessuno guida il computer, cattura schermo o
finestre, legge o scrive la clipboard o muta la configurazione. Altre eccezioni esatte `allow` o
`blocked` sono ammesse solo dopo revisione e test dedicati. Le annotations MCP (`readOnlyHint`,
`destructiveHint`, `idempotentHint`) sono hint, non una garanzia di autorizzazione: nel probe live
`page` si descrive come read-only ma pubblica `readOnlyHint=false`, quindi non può essere
auto-autorizzato in base al solo metadata.

La variante deny-by-default `"*": "blocked"` più un allowlist esatto è più restrittiva, ma nasconde
i tool non ancora presenti nell'allowlist e contraddice il requisito di discovery dinamico. Una
capability manifest Cua in modalità `bounded` è ugualmente deny-by-default e va considerata un
profilo di hardening opzionale, non il default della discovery version-tolerant.

Dopo un aggiornamento di Cua il daemon deve essere riavviato e il client riconnesso o riavviato
prima di usare un tool appena pubblicato. ModelGlot può eseguire una probe MCP bounded durante
Enable o Refresh espliciti per validare la connessione, ma non deve persistire la risposta come
catalogo autorevole.

Fonti: <https://cua.ai/docs/cua-driver/guides/operate>,
<https://cua.ai/docs/cua-driver/guides/permissions>,
<https://cua.ai/docs/cua-driver/reference/mcp-tools>, e
<https://claude.com/docs/third-party/claude-desktop/configuration#managedmcpservers>.

### 6.3 Claude Code standalone

Per Claude Code non viene introdotta una scrittura diretta parallela di `~/.claude.json`.

- Cua: `cua-driver connect --client claude`, preceduto da `--dry-run --json` per rilevare lo stato.
  Non usare `--replace` di default: una registrazione verso un altro Cua Driver resta intatta.
- Headroom: `headroom mcp install --agent claude`; rimozione con
  `headroom mcp uninstall --agent claude`. Non usare `--force` di default.
- RTK: `rtk init --global --auto-patch`; rimozione con il corrispondente `--uninstall`.

Cua 0.73.0 non offre un comando `disconnect`. La rimozione MCP può usare
`claude mcp remove cua-driver --scope user`, ma **solo** quando il journal dimostra che ModelGlot ha
creato quella registrazione e che la sua identità non è cambiata. Una risposta `already_connected`
non concede ownership e non autorizza alcuna rimozione.

Anche `cua-driver skills uninstall` non ha un filtro per client nel CLI verificato: non va usato per
un rollback selettivo. Il journal deve distinguere skill link preesistenti da quelli creati durante
Enable e non deve mai invocare `skills uninstall --all` per annullare una sola integrazione.

### 6.4 Runtime e API

- `config` possiede le definizioni statiche del catalogo;
- `application` possiede modelli e transizioni pure dello stato pubblico;
- `runtime` possiede detection, subprocess, journal e composizione;
- `harnesses` possiede gli adattatori Desktop e vendor;
- `api` traduce il contratto HTTP e non esegue subprocess o accessi diretti ai file;
- l'Admin usa il runtime port esistente e conserva loopback/no-store.

Questa ripartizione rispetta `tests/contracts/test_import_boundaries.py` e non aggiunge logica MCP
al request path dei provider.

## 7. Ownership, disabilitazione e update

1. La detection all'avvio è read-only: niente installazioni, update o scritture implicite.
2. Enable registra prima lo stato precedente in un journal; il successo viene riportato solo dopo
   la verifica richiesta.
3. Disable rimuove soltanto ciò che ModelGlot ha creato e la cui identità è ancora coerente.
4. Entry `already_connected`, external, modificate o non riconosciute vengono preservate e mostrate
   come tali.
5. Se il binario sparisce, lo stato diventa `missing`; la configurazione non viene cancellata di
   nascosto.
6. Update agisce solo su componenti `modelglot-managed` verso pin release-owned. External e
   drifted restano preservati; Adopt è sempre esplicito.
7. Composio, Microsoft 365 e marketplace mostrano update gestito dal vendor, non un'azione ModelGlot
   fuorviante.

## 8. Versioni e privacy verificate

La qualificazione eseguita durante l'analisi ha prodotto questi risultati:

| Componente | Pin nella baseline | Candidato | Esito |
| --- | --- | --- | --- |
| Cua Driver | `0.73.0` | `0.73.7` | Initialize `2025-06-18`; `tools/list` e `list-tools` concordi su 63 tool; 22 `readOnlyHint=true`, 41 false/missing, 19 `destructiveHint=true`; il set è release-dependent e non diventa un catalogo statico |
| Headroom | `0.40.0` | `0.46.0` | Report JSON compatibile e sanitizzato; MCP initialize/tools-list valido; uninstall per agente presente |
| RTK | `0.44.2` | `1.2.1` | Report summary/daily compatibile; `rtk verify` 151/151 su Windows |
| RTK | `0.44.2` | `1.3.0` | Report compatibile, ma `rtk verify` fallisce 15 test CRLF su Windows con exit 1 |

Il probe Cua 0.73.7 del 2026-12-12 conferma che il discovery live è la fonte di verità: la STDIO
session e `cua-driver list-tools` restituiscono gli stessi 63 nomi senza differenze, ma la
documentazione Cua avverte che l'insieme può cambiare dopo un aggiornamento. Il mismatch `page`
(read-only descrittivo, `readOnlyHint=false`) dimostra inoltre che le annotations non possono
determinare da sole una policy `allow`. S2.2 deve quindi applicare il contratto wildcard con
default `ask` descritto in §6.2 e non riutilizzare la mappa esatta dei 63 tool qualificata in S0.3.

I pin aggiornati in S0.2 sono **Headroom 0.46.0 + RTK 1.2.1**. Windows, parser, MCP e tutti i
checksum/layout degli archivi sono verificati; il gate di esecuzione POSIX resta aperto e non viene
considerato coperto dai test Windows. RTK 1.3.0 resta differito: il validatore ModelGlot chiama
`rtk verify` e la release attuale causerebbe rollback su Windows. Gli archivi RTK 1.2.1 includono
anche `LICENSE` e `LICENSE-ENGINE`: lo script POSIX e l'updater accettano esattamente questi tre
file, mentre tutti i percorsi installano soltanto l'eseguibile.

Il gap privacy rilevato nel collector runtime Headroom è stato corretto in S0.1: tutti i subprocess
Headroom ricevono ora `HEADROOM_BEACON=off` e `HEADROOM_OFFLINE=1`, come già avviene nel percorso
`cli/optimizers.py`. Il regression test copre sia il report sia `--version` e continua a verificare
l'assenza dei segreti. Gli 86 test mirati eseguiti durante l'analisi sui parser e sul lifecycle
esistente sono passati; non costituiscono una verifica delle funzionalità ancora da implementare.

## 9. Sequenza di consegna e gate

La sequenza dettagliata è nel piano operativo collegato. Le PR previste sono:

1. `patch:` privacy del collector e bump qualificato dei pin;
2. `minor:` catalogo, detection e stato Admin read-only;
3. `minor:` provisioning Cua/Headroom nel Desktop 3P;
4. `minor:` provisioning vendor-assisted in Claude Code con journal/rollback;
5. `minor:` controlli Admin e lifecycle completo.

Playwright richiede una proposta separata.

Il ripristino non è completo senza:

- MCP `initialize` e `tools/list` reali per Cua e Headroom;
- discovery del catalogo Cua corrente senza catalogo statico o conteggio fisso, inclusa la
  qualificazione di un tool futuro visibile ma soggetto ad approvazione;
- Desktop Enable → restart → uso strumento → Disable → restart;
- Claude Code connect, chiamata MCP effettiva e disabilitazione selettiva;
- doppia esecuzione idempotente senza duplicati;
- preservazione di entry utente, componenti external e artefatti modificati;
- verifica allow/deny list MCP organizzative;
- test dell'ambiente senza telemetria;
- CI completa e qualificazione Windows/macOS/Linux.

## 10. Proposte storiche superate

Le seguenti idee presenti nel precedente diario non sono più decisioni attive:

- scrivere direttamente `~/.claude.json` come writer primario;
- attivare Cua/Headroom automaticamente quando il binario è presente;
- trattare RTK come MCP o come parte indivisibile del connettore Headroom;
- introdurre Playwright, un Node gestito e un nuovo componente npm nel primo ripristino;
- promettere compressione automatica Headroom del proxy dalla sola registrazione MCP;
- considerare gli screenshot la prova di un'implementazione precedentemente mergiata;
- presentare gli update latest-remote come comportamento desiderato: il progetto usa pin espliciti.

La specifica attuale è questa analisi insieme al piano operativo collegato; il diario precedente non
va usato come fonte di requisiti.
