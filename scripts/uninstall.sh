#!/bin/sh
set -eu

PACKAGE_NAME="modelglot"
MODELGLOT_HOME_DIRNAME=".modelglot"
MODELGLOT_MACOS_BUNDLE_ID="io.github.amedeo82.modelglot"
MODELGLOT_MACOS_OWNER_FILE=".modelglot-owner"
MODELGLOT_COMMANDS="modelglot-desktop modelglot-server modelglot-claude modelglot-codex modelglot-pi modelglot-opencode modelglot-cline modelglot-hermes modelglot-dsh modelglot-grok modelglot-muse modelglot-aider modelglot-agy modelglot-doctor modelglot-optimizers modelglot-update modelglot-cleanup"
UI_HEADER="⦿ MODELGLOT — UNINSTALL"
UI_RULE="──────────────────────────────────────────────────────"

dry_run=0
keep_integrations=0
keep_optimizers=0
keep_components=0
uv_tool_bin=""

show_usage() {
    cat <<'USAGE'
Usage: uninstall.sh [options]

Removes the ModelGlot uv tools, then deletes ~/.modelglot/ after removal is verified.
Removes the coding agents, npm globals, the aider uv tool, uv and the PATH entries ModelGlot added.
Keeps user data, pre-existing installations and shared PATH directories (~/.local/bin, the npm prefix).
Removes RTK, Headroom and Cua Driver only when ModelGlot installed them; external installations are preserved.

Options:
  --dry-run                Print commands without running them.
  --keep-components        Keep the components ModelGlot installed.
  --keep-integrations      Leave editor/app integrations unchanged.
  --keep-optimizers        Keep ModelGlot-managed RTK, Headroom and Cua Driver installed.
  --help                   Show this help text.
USAGE
}

fail() {
    printf 'error: %s\n' "$*" >&2
    exit 1
}

step() {
    if ui_supports_color; then
        printf '\n%s==> %s\033[0m\n' "$(ui_tone_color accent)" "$1"
    else
        printf '\n==> %s\n' "$1"
    fi
}

ui_supports_color() {
    [ -z "${NO_COLOR:-}" ] || return 1
    if [ "${MODELGLOT_FORCE_COLOR:-}" = "1" ]; then
        return 0
    fi
    [ -t 1 ] || return 1
    case "${TERM:-}" in
        dumb) return 1 ;;
    esac
    return 0
}

ui_supports_truecolor() {
    case "${COLORTERM:-}" in
        truecolor|24bit) return 0 ;;
    esac
    case "${TERM:-}" in
        *256color*|*truecolor*|*direct*) return 0 ;;
    esac
    return 1
}

ui_tone_color() {
    case "$1" in
        accent)
            if ui_supports_truecolor; then printf '\033[38;2;34;211;238m'; else printf '\033[36m'; fi
            ;;
        violet)
            if ui_supports_truecolor; then printf '\033[38;2;139;92;246m'; else printf '\033[35m'; fi
            ;;
        blue)
            if ui_supports_truecolor; then printf '\033[38;2;122;162;255m'; else printf '\033[94m'; fi
            ;;
        dim)
            if ui_supports_truecolor; then printf '\033[38;2;140;160;192m'; else printf '\033[90m'; fi
            ;;
        white)
            if ui_supports_truecolor; then printf '\033[38;2;248;250;252m'; else printf '\033[97m'; fi
            ;;
        ok)
            if ui_supports_truecolor; then printf '\033[38;2;61;220;151m'; else printf '\033[32m'; fi
            ;;
        warn)
            if ui_supports_truecolor; then printf '\033[38;2;245;180;85m'; else printf '\033[33m'; fi
            ;;
        fail)
            if ui_supports_truecolor; then printf '\033[38;2;242;112;138m'; else printf '\033[31m'; fi
            ;;
        *)
            printf '\033[0m'
            ;;
    esac
}

ui_paint() {
    # $1: tone, $2: text
    if ui_supports_color; then
        printf '%s%s\033[0m\n' "$(ui_tone_color "$1")" "$2"
    else
        printf '%s\n' "$2"
    fi
}

ui_rule() {
    ui_paint dim "$UI_RULE"
}

ui_header() {
    ui_paint fail "$UI_HEADER"
    ui_rule
    printf '\n'
    if [ "$dry_run" -eq 1 ]; then
        ui_paint warn "Dry run: nothing will be removed from this computer."
        printf '\n'
    fi
}

