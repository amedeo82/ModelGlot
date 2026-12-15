# Piano di implementazione: classificazione e filtri dei provider nell'Admin

Status: proposed; nessuno degli step di questo piano è implementato
Data: 2026-12-14
Indice: [`implementation-plan-index.md`](implementation-plan-index.md)
Audience: maintainers and contributors

## Obiettivo

Permettere di individuare rapidamente i provider supportati nell'area Admin di ModelGlot in base
al tipo di accesso, alla modalità economica disponibile e al ruolo del provider, senza mostrare
prezzi, costi per token o informazioni non verificate sul piano personale dell'utente.

Il risultato atteso è una barra di ricerca e filtri applicati ai provider, accompagnata da badge
brevi e oneste sulle card. La classificazione deve essere strutturata, deterministica e verificabile;
non può essere dedotta dal nome di un modello, dalla presenza di una chiave API o da una descrizione
testuale non strutturata.

## Baseline corrente

L'Admin mostra i provider in quattro gruppi:

- OAuth providers;
- Cloud providers;
- Local providers;
- Custom providers.

Ogni gruppo remoto è inoltre separato in provider configurati e non configurati. La scelta dei
gruppi e degli stati è implementata in
`src/modelglot/api/admin_static/admin.js:360-422`. La categoria `cloud` è residuale: include
ogni provider che non è OAuth, local o custom.

Il payload `provider_status` espone oggi identificatore, nome, sito, logo, tipo operativo, stato,
label e chiavi di configurazione (`src/modelglot/config/admin/status.py:15-96`). Non contiene una
classificazione economica o di ruolo.

Alcune informazioni economiche sono presenti, ma solo nel testo delle istruzioni di
configurazione. Esempi:

- free tier di Mistral e Gemini
  (`src/modelglot/config/admin/provider_manifest.py:48-52`,
  `src/modelglot/config/admin/provider_manifest.py:139-146`);
- subscription Kimi Code e ClinePass
  (`src/modelglot/config/admin/provider_manifest.py:125-130`,
  `src/modelglot/config/admin/provider_manifest.py:156-162`);
- pay-as-you-go di Alibaba Cloud, Z.ai e QwenCloud
  (`src/modelglot/config/admin/provider_manifest.py:99-105`,
  `src/modelglot/config/admin/provider_manifest.py:171-198`).

Queste informazioni sono utili ma non possono essere usate come filtro senza una fonte di verità
strutturata. Un provider può inoltre offrire contemporaneamente piani differenti: OpenCode, per
esempio, espone un gateway curated e un gateway subscription
(`src/modelglot/config/admin/provider_manifest.py:61-66`).

## Regole di prodotto

1. **Nessun prezzo.** Il piano non mostra prezzi per token, costi stimati, saldo, fatturazione o
   prezzi ricavati da models.dev.
2. **Nessuna promessa commerciale.** I badge usano formulazioni come `Free tier`,
   `Subscription` e `Pay-as-you-go`; non dichiarano importi, limiti o disponibilità per un account.
3. **Più modalità ammesse.** Un provider può avere più di una modalità economica e deve poter
   comparire in più filtri commerciali.
4. **Accesso e modalità sono dimensioni diverse.** OAuth non implica free o paid; una API key non
   implica subscription; un provider locale non viene classificato come servizio commerciale.
5. **Unknown resta unknown.** Una classificazione assente non viene convertita in free, paid o
   false. Il filtro `Unclassified` mostra i provider senza metadati commerciali.
6. **Nessuna inferenza dal nome del modello.** Un identificatore come `openrouter/free` non
   classifica l'intero provider come gratuito.
7. **Ruolo descrive il punto di accesso.** Non dichiara chi possiede o addestra un modello e non
   sostituisce l'attribuzione del modello nel catalogo.
8. **Classificazione statica e revisionabile.** Ogni classificazione deve avere una fonte
   pubblica ufficiale o documentazione del provider e una data di revisione interna.
9. **Nessun impatto sul routing.** La classificazione non modifica chiavi, base URL, provider
   selezionati, fallback, modelli o wire protocol.
10. **Nessuna credenziale.** Fonti, fixture e test non contengono token, chiavi, cookie o URL
    privati.

