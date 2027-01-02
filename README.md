<div align="center">

<h1>
  <picture>
    <source media="(prefers-color-scheme: light)" srcset="assets/modelglot-wordmark-light.svg">
    <img src="assets/modelglot-wordmark-dark.svg" alt="ModelGlot" width="610">
  </picture>
</h1>

<p><strong>One local control plane for your coding agents and your AI models.</strong></p>
<p>Use Claude Code, Codex, OpenCode, VS Code and 8 other harnesses with 61 providers —
free, paid, subscription and local — without changing how you work.</p>

[![License: AGPL v3](https://img.shields.io/badge/License-AGPL_v3-2e7d32.svg?style=for-the-badge)](LICENSE)
[![Python 3.14](https://img.shields.io/badge/python-3.14-3776ab.svg?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
![Providers: 61](https://img.shields.io/badge/providers-61-00695c.svg?style=for-the-badge)
![API protocols: 4](https://img.shields.io/badge/API%20protocols-4-3776ab.svg?style=for-the-badge)
![Harnesses: 12](https://img.shields.io/badge/harnesses-12-2e7d32.svg?style=for-the-badge)
[![PyPI downloads](https://img.shields.io/pypi/dm/modelglot.svg)](https://pypi.org/project/modelglot/)
[![GitHub stars](https://img.shields.io/github/stars/amedeo82/ModelGlot.svg)](https://github.com/amedeo82/ModelGlot/stargazers)

[Quick Start](#quick-start) · [What ModelGlot adds](#what-modelglot-adds-to-upstream) · [Providers](#choose-a-provider) · [Code sessions](#code-sessions) · [Integrations](#integrations) · [API](#use-the-api-directly) · [Phone](#use-from-your-phone) · [Manage](#manage-your-installation)

</div>

<p align="center">
  <em>Independent open-source project based on an upstream open-source codebase.
  Not affiliated with or endorsed by Anthropic, OpenAI or Google.
  Claude and Claude Code are trademarks of Anthropic.</em>
</p>

## Features

- Route any supported harness to models from any supported provider.
- 12 supported harnesses: [Claude Code](https://code.claude.com/docs/en/overview), [Codex](https://github.com/openai/codex), [Pi](https://github.com/earendil-works/pi), [OpenCode](https://github.com/anomalyco/opencode), [Cline](https://github.com/cline/cline), [Hermes](https://github.com/NousResearch/hermes-agent), [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness), [Grok Build](https://github.com/xai-org/grok-build), [Muse Code](https://research.meta.ai/blog/introducing-muse-code-and-muse-spark-1-2/), [Aider](https://aider.chat/), [Antigravity CLI](https://antigravity.google/docs/getting-started/), or [VS Code Chat](https://code.visualstudio.com/).
  - Preserved native streaming, tool use, and interleaved thinking for maximum performance.
  - For Claude Code, route [Fable](https://www.anthropic.com/claude/fable), [Opus](https://www.anthropic.com/claude/opus), [Sonnet](https://www.anthropic.com/claude/sonnet), and [Haiku](https://www.anthropic.com/claude/haiku) to supported models.
- Use any model through any of four APIs: [Anthropic Messages](https://platform.claude.com/docs/en/api/messages) (`/v1/messages`), [OpenAI Chat Completions](https://platform.openai.com/docs/api-reference/chat/create) (`/v1/chat/completions`), [OpenAI Responses](https://platform.openai.com/docs/api-reference/responses/create) (`/v1/responses`), or [Gemini](https://ai.google.dev/api/generate-content) (`generateContent`). See [Use The API Directly](#use-the-api-directly).
- 61 supported providers, including free, paid, subscription, and local providers.
  - Free-tier availability and limits are controlled by each provider and may change.
- Use through terminal launchers, supported desktop apps ([Claude Desktop](https://claude.ai/download), the local Codex workspace in the [ChatGPT desktop app](https://learn.chatgpt.com/docs/app), and [DeepSeek Harness Desktop](https://github.com/deepseek-ai/deepseek-harness)), supported IDE surfaces ([VS Code Chat](https://code.visualstudio.com/), [Claude Code in VS Code](https://marketplace.visualstudio.com/items?itemName=anthropic.claude-code), the [Codex IDE extension](https://marketplace.visualstudio.com/items?itemName=openai.chatgpt), and [Claude Agent in JetBrains (ACP)](https://www.jetbrains.com/)), [your phone](#use-from-your-phone) ([Discord](https://discord.com/) and [Telegram](https://telegram.org/)), or your browser through native Code sessions.
  - Voice notes supported for Discord and Telegram using local [Whisper](https://github.com/openai/whisper) or [NVIDIA NIM](https://docs.nvidia.com/nim/speech/latest/asr/deploy-asr-models/whisper.html).
- Read-only connector inventory for Composio, Microsoft 365, Cua Driver, Headroom, and RTK, including availability, ownership, and target configuration without changing local clients.
- Opt-in Cua Driver and Headroom MCP connectors in the ModelGlot-owned Claude Desktop profile, with explicit Enable/Disable, persistent opt-out, live MCP discovery, and approval-gated Cua tools.
- Token usage optimization through [RTK](https://github.com/rtk-ai/rtk) and [Headroom](https://github.com/headroomlabs-ai/headroom), reported by each tool separately in the read-only Admin usage dashboard.
- Reliability features so you can keep coding through provider outages:
  - Automatic retries.
  - Configurable rate limits.
  - Configurable concurrency control.
  - Automatic model/provider fallback.
  - Automatic multi-API-key fallback.

## What ModelGlot Is

ModelGlot runs on your computer and sits between your coding agent and the model
provider. Your agent talks to ModelGlot, ModelGlot translates the request into the
provider's protocol, and the answer comes back with native streaming, tool calls
and thinking blocks intact.

In practice this means:

- **You keep your tools.** [Claude Code](https://code.claude.com/docs/en/overview),
  [Codex](https://github.com/openai/codex), [OpenCode](https://github.com/anomalyco/opencode),
  [Cline](https://github.com/cline/cline), [Pi](https://github.com/earendil-works/pi),
  [Hermes](https://github.com/NousResearch/hermes-agent),
  [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness),
  [Grok Build](https://github.com/xai-org/grok-build),
  [Muse Code](https://research.meta.ai/blog/introducing-muse-code-and-muse-spark-1-2/),
  [Aider](https://aider.chat/),
  [Antigravity CLI](https://antigravity.google/docs/getting-started/) and
  [VS Code Chat](https://code.visualstudio.com/) all work the way they always did.
- **You keep your workflow.** Credentials, model choice, reasoning effort, fallback
  order and rate limits live in one local Admin UI.
- **You choose the model.** 61 providers, including local Ollama, LM Studio and
  llama.cpp servers, plus free and paid cloud models.
- **You stay in control.** The proxy, the Admin UI and the local database stay on
  your machine; you decide what is exposed to the network.

<div align="center">
  <img src="assets/pic.png" alt="Claude Code running with ModelGlot" width="700">
  <p><em>Claude Code running through ModelGlot.</em></p>
</div>

## What ModelGlot Adds To Upstream

ModelGlot keeps the upstream core — the harnesses, the provider catalog, the four
API protocols and the routing engine — and adds its own identity, its own
observability and a set of product improvements.

| Area | ModelGlot |
| --- | --- |
| **Own identity and state** | `modelglot-*` commands, `~/.modelglot` state, port `16969`, branded desktop app, tray, notifications and icons. Nothing collides with an upstream installation. |
| **Readable model catalog** | Descriptive titles, provider logos, capability badges, context limits, release state, provenance and freshness in the picker — while every canonical model ID and route stays unchanged. |
| **Connector inventory** | A read-only Admin view groups connectors and command optimizers separately and reports their detected availability, ownership, versions, and per-target configuration without enabling or changing them. |
| **Token optimization and usage dashboard** | A read-only Admin page that shows RTK and Headroom reports, provider-observed usage per model/provider/day, and Code session context occupancy — each with its own basis, never merged into one number. |
| **Guided desktop experience** | Check for updates from the tray, install a stable release and reopen automatically, with branded native notifications and update logs. |
| **Claude Desktop profile** | A ModelGlot-owned profile that prefers 1M context for compatible models, registers Anthropic's official plugin marketplaces, and optionally provisions Composio, Microsoft 365, Cua Driver, or Headroom MCP connectors. |
| **Clearer Admin UI** | Runtime settings now explain their unit, their effect and when a restart is needed; sections adapt to your platform and your configured providers. |
| **Cleaner interruptions** | `Ctrl+C` closes the native client and its launcher with exit code 130 and no Python traceback; the local proxy keeps running. |
| **Safer new data paths** | Admin routes stay loopback-only with `Cache-Control: no-store`; the usage schema stores no prompts, completions, tool arguments or credentials; CSV export neutralizes formula injection. |

> **Switching from the upstream project?** ModelGlot deliberately does **not**
> import legacy state, commands or environment variables. Configure your providers
> again and point your clients at `http://127.0.0.1:16969`.

Code sessions and local web tools (`web_search` / `web_fetch`) already existed
upstream: ModelGlot keeps them and documents them properly
([Code sessions](#code-sessions), [`docs/code-sessions.md`](docs/code-sessions.md),
[`docs/web-tools.md`](docs/web-tools.md)).

## Quick Start

<a id="install"></a>

### 1. Install

macOS/Linux:

```bash
curl -fsSL "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.sh" | sh
```

Windows PowerShell:

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.ps1")))
```

These commands install the latest stable release. Add `--ref main` or `-Ref main`
to install the current commit on the `main` branch instead; that development
version includes the VCS build identifier. Run `modelglot-server --version` to
display the installed version.

When prompted, choose at least one coding agent and optionally enable
[RTK](https://github.com/rtk-ai/rtk) + [Headroom](https://github.com/headroomlabs-ai/headroom)
token optimization for supported agents.

Add `--wizard` or `-Wizard` to open a single multi-select panel instead of the
one-question-per-agent prompts: type the agent numbers separated by spaces or
commas, `all` to select every agent, then press Enter. Agents that are already
installed stay selected automatically, and the panel shows the requirement of
each agent that needs one (Node.js, npm, platform support, minimum CLI
version). Pressing Enter without typing a number installs ModelGlot only, with
no coding agent. The one-question-per-agent flow still requires at least one
coding agent, so an accidental empty answer is rejected instead of silently
installing nothing.

The installer prints the ModelGlot banner and a colored step plan. Colors are
skipped automatically when the output is redirected, `NO_COLOR` is set, or the
terminal does not support them.

<details>
<summary><strong>Preview the installer without changing the computer</strong></summary>

```bash
curl -fsSL "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.sh" | sh -s -- --dry-run
```

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.ps1"))) -DryRun
```

The dry run shows the banner, the installation plan, and every command that
would run, without downloading or installing anything.

</details>

<details>
<summary><strong>Installer options</strong></summary>

| macOS/Linux | Windows | Effect |
| --- | --- | --- |
| `--ref REF` | `-Ref REF` | Install from a branch or tag. Without it, install the latest stable release. |
| `--wizard` | `-Wizard` | Replace the per-agent questions with one multi-select panel. |
| `--rtk-headroom` | `-RtkHeadroom` | Install and configure RTK + Headroom without the interactive prompt. |
| `--cua-driver` | `-CuaDriver` | Install the recommended Cua Driver computer use component without the interactive prompt. |
| `--voice-local` | `-VoiceLocal` | Install local Whisper transcription support. |
| `--torch-backend VALUE` | `-TorchBackend VALUE` | Select a uv PyTorch backend, such as `cu130`. Requires local voice. |
| `--update` | `-Update` | Skip when the installed ModelGlot version is already current. |
| `--dry-run` | `-DryRun` | Print the installation commands without changing the system. |

</details>

### 2. Start ModelGlot

#### Windows

Open **ModelGlot** from your desktop or Start menu.

#### macOS

Open **ModelGlot** from your desktop or Applications folder.

#### Linux

Run:

```bash
modelglot-server
```

ModelGlot opens the Admin UI after starting. On Windows and macOS, use the tray or
menu-bar icon to open Admin, check the server status, restart the server, check
for project updates, open the logs folder, or quit. The tray icon carries a
colored status badge: green while the server runs, amber while it starts,
stops, or restarts, red when it is stopped, and gray when the state is
unknown. The status row of the menu repeats the state with a matching indicator.
On Windows, native alpha-blended bitmap icons provide the colored status LED and
branded action glyphs; other platforms use colored text indicators. A small cyan
dot marks a pending update. **Check for Updates** runs the
release check in the background and shows the installed and latest stable
versions in a native notification and in the tray menu. If an update is
available, ModelGlot asks for confirmation before closing, installing it, and
reopening. When using `modelglot-server`, keep its terminal open.

The tray menu is a native menu drawn by the operating system, so it follows
the system light or dark choice instead of forcing the ModelGlot dark theme.
On Windows ModelGlot opts the tray window into the current system theme, so
the menu matches the rest of the desktop and switches with the system setting;
on macOS the menu bar follows the system appearance natively. The ModelGlot
dark theme stays where ModelGlot draws the pixels itself: the tray icon, the
Admin UI, and the branded notifications.

Notifications are branded on every platform: Windows uses a native toast with
the ModelGlot logo, macOS uses the native `UNUserNotificationCenter` backend
with the bundle identity, and the portable tray fallback keeps the same wording.
On Windows, a pending app-identity repair never delays a notification: ModelGlot
uses the branded balloon fallback immediately. Notification backends and failures
are recorded in `~/.modelglot/logs/server.log`. On Windows the update notification
carries **Update now** and **Later** buttons,
and a failed restart notification carries **Open Logs**; the buttons reach the
running ModelGlot instance through the per-user `modelglot://` protocol, which
the desktop shell registers automatically. macOS asks for the notification
permission the first time a notification is needed and never overrides a denied
permission.

The desktop shell owns the Admin window: it starts one dedicated browser
instance with a private profile in `~/.modelglot/browser-profile`, remembers its
process id, and brings that same window back to the front on every **Open
Admin** click instead of opening a new window each time. The window opens
maximized (fullscreen on macOS) so the Admin UI fills the screen, and keeps that
size when it is brought back to the front. **Quit** closes that Admin window
together with the server, so only the ModelGlot window is affected and your
everyday browser stays untouched.

> **Network exposure:** the current defaults bind the server to `0.0.0.0` and leave
> Proxy Authentication disabled, so generation endpoints are reachable from other
> hosts on the local network. On a shared or untrusted network, set
> `MODELGLOT_HOST=127.0.0.1` or enable Proxy Authentication in Admin before using
> configured provider credentials. The Admin API and UI remain restricted to
> loopback callers.

### 3. Add A Provider

1. Open the Admin UI URL from the server log.
2. Open **Providers** and click **Add key** on the provider you want to use.
3. Paste the key and click **Save**.
4. Open **Model Config**, search the `MODEL` dropdown and select a model.
5. Click **Apply**.

For example, to start with NVIDIA NIM: create an API key at
[build.nvidia.com/settings/api-keys](https://build.nvidia.com/settings/api-keys),
then leave `MODEL` on the default
`nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` or pick another model from the
dropdown.

To protect the local proxy with a bearer token, enable **Proxy Authentication**
in Admin.

<div align="center">
  <img src="assets/admin-page.png" alt="ModelGlot Admin UI with the provider catalog and runtime settings" width="620">
  <p><em>The ModelGlot Admin UI: providers, local providers, custom providers and runtime settings.</em></p>
</div>

### 4. Run Your Coding Agent

| Surface | Command | Surface | Command |
| --- | --- | --- | --- |
| Claude Code CLI | `modelglot-claude` | Hermes Agent CLI | `modelglot-hermes` |
| Codex CLI | `modelglot-codex` | DeepSeek Harness CLI | `modelglot-dsh` |
| Pi CLI | `modelglot-pi` | Grok Build TUI | `modelglot-grok` |
| OpenCode CLI | `modelglot-opencode` | Muse Code CLI | `modelglot-muse` |
| Cline CLI | `modelglot-cline` | Aider | `modelglot-aider` |
| Antigravity CLI | `modelglot-agy` | VS Code Chat | [Connect](#integrations) |

Pressing `Ctrl+C` while a native client is running exits that client and its
ModelGlot launcher cleanly, without a Python traceback. The local ModelGlot proxy
keeps running and remains available for the next client session.

Other clients and SDKs can call ModelGlot directly.
See [Use The API Directly](#use-the-api-directly).

<a id="model-picker"></a>

<div align="center">
  <img src="assets/cc-model-picker.png" alt="Claude Code model picker showing ModelGlot models" width="700">
  <p><em>Select a ModelGlot model from Claude Code's native <code>/model</code> picker.</em></p>
</div>

<a id="code-sessions"></a>

## Code Sessions

ModelGlot includes a browser workspace for running Codex against a local project
folder. Open **Admin UI → Code sessions**, select **New code session**, and choose an
existing folder or enter its absolute path. Each session persists its title, model,
reasoning effort, permission mode, turns and transcript in ModelGlot's local SQLite
database.

Codex must be installed separately and available on `PATH`:

```bash
npm install -g @openai/codex
```

The session controls include the provider, model, reasoning effort and Codex
permission mode: **Use config**, **Ask**, **Auto-review** or **Full access**. The
browser receives live turn and tool events over Server-Sent Events. Use **Stop** to
cancel the active turn and **Delete** to remove both the ModelGlot session and its
native Codex conversation.

<div align="center">
  <img src="assets/browser-code-session.png" alt="Native Codex browser session in ModelGlot, showing model controls and a repository exploration" width="900">
  <p><em>A native Codex session in ModelGlot's browser UI.</em></p>
</div>

See [`docs/code-sessions.md`](docs/code-sessions.md) for the complete workflow,
Admin API and current limitations.

## Choose A Provider

1. Open a provider link below for its key, models or setup instructions.
2. In the Admin UI, configure the listed setting. For OpenAI / ChatGPT
   subscription access, use **Providers → OAuth providers** instead.
3. Search the `MODEL` dropdown and select a model. If the provider cannot list
   models, enter `<provider-id>/<exact-provider-model-id>` manually.
4. Click **Apply**.

Optional: add an ordered **Fallback Models** list under **Model Config**. It
applies to every connected client. A failed request may reach and consume usage
from more than one provider before succeeding.

Provider modals support numbered API keys. Use **Add key**, remove rows, or drag
their handles to reorder them. The primary route always uses key 1; to try another
key, add the same model to **Fallback Models** and select the desired key number.

For another API endpoint, open **Providers → Custom providers → Add provider**.
Enter its API base URL, optional keys, and API format. Leave **Model IDs** empty to
discover models automatically, or enter one upstream model ID per line. Save, then
select a model in **Model Config**.

<details>
<summary><strong>Provider catalog (61 providers)</strong></summary>

| Provider | Admin UI setting | Example `MODEL` |
| --- | --- | --- |
| [NVIDIA NIM](https://build.nvidia.com/settings/api-keys) | `NVIDIA_NIM_API_KEY` | `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` |
| [OpenRouter](https://openrouter.ai/keys) | `OPENROUTER_API_KEY` | `open_router/openrouter/free` |
| [Groq](https://console.groq.com/keys) | `GROQ_API_KEY` | `groq/llama-3.3-70b-versatile` |
| [ClinePass](https://docs.cline.bot/getting-started/clinepass) | `CLINE_API_KEY` | `cline_pass/cline-pass/kimi-k3` |
| [OpenAI / ChatGPT](https://learn.chatgpt.com/docs/auth) | Connect ChatGPT in the Admin UI | `openai/<model-id>` |
| [OpenAI API](https://platform.openai.com/api-keys) | `OPENAI_API_KEY` | `openai_api/gpt-5.6-sol` |
| [GitHub Copilot](https://docs.github.com/en/copilot/how-tos/copilot-sdk/auth/authenticate) | Connect GitHub Copilot in the Admin UI | `github_copilot/<model-id>` |
| [xAI (Grok)](https://console.x.ai/team/default/api-keys) | `XAI_API_KEY` | `xai/grok-4.5` |
| [Alibaba Cloud](https://www.alibabacloud.com/help/en/model-studio/get-api-key) | `ALIBABA_CLOUD_API_KEY` | `alibaba_cloud/<model-id>` |
| [QwenCloud Token Plan](https://home.qwencloud.com/api-keys) | `QWENCLOUD_API_KEY` | `qwencloud/qwen3.7-plus` |
| [QwenCloud Coding Plan](https://home.qwencloud.com/api-keys) | `QWENCLOUD_CODING_API_KEY` | `qwencloud_coding/qwen3.7-plus` |
| [Together AI](https://api.together.ai/settings/api-keys) | `TOGETHER_API_KEY` | `together/zai-org/GLM-5.2` |
| [DeepInfra](https://deepinfra.com/dash/api_keys) | `DEEPINFRA_API_KEY` | `deepinfra/deepseek-ai/DeepSeek-V4-Flash` |
| [SiliconFlow](https://cloud.siliconflow.com/account/ak) | `SILICONFLOW_API_KEY` | `siliconflow/Qwen/Qwen3-32B` |
| [Nebius Token Factory](https://tokenfactory.nebius.com/project/api-keys) | `NEBIUS_API_KEY` | `nebius/Qwen/Qwen3-30B-A3B` |
| [Chutes](https://chutes.ai/docs/getting-started/authentication) | `CHUTES_API_KEY` | `chutes/Qwen/Qwen3-32B-TEE` |
| [Featherless AI](https://featherless.ai/account/api-keys) | `FEATHERLESS_API_KEY` | `featherless/Qwen/Qwen3-32B` |
| [Agnes AI](https://agnes-ai.com/) | `AGNES_API_KEY` | `agnes/agnes-2.0-flash` |
| [ZenMux](https://zenmux.ai/platform/pay-as-you-go) | `ZENMUX_API_KEY` | `zenmux/deepseek/deepseek-v4-flash-free` |
| [W&B Inference](https://wandb.ai/settings) | `WANDB_API_KEY` | `wandb/openai/gpt-oss-20b` |
| [Anthropic](https://platform.claude.com/settings/keys) | `ANTHROPIC_API_KEY` | `anthropic/<model-id>` |
| [Azure OpenAI](https://learn.microsoft.com/azure/foundry/openai/how-to/chatgpt) | `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_BASE_URL` | `azure_openai/<deployment-name>` |
| [Google AI Studio (Gemini)](https://aistudio.google.com/apikey) | `GEMINI_API_KEY` | `gemini/models/gemini-3.1-flash-lite` |
| [Google Vertex AI](https://cloud.google.com/vertex-ai/generative-ai/docs/start/openai) | `VERTEX_PROJECT_ID` + ADC | `vertex/google/gemini-3.5-flash` |
| [DeepSeek](https://platform.deepseek.com/api_keys) | `DEEPSEEK_API_KEY` | `deepseek/deepseek-chat` |
| [Mistral La Plateforme](https://console.mistral.ai/) | `MISTRAL_API_KEY` | `mistral/devstral-small-latest` |
| [Mistral Codestral](https://console.mistral.ai/) | `CODESTRAL_API_KEY` | `mistral_codestral/codestral-latest` |
| [OpenCode Zen](https://opencode.ai/auth) | `OPENCODE_API_KEY` | `opencode_zen/gpt-5.3-codex` |
| [OpenCode Go](https://opencode.ai/auth) | `OPENCODE_API_KEY` | `opencode_go/minimax-m2.7` |
| [Vercel AI Gateway](https://vercel.com/docs/ai-gateway/models-and-providers) | `AI_GATEWAY_API_KEY` | `vercel/openai/gpt-5.5` |
| [Amazon Bedrock](https://console.aws.amazon.com/bedrock/) | `AWS_BEARER_TOKEN_BEDROCK` | `bedrock/openai.gpt-oss-120b` |
| [Hugging Face Inference Providers](https://huggingface.co/settings/tokens) | `HUGGINGFACE_API_KEY` | `huggingface/Qwen/Qwen3-Coder-480B-A35B-Instruct:fastest` |
| [Cohere](https://dashboard.cohere.com/api-keys) | `COHERE_API_KEY` | `cohere/command-a-plus-05-2026` |
| [Wafer](https://wafer.ai/) | `WAFER_API_KEY` | `wafer/DeepSeek-V4-Pro` |
| [Kimi API](https://platform.moonshot.ai/console/api-keys) | `KIMI_API_KEY` | `kimi/kimi-k2.5` |
| [Kimi Code](https://www.kimi.com/code/console) | `KIMI_CODE_API_KEY` | `kimi_code/k3` |
| [MiniMax](https://platform.minimax.io/user-center/basic-information/interface-key) | `MINIMAX_API_KEY` | `minimax/MiniMax-M3` |
| [Cerebras Inference](https://cloud.cerebras.ai/) | `CEREBRAS_API_KEY` | `cerebras/gpt-oss-120b` |
| [SambaNova](https://cloud.sambanova.ai/apis) | `SAMBANOVA_API_KEY` | `sambanova/Meta-Llama-3.3-70B-Instruct` |
| [Kilo.ai](https://kilo.ai) | `KILO_API_KEY` | `kilo/kilo-auto/free` |
| [Fireworks AI](https://fireworks.ai/account/api-keys) | `FIREWORKS_API_KEY` | `fireworks/accounts/fireworks/models/llama-v3p3-70b-instruct` |
| [Novita AI](https://novita.ai/settings/key-management) | `NOVITA_API_KEY` | `novita/deepseek/deepseek-v4-flash-0731` |
| [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/) | `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` | `cloudflare/@cf/moonshotai/kimi-k2.6` |
| [Z.ai Coding Plan](https://z.ai/manage/apikey/apikey-list) | `ZAI_API_KEY` | `zai/glm-5.2` |
| [Z.ai API (pay as you go)](https://z.ai/manage/apikey/apikey-list) | `ZAI_API_KEY` | `zai_api/glm-4.7-flash` |
| [TokenRouter](https://www.tokenrouter.com/) | `TOKENROUTER_API_KEY` | `tokenrouter/moonshotai/kimi-k3-free` |
| [NaraRoute](https://router.bynara.id/) | `NARAROUTE_API_KEY` | `nararoute/kimi-k3-free` |
| [Poolside AI](https://platform.poolside.ai/) | `POOLSIDE_API_KEY` | `poolside/poolside/laguna-s-2.1` |
| [LLM7.io](https://dash.llm7.io/) | `LLM7_API_KEY` | `llm7/default` |
| [Scaleway](https://console.scaleway.com/iam/api-keys) | `SCW_SECRET_KEY` | `scaleway/deepseek/deepseek-v4-flash` |
| [Lightning AI](https://lightning.ai/) | `LIGHTNING_API_KEY` | `lightning/lightning-ai/Qwen3.8-27B` |
| [Experiential Labs](https://platform.experientiallabs.ai/) | `EXPLABS_API_KEY` | `experiential/union-alpha` |
| [Cheaper Inference](https://cheaperinference.com/signup) | `CHEAPER_INFERENCE_API_KEY` | `cheaperinference/gpt-5.4-mini` |
| [OrcaRouter](https://www.orcarouter.ai/) | `ORCAROUTER_API_KEY` | `orcarouter/deepseek/deepseek-v4-flash-free` |
| [Atlas Cloud](https://console.atlascloud.ai/api-keys) | `ATLASCLOUD_API_KEY` | `atlascloud/deepseek-ai/deepseek-v4-flash` |
| [xKiro](https://xkiro.com/) | `XKIRO_API_KEY` | `xkiro/qwen/qwen3.7-flash:free` |
| [Opper](https://platform.opper.ai/) | `OPPER_API_KEY` | `opper/claude-sonnet-4-6` |
| [Ollama Cloud](https://ollama.com/settings/keys) | `OLLAMA_API_KEY` | `ollama_cloud/qwen3-coder:480b` |
| [LM Studio](https://lmstudio.ai/) | `LM_STUDIO_BASE_URL` | `lmstudio/<model-id>` |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | `LLAMACPP_BASE_URL` | `llamacpp/<model-id>` |
| [Ollama](https://ollama.com/) | `OLLAMA_BASE_URL` | `ollama/<model-tag>` |

</details>

<details>
<summary><strong>Provider-specific setup</strong></summary>

- OpenAI / ChatGPT uses your ChatGPT subscription rather than an API key. Connect from
  **Providers → OAuth providers → OpenAI / ChatGPT → Connect** in the Admin UI
  and finish signing in through your browser. Restart an already-running agent after connecting.
- Anthropic uses a separately billed API key. Add it under
  **Providers → Cloud providers → Anthropic → Configure**, then choose a discovered
  model. Multi-workspace keys also require `ANTHROPIC_WORKSPACE_ID`.
- OpenAI API uses a separate Platform API key. Enter it under
  **Providers → Cloud providers → OpenAI API → Configure**. The model list may
  include IDs that cannot handle coding requests. Choose a text-generation model.
- GitHub Copilot uses your signed-in GitHub account and subscription. Install
  [Copilot CLI 1.0.83](https://github.com/github/copilot-cli/releases/tag/v1.0.83)
  on PATH, then choose **Providers → OAuth providers → GitHub Copilot → Connect**.
  Finish signing in, then select a `github_copilot/<model-id>` from the model picker.
  Available models and quotas depend on your subscription and organization policies.
  Restart an already-running agent after connecting.
- Azure OpenAI uses the deployment names from your resource. Set
  `AZURE_OPENAI_BASE_URL` to its complete v1 endpoint, such as
  `https://YOUR-RESOURCE-NAME.openai.azure.com/openai/v1/`, and select a
  deployment that supports Chat Completions. Enter the deployment name as a
  custom model slug if it does not appear in the model dropdown.
- Mistral Codestral uses a separate key from Mistral La Plateforme.
- Kimi Code subscription keys use `kimi_code/`. Kimi API credit keys use
  `kimi/`. Kimi Code plans are for personal interactive coding-agent use under
  [Kimi's community guidelines](https://www.kimi.com/code/docs/en/kimi-code/community-guidelines.html).
- Alibaba Cloud uses a Model Studio pay-as-you-go key and defaults to Singapore.
  For another region or workspace, set `ALIBABA_CLOUD_BASE_URL` to its
  [OpenAI-compatible endpoint](https://www.alibabacloud.com/help/en/model-studio/base-url)
  ending in `/compatible-mode/v1`. The key and endpoint must use the same region.
- QwenCloud Coding Plan keys use `qwencloud_coding/`. QwenCloud Token Plan keys
  use `qwencloud/`. The keys and endpoints are not interchangeable. Coding Plan
  is for local, personal, interactive coding-agent use under the
  [Coding Plan terms](https://www.alibabacloud.com/help/en/model-studio/coding-plan).
- OpenCode Zen and OpenCode Go share `OPENCODE_API_KEY` but use the explicit
  `opencode_zen/` and `opencode_go/` model prefixes.
- For Amazon Bedrock, set `BEDROCK_BASE_URL` to the URL for the same region as
  the API key and select one of the listed models.
- Vertex AI uses Google Application Default Credentials instead of an API key.
  Locally, run `gcloud auth application-default login` once. Service-account
  files and attached service accounts also work. Set `VERTEX_PROJECT_ID`, and
  optionally change `VERTEX_LOCATION` from its `global` default.
- Cloudflare requires both its API token and account ID.
- For Ollama Cloud, use the exact model IDs shown in the model picker. Local
  Ollama uses the separate `ollama/` prefix.
- Prefer tool-capable models for coding agents. Local models also need enough context for the agent's system prompt and tool definitions.

</details>

<details>
<summary><strong>Local provider setup</strong></summary>

ModelGlot automatically discovers models from running local servers at startup. If you start a server later, click **Refresh models** in Admin to add its models to the picker.

### LM Studio

Start LM Studio's local server, load a tool-capable model, and use the model identifier shown by LM Studio with the `lmstudio/` prefix. The default URL is `http://localhost:1234/v1`.

### llama.cpp

Start `llama-server` with its OpenAI-compatible Chat Completions API and enough context for the model. Use the local model ID with the `llamacpp/` prefix. `LLAMACPP_BASE_URL` defaults to `http://localhost:8080/v1`.

### Ollama

```bash
ollama pull llama3.1
ollama serve
```

Use the tag shown by `ollama list` with the `ollama/` prefix. `OLLAMA_BASE_URL` defaults to `http://localhost:11434`.

Provider cards show the checked endpoint and response time, with a useful message when a local server is unavailable. After starting the server or correcting its settings, click **Test** to refresh its models.

</details>

<details>
<summary><strong>Model tier routing and reasoning effort</strong></summary>

`MODEL` is the fallback for every request. Select a model for `MODEL_FABLE`, `MODEL_OPUS`, `MODEL_SONNET`, or `MODEL_HAIKU` to override an individual Claude Code tier. Select **None** to use `MODEL`.

In **Admin UI → Model Config**, add **Fallback Models** in the order ModelGlot should try them if the selected model fails. Each fallback has its own reasoning effort: **Inherit**, **Off**, **From client**, **Low**, **Medium**, **High**, **X-High**, or **Max**.

Choose a model, effort, and API key number in the bottom row, then click **+**. **Key 1**, **Key 2**, and so on refer to the current numbered keys in that provider's settings. The primary route always uses key 1, so a fallback row is required to rotate to another key. Edit the selections in place, drag the handle to change the order, or click the red trash button to remove a fallback.

Open **Admin UI → Model Config → Model Routing** to choose an effort beside each model. **Default Effort** starts at **From client**. Fable, Opus, Sonnet, and Haiku start at **Inherit**.

| Selection | Behavior |
| --- | --- |
| **From client** | Use the effort sent by your coding agent. If none is sent, keep the provider default. |
| **Off** | Request reasoning to be disabled. |
| **Low**, **Medium**, **High**, **X-High**, or **Max** | Override the client with the selected reasoning level. |
| **Inherit** | Tier overrides use Default Effort. Fallbacks keep the original request's resolved effort. |

</details>

## Model Names You Can Read

The Admin model picker shows a readable title, the provider, an optional attributed
description and capability/limit badges. It saves only the canonical `provider/model`
reference, which remains in component state, search, accessibility identity and Apply
payloads without being rendered in normal model information. Routing therefore never
depends on a display name.

Titles are resolved in this order:

1. Curated ModelGlot titles, such as `Nemotron 3 Ultra 550B A55B` and `MiniMax-M3.1-Flash`.
2. The shared models.dev catalog, refreshed in the background and cached for 24 hours.
3. A deterministic title derived from the model ID.
4. The original provider/model reference when no readable title can be derived.

Solid capability and token-limit badges are provider/ModelGlot-confirmed facts.
Dashed badges labeled **Catalog** are provider-scoped models.dev declarations, not
runtime guarantees. The selected detail card shows exact limits, source, scope and
freshness.

The catalog is never required to serve a model list: an offline, cold or stale cache
degrades to curated, heuristic or raw labels, and missing provider logos fall back
to initials. The reduced cache lives in `~/.modelglot/models-dev-catalog.json`, and
`modelglot-doctor` reports its source, age and last refresh outcome.

External catalog access can be disabled completely:

```dotenv
MODELGLOT_MODEL_CATALOG_SOURCE=none
```

`MODELGLOT_MODEL_CATALOG_URL` may point to an operator-controlled compatible
catalog endpoint.

<details>
<summary><strong>Claude Code terminal discovery</strong></summary>

Claude Code Terminal and Claude Desktop use the same ModelGlot catalog and
descriptive-title resolver. The Terminal discovers them through `GET /v1/models`
and uses `display_name` as the picker title and `description` as the secondary
provider label.

Launch the Terminal through `modelglot-claude` to configure the gateway URL,
credential and `CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY=1` automatically. For a
manual launch, configure the same contract explicitly:

```bash
export ANTHROPIC_BASE_URL="http://127.0.0.1:16969"
export ANTHROPIC_AUTH_TOKEN="your-modelglot-proxy-token"
export CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY="1"
```

Claude Code owns the discovered-model cache at `~/.claude/cache/gateway-models.json`
on Unix-like systems and `%USERPROFILE%\.claude\cache\gateway-models.json` on
Windows. Set `CLAUDE_CONFIG_DIR` to use another location. Restart Claude Code to
refresh titles. Run `claude --debug` and inspect the `[gatewayDiscovery]` lines
under `~/.claude/debug/` to confirm whether discovery ran.

`modelglot-claude` refuses to start when a Claude Code settings file (`settings.json`
in `CLAUDE_CONFIG_DIR`, or `.claude/settings.json` and `.claude/settings.local.json`
in the launch directory) defines an `env` block with `ANTHROPIC_*` or
`CLAUDE_CODE_USE_*` keys, because those values would send requests past ModelGlot.
The error names each file and key to remove. ModelGlot also leaves
`CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST` unset, so Claude Code background agents keep
the credentials that the gateway provided.

</details>

## Connector Inventory

Open **Admin UI → Connectors** for a local-only, read-only inventory grouped into
**Connectors** and **Token optimization**. It reports the detected state of Composio,
Microsoft 365, Cua Driver, Headroom, and RTK, including a short description of what
each connector provides, availability, ownership, installed and supported versions,
and the configuration of each supported client target.

- Detection is side-effect free. Opening, refreshing, or reading the inventory never
  installs, updates, configures, enables, disables, or removes a component or connector.
- **Recommended**, **External**, **Managed**, **Configured**, **Missing**, and **Error**
  appear only when the detected read model supports them. RTK remains a command
  optimizer and is not presented as an MCP connector.
- RTK and Headroom Claude Code configuration is checked against the component record
  and the tools' own read-only status commands, so an existing configuration remains
  visible even if the optional ownership record is absent.
- The inventory exposes safe status and messages only. It does not return executable
  paths, command arguments, environment values, OAuth tokens, or journal locations.
- Connector descriptions come from one shared catalog. The same text is rendered in the
  inventory cards, in the Claude Desktop integration dialog, and in the token
  optimization overview, so the three Admin surfaces cannot drift apart.
- The endpoint is loopback-only and uses `Cache-Control: no-store`. The five connector
  icons, including the official RTK icon, are served through an exact packaged-file
  allowlist.

The inventory does not replace the separate **Admin UI → Integrations** actions for the
existing Claude Desktop profile or the **Token optimization** savings dashboard.

## Token Optimization And Usage

Open **Admin UI → Token optimization** for a local-only, read-only dashboard with
no Apply action. It answers three different questions, and never mixes their
answers:

| Panel | What it shows | Where the data comes from |
| --- | --- | --- |
| **RTK and Headroom** | Reported savings and UTC daily trends per tool | The tools themselves (`rtk gain --format json`, `headroom savings --json`) |
| **ModelGlot usage** | Requests, attempts, retries, fallbacks, tokens and cache usage, grouped by model, provider or UTC day | ModelGlot's own provider observations, up to 31 days |
| **Context occupancy** | Current Code session context, separate from provider-reported request input | The coding agent, with the model context limit confirmed by the provider |

- **RTK filters command output.** It reduces repetitive logs, Git, and test output before they
  reach a supported coding agent, leaving more context room for source code and conversation.
- **Headroom provides on-demand MCP compression and retrieval.** The agent must explicitly call
  its tools; registering the MCP server alone does not compress ModelGlot model traffic. Neither
  tool is inserted into the ModelGlot request path.
- **Installed versions come from the executables.** The Admin reads `--version` from RTK and
  Headroom during collection and labels the result “Installed version”. It can differ from the
  release pins, especially for external installations that ModelGlot preserves rather than updates.
- **Missing tools lead to setup.** When neither executable is detected, report cards are replaced
  by instructions to rerun the ModelGlot setup with `-RtkHeadroom` or `--rtk-headroom`. Opening the
  page never installs or updates components automatically.
- **RTK and Headroom stay separate.** Their ledgers have different bases and may
  overlap, so values are never added across tools and never presented as provider
  usage, billing or monetary savings. Missing tools, timeouts, invalid output and
  zero reports have distinct states and do not prove tool inactivity.
- **Cold starts remain bounded.** Headroom report and optional version calls use an
  independent 10-second startup budget, while RTK calls retain their 3-second budget.
  A slow version command never invalidates a valid savings report, and every command
  still has bounded execution time and captured output.
- **One logical request, one finalized result.** A client request is finalized once,
  using its winning terminal attempt. Retries, fallback attempts, failed-attempt
  tokens and pre-flight input estimates stay separate, and missing provider values
  remain unknown instead of becoming zero.
- **Context populations are not combined.** Percentages appear only with a positive
  provider-confirmed context limit and a sample timestamp; the 200k client default
  is not treated as a confirmed limit. Provider and model labels come from the same
  catalog used by Model Config, with canonical IDs retained as fallback.
- **Grouping and trends stay truthful.** Day, provider, and model columns appear only
  when they apply to the selected aggregate; daily rows explain that they combine all
  providers and models. Native SVG trend charts include UTC scales, date labels, period
  totals, and accessible daily values. Missing samples remain unknown rather than zero.
- **Retention and export are explicit.** Usage metadata shares ModelGlot's SQLite
  database with 30-day retention and a 50,000-row cap. CSV export contains the same
  filtered aggregate rows visible in the table, up to 5,000 rows, with their basis
  and coverage.
- **Only minimal metadata is retained.** No prompts, completions, tool arguments,
  credentials, local ledger paths or raw subprocess output are stored or returned.
  Admin pages and APIs remain loopback-only with `Cache-Control: no-store`.

Approximate cost estimation is not enabled. External tool installation and
optimization policy are unchanged.

## Web Tools

ModelGlot can execute the Anthropic server-tool shapes used by Claude Code:

- `web_search_20250305` for Claude Code's automatic web search;
- `web_fetch_20250910` when the client explicitly forces a `web_fetch` tool.

The feature is enabled by default and can be managed in **Admin UI → Model Config →
Web Tools**. Automatic search supports `web_search_20250305` either alone or alongside
ordinary custom tools with `auto` or `any` tool choice. Automatic `web_fetch`, other
Anthropic server-tool families and custom-tool constraints that cannot be represented
in the translated provider request are rejected with a clear error.

<div align="center">
  <img src="assets/admin-web-tools.png" alt="ModelGlot Admin UI showing model routing and the Web Tools configuration" width="900">
  <p><em>Model routing, fallback models and the Web Tools configuration.</em></p>
</div>

`web_fetch` is protected by an SSRF egress policy. By default it allows only `http`
and `https`, rejects loopback, private, link-local, `.local` and `localhost`
targets, pins DNS resolution during redirects, and bounds response size and
redirect count. The policy can be configured with:

| Variable | Default | Effect |
| --- | --- | --- |
| `ENABLE_WEB_SERVER_TOOLS` | `true` | Enables local web server tools. |
| `WEB_FETCH_ALLOWED_SCHEMES` | `http,https` | Comma-separated URL schemes accepted by `web_fetch`. |
| `WEB_FETCH_ALLOW_PRIVATE_NETWORKS` | `false` | Allows private and loopback targets. Use only in a trusted lab environment. |

See [`docs/web-tools.md`](docs/web-tools.md) for supported request shapes, search
controls, failure behavior and the complete egress policy.

<a id="integrations"></a>
<a id="connect-your-client"></a>

## Integrations

ModelGlot launchers automatically start the server.

For editor and app integrations, install the client, start ModelGlot, then open
**Admin UI → Integrations** and click **Connect** on its card.

ModelGlot supports these desktop and IDE surfaces:

| Surface type | Supported surface | Scope |
| --- | --- | --- |
| Desktop | Claude Desktop | Chat, Cowork, and Code through the ModelGlot-owned 3P profile. |
| Desktop | ChatGPT desktop app | The local Codex workspace only; Chat and cloud features continue to use OpenAI services. |
| Desktop | DeepSeek Harness Desktop | Model selection for new DeepSeek Harness sessions. |
| IDE | VS Code Chat | Models in VS Code's built-in Chat picker. |
| IDE | Claude Code in VS Code | Claude Code running in the VS Code extension. |
| IDE | Codex IDE extension | The shared local Codex workspace configuration. |
| IDE | Claude Agent in JetBrains (ACP) | The Claude Agent installed in JetBrains AI Assistant. |

Other desktop or standalone desktop variants are not ModelGlot integrations.

| Client | What to do |
| --- | --- |
| **Claude Code in VS Code** | Install the [Claude Code extension](https://marketplace.visualstudio.com/items?itemName=anthropic.claude-code). |
| **VS Code Chat** | Install the latest [VS Code](https://code.visualstudio.com/), connect, and select a ModelGlot model in its built-in Chat model picker. |
| **Claude Desktop** | Install [Claude Desktop](https://claude.ai/download) and fully quit it before connecting or disconnecting, then reopen it. |
| **Codex CLI, Codex IDE extension & ChatGPT desktop app** | Install Codex CLI, the [Codex extension](https://marketplace.visualstudio.com/items?itemName=openai.chatgpt) or [ChatGPT desktop app](https://learn.chatgpt.com/docs/app), then connect. ModelGlot routes only the local Codex workspace; Chat and cloud features continue to use OpenAI services. |
| **DeepSeek Harness Desktop** | Install and open the app once before connecting. Start a new session to use ModelGlot models. |
| **Claude Agent in JetBrains (ACP)** | Install Claude Agent in JetBrains AI Assistant and start it once, then click **Connect**. Reopen the IDE, select **Claude Agent (ModelGlot)** and start a new chat. After JetBrains updates the agent, restart ModelGlot before starting a new chat. Requires a local IDE in its standard installation locations. |

Reload VS Code or restart the app/IDE after connecting. In Codex and Claude
Desktop, select a ModelGlot model from the model picker. Reload or restart the
client when ModelGlot reports updated settings. Use **Disconnect** on the same card
to remove the integration.

To complete Claude Code onboarding separately, open **Admin UI → Integrations →
Claude Code onboarding** and click **Complete onboarding**. Connecting Claude Code
in VS Code also completes onboarding.

Run ModelGlot on the same computer and in the same user environment as the client
you are configuring.

<details>
<summary><strong>Claude Desktop: the ModelGlot-owned profile</strong></summary>

The dedicated [ModelGlot-owned Claude Desktop profile](docs/claude-desktop-modelglot-profile.md)
adds 1M-context metadata for compatible models, all five **Curated by Anthropic**
plugin marketplaces (Claude Code, Cowork, Financial Services, Legal and Life Sciences),
sealed-key continuity, and preserves your custom model overrides. Plugins remain
available for manual installation; ModelGlot does not auto-install them.
The integration dialog shows MCP connector choices before **Connect** and applies
them in the same operation. **Composio**, including its Microsoft 365 toolkit, is
enabled by default on new profiles and migrated into connected profiles that have
no `managedMcpServers` field. You can disable it explicitly; an empty array records
that choice and prevents startup refresh from re-enabling it. The optional direct
Microsoft 365 connector is remote-only, using `https://microsoft365.mcp.claude.com/mcp`
and browser OAuth without requesting tenant or client IDs in ModelGlot. **Cua Driver**
and **Headroom** are local, opt-in connectors: ModelGlot never installs either
component implicitly, and **Save connectors** enables or disables only the entries you
select. A disabled local connector stays disabled across refreshes, while a configured
entry whose executable disappears is preserved and reported as missing. The profile
also sets `isDesktopExtensionEnabled: true`, allowing Claude Desktop to load desktop
extensions already installed on the device.

| Connector | What it provides | Authorization and data path |
| --- | --- | --- |
| **Composio** | One MCP connection for Microsoft 365 and many other SaaS toolkits. Tool discovery is allowed, execution asks for approval, and remote Workbench/Bash remain blocked. | Uses the Composio cloud. Each account-backed app is authorized in the browser; ModelGlot stores no Composio API key or OAuth token. |
| **Microsoft 365 remote** | Direct Microsoft 365 access, as an alternative to the Composio Microsoft 365 toolkit. Enable both only when duplicate tool coverage is intentional. | Uses the Anthropic-hosted remote MCP server and browser OAuth. ModelGlot requests no tenant or client IDs; Microsoft 365 data passes through the Anthropic-hosted service. |
| **Cua Driver** | Local computer-use MCP tools discovered live by Claude Desktop. | Runs locally as STDIO. Actions and screen or clipboard reads require approval under the version-tolerant `{"*": "ask"}` policy, with exact `allow` exceptions only for reviewed read-only maintenance and state tools. Tools introduced by a later Cua release keep asking. ModelGlot stores no static tool inventory. |
| **Headroom** | Local on-demand MCP compression and retrieval. | Runs locally as STDIO with telemetry disabled and offline mode enabled. It does not proxy or compress ModelGlot model traffic. |

The integration dialog includes a short **What these connectors provide** guide before
**Connect**. The guide text is rendered from the shared connector catalog, so it always
matches the descriptions shown in **Admin UI → Connectors**. Claude Desktop's
managed-profile schema can declare these servers and their OAuth behavior, but cannot
embed a custom ModelGlot documentation page inside the app; this README and the linked
profile guide contain the detailed explanation.

Authorize each account-backed connector in **Claude Desktop → Customize → Connectors → Connect**.
ModelGlot stores only non-secret connector configuration, never OAuth tokens or
Composio API keys. Disabling a connector removes its ModelGlot-owned entry but does
not revoke the vendor authorization; disconnect it in Claude Desktop or the vendor
account as well. When the ModelGlot profile is
active, **Disconnect** removes the whole profile and returns Desktop to the normal
Claude sign-in path; it does not restore a previously active native profile.

The 1M preference exposes the larger context only when the provider catalog
declares a context window of at least one million tokens, and only for models that
actually support it.

</details>

<a id="use-the-api-directly"></a>

## Use The API Directly

Any client or SDK for these APIs can call ModelGlot. Set the base URL to
`http://127.0.0.1:16969/v1` for OpenAI clients and `http://127.0.0.1:16969` for
Anthropic and Gemini clients.

| Protocol | Endpoint |
| --- | --- |
| [Anthropic Messages](https://platform.claude.com/docs/en/api/messages) | `POST /v1/messages` |
| [Anthropic token count](https://platform.claude.com/docs/en/api/messages-count-tokens) | `POST /v1/messages/count_tokens` |
| [OpenAI Chat Completions](https://platform.openai.com/docs/api-reference/chat/create) | `POST /v1/chat/completions` |
| [OpenAI Responses](https://platform.openai.com/docs/api-reference/responses/create) | `POST /v1/responses` |
| [Gemini](https://ai.google.dev/api/generate-content) | `POST /v1/models/{model}:generateContent` |

Every ModelGlot model works on every endpoint. If Proxy Authentication is enabled,
use its token as the client's API key and send it as
`Authorization: Bearer <token>`. Anthropic Messages and token-count requests also
accept `x-api-key: <token>`. Gemini endpoints accept the token through
`Authorization`, `x-goog-api-key`, or the `key` query parameter. The model-list
endpoint uses Bearer authentication.

List the available models with
`curl "http://127.0.0.1:16969/v1/models?view=messages"`. Check server liveness
with `curl "http://127.0.0.1:16969/health"`.

```bash
curl http://127.0.0.1:16969/v1/messages \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "max_tokens": 1024,
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

<details>
<summary><strong>More API examples</strong></summary>

`POST /v1/messages/count_tokens`:

```bash
curl http://127.0.0.1:16969/v1/messages/count_tokens \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

`POST /v1/chat/completions`:

```bash
curl http://127.0.0.1:16969/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

`POST /v1/responses`:

```bash
curl http://127.0.0.1:16969/v1/responses \
  -H "Content-Type: application/json" \
  -d '{
    "model": "nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b",
    "input": "Hello!"
  }'
```

`POST /v1/models/{model}:generateContent`:

```bash
curl http://127.0.0.1:16969/v1/models/nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b:generateContent \
  -H "Content-Type: application/json" \
  -d '{"contents": [{"role": "user", "parts": [{"text": "Hello!"}]}]}'
```

Responses replies always stream. To stream Messages or Chat Completions replies, add
`"stream": true`. For Gemini, call `:streamGenerateContent?alt=sse` instead of
`:generateContent`.

</details>

<a id="use-from-your-phone"></a>
<a id="optional-integrations"></a>

## Use From Your Phone

Run coding tasks from Discord or Telegram, and send voice notes. Configure them
in **Admin UI → Messaging**, then click **Apply**.

<div align="center">
  <img src="assets/admin-messaging.png" alt="ModelGlot Admin UI showing the Messaging configuration" width="900">
  <p><em>Messaging configuration in the Admin UI.</em></p>
</div>

<details>
<summary><strong>Discord bot</strong></summary>

1. Create a bot in the [Discord Developer Portal](https://discord.com/developers/applications).
2. Enable **Message Content Intent** and invite it with read, send,
   message-history, and **Manage Messages** permissions so `/clear` can remove
   user prompts.
3. Set **Messaging Platform** to **discord**.
4. Enter **Discord Bot Token**, **Allowed Discord Channels**, and an absolute **Allowed Directory**.
5. Apply the settings and restart the server if requested.

</details>

<details>
<summary><strong>Telegram bot</strong></summary>

1. Create a bot with [@BotFather](https://t.me/BotFather).
2. Get your numeric user ID from [@userinfobot](https://t.me/userinfobot).
   In groups, grant the bot permission to delete messages.
3. Set **Messaging Platform** to **telegram**.
4. Enter **Telegram Bot Token**, **Allowed Telegram User ID**, and an absolute **Allowed Directory**.
5. Apply the settings and restart the server if requested.

</details>

### Messaging commands

| Usage | Behavior |
| --- | --- |
| `/stats` | Show session state. |
| Standalone `/stop` | Cancel all work. |
| Reply with `/stop` | Cancel only the selected request while other queued requests continue. |
| Standalone `/clear` | Clear all ModelGlot conversations and their messages in this chat. |
| Reply with `/clear` | Delete the selected message and the chain of replies to it. Keep other conversations. |

<details>
<summary><strong>Voice notes</strong></summary>

NVIDIA NIM transcription support is included in every installation. In **Admin UI → Messaging → Voice**, enable voice notes, select `nvidia_nim`, and choose a supported model. Configure your **NVIDIA NIM API key** on the Providers page.

For local Whisper on CPU or CUDA, re-run the installer with the local voice option:

macOS/Linux:

```bash
curl -fsSL "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.sh" | sh -s -- --ref main --voice-local
```

Local Whisper with CUDA 13.0:

```bash
curl -fsSL "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.sh" | sh -s -- --ref main --voice-local --torch-backend cu130
```

Windows PowerShell:

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.ps1"))) -Ref main -VoiceLocal
```

Local Whisper with CUDA 13.0:

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install.ps1"))) -Ref main -VoiceLocal -TorchBackend cu130
```

After installing local support, restart `modelglot-server`. In **Admin UI → Messaging → Voice**, enable voice notes, select `cpu` or `cuda`, and choose the Whisper model. Local gated models need `HUGGINGFACE_API_KEY`.

</details>

## Manage Your Installation

Run `modelglot-server --version` to check the installed version without starting ModelGlot.

### Update

On Windows and macOS, select **Check for Updates** from the ModelGlot tray or
menu-bar icon to check whether a newer stable release is available. When one is
found, ModelGlot displays a system notification and asks whether to install it. On
Windows the notification carries **Update now** and **Later** buttons; **Update
now** starts the installation without a second dialog, while **Later** keeps the
update pending in the tray menu. On macOS the native notification confirms the
install in a modal dialog. If you confirm, ModelGlot closes, installs the
detected release, and reopens automatically. Declining leaves the current
installation running and lets you retry later.

To check and install the latest stable release from a terminal instead, stop all
running ModelGlot commands, then run:

```sh
modelglot-update
```

Both the tray and `modelglot-update` use the same stable-release channel. After an
update attempt, ModelGlot tries to reopen automatically and reports startup failures;
desktop updater output is stored in `~/.modelglot/logs/desktop-update-*.log`. If
`modelglot-update` is unavailable or fails, try running the [install command](#install)
again.

To reinstall ModelGlot or change optional components while already up to date, run the [installer](#install) directly.

For local voice support, include `--voice-local` (macOS/Linux) or `-VoiceLocal` (Windows), plus your `--torch-backend` or `-TorchBackend` option if used.

### Muse Code on native Windows

To install or update only Muse Code:

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/install-muse.ps1")))
```

To remove the Muse Code copy installed by ModelGlot, keeping its data:

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/uninstall-muse.ps1")))
```

The main uninstaller removes the same copy on its own; the standalone script
stays available when you only want to remove Muse Code.

### Uninstall

Stop every running ModelGlot command and quit connected desktop/editor apps before uninstalling.

The uninstaller reverses the installation: every artifact the setup installed or
configured is removed again, in reverse order.

**Removes**

- ModelGlot, including its desktop launcher and commands
- `~/.modelglot/`, including the install manifest that records what was installed
- RTK, Headroom, and Cua Driver — but only the copies ModelGlot installed;
  external installations are preserved
- The coding agents ModelGlot installed — Claude Code, Codex, Pi, OpenCode,
  Cline, Hermes, DeepSeek Harness, Grok Build, Muse Code, and Antigravity CLI
- The program files of those agents, including the checkouts, runtimes and
  toolchains their installers created
- The npm globals ModelGlot installed (`cline`, `@deepseek-ai/dsh`) and the
  `aider-chat` uv tool
- uv — but only the copy ModelGlot installed
- The PATH entries ModelGlot added for those components, on Windows and in the
  shell startup files on macOS/Linux, including the entries that pointed at a
  directory the uninstall emptied

**Keeps**

- Your data: agent sessions, credentials, settings, and project state
- Every tool that was already installed when ModelGlot ran, including external
  RTK, Headroom, Cua Driver, and agent installations
- Shared directories that still hold other tools, such as `~/.local/bin` and
  the npm prefix
- Node.js, npm, and Python

Use `--keep-optimizers` (`-KeepOptimizers`) to keep the ModelGlot-managed
copies of RTK, Headroom, and Cua Driver installed, `--keep-components`
(`-KeepComponents`) to keep the components ModelGlot installed, and
`--keep-integrations` (`-KeepIntegrations`) to leave editor and desktop
integrations connected.

The uninstaller prints the same banner as the installer and shows this
removal/keep summary before it changes anything. Add `--dry-run` (`-DryRun`)
to preview it without removing anything.

macOS/Linux:

```bash
curl -fsSL "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/uninstall.sh" | sh
```

Windows PowerShell:

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/uninstall.ps1")))
```

See [docs/uninstall.md](docs/uninstall.md) for the ownership rules the
uninstaller follows and for the `modelglot-cleanup` command that replays the
recorded removal plan.

## Project Links

For a problem after installation, run the command below and paste its output into your bug report.

```bash
modelglot-doctor
```

- [Report bugs or request features](https://github.com/amedeo82/ModelGlot/issues)
- [Releases](https://github.com/amedeo82/ModelGlot/releases)
- [Contributing guide](CONTRIBUTING.md)
- [Maintainer release runbook](docs/releasing.md)

## Maintainers

See [MAINTAINERS.md](MAINTAINERS.md) for the project's maintainers and their areas of responsibility.

### Review the terminal UI

The installer, uninstaller, updater, and CLI screens follow the brand standard in
[`docs/installer-ux-brand-mockups.html`](docs/installer-ux-brand-mockups.html).
Capture the real screens with colors forced on and review them as one HTML
contact sheet:

```bash
uv run --locked python tools/terminal_ui_capture.py --output build/terminal-ui-preview.html
```

The capture covers the POSIX and PowerShell installers, the uninstallers, the
wizard panel, `modelglot-doctor`, the launcher header, and the updater header.
`MODELGLOT_FORCE_COLOR=1` keeps the ANSI colors when the output is redirected.

## License

GNU Affero General Public License version 3 only (`AGPL-3.0-only`). See [LICENSE](LICENSE) for details.