ui_impact_panel() {
    ui_paint fail "  will be removed"
    ui_paint dim "  · uv tools: modelglot-desktop, modelglot-server, modelglot-claude ... modelglot-agy (17 commands)"
    ui_paint dim "  · the coding agents, npm globals and the aider uv tool ModelGlot installed"
    ui_paint dim "  · uv, when ModelGlot installed it"
    ui_paint dim "  · the PATH entries ModelGlot added"
    ui_paint dim "  · ModelGlot-managed RTK, Headroom and Cua Driver components"
    ui_paint dim "  · ${HOME:-~}/$MODELGLOT_HOME_DIRNAME/  (logs, cache, local SQLite state)"
    printf '\n'
    ui_paint ok "  will be kept"
    ui_paint dim "  · your data: agent sessions, credentials and project state"
    ui_paint dim "  · pre-existing installations ModelGlot found and reused"
    ui_paint dim "  · shared PATH directories: ${HOME:-~}/.local/bin and the npm prefix"
    printf '\n'
}

quote_arg() {
    case "$1" in
        *[!A-Za-z0-9_./:@%+=,-]*|"")
            escaped=$(printf '%s' "$1" | sed 's/\\/\\\\/g; s/"/\\"/g')
            printf '"%s"' "$escaped"
            ;;
        *)
            printf '%s' "$1"
            ;;
    esac
}

print_command() {
    command_line="+"
    for arg in "$@"; do
        command_line="$command_line $(quote_arg "$arg")"
    done
    ui_paint dim "$command_line"
}

run() {
    print_command "$@"
    if [ "$dry_run" -eq 1 ]; then
        return 0
    fi

    if "$@"; then
        return 0
    else
        status=$?
    fi
    fail "Command failed with exit code $status: $1"
}

is_missing_uv_tool_error() {
    output=$1
    package_name=$2
    normalized=$(printf '%s' "$output" | tr '[:upper:]' '[:lower:]')
    case "$normalized" in
        *"$package_name"*"is not installed"*) return 0 ;;
        *) return 1 ;;
    esac
}

add_path_entry() {
    [ -n "$1" ] || return 0
    case ":$PATH:" in
        *":$1:"*) ;;
        *) PATH="$1:$PATH" ;;
    esac
}

add_known_uv_paths() {
    if [ -n "${XDG_BIN_HOME:-}" ]; then
        add_path_entry "$XDG_BIN_HOME"
    fi
    add_path_entry "$HOME/.local/bin"
    add_path_entry "$HOME/.cargo/bin"
    export PATH
    hash -r 2>/dev/null || true
}

modelglot_process_ids() {
    command_name=$1

    if command -v pgrep >/dev/null 2>&1; then
        {
            pgrep -x "$command_name" 2>/dev/null || true
            pgrep -f "(^|/)${command_name}([[:space:]]|$)" 2>/dev/null || true
        } | sort -nu
        return 0
    fi

    ps -A -o pid= -o args= 2>/dev/null |
        awk -v command_name="$command_name" '
            BEGIN {
                pattern = "(^|/)" command_name "([[:space:]]|$)"
            }
            {
                process_id = $1
                sub(/^[[:space:]]*[0-9]+[[:space:]]+/, "")
                if ($0 ~ pattern) {
                    print process_id
                }
            }
        ' || true
}

is_modelglot_command_running() {
    [ -n "$(modelglot_process_ids "$1")" ]
}

assert_no_modelglot_processes_running() {
    running=""
    for command_name in $MODELGLOT_COMMANDS; do
        if is_modelglot_command_running "$command_name"; then
            running="${running} ${command_name}"
        fi
    done

    if [ -n "$running" ]; then
        fail "ModelGlot is still running (${running# }). Stop those processes, then rerun uninstall."
    fi
}

initialize_uv_context() {
    add_known_uv_paths

    if [ "$dry_run" -eq 1 ]; then
        print_command uv tool dir --bin
        return 0
    fi

    if ! command -v uv >/dev/null 2>&1; then
        fail "uv is required to remove the ModelGlot tool. Install uv, then rerun this uninstaller; ~/.modelglot was not deleted."
    fi

    print_command uv tool dir --bin
    if uv_tool_bin=$(uv tool dir --bin); then
        :
    else
        status=$?
        fail "Could not determine the uv tool bin directory (exit code $status); ~/.modelglot was not deleted."
    fi
    [ -n "$uv_tool_bin" ] || fail "uv returned an empty tool bin directory; ~/.modelglot was not deleted."
}