## Tassonomia proposta

### Accesso

Il tipo di accesso continua a derivare dai dati esistenti e non viene duplicato in un nuovo enum:

| UI | Origine |
| --- | --- |
| OAuth | `ProviderAuthKind.CONNECTED_ACCOUNT` |
| API key | provider remoto con `ProviderAuthKind.CONFIGURATION` |
| Local | descriptor con `local_probe_path` |
| Custom | provider definito dall'utente |

La label `Cloud providers` viene rinominata `API key providers`, perché `cloud` è residuale e non
descrive il requisito di autenticazione.

### Modalità economica

Il contratto Admin deve consentire zero o più valori per provider:

| Valore | Label UI | Definizione |
| --- | --- | --- |
| `free_tier` | Free tier | Il provider offre un accesso gratuito limitato o un piano gratuito |
| `subscription` | Subscription | L'accesso è incluso in una subscription o in un piano ricorrente |
| `pay_as_you_go` | Pay-as-you-go | Il consumo viene fatturato in funzione dell'utilizzo o del credito prepagato |

La lista vuota significa `Unclassified`. Non viene introdotta una modalità `free` separata da
`free_tier`, perché non è possibile affermare che un provider sia gratuito in assoluto.

### Ruolo

Il ruolo è una classificazione multipla perché alcuni provider ricoprono più funzioni:

| Valore | Label UI | Definizione |
| --- | --- | --- |
| `model_provider` | Model provider | Il provider offre direttamente API e modelli sotto il proprio marchio |
| `gateway` | Gateway | Il provider instrada richieste verso modelli o servizi di altri provider |
| `inference_host` | Inference host | Il provider ospita e serve modelli tramite un'infrastruttura inferenziale dedicata |
| `developer_service` | Developer service | Il provider offre un piano o gateway ottimizzato per un servizio di sviluppo |
| `local` | Local | Il runtime o i modelli sono eseguiti sulla macchina dell'utente |
| `custom` | Custom | La classificazione non è gestita dal catalogo ModelGlot |

Il ruolo è un filtro, non un nuovo raggruppamento predefinito: un provider multi-ruolo deve poter
essere selezionato da ciascun ruolo senza duplicare la card o inventare un ruolo primario.

## Contratto dati

La classificazione è metadato di presentazione Admin e deve vivere in un modulo dedicato, senza
aggiungere campi commerciali al runtime dei provider. Percorso previsto:

```text
src/modelglot/config/admin/provider_classification.py
  -> src/modelglot/config/admin/status.py
  -> payload provider_status in config/admin/values.py
  -> src/modelglot/api/admin_static/admin.js
```

Il modulo previsto definisce:

```python
class ProviderCommercialMode(StrEnum):
    FREE_TIER = "free_tier"
    SUBSCRIPTION = "subscription"
    PAY_AS_YOU_GO = "pay_as_you_go"


class ProviderRole(StrEnum):
    MODEL_PROVIDER = "model_provider"
    GATEWAY = "gateway"
    INFERENCE_HOST = "inference_host"
    DEVELOPER_SERVICE = "developer_service"
    LOCAL = "local"
    CUSTOM = "custom"
```

Una classificazione tipizzata deve contenere almeno:

- `commercial_modes`: tupla di `ProviderCommercialMode`;
- `roles`: tupla di `ProviderRole`;
- `source_url`: fonte pubblica usata per la revisione;
- `reviewed_at`: data della revisione.

Il payload `provider_status` espone solo i dati necessari alla UI:

```json
{
  "provider_id": "example",
  "commercial_modes": ["free_tier", "pay_as_you_go"],
  "roles": ["model_provider"]
}
```

`source_url` e `reviewed_at` restano metadati interni inizialmente. L'Admin deve mostrare soltanto
i valori classificati e deve usare `[]` per un provider custom non classificato.

## Esperienza Admin proposta

La barra dei filtri precede l'elenco provider e contiene:

- ricerca testuale per nome visualizzato e provider ID;
- filtro `Access` con OAuth, API key, Local e Custom;
- filtro `Commercial model` con Free tier, Subscription, Pay-as-you-go e Unclassified;
- filtro `Provider role` con i ruoli definiti dalla tassonomia;
- filtro `Status` con All, Ready e Needs setup;
- conteggio dei provider corrispondenti;
- pulsante `Reset filters`.

