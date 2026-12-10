# Uninstalling ModelGlot

The uninstaller reverses the installation. Every artifact the setup installed or
configured is removed again, in reverse setup order, and everything the setup
found already in place is preserved.

```bash
curl -fsSL "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/uninstall.sh" | sh
```

```powershell
& ([scriptblock]::Create((irm "https://raw.githubusercontent.com/amedeo82/ModelGlot/main/scripts/uninstall.ps1")))
```

Add `--dry-run` (`-DryRun`) to see the removal plan without changing anything.

## Order of operations

1. The uninstaller refuses to run while a ModelGlot command is still active.
2. Editor and desktop integrations are disconnected.
3. RTK, Headroom, and Cua Driver are removed through `modelglot-optimizers`,
   which only touches the copies ModelGlot installed.
4. The components ModelGlot installed are removed through `modelglot-cleanup`,
   in reverse setup order.
5. The `modelglot` uv tool is uninstalled.
6. The deferred teardown plan removes uv itself when ModelGlot installed it.
7. The desktop shortcut, the Windows app identity, and `~/.modelglot/` are
   removed last.

## Ownership rules

The installers record what they installed in `~/.modelglot/install-manifest.txt`,
a tab-separated file with one removal step per line:

```text
claude-code	modelglot-managed	vendor-installer	delete-path	/home/u/.local/bin/claude
```

Each component is owned by exactly one party:

| Ownership | Behaviour |
|---|---|
| `modelglot-managed` | ModelGlot installed it in this run; the recorded removal steps are executed. |
| `external` | The command already existed when ModelGlot ran; it is preserved. |

In-place upgrades of an existing installation stay `external`: ModelGlot updates
a tool the user already had, but never claims ownership of it.

## What is removed

- ModelGlot itself, its commands, its desktop launcher, and its Windows app identity.
- The coding agents ModelGlot installed: Claude Code, Codex, Pi, OpenCode, Cline,
  Hermes, DeepSeek Harness, Grok Build, Muse Code, and Antigravity CLI.
- The program files of those agents, including the checkouts, runtimes and
  toolchains their installers created: the Hermes checkout and its bundled uv,
  the Pi node runtime and the Pi agent packages, the Codex standalone package,
  the Grok, OpenCode and Antigravity binaries.
- The npm globals ModelGlot installed: `cline` and `@deepseek-ai/dsh`.
- The `aider-chat` uv tool.
- RTK, Headroom, and Cua Driver, when ModelGlot installed them.
- uv itself, when ModelGlot installed it.
- The PATH entries ModelGlot added for those components: on Windows the persisted
  user PATH, on macOS and Linux the shell startup files (`~/.profile`,
  `~/.bash_profile`, `~/.bashrc`, `~/.zshrc`, `~/.zshenv`, and
  `~/.config/fish/config.fish`).
- The PATH entries that pointed at a directory the cleanup emptied, including the
  entries the vendor installers wrote for their own command directories.
- `~/.modelglot/`, including the manifest itself.

## What is kept

- Agent sessions, credentials, settings, and project state.
- Tools that were already installed before ModelGlot ran.
- Shared directories that still hold other tools, such as `~/.local/bin` and the
  npm prefix: ModelGlot never removes a shared directory from PATH.
- Node.js, npm, and Python.
- The directories the vendor installers created for their own state, such as
  `~/.hermes/config.yaml`, `~/.pi/agent/settings.json`, `~/.claude` and
  `~/.codex/config.toml`.

## Replaying the removal plan manually

`modelglot-cleanup` is the command that replays the recorded plan:

```bash
modelglot-cleanup show           # print the recorded components
modelglot-cleanup show --json    # the same data as JSON
modelglot-cleanup run --dry-run  # show what would be removed
modelglot-cleanup run            # remove the components ModelGlot installed
```

`modelglot-cleanup run --defer uv` skips the uv component and writes the
remaining steps to `~/.modelglot/teardown.txt`. The uninstall scripts use that
mode so that uv can remove the `modelglot` tool before uv itself is deleted.

The installers record the manifest directly, so the file stays accurate even when
the setup is interrupted before the ModelGlot package is installed.

## Preserved components

A component can be preserved even when ModelGlot owns it:

- A modified installation, such as an RTK binary whose digest no longer matches
  the recorded one, is preserved and reported.
- An artifact whose ownership record is missing is preserved and reported as
  `ownership-unknown`, because ModelGlot cannot prove that it owns it.

Both cases are reported by the uninstaller, and the removal plan stays in
`~/.modelglot/` so that a later run can finish the job.

The setup creates the optimizer ownership record with `modelglot-optimizers
init` right after ModelGlot itself is installed, so a fresh installation can
always prove which copies it owns.

## Options

| Option | Effect |
|---|---|
| `--dry-run` / `-DryRun` | Print the plan and change nothing. |
| `--keep-optimizers` / `-KeepOptimizers` | Keep the ModelGlot-managed RTK, Headroom, and Cua Driver copies. |
| `--keep-components` / `-KeepComponents` | Keep the components ModelGlot installed. |
| `--keep-integrations` / `-KeepIntegrations` | Leave editor and desktop integrations connected. |