uninstall_uv_tool() {
    package_name=$1
    print_command uv tool uninstall "$package_name"
    if [ "$dry_run" -eq 1 ]; then
        return 0
    fi

    if output=$(uv tool uninstall "$package_name" 2>&1); then
        if [ -n "$output" ]; then
            printf '%s\n' "$output"
        fi
        return 0
    else
        status=$?
    fi

    if is_missing_uv_tool_error "$output" "$package_name"; then
        printf '%s uv tool is already absent; continuing with entry point verification.\n' "$package_name"
        return 0
    fi
    if [ -n "$output" ]; then
        printf '%s\n' "$output" >&2
    fi
    fail "uv tool uninstall $package_name failed with exit code $status; ~/.modelglot was not deleted."
}

uninstall_modelglot() {
    uninstall_uv_tool "$PACKAGE_NAME"
}

disconnect_integrations() {
    [ "$keep_integrations" -eq 0 ] || return 0
    if [ "$dry_run" -eq 1 ]; then
        print_command modelglot-doctor --disconnect-integrations
        return 0
    fi
    doctor="$uv_tool_bin/modelglot-doctor"
    if [ ! -x "$doctor" ]; then
        fail "ModelGlot's integration cleanup command is unavailable. Update ModelGlot first, or disconnect editor/app integrations manually and rerun with --keep-integrations. ModelGlot data was not deleted."
    fi
    print_command "$doctor" --disconnect-integrations
    if "$doctor" --disconnect-integrations; then
        return 0
    fi
    fail "Editor/app integration cleanup failed. Correct the reported problem and retry. For older ModelGlot versions, update first or disconnect manually and rerun with --keep-integrations. ModelGlot and its data were not deleted."
}

verify_modelglot_commands_removed() {
    if [ "$dry_run" -eq 1 ]; then
        printf '+ verify all ModelGlot entry points are absent from the uv tool bin directory\n'
        return 0
    fi

    remaining=""
    for command_name in $MODELGLOT_COMMANDS modelglot-update.cmd; do
        command_path="$uv_tool_bin/$command_name"
        if [ -e "$command_path" ] || [ -L "$command_path" ]; then
            remaining="${remaining} ${command_path}"
        fi
    done
    if [ -n "$remaining" ]; then
        fail "ModelGlot entry points remain after uv uninstall:${remaining}; ~/.modelglot was not deleted."
    fi
}

macos_app_is_modelglot_owned() {
    app_dir=$1
    [ -d "$app_dir" ] && [ ! -L "$app_dir" ] || return 1
    for owner_file in "$app_dir/Contents/Resources/$MODELGLOT_MACOS_OWNER_FILE" "$app_dir/Contents/$MODELGLOT_MACOS_OWNER_FILE"; do
        if [ ! -f "$owner_file" ]; then
            continue
        fi
        owner_id=$(cat "$owner_file")
        if [ "$owner_id" = "$MODELGLOT_MACOS_BUNDLE_ID" ]; then
            return 0
        fi
    done
    return 1
}

remove_macos_desktop_app() {
    [ "$(uname -s)" = "Darwin" ] || return 0

    app_dir="$HOME/Applications/ModelGlot.app"
    desktop_link="$HOME/Desktop/ModelGlot.app"

    if ! macos_app_is_modelglot_owned "$app_dir"; then
        if [ -e "$app_dir" ] || [ -L "$app_dir" ]; then
            printf 'An app not managed by ModelGlot exists at %s; leaving it unchanged.\n' "$app_dir"
        fi
        if [ -e "$desktop_link" ] || [ -L "$desktop_link" ]; then
            printf 'The ModelGlot desktop item cannot be verified; leaving it unchanged.\n'
        fi
        return 0
    fi

    if [ -L "$desktop_link" ]; then
        if [ "$(readlink "$desktop_link")" = "$app_dir" ]; then
            run rm -f "$desktop_link"
        else
            printf 'A non-ModelGlot link exists at %s; leaving it unchanged.\n' "$desktop_link"
        fi
    elif [ -e "$desktop_link" ]; then
        printf 'A non-ModelGlot item exists at %s; leaving it unchanged.\n' "$desktop_link"
    fi
    if [ -e "$app_dir" ]; then
        run rm -rf "$app_dir"
    fi
}

purge_modelglot_home() {
    modelglot_home="$HOME/$MODELGLOT_HOME_DIRNAME"
    if [ ! -e "$modelglot_home" ]; then
        printf 'No ModelGlot config directory at %s; skipping purge.\n' "$modelglot_home"
        return 0
    fi

    run rm -rf "$modelglot_home"
    if [ "$dry_run" -eq 0 ] && [ -e "$modelglot_home" ]; then
        fail "ModelGlot config directory still exists after deletion: $modelglot_home"
    fi
}