Le dimensioni diverse si combinano con AND. All'interno della dimensione commerciale un singolo
valore selezionato include ogni provider che possiede almeno quella modalità. La ricerca testuale
è case-insensitive e non modifica i dati del provider.

Le card mostrano uno o più badge commerciali. Il badge `Unclassified` non viene mostrato sulla
card: la condizione è disponibile solo nel filtro. I badge devono avere testo accessibile e non
possono affidare il significato al solo colore.

La presentazione predefinita mantiene i raggruppamenti per accesso e le sottosezioni di stato
esistenti. Il piano non introduce un selettore `Group by`, perché un provider con più modalità o
ruoli renderebbe i raggruppamenti multipli ambigui o duplicati. Filtri e badge risolvono il caso
d'uso senza duplicare le card.

Gli stati OAuth devono usare la stessa logica effective-state già impiegata dal rendering delle
card, includendo `loading`, `connected` e `disconnected`; filtro e posizione nella card non possono
divergere.

## Wave 0 — Baseline e decisioni

### PC0.1 — Registrare il contratto e il baseline corrente

**Stato:** aperto.

**Attività:**

1. Registrare il payload `GET /admin/api/config` per un provider OAuth, uno API key, uno local e
   uno custom.
2. Registrare i quattro gruppi e le sottosezioni configurato/non configurato verificati dal test
   `e2e/test_provider_modals.py:122-140`.
3. Definire la semantica di `Ready` e `Needs setup` per OAuth, API key e local senza duplicare le
   regole presenti in `admin.js:416-422`.
4. Definire il comportamento atteso per ricerca, combinazione dei filtri, zero risultati, reset e
   aggiornamento asincrono dello stato OAuth.
5. Decidere se i filtri devono sopravvivere alla navigazione tra le viste Admin. La raccomandazione
   iniziale è mantenerli in memoria per la sola vista Providers e azzerarli al reload della pagina.

**Acceptance:** il contratto copre i quattro tipi di accesso, gli stati effettivi, i filtri
combinati, il reset e il caso senza risultati.

### PC0.2 — Auditare la tassonomia sui provider supportati

**Stato:** aperto; decision gate.

**Attività:**

1. Produrre una classificazione per tutti i provider del catalogo, usando una fonte pubblica
   ufficiale o la documentazione primaria del provider.
2. Separare le modalità documentate dal ruolo del provider e assegnare entrambe indipendentemente.
3. Registrare esplicitamente i provider per cui la modalità economica resta `Unclassified`.
4. Verificare i casi noti già citati nelle descrizioni: Mistral, Gemini, Kimi Code, ClinePass,
   OpenCode, Alibaba Cloud, Z.ai e QwenCloud.
5. Rivedere almeno una seconda volta i provider che combinano più modalità o ruoli.
6. Identificare i nomi di provider la cui granularità non consente una classificazione onesta e
   proporre una correzione del catalogo solo se necessaria, senza inventare un nuovo provider.

**Acceptance:** ogni provider ha una classificazione verificabile, le modalità multiple sono
consentite e nessuna categoria è inferita da nomi di modelli o da key di configurazione.

## Wave 1 — Metadati e contratto Admin

### PC1.1 — Introdurre il modello di classificazione Admin

**Stato:** aperto.

**Attività:**

1. Creare `src/modelglot/config/admin/provider_classification.py` con enum, dataclass e registry
   dei provider built-in.
2. Mantenere il registry separato dal runtime provider e dagli `ProviderDescriptor`.
3. Usare tuple immutabili e valori `StrEnum`; non introdurre `from __future__ import annotations`,
   type ignore o un secondo catalogo parallelo.
4. Registrare fonte e data di revisione per ogni classificazione.
5. Fallire esplicitamente sui provider ID duplicati, sui valori enum sconosciuti e sui mapping
   inattesi.

**Test:**

- validazione di tutti gli ID presenti in `PROVIDER_CATALOG`;
- completezza del registry per i provider built-in;
- presenza e validità delle fonti e coerenza dei valori ammessi;
- copertura dei provider locali e custom.