parse_args() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --dry-run)
                dry_run=1
                ;;
            --keep-integrations)
                keep_integrations=1
                ;;
            --keep-optimizers)
                keep_optimizers=1
                ;;
            --keep-components)
                keep_components=1
                ;;
            --help|-h)
                show_usage
                exit 0
                ;;
            *)
                show_usage >&2
                fail "unknown option: $1"
                ;;
        esac
        shift
    done
}

remove_managed_components() {
    if [ "$keep_optimizers" -eq 1 ]; then
        printf 'Keeping ModelGlot-managed RTK, Headroom and Cua Driver components.\n'
        return 0
    fi
    optimizers_manager="$uv_tool_bin/modelglot-optimizers"
    if [ ! -x "$optimizers_manager" ]; then
        printf 'No ModelGlot component manager found; skipping managed component removal.\n'
        return 0
    fi
    if [ "$dry_run" -eq 1 ]; then
        print_command "$optimizers_manager" remove
        return 0
    fi
    print_command "$optimizers_manager" remove
    if "$optimizers_manager" remove; then
        return 0
    fi
    status=$?
    fail "Managed component removal failed (exit code $status). ~/.modelglot was not deleted. Correct the reported problem and retry, or rerun with --keep-optimizers to keep the components."
}

remove_recorded_components() {
    if [ "$keep_components" -eq 1 ]; then
        printf 'Keeping the components ModelGlot installed.\n'
        return 0
    fi
    if [ "$dry_run" -eq 1 ]; then
        print_command "<uv-tool-bin>/modelglot-cleanup" run --defer uv
        return 0
    fi
    cleanup_manager="$uv_tool_bin/modelglot-cleanup"
    if [ ! -x "$cleanup_manager" ]; then
        ui_paint warn "The ModelGlot cleanup command is unavailable; the recorded components could not be removed."
        return 0
    fi
    print_command "$cleanup_manager" run --defer uv
    cleanup_status=0
    "$cleanup_manager" run --defer uv || cleanup_status=$?
    if [ "$cleanup_status" -ne 0 ]; then
        fail "Component cleanup failed (exit code $cleanup_status). ~/.modelglot was not deleted. Correct the reported problem and rerun the uninstaller."
    fi
}

apply_teardown_delete_path() {
    teardown_delete_target=$1
    if [ "$dry_run" -eq 1 ]; then
        print_command rm -rf "$teardown_delete_target"
        return 0
    fi
    if [ ! -e "$teardown_delete_target" ] && [ ! -L "$teardown_delete_target" ]; then
        return 0
    fi
    run rm -rf "$teardown_delete_target"
}

remove_path_entry_from_profile() {
    teardown_profile_file=$1
    teardown_profile_entry=$2
    [ -f "$teardown_profile_file" ] || return 0
    grep -q -F -- "$teardown_profile_entry" "$teardown_profile_file" 2>/dev/null || return 0
    if [ "$dry_run" -eq 1 ]; then
        printf '+ remove the PATH entry %s from %s\n' "$teardown_profile_entry" "$teardown_profile_file"
        return 0
    fi
    teardown_profile_temporary=$(mktemp "${TMPDIR:-/tmp}/modelglot-teardown.XXXXXX") || return 0
    if awk -v entry="$teardown_profile_entry" '
        function escape_regex(value,   result, position, character) {
            result = ""
            for (position = 1; position <= length(value); position++) {
                character = substr(value, position, 1)
                if (index(".[](*+?^$|\\", character) > 0) {
                    result = result "\\" character
                } else {
                    result = result character
                }
            }
            return result
        }
        {
            line = $0
            if (index(line, entry) > 0) {
                pattern = "(^|[^A-Za-z0-9_./+-])" escape_regex(entry) "([^A-Za-z0-9_./+-]|$)"
                gsub(pattern, "\\1\\2", line)
                gsub(/::+/, ":", line)
            }
            print line
        }
    ' "$teardown_profile_file" > "$teardown_profile_temporary" 2>/dev/null; then
        cat "$teardown_profile_temporary" > "$teardown_profile_file" 2>/dev/null || true
    fi
    rm -f "$teardown_profile_temporary"
    return 0
}