**Acceptance:** il modello è tipizzato, immutabile, completo e non modifica il runtime provider.

### PC1.2 — Esporre la classificazione nel payload Admin

**Stato:** aperto.

**Attività:**

1. Integrare i metadati in `src/modelglot/config/admin/status.py` senza effettuare chiamate di rete.
2. Esporre `commercial_modes` e `roles` per ogni provider built-in.
3. Assegnare ai custom provider `commercial_modes: []` e `roles: ["custom"]`, salvo una decisione
   successiva per consentire metadata manuali.
4. Mantenere invariati `provider_id`, `kind`, `status`, `label`, `settings_keys` e gli altri campi
   esistenti.
5. Aggiornare il contract test del manifest Admin e i test API che validano la forma di
   `provider_status`.

**Acceptance:** il payload conserva il contratto esistente e aggiunge solo campi additivi,
deterministici e serializzabili.

## Wave 2 — Filtri e badge

### PC2.1 — Implementare ricerca e filtri

**Stato:** aperto.

**Attività:**

1. Aggiungere la toolbar in `src/modelglot/api/admin_static/index.html` e il relativo stile in
   `admin.css`.
2. Implementare in `admin.js` un modello di stato dei filtri e una funzione pura che determini la
   corrispondenza di un provider.
3. Centralizzare il calcolo dell'accesso e dello stato effettivo, evitando che il filtro e il
   rendering delle card implementino regole diverse.
4. Applicare i filtri senza rimuovere o ricreare le card già focalizzate, per non perdere il focus
   durante l'aggiornamento dello stato.
5. Nascondere i gruppi vuoti, mostrare il conteggio e fornire un empty state con azione di reset.
6. Mantenere il reset accessibile da tastiera e annunciare il numero di risultati tramite
   `aria-live="polite"`.

**Test browser:**

- ricerca per nome e ID, case-insensitive;
- combinazione AND tra accesso, modalità, ruolo e stato;
- provider con più modalità commerciali;
- provider custom non classificato;
- zero risultati e reset;
- navigazione da e verso un'altra vista Admin;
- focus conservato durante il refresh dello stato OAuth.

**Acceptance:** l'utente può isolare un provider con una combinazione di filtri e tornare
all'elenco completo senza ricaricare la pagina.

### PC2.2 — Mostrare i badge commerciali e correggere le label

**Stato:** aperto.

**Attività:**

1. Mostrare un badge per ciascuna modalità economica dichiarata, nell'ordine `Free tier`,
   `Subscription`, `Pay-as-you-go`.
2. Rinominare `Cloud providers` in `API key providers` nei test e nella UI.
3. Mantenere le label `Configured`, `Connected` e `Not configured` come distinzione operativa
   separata dalla modalità economica.
4. Non mostrare prezzi, costi, limiti numerici o icone che implicano un entitlement verificato.
5. Assicurare che i badge siano leggibili con tema chiaro e scuro, in contrasto corretto e senza
   dipendere dal solo colore.

**Test:** rendering di provider con zero, una e più modalità; ordine dei badge; label del gruppo
API key; assenza di stringhe di prezzo; navigazione da tastiera.

**Acceptance:** le card rendono evidente la classificazione commerciale senza trasformarla in una
promessa di piano o disponibilità.

### PC2.3 — Verificare i provider OAuth e locali

**Stato:** aperto.

**Attività:**

1. Verificare che `loading`, `connected` e `disconnected` siano filtrabili senza stati intermedi
   falsi.
2. Verificare che la classificazione di OpenAI/ChatGPT e GitHub Copilot non implichi free o paid
   dal solo fatto che l'accesso avvenga tramite account collegato.
3. Verificare che LM Studio, llama.cpp e Ollama restino nel gruppo Local e non ricevano badge
   commerciali derivati dall'infrastruttura remota del servizio.
4. Verificare che Ollama Cloud e un eventuale endpoint remoto omonimo non vengano confusi con il
   provider locale.

**Acceptance:** accesso, stato, ruolo e modalità restano indipendenti e non producono badge
commerciali fuorvianti.

## Wave 3 — Completezza, accessibilità e documentazione