remove_path_entry_from_process() {
    teardown_process_entry=$1
    teardown_process_path=""
    teardown_process_ifs=$IFS
    IFS=:
    for teardown_process_element in $PATH; do
        [ -n "$teardown_process_element" ] || continue
        [ "$teardown_process_element" = "$teardown_process_entry" ] && continue
        if [ -z "$teardown_process_path" ]; then
            teardown_process_path=$teardown_process_element
        else
            teardown_process_path="$teardown_process_path:$teardown_process_element"
        fi
    done
    IFS=$teardown_process_ifs
    if [ -n "$teardown_process_path" ]; then
        PATH=$teardown_process_path
        export PATH
    fi
    return 0
}

apply_teardown_path_entry() {
    teardown_path_directory=$1
    if [ "$dry_run" -eq 1 ]; then
        printf '+ remove the PATH entry %s from the shell startup files and the current PATH\n' "$teardown_path_directory"
        return 0
    fi
    for teardown_profile in "$HOME/.profile" "$HOME/.bash_profile" "$HOME/.bashrc" \
        "$HOME/.zshrc" "$HOME/.zshenv" "$HOME/.config/fish/config.fish"; do
        remove_path_entry_from_profile "$teardown_profile" "$teardown_path_directory"
    done
    remove_path_entry_from_process "$teardown_path_directory"
    return 0
}

apply_teardown_npm_global() {
    teardown_npm_package=$1
    if [ "$dry_run" -eq 1 ]; then
        print_command npm uninstall -g "$teardown_npm_package"
        return 0
    fi
    if ! command -v npm >/dev/null 2>&1; then
        printf 'warning: npm is not available; the global package %s was not removed.\n' "$teardown_npm_package"
        return 0
    fi
    run npm uninstall -g "$teardown_npm_package"
}

apply_teardown_uv_tool() {
    teardown_uv_tool_name=$1
    if [ "$dry_run" -eq 1 ]; then
        print_command uv tool uninstall "$teardown_uv_tool_name"
        return 0
    fi
    if ! command -v uv >/dev/null 2>&1; then
        printf 'Skipping the uv tool %s; uv is not available.\n' "$teardown_uv_tool_name"
        return 0
    fi
    run uv tool uninstall "$teardown_uv_tool_name"
}

apply_deferred_teardown() {
    teardown_plan="$HOME/$MODELGLOT_HOME_DIRNAME/teardown.txt"
    if [ ! -f "$teardown_plan" ]; then
        printf 'No deferred teardown plan found; skipping deferred component removal.\n'
        return 0
    fi
    printf 'Applying the deferred teardown plan at %s.\n' "$teardown_plan"
    while IFS="$(printf '\t')" read -r teardown_kind teardown_target; do
        case "$teardown_kind" in
            ''|'#'*) continue ;;
        esac
        [ -n "$teardown_target" ] || continue
        case "$teardown_kind" in
            delete-path)
                apply_teardown_delete_path "$teardown_target"
                ;;
            path-entry)
                apply_teardown_path_entry "$teardown_target"
                ;;
            npm-global)
                apply_teardown_npm_global "$teardown_target"
                ;;
            uv-tool)
                apply_teardown_uv_tool "$teardown_target"
                ;;
            *)
                printf 'warning: Unknown deferred teardown step "%s"; skipping %s.\n' "$teardown_kind" "$teardown_target"
                ;;
        esac
    done < "$teardown_plan"
    return 0
}

parse_args "$@"
[ -n "${HOME:-}" ] || fail "HOME is not set; cannot locate ModelGlot data."

ui_header
ui_impact_panel

step "Checking for running ModelGlot processes"
assert_no_modelglot_processes_running

step "Locating the uv-managed ModelGlot installation"
initialize_uv_context

step "Disconnecting ModelGlot editor/app integrations"
disconnect_integrations

step "Removing ModelGlot-managed components"
remove_managed_components

step "Removing the components ModelGlot installed"
remove_recorded_components

step "Removing ModelGlot uv tools"
uninstall_modelglot

step "Applying the deferred teardown plan"
apply_deferred_teardown

step "Verifying ModelGlot entry points were removed"
verify_modelglot_commands_removed

step "Removing the ModelGlot desktop launcher"
remove_macos_desktop_app

step "Purging ModelGlot config and data from ~/.modelglot"
purge_modelglot_home

if [ "$dry_run" -eq 1 ]; then
    ui_paint warn "Dry run complete. No changes were made."
else
    ui_paint ok "✔ MODELGLOT has been uninstalled."
    ui_paint dim "The components ModelGlot installed were removed again; pre-existing installations were left in place."
    ui_paint dim "Your data, Node.js, npm, Python and shared PATH entries (~/.local/bin, the npm prefix) were kept."
fi