### PC3.1 — Copertura del catalogo e dei custom provider

**Stato:** aperto.

**Attività:**

1. Verificare che tutti i 61 provider built-in siano visibili con la classificazione auditata.
2. Verificare che l'aggiunta di un provider custom non richieda una classificazione economica e
   che il custom provider rimanga nel filtro `Unclassified`.
3. Aggiungere un test deterministico che derivi il numero atteso di provider dal catalogo, senza
   fissare un numero magico scollegato dalla sorgente.
4. Aggiornare il test E2E dei quattro gruppi e aggiungere il caso `API key providers`.

**Acceptance:** l'interfaccia non perde provider e il contratto copre catalogo, local, OAuth e
custom senza casi duplicati.

### PC3.2 — Accessibilità e comportamento responsive

**Stato:** aperto.

**Attività:**

1. Verificare etichette, focus, ordine di tabulazione e uso del tastierino nei controlli filtro.
2. Verificare annunci del conteggio e degli empty state con un reader screen.
3. Verificare layout a viewport desktop stretta e mobile senza perdita dei filtri o delle azioni.
4. Verificare contrasto dei badge in entrambi i temi e rispetto di `prefers-reduced-motion` per gli
   eventuali cambi di visibilità.

**Acceptance:** la nuova UI resta utilizzabile con tastiera e reader screen e non introduce
scroll orizzontale o azioni irraggiungibili.

### PC3.3 — Documentazione e verifica finale

**Stato:** aperto.

**Attività:**

1. Aggiornare la sezione provider del README con ricerca, filtri, badge e significato di
   `Unclassified`.
2. Documentare che le classificazioni descrivono le opzioni del provider e non lo stato del piano
   o del saldo dell'utente.
3. Aggiornare `docs/implementation-plan-index.md` e questo piano con stati, evidenze e comandi
   realmente eseguiti.
4. Verificare i link e i riferimenti ai file del piano.
5. Eseguire la sequenza CI locale completa prevista da `AGENTS.md` prima della consegna.

**Acceptance:** utente e maintainer distinguono classificazione statica, stato della configurazione
e disponibilità effettiva del proprio account.

## Verifica richiesta

Durante l'implementazione sono obbligatori almeno:

```powershell
uv run --locked pytest tests/config/test_provider_catalog.py tests/contracts/test_admin_provider_manifest.py -n 0
uv run --locked pytest tests/api/test_admin.py -n 0
uv run --locked pytest e2e/test_provider_modals.py -n 0
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyrefly check
```

La sequenza completa richiesta per modifiche runtime, test, configurazione o dipendenze è:

```powershell
.\scripts\ci.ps1
```

Un failure Playwright parallelo noto deve essere diagnosticato e verificato serialmente con `-n 0`
prima di essere classificato come regressione, come indicato in
`docs/local-ci-troubleshooting.md`.

## Rischi e mitigazioni

| Rischio | Mitigazione |
| --- | --- |
| Metadati commerciali obsoleti | Fonte e data di revisione per provider; badge descrittivi, non garanzie |
| Provider con più modalità | Campi multi-valore e filtri che richiedono la presenza del valore |
| Classificazione soggettiva del ruolo | Definizioni esplicite, fonti primarie e riesame dei casi ambigui |
| Regressione della gerarchia provider | Nessuna modifica a routing, modelli, chiavi o fallback |
| Filtri e card con stati divergenti | Una sola funzione per accesso e stato effettivo |
| Scope eccessivo | Nessun prezzo, nessun entitlement live, nessuna nuova configurazione utente |
| Regressione responsive/accessibile | Test browser mirati e verifica dei due temi |

## Definition of Done

Il piano è completato solo quando:

- tutti i provider built-in hanno una classificazione verificata e il payload Admin la espone;
- ricerca, filtri, badge, reset, empty state e Unclassified sono implementati e accessibili;
- i custom provider restano supportati e non classificati implicitamente;
- i test unitari, API, browser, Ruff e Pyrefly sono verdi;
- la sequenza CI locale completa è verdi;
- README, piano dettagliato e indice master sono aggiornati con evidenze reali;
- il diff finale contiene solo modifiche correlate e nessun segreto o artefatto generato.
