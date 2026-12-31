#!/bin/sh
set -eu

# Filled from the selected release before installation; placeholders are for dry-run.
PYTHON_VERSION="<release-python>"
MIN_UV_VERSION="<release-uv-minimum>"
CLAUDE_INSTALL_URL="https://claude.ai/install.sh"
CODEX_INSTALL_URL="https://chatgpt.com/codex/install.sh"
PI_INSTALL_URL="https://pi.dev/install.sh"
OPENCODE_INSTALL_URL="https://opencode.ai/v2/install"
HERMES_INSTALL_URL="https://hermes-agent.nousresearch.com/install.sh"
MIN_DSH_VERSION="0.2.0-rc.2"
DSH_PACKAGE="@deepseek-ai/dsh@latest"
GROK_INSTALL_URL="https://x.ai/cli/install.sh"
MUSE_INSTALL_URL="https://dev.meta.ai/install.sh"
AGY_INSTALL_URL="https://antigravity.google/cli/install.sh"
MIN_AGY_VERSION="1.5.9"
RTK_VERSION="1.2.1"
HEADROOM_PACKAGE="headroom-ai[mcp]==0.46.0"
RTK_RELEASE_BASE_URL="https://github.com/rtk-ai/rtk/releases/download/v$RTK_VERSION"
UV_INSTALL_URL="https://astral.sh/uv/install.sh"
CUA_INSTALL_URL="https://cua.ai/driver/install.sh"
MODELGLOT_REPOSITORY="https://github.com/amedeo82/ModelGlot"
MODELGLOT_RAW_BASE="https://raw.githubusercontent.com/amedeo82/ModelGlot"
MODELGLOT_GIT_BASE="$MODELGLOT_REPOSITORY.git"
MODELGLOT_MINIMUM_RELEASE="7.0.0"
MODELGLOT_COMMANDS="modelglot-desktop modelglot-server modelglot-claude modelglot-codex modelglot-pi modelglot-opencode modelglot-cline modelglot-hermes modelglot-dsh modelglot-grok modelglot-muse modelglot-aider modelglot-agy modelglot-doctor modelglot-optimizers modelglot-cleanup modelglot-update"
UI_WORDMARK_1="█   █  ███  ████  █████ █      ████ █      ███  █████"
UI_WORDMARK_2="██ ██ █   █ █   █ █     █     █     █     █   █   █  "
UI_WORDMARK_3="█ █ █ █   █ █   █ ████  █     █ ███ █     █   █   █  "
UI_WORDMARK_4="█   █ █   █ █   █ █     █     █   █ █     █   █   █  "
UI_WORDMARK_5="█   █  ███  ████  █████ █████  ███  █████  ███    █  "
UI_WORDMARK_COMPACT_1="█   █  ███      █  ███   █     ████  █     ███  █████"
UI_WORDMARK_COMPACT_2="██ ██ █   █  ██ █ █   █  █    █   █  █    █   █  █    "
UI_WORDMARK_COMPACT_3="█   █  ███   ████  ████  ███   ███   ███   ███   ███ "
UI_WORDMARK_ASCII_1=" __  __           ___     _____   _        ___    _               _____"
UI_WORDMARK_ASCII_2="|  \\/  |   ___   |   \\   | ____| | |      / __|  | |       ___   |_   _|"
UI_WORDMARK_ASCII_3="| |\\/| |  / _ \\  | |) |  |  _|   | |     | /  |  | |      / _ \\    | |"
UI_WORDMARK_ASCII_4="| |  | | | (_) | |    \\  | |___  | |___  | \\__|  | |___  | (_) |   | |"
UI_WORDMARK_ASCII_5="|_|  |_|  \\___/  |___/   |____|  |____|   \\___|  |____|   \\___/    |_|"
UI_LOCKUP_LINE="⦿ MODELGLOT · local control plane"
UI_SUBTITLE="Open-source local control plane for coding agents and AI clients."
UI_TAGLINE="Four API protocols · 61 providers · resilient routing · browser sessions · messaging"
UI_METADATA_1="AGPL-3.0"
UI_METADATA_2="Python 3.14"
UI_METADATA_3="12 harnesses"
UI_URL="https://github.com/amedeo82/ModelGlot"
WIZARD_AGENT_LIST="claude|Claude Code CLI|modelglot-claude||;codex|Codex CLI|modelglot-codex||;pi|Pi CLI|modelglot-pi||;opencode|OpenCode CLI|modelglot-opencode||;cline|Cline CLI|modelglot-cline|richiede npm|richiede npm;hermes|Hermes Agent CLI|modelglot-hermes||;dsh|DeepSeek Harness CLI|modelglot-dsh|richiede Node >= 22.19|Node >= 22.19;grok|Grok Build TUI|modelglot-grok||;muse|Muse Code CLI|modelglot-muse|solo macOS/Linux/WSL|macOS/Linux;aider|Aider|modelglot-aider||;agy|Antigravity CLI|modelglot-agy|richiede CLI >= 1.5.9|CLI >= 1.5.9"

dry_run=0
update_only=0
wizard_mode=0
modelglot_only=0
voice_local=0
modelglot_install_version=${MODELGLOT_INSTALL_VERSION:-}
if [ -n "$modelglot_install_version" ] && [ -z "${MODELGLOT_INSTALL_REF+x}" ]; then
    modelglot_install_ref=""
else
    modelglot_install_ref=${MODELGLOT_INSTALL_REF-}
fi
install_claude=1
install_codex=1
install_pi=1
install_opencode=1
install_cline=0
install_hermes=1
install_dsh=1
install_grok=1
install_muse=1
install_aider=1
install_agy=1
enable_rtk_headroom=0
enable_cua_driver=0
torch_backend=""
temporary_file=""
temporary_binary=""
tool_bin=""
pi_available=0
rtk_path=""
headroom_path=""
cua_path=""
rtk_ownership=external
headroom_ownership=external
cua_ownership=external
install_log=""
install_log_warning=0
install_report_started=0
install_report=""
pending_steps=""
current_install_step=""
install_step_outcome=Completed
install_stage_number=0
install_stage_count=0
install_cancelled=0
modelglot_verified=0
desktop_ready=0
installer_path=$0
# With a piped installer, $0 names the shell, which may be an existing binary.
case "${installer_path##*/}" in
    sh|-sh|bash|-bash|dash|ksh|zsh) installer_path="" ;;
esac

show_usage() {
    cat <<'USAGE'
Usage: install.sh [options]

Installs or updates ModelGlot and lets you choose which coding agents to install or verify.

Options:
  --ref REF                Install from a Git branch or tag in this fork's repository.
  --voice-local            Install local Whisper voice transcription support.
  --torch-backend VALUE    Use a uv PyTorch backend, such as cu130. Requires local voice.
  --rtk-headroom           Install and configure RTK + Headroom token optimization.
  --cua-driver             Install the recommended Cua Driver computer use component.
  --update                 Skip when ModelGlot is already this release or newer.
  --dry-run                Print commands without running them.
  --wizard                 Use the guided multi-select panel for coding agents.
  --help                   Show this help text.
USAGE
}

fail() {
    write_install_log "error: $*"
    printf 'error: %s\n' "$*" >&2
    exit 1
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

ui_terminal_width() {
    if [ -n "${COLUMNS:-}" ]; then
        printf '%s' "$COLUMNS"
        return 0
    fi
    width=$(tput cols 2>/dev/null || true)
    case "$width" in
        ''|*[!0-9]*) width=80 ;;
    esac
    printf '%s' "$width"
}

ui_supports_block_glyphs() {
    case "${LC_ALL:-${LC_CTYPE:-${LANG:-}}}" in
        *UTF-8*|*utf8*|*UTF8*) return 0 ;;
    esac
    return 1
}

ui_banner_variant() {
    width=$1
    if [ "$width" -lt 40 ]; then
        printf 'lockup'
        return 0
    fi
    if ! ui_supports_block_glyphs; then
        printf 'ascii'
        return 0
    fi
    if [ "$width" -lt 70 ]; then
        printf 'compact'
        return 0
    fi
    printf 'wordmark'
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
    ui_paint dim "──────────────────────────────────────────────────────"
}

ui_metadata_line() {
    version_label=$1
    if ui_supports_color; then
        dim=$(ui_tone_color dim)
        accent=$(ui_tone_color accent)
        printf '%s──\033[0m %s%s\033[0m %s·\033[0m %s%s\033[0m %s·\033[0m %s%s\033[0m %s·\033[0m %s%s\033[0m\n' \
            "$dim" \
            "$accent" "$UI_METADATA_1" \
            "$dim" \
            "$accent" "$UI_METADATA_2" \
            "$dim" \
            "$accent" "$UI_METADATA_3" \
            "$dim" \
            "$accent" "$version_label"
    else
        printf '── %s · %s · %s · %s\n' \
            "$UI_METADATA_1" "$UI_METADATA_2" "$UI_METADATA_3" "$version_label"
    fi
}

ui_version_label() {
    if [ -n "$modelglot_install_version" ]; then
        printf 'v%s' "$modelglot_install_version"
    else
        printf 'local preview'
    fi
}

ui_banner_art() {
    variant=$1
    case "$variant" in
        lockup)
            ui_paint accent "$UI_LOCKUP_LINE"
            return 0
            ;;
        ascii)
            ui_paint accent "$UI_WORDMARK_ASCII_1"
            ui_paint accent "$UI_WORDMARK_ASCII_2"
            ui_paint violet "$UI_WORDMARK_ASCII_3"
            ui_paint violet "$UI_WORDMARK_ASCII_4"
            ui_paint violet "$UI_WORDMARK_ASCII_5"
            return 0
            ;;
        compact)
            ui_paint accent "$UI_WORDMARK_COMPACT_1"
            ui_paint blue "$UI_WORDMARK_COMPACT_2"
            ui_paint violet "$UI_WORDMARK_COMPACT_3"
            return 0
            ;;
    esac
    if ui_supports_color && ui_supports_truecolor; then
        printf '\033[38;2;34;211;238m%s\033[0m\n' "$UI_WORDMARK_1"
        printf '\033[38;2;56;182;242m%s\033[0m\n' "$UI_WORDMARK_2"
        printf '\033[38;2;106;157;245m%s\033[0m\n' "$UI_WORDMARK_3"
        printf '\033[38;2;139;92;246m%s\033[0m\n' "$UI_WORDMARK_4"
        printf '\033[38;2;124;77;237m%s\033[0m\n' "$UI_WORDMARK_5"
    elif ui_supports_color; then
        printf '\033[36m%s\033[0m\n' "$UI_WORDMARK_1"
        printf '\033[36m%s\033[0m\n' "$UI_WORDMARK_2"
        printf '\033[36m%s\033[0m\n' "$UI_WORDMARK_3"
        printf '\033[35m%s\033[0m\n' "$UI_WORDMARK_4"
        printf '\033[35m%s\033[0m\n' "$UI_WORDMARK_5"
    else
        printf '%s\n%s\n%s\n%s\n%s\n' "$UI_WORDMARK_1" "$UI_WORDMARK_2" "$UI_WORDMARK_3" "$UI_WORDMARK_4" "$UI_WORDMARK_5"
    fi
}

ui_banner() {
    ui_banner_art "$(ui_banner_variant "$(ui_terminal_width)")"
    printf '\n'
    ui_paint white "$UI_SUBTITLE"
    ui_paint dim "$UI_TAGLINE"
    printf '\n'
    ui_metadata_line "$(ui_version_label)"
    ui_paint dim "$UI_URL"
    printf '\n'
    if [ "$dry_run" -eq 1 ]; then
        ui_paint warn "Dry run: no installation, download or system change will happen."
        printf '\n'
    fi
}

write_install_log() {
    [ -n "$install_log" ] || return 0
    if { printf '%s %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*" >>"$install_log"; } 2>/dev/null; then
        return 0
    fi
    install_log=""
    if [ "$install_log_warning" -eq 0 ]; then
        install_log_warning=1
        printf 'warning: Could not write the installer log. Installation will continue.\n' >&2
    fi
}

initialize_install_log() {
    [ "$dry_run" -eq 0 ] || return 0
    log_timestamp=$(date '+%Y%m%d-%H%M%S' 2>/dev/null) || log_timestamp=unknown
    install_log="${HOME:-}/.modelglot/logs/install-$log_timestamp-$$.log"
    if [ -n "${HOME:-}" ] && (umask 077; mkdir -p "$HOME/.modelglot/logs" && set -C && : >"$install_log") 2>/dev/null; then
        write_install_log "Starting ModelGlot installer"
    else
        install_log=""
        install_log_warning=1
        printf 'warning: Could not create the installer log. Installation will continue.\n' >&2
    fi
}

complete_install_step() {
    [ -n "$current_install_step" ] || return 0
    install_step_result="${1:-$install_step_outcome}: $current_install_step"
    install_report="${install_report}${install_step_result}
"
    write_install_log "$install_step_result"
    current_install_step=""
}

start_install_step() {
    if [ "$dry_run" -eq 1 ]; then step "${2:-$1}"; return 0; fi
    [ "$install_report_started" -eq 1 ] || return 0
    complete_install_step
    current_install_step=$1
    install_step_outcome=Completed
    install_newline='
'
    case "$pending_steps" in
        "$1") pending_steps="" ;;
        "$1$install_newline"*) pending_steps=${pending_steps#*'
'} ;;
    esac
    write_install_log "Starting: $1"
    if [ "$install_stage_count" -gt 0 ]; then
        install_stage_number=$((install_stage_number + 1))
        if ui_supports_color; then
            printf '\n[%s/%s] \033[36m%s\033[0m\n' "$install_stage_number" "$install_stage_count" "${2:-$1}"
        else
            printf '\n[%s/%s] %s\n' "$install_stage_number" "$install_stage_count" "${2:-$1}"
        fi
    fi
}

print_installer_retry() {
    printf 'Retry: '
    if [ -f "$installer_path" ]; then
        if [ -n "$modelglot_install_version" ]; then
            printf 'MODELGLOT_INSTALL_VERSION='
            shell_quote "$modelglot_install_version"
            printf ' '
        fi
        printf 'sh '
        shell_quote "$installer_path"
    else
        installer_source_ref=main
        if [ -n "$modelglot_install_ref" ]; then
            installer_source_ref=$modelglot_install_ref
        elif [ -n "$modelglot_install_version" ]; then
            installer_source_ref="v$modelglot_install_version"
        fi
        printf "curl -fsSL '%s/%s/scripts/install.sh' | " "$MODELGLOT_RAW_BASE" "$installer_source_ref"
        if [ -n "$modelglot_install_version" ]; then
            printf 'MODELGLOT_INSTALL_VERSION='
            shell_quote "$modelglot_install_version"
            printf ' '
        fi
        printf 'sh -s --'
    fi
    if [ -n "$modelglot_install_ref" ]; then
        printf ' --ref '
        shell_quote "$modelglot_install_ref"
    fi
    [ "$voice_local" -eq 0 ] || printf ' --voice-local'
    if [ -n "$torch_backend" ]; then
        printf ' --torch-backend '
        shell_quote "$torch_backend"
    fi
    [ "$enable_rtk_headroom" -eq 0 ] || printf ' --rtk-headroom'
    [ "$enable_cua_driver" -eq 0 ] || printf ' --cua-driver'
    printf '\n'
}

finish_install() {
    install_exit_code=$1
    trap - EXIT
    set +e
    if [ "$install_report_started" -eq 1 ]; then
        if [ "$install_cancelled" -eq 1 ]; then
            complete_install_step Cancelled
        elif [ "$install_exit_code" -ne 0 ]; then
            complete_install_step Failed
        else
            complete_install_step
        fi
        if [ "$install_exit_code" -ne 0 ]; then
            if [ "$install_cancelled" -eq 1 ]; then
                printf '\nInstallation cancelled.\n'
            else
                printf '\nInstallation did not finish.\n'
            fi
            printf '%s' "$install_report"
            if [ -n "$pending_steps" ]; then
                printf '%s\n' "$pending_steps" | while IFS= read -r pending; do
                    printf 'Not attempted: %s\n' "$pending"
                done
            fi
            printf 'Completed changes have been kept. Rerun the installer to try again.\n'
            print_installer_retry
            if [ "$install_cancelled" -eq 0 ]; then
                printf 'For help, include the terminal error and the installer log.\n'
            fi
        fi
        [ -z "$install_log" ] || printf 'Installer log: %s\n' "$install_log"
        if [ "$modelglot_verified" -eq 1 ]; then show_installer_next_steps; fi
    fi
    cleanup
    exit "$install_exit_code"
}

installer_is_interactive() {
    [ -t 1 ] && ( : </dev/tty ) 2>/dev/null
}

prompt_yes_no() {
    question=$1
    default_answer=${2:-no}
    case "$default_answer" in
        yes) prompt='[Y/n]' ;;
        no) prompt='[y/N]' ;;
        *) fail "Unsupported prompt default: $default_answer" ;;
    esac

    while :; do
        if ui_supports_color; then
            printf '%s%s%s %s%s%s ' \
                "$(ui_tone_color accent)" "$question" "$(ui_tone_color dim)" \
                "$(ui_tone_color accent)" "$prompt" "$(ui_tone_color dim)" >&4
        else
            printf '%s %s ' "$question" "$prompt" >&4
        fi
        if ! IFS= read -r answer <&3; then
            fail "Could not read the installer selection."
        fi
        case "$answer" in
            '')
                if [ "$default_answer" = "yes" ]; then
                    return 0
                fi
                return 1
                ;;
            [Yy]|[Yy][Ee][Ss]) return 0 ;;
            [Nn]|[Nn][Oo]) return 1 ;;
            *) printf 'Please answer Y or N.\n' >&4 ;;
        esac
    done
}

find_installed_coding_agent() (
    # Lookup may prepare search paths, but must not change the installer's state.
    case "$1" in
        pi|cline|dsh)
            add_npm_bin_directories
            ;;
        aider)
            if ! command -v aider >/dev/null 2>&1; then
                if [ -n "${UV_TOOL_BIN_DIR:-}" ]; then
                    add_path_entry "$UV_TOOL_BIN_DIR"
                elif [ -n "${XDG_BIN_HOME:-}" ]; then
                    add_path_entry "$XDG_BIN_HOME"
                elif [ -n "${XDG_DATA_HOME:-}" ]; then
                    add_path_entry "$XDG_DATA_HOME/../bin"
                elif [ -n "${HOME:-}" ]; then
                    add_path_entry "$HOME/.local/bin"
                fi
            fi
            ;;
    esac

    if [ "$1" = opencode ] && [ -n "$original_opencode_path" ]; then
        printf '%s\n' "$original_opencode_path"
        return 0
    fi
    command_path=$(command -v "$1" 2>/dev/null) || return 1
    if [ "$1" = pi ] && [ "$dry_run" -eq 0 ]; then
        pi_command_is_compatible || return 1
    fi
    printf '%s\n' "$command_path"
)

select_coding_agent() {
    if find_installed_coding_agent "$1" >/dev/null; then
        ui_paint dim "$2 already installed; will verify." >&4
        return 0
    fi
    prompt_yes_no "Install $2 for $3?"
}

wizard_agent_is_installed() {
    find_installed_coding_agent "$1" >/dev/null 2>&1
}

ui_write() {
    # $1: tone, $2: text without a trailing newline
    if ui_supports_color; then
        printf '%s%s\033[0m' "$(ui_tone_color "$1")" "$2"
    else
        printf '%s' "$2"
    fi
}

wizard_panel_rule() {
    # Structural rules stay ASCII so every terminal font keeps the columns aligned.
    wizard_rule=""
    wizard_index=0
    while [ "$wizard_index" -lt "$1" ]; do
        wizard_rule="${wizard_rule}-"
        wizard_index=$((wizard_index + 1))
    done
    ui_write accent "$wizard_rule" >&4
    printf '\n' >&4
}

wizard_select_coding_agents() {
    agent_count=0
    wizard_agents=""
    wizard_installed_ids=""
    if [ "$(ui_terminal_width)" -ge 56 ]; then
        wizard_status_width=24
        wizard_requirement_field=4
    else
        wizard_status_width=14
        wizard_requirement_field=5
    fi
    wizard_panel_width=$((2 + 2 + 22 + 1 + wizard_status_width))
    while IFS='|' read -r agent_id agent_label agent_command agent_requirement agent_requirement_short; do
        [ -n "$agent_id" ] || continue
        agent_count=$((agent_count + 1))
        if wizard_agent_is_installed "$agent_id"; then
            wizard_status="gia installato"
            wizard_tone="ok"
            wizard_installed_ids="$wizard_installed_ids $agent_id"
        elif [ -n "$agent_requirement" ]; then
            if [ "$wizard_requirement_field" = "4" ]; then
                wizard_status="$agent_requirement"
            else
                wizard_status="$agent_requirement_short"
            fi
            wizard_tone="warn"
        else
            wizard_status="verra installato"
            wizard_tone="dim"
        fi
        wizard_agents="$wizard_agents$agent_count|$agent_id|$agent_label|$agent_command|$wizard_status|$wizard_tone
"
    done <<EOF
$(printf '%s' "$WIZARD_AGENT_LIST" | tr ';' '\n')
EOF

    while :; do
        printf '\n' >&4
        ui_write white "Quali agenti vuoi usare con ModelGlot?" >&4
        printf '\n' >&4
        ui_write dim "digita i numeri separati da spazio, poi Invio" >&4
        printf '\n' >&4
        ui_write dim "Invio senza numeri = solo ModelGlot (nessun coding agent)" >&4
        printf '\n' >&4
        wizard_panel_rule "$wizard_panel_width"
        wizard_row=$(printf '%s' "$wizard_agents")
        while IFS='|' read -r row_number row_id row_label row_command row_status row_tone; do
            [ -n "$row_number" ] || continue
            wizard_row_prefix=$(printf '%2s  %-22s ' "$row_number" "$row_label")
            wizard_row_text=$(printf '%-*s' "$wizard_status_width" "$row_status")
            ui_write white "$wizard_row_prefix" >&4
            ui_write "$row_tone" "$wizard_row_text" >&4
            printf '\n' >&4
        done <<EOF
$wizard_row
EOF
        wizard_panel_rule "$wizard_panel_width"
        printf '\n' >&4

        if ui_supports_color; then
            printf '%sselezione:%s ' "$(ui_tone_color accent)" "$(ui_tone_color dim)" >&4
        else
            printf 'selezione: ' >&4
        fi
        if ! IFS= read -r wizard_answer <&3; then
            fail "Could not read the installer selection."
        fi

        wizard_selection=""
        wizard_invalid=""
        wizard_all=0
        wizard_tokens=$(printf '%s' "$wizard_answer" | tr ',' ' ' | tr ';' ' ' | tr -d '\r')
        for wizard_token in $wizard_tokens; do
            case "$wizard_token" in
                '')
                    ;;
                [Aa]|[Aa][Ll][Ll])
                    wizard_all=1
                    ;;
                *[!0-9]*)
                    wizard_invalid="$wizard_token"
                    ;;
                *)
                    if [ "$wizard_token" -lt 1 ] || [ "$wizard_token" -gt "$agent_count" ]; then
                        wizard_invalid="$wizard_token"
                    fi
                    ;;
            esac
        done
        if [ -n "$wizard_invalid" ]; then
            ui_paint warn "Selezione non valida: $wizard_invalid. Usa numeri da 1 a $agent_count." >&4
            continue
        fi
        if [ "$wizard_all" -eq 1 ]; then
            wizard_selection=$(printf '%s' "$wizard_agents" | awk -F'|' '{ print $2 "|" $4 }')
        else
            wizard_selection=""
            for wizard_token in $wizard_tokens; do
                [ -n "$wizard_token" ] || continue
                wizard_selection="$wizard_selection$(printf '%s' "$wizard_agents" | awk -F'|' -v n="$wizard_token" '$1 == n { print $2 "|" $4 }')
"
            done
        fi
        for wizard_id in $wizard_installed_ids; do
            [ -n "$wizard_id" ] || continue
            wizard_command=$(printf '%s' "$wizard_agents" | awk -F'|' -v id="$wizard_id" '$2 == id { print $4 }')
            wizard_selection="$wizard_selection$wizard_id|$wizard_command
"
        done

        wizard_chosen=""
        while IFS='|' read -r chosen_id chosen_command; do
            [ -n "$chosen_id" ] || continue
            case " $wizard_chosen " in
                *" $chosen_id "*) ;;
                *) wizard_chosen="$wizard_chosen $chosen_id" ;;
            esac
        done <<EOF
$wizard_selection
EOF

        if [ -z "$wizard_chosen" ]; then
            modelglot_only=1
            ui_paint dim "Nessun coding agent selezionato: installerai solo ModelGlot." >&4
            printf '\n' >&4
        fi

        install_claude=0
        install_codex=0
        install_pi=0
        install_opencode=0
        install_cline=0
        install_hermes=0
        install_dsh=0
        install_grok=0
        install_muse=0
        install_aider=0
        install_agy=0
        for wizard_id in $wizard_chosen; do
            case "$wizard_id" in
                claude) install_claude=1 ;;
                codex) install_codex=1 ;;
                pi) install_pi=1 ;;
                opencode) install_opencode=1 ;;
                cline) install_cline=1 ;;
                hermes) install_hermes=1 ;;
                dsh) install_dsh=1 ;;
                grok) install_grok=1 ;;
                muse) install_muse=1 ;;
                aider) install_aider=1 ;;
                agy) install_agy=1 ;;
            esac
        done
        break
    done
}

choose_coding_agents() {
    selection_input=$1
    selection_output=$2
    exec 3<"$selection_input"
    exec 4>"$selection_output"

    while :; do
        if [ "$wizard_mode" -eq 1 ]; then
            wizard_select_coding_agents
            break
        fi
        if select_coding_agent claude "Claude Code CLI" modelglot-claude; then
            install_claude=1
        else
            install_claude=0
        fi
        if select_coding_agent codex "Codex CLI" modelglot-codex; then
            install_codex=1
        else
            install_codex=0
        fi
        if select_coding_agent pi "Pi CLI" modelglot-pi; then
            install_pi=1
        else
            install_pi=0
        fi
        if select_coding_agent opencode "OpenCode CLI" modelglot-opencode; then
            install_opencode=1
        else
            install_opencode=0
        fi

        if select_coding_agent cline "Cline CLI" modelglot-cline; then
            install_cline=1
        else
            install_cline=0
        fi

        if select_coding_agent hermes "Hermes Agent CLI" modelglot-hermes; then
            install_hermes=1
        else
            install_hermes=0
        fi

        if select_coding_agent dsh "DeepSeek Harness CLI" modelglot-dsh; then
            install_dsh=1
        else
            install_dsh=0
        fi

        if select_coding_agent grok "Grok Build TUI" modelglot-grok; then
            install_grok=1
        else
            install_grok=0
        fi

        if select_coding_agent muse "Muse Code CLI" modelglot-muse; then
            install_muse=1
        else
            install_muse=0
        fi

        if select_coding_agent aider Aider modelglot-aider; then
            install_aider=1
        else
            install_aider=0
        fi

        if select_coding_agent agy "Antigravity CLI" modelglot-agy; then
            install_agy=1
        else
            install_agy=0
        fi

        if [ "$install_claude" -eq 1 ] || [ "$install_codex" -eq 1 ] || [ "$install_pi" -eq 1 ] || [ "$install_opencode" -eq 1 ] || [ "$install_cline" -eq 1 ] || [ "$install_hermes" -eq 1 ] || [ "$install_dsh" -eq 1 ] || [ "$install_grok" -eq 1 ] || [ "$install_muse" -eq 1 ] || [ "$install_aider" -eq 1 ] || [ "$install_agy" -eq 1 ]; then
            break
        fi
        printf 'Select at least one coding agent.\n\n' >&4
    done

    if [ "$enable_rtk_headroom" -eq 0 ]; then
        if prompt_yes_no "Enable RTK + Headroom token optimization? (recommended)" no; then
            enable_rtk_headroom=1
        fi
    fi

    if [ "$enable_cua_driver" -eq 0 ]; then
        if prompt_yes_no "Install recommended Cua Driver computer use? (recommended)" yes; then
            enable_cua_driver=1
        fi
    fi

    exec 3<&-
    exec 4>&-
}

step() {
    if ui_supports_color; then
        printf '\n%s==> %s\033[0m\n' "$(ui_tone_color accent)" "$1"
    else
        printf '\n==> %s\n' "$1"
    fi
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

    run_started=$(date +%s)
    write_install_log "$(print_command "$@")"
    if "$@"; then
        write_install_log "Exit code 0 after $(($(date +%s) - run_started))s: $1"
        return 0
    else
        status=$?
    fi

    fail "Command failed with exit code $status: $1"
}

record_install_component() {
    component_id=$1
    component_ownership=$2
    component_method=$3
    component_kind=$4
    component_target=$5
    if [ -z "${HOME:-}" ]; then
        fail "HOME is required to record the ModelGlot install manifest."
    fi
    manifest_file="$HOME/.modelglot/install-manifest.txt"
    if [ "$dry_run" -eq 1 ]; then
        printf '+ record install manifest: %s	%s	%s	%s	%s\n' \
            "$component_id" "$component_ownership" "$component_method" \
            "$component_kind" "$component_target"
        return 0
    fi
    if [ ! -d "$HOME/.modelglot" ]; then
        run mkdir -p "$HOME/.modelglot"
        run chmod 700 "$HOME/.modelglot"
    fi
    if [ ! -f "$manifest_file" ]; then
        printf '# modelglot install manifest v1\n' >> "$manifest_file"
    fi
    printf '%s	%s	%s	%s	%s\n' \
        "$component_id" "$component_ownership" "$component_method" \
        "$component_kind" "$component_target" >> "$manifest_file"
}

record_installed_command_component() {
    component_id=$1
    component_method=$2
    component_command=$3
    component_display_name=$4
    if [ "$dry_run" -eq 1 ]; then
        record_install_component "$component_id" modelglot-managed "$component_method" \
            delete-path "<path-to-$component_command>"
        return 0
    fi
    component_command_path=$(command -v "$component_command" 2>/dev/null || true)
    [ -n "$component_command_path" ] ||
        fail "$component_display_name is not available on PATH after installation."
    record_install_component "$component_id" modelglot-managed "$component_method" \
        delete-path "$component_command_path"
}

record_uv_component() {
    uv_component_ownership=$1
    if [ "$uv_component_ownership" = external ]; then
        record_install_component uv external standalone-installer - -
        return 0
    fi
    uv_component_bin=$(uv_install_bin_directory) ||
        fail "Could not determine the uv install bin directory."
    record_install_component uv modelglot-managed standalone-installer delete-path "$uv_component_bin/uv"
    record_install_component uv modelglot-managed standalone-installer delete-path "$uv_component_bin/uvx"
    record_install_component uv modelglot-managed standalone-installer delete-path "$uv_component_bin/env"
    record_install_component uv modelglot-managed standalone-installer delete-path "$uv_component_bin/env.fish"
    uv_component_receipt=""
    if [ -n "${XDG_DATA_HOME:-}" ] && [ -f "$XDG_DATA_HOME/uv/uv-receipt.json" ]; then
        uv_component_receipt="$XDG_DATA_HOME/uv/uv-receipt.json"
    elif [ -n "${HOME:-}" ] && [ -f "$HOME/.local/share/uv/uv-receipt.json" ]; then
        uv_component_receipt="$HOME/.local/share/uv/uv-receipt.json"
    fi
    [ -z "$uv_component_receipt" ] ||
        record_install_component uv modelglot-managed standalone-installer delete-path "$uv_component_receipt"
}

cleanup() {
    if [ -n "$temporary_file" ] && [ -e "$temporary_file" ]; then
        rm -f "$temporary_file"
    fi
    if [ -n "$temporary_binary" ] && [ -e "$temporary_binary" ]; then
        rm -f "$temporary_binary"
    fi
}

trap 'finish_install "$?"' EXIT
trap 'install_cancelled=1; exit 130' INT
trap 'install_cancelled=1; exit 143' HUP TERM

add_path_entry() {
    [ -n "$1" ] || return 0
    case ":$PATH:" in
        *":$1:"*) ;;
        *) PATH="$1:$PATH" ;;
    esac
}

prioritize_path_entry() {
    [ -n "$1" ] || return 0
    PATH="$1:$PATH"
    export PATH
    hash -r 2>/dev/null || true
}

add_known_bin_directories() {
    if [ -n "${XDG_BIN_HOME:-}" ]; then
        add_path_entry "$XDG_BIN_HOME"
    fi

    if [ -n "${HOME:-}" ]; then
        add_path_entry "$HOME/.local/bin"
        add_path_entry "$HOME/.cargo/bin"
        add_path_entry "$HOME/.opencode/bin"
        add_path_entry "${XDG_DATA_HOME:-$HOME/.local/share}/pi-node/current/bin"
    fi

    if [ -n "${GROK_BIN_DIR:-}" ]; then
        add_path_entry "$GROK_BIN_DIR"
    elif [ -n "${HOME:-}" ]; then
        add_path_entry "$HOME/.grok/bin"
    fi

    export PATH
    hash -r 2>/dev/null || true
}

add_uv_tool_bin_directory() {
    print_command uv tool dir --bin
    if tool_bin=$(uv tool dir --bin); then
        :
    else
        status=$?
        fail "Could not determine the uv tool bin directory (exit code $status)."
    fi
    [ -n "$tool_bin" ] || fail "uv returned an empty tool bin directory."

    add_path_entry "$tool_bin"
    export PATH
    hash -r 2>/dev/null || true
}

add_npm_bin_directories() {
    [ "$dry_run" -eq 0 ] || return 0
    add_known_bin_directories
    if command -v npm >/dev/null 2>&1; then
        pi_npm_prefix=$(npm prefix -g 2>/dev/null || npm config get prefix 2>/dev/null || true)
        if [ -n "$pi_npm_prefix" ]; then
            add_path_entry "$pi_npm_prefix/bin"
            export PATH
            hash -r 2>/dev/null || true
        fi
    fi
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

assert_no_modelglot_processes_running() {
    running=""
    for command_name in $MODELGLOT_COMMANDS; do
        process_ids=$(modelglot_process_ids "$command_name")
        [ -n "$process_ids" ] || continue

        for process_id in $process_ids; do
            process="$command_name (PID $process_id)"
            if [ -n "$running" ]; then
                running="$running, $process"
            else
                running=$process
            fi
        done
    done

    if [ -n "$running" ]; then
        fail "ModelGlot is still running ($running). Stop those processes, then rerun the installer."
    fi
}

require_command() {
    if [ "$dry_run" -eq 0 ] && ! command -v "$1" >/dev/null 2>&1; then
        fail "$1 is required. Install it first, then rerun this installer."
    fi
}

download_and_run() {
    url=$1
    interpreter=$2
    label=$3
    shift 3
    non_interactive=0
    if [ "$#" -gt 0 ]; then
        non_interactive=$1
        shift
    fi

    if [ "$dry_run" -eq 1 ]; then
        print_command curl -fsSL "$url" -o "<temporary-script>"
        if [ "$non_interactive" -eq 1 ]; then
            printf '+ CODEX_NON_INTERACTIVE=1 '
            quote_arg "$interpreter"
            printf ' <temporary-script>'
            for arg in "$@"; do
                printf ' '
                quote_arg "$arg"
            done
            printf '\n'
        else
            print_command "$interpreter" "<temporary-script>" "$@"
        fi
        return 0
    fi

    temporary_file=$(mktemp "${TMPDIR:-/tmp}/modelglot-install.XXXXXX") || fail "Unable to create a temporary file for $label."
    print_command curl -fsSL "$url" -o "$temporary_file"
    if curl -fsSL "$url" -o "$temporary_file"; then
        :
    else
        status=$?
        fail "Could not download the $label installer (curl exit code $status)."
    fi

    if [ ! -s "$temporary_file" ]; then
        fail "The downloaded $label installer was empty."
    fi

    installer_started=$(date +%s)
    write_install_log "$(print_command "$interpreter" "$temporary_file" "$@")"
    if [ "$non_interactive" -eq 1 ]; then
        printf '+ CODEX_NON_INTERACTIVE=1 '
        quote_arg "$interpreter"
        printf ' '
        quote_arg "$temporary_file"
        for arg in "$@"; do
            printf ' '
            quote_arg "$arg"
        done
        printf '\n'
        if CODEX_NON_INTERACTIVE=1 "$interpreter" "$temporary_file" "$@"; then
            :
        else
            status=$?
            fail "$label installation failed with exit code $status."
        fi
    else
        print_command "$interpreter" "$temporary_file" "$@"
        if "$interpreter" "$temporary_file" "$@"; then
            :
        else
            status=$?
            fail "$label installation failed with exit code $status."
        fi
    fi

    write_install_log "$label installer completed after $(($(date +%s) - installer_started))s"
    rm -f "$temporary_file"
    temporary_file=""
}

verify_command() {
    command_name=$1
    display_name=$2

    if [ "$dry_run" -eq 1 ]; then
        print_command "$command_name" --version
        return 0
    fi

    command_path=$(command -v "$command_name" 2>/dev/null) || fail "$display_name was installed, but '$command_name' is not available on PATH."
    run "$command_path" --version
}

pi_command_is_compatible() {
    pi_command_path=$(command -v pi 2>/dev/null) || return 1
    pi_help=$("$pi_command_path" --help 2>/dev/null) || return 1
    case "$pi_help" in
        *--extension*) ;;
        *) return 1 ;;
    esac
    case "$pi_help" in
        *--models*) return 0 ;;
        *) return 1 ;;
    esac
}

verify_pi_command() {
    if [ "$dry_run" -eq 1 ]; then
        printf '+ pi --help (verify --extension and --models support)\n'
        print_command pi --version
        return 0
    fi

    pi_command_path=$(command -v pi 2>/dev/null) || fail "Pi was installed, but 'pi' is not available on PATH."
    pi_command_is_compatible || fail "The 'pi' command at $pi_command_path is not a compatible Pi Coding Agent."
    run "$pi_command_path" --version
}

verify_rtk_command() {
    if [ "$dry_run" -eq 1 ]; then
        print_command env RTK_TELEMETRY_DISABLED=1 rtk --version
        print_command env RTK_TELEMETRY_DISABLED=1 rtk gain
        return 0
    fi

    rtk_path=$(command -v rtk 2>/dev/null) || fail "RTK was installed, but 'rtk' is not available on PATH."
    print_command env RTK_TELEMETRY_DISABLED=1 "$rtk_path" --version
    if ! RTK_TELEMETRY_DISABLED=1 "$rtk_path" --version; then
        fail "The 'rtk' command at $rtk_path is not a compatible Rust Token Killer installation. Remove the conflicting command from PATH, then rerun the installer."
    fi

    print_command env RTK_TELEMETRY_DISABLED=1 "$rtk_path" gain
    if ! RTK_TELEMETRY_DISABLED=1 "$rtk_path" gain; then
        fail "The 'rtk' command at $rtk_path is not a compatible Rust Token Killer installation. Remove the conflicting command from PATH, then rerun the installer."
    fi
}

select_rtk_release() {
    rtk_platform=$(uname -s)
    rtk_architecture=$(uname -m)
    case "$rtk_platform:$rtk_architecture" in
        Linux:x86_64|Linux:amd64)
            rtk_asset_name="rtk-x86_64-unknown-linux-musl.tar.gz"
            rtk_asset_sha256="75f64525711be935657a6b228d929c24bd9d1ab7d640ea374a8b913e5b5bac05"
            ;;
        Linux:aarch64|Linux:arm64)
            rtk_asset_name="rtk-aarch64-unknown-linux-gnu.tar.gz"
            rtk_asset_sha256="5fd75151feeae2b81b1844fca9889610cc77408361653ef3f95d4b9d3e278f4f"
            ;;
        Darwin:x86_64|Darwin:amd64)
            rtk_asset_name="rtk-x86_64-apple-darwin.tar.gz"
            rtk_asset_sha256="107e272253c0aa36c9c85fbf9dd188bdb58d86c6ba9a85b49122420baf6e4c5c"
            ;;
        Darwin:aarch64|Darwin:arm64)
            rtk_asset_name="rtk-aarch64-apple-darwin.tar.gz"
            rtk_asset_sha256="3bc2a92f1d3e404ef99c200cddcc0f4917d6c4ed5b127a751938a96f57d4ed9a"
            ;;
        *)
            fail "RTK $RTK_VERSION does not provide a release for $rtk_platform $rtk_architecture."
            ;;
    esac
}

install_rtk() {
    select_rtk_release
    rtk_archive_url="$RTK_RELEASE_BASE_URL/$rtk_asset_name"
    if [ "$dry_run" -eq 1 ]; then
        print_command curl -fsSL "$rtk_archive_url" -o "<temporary-archive>"
        printf '+ verify pinned SHA-256 for %s\n' "$rtk_asset_name"
        printf '+ extract rtk to %s\n' "${HOME:-~}/.local/bin/rtk"
        return 0
    fi

    [ -n "${HOME:-}" ] || fail "HOME is required to install RTK."
    temporary_file=$(mktemp "${TMPDIR:-/tmp}/modelglot-rtk.XXXXXX") || fail "Unable to create a temporary RTK archive."
    print_command curl -fsSL "$rtk_archive_url" -o "$temporary_file"
    if curl -fsSL "$rtk_archive_url" -o "$temporary_file"; then
        :
    else
        status=$?
        fail "Could not download RTK $RTK_VERSION (curl exit code $status)."
    fi
    [ -s "$temporary_file" ] || fail "The downloaded RTK archive was empty."

    if command -v sha256sum >/dev/null 2>&1; then
        print_command sha256sum "$temporary_file"
        rtk_actual_sha256=$(sha256sum "$temporary_file") || fail "Could not hash the downloaded RTK archive."
    elif command -v shasum >/dev/null 2>&1; then
        print_command shasum -a 256 "$temporary_file"
        rtk_actual_sha256=$(shasum -a 256 "$temporary_file") || fail "Could not hash the downloaded RTK archive."
    else
        fail "RTK installation requires sha256sum or shasum for checksum verification."
    fi
    rtk_actual_sha256=${rtk_actual_sha256%% *}
    [ "$rtk_actual_sha256" = "$rtk_asset_sha256" ] || fail "RTK checksum verification failed for $rtk_asset_name."

    if rtk_archive_entries=$(tar -tzf "$temporary_file"); then
        :
    else
        fail "The verified RTK archive could not be inspected."
    fi
    rtk_archive_entries=$(printf '%s\n' "$rtk_archive_entries" | sort)
    expected_rtk_archive_entries='LICENSE
LICENSE-ENGINE
rtk'
    [ "$rtk_archive_entries" = "$expected_rtk_archive_entries" ] || fail "The verified RTK archive must contain only root rtk, LICENSE, and LICENSE-ENGINE files."

    rtk_install_directory="$HOME/.local/bin"
    run mkdir -p "$rtk_install_directory"
    temporary_binary=$(mktemp "$rtk_install_directory/.rtk.XXXXXX") || fail "Unable to create a temporary RTK executable."
    print_command tar -xOzf "$temporary_file" rtk
    if tar -xOzf "$temporary_file" rtk >"$temporary_binary"; then
        :
    else
        fail "The verified RTK archive could not be extracted."
    fi
    [ -s "$temporary_binary" ] || fail "The verified RTK executable was empty."
    run chmod +x "$temporary_binary"
    run mv "$temporary_binary" "$rtk_install_directory/rtk"
    temporary_binary=""
    rm -f "$temporary_file"
    temporary_file=""
}

ensure_rtk() {
    if command -v rtk >/dev/null 2>&1; then
        rtk_ownership=external
        printf 'RTK already found on PATH; verifying it without updating it.\n'
    else
        rtk_ownership=modelglot-managed
        install_rtk
        add_known_bin_directories
    fi

    verify_rtk_command
}

run_rtk_init() {
    print_command env RTK_TELEMETRY_DISABLED=1 rtk "$@"
    if [ "$dry_run" -eq 1 ]; then
        return 0
    fi

    rtk_started=$(date +%s)
    write_install_log "$(print_command "$rtk_path" "$@")"
    if RTK_TELEMETRY_DISABLED=1 "$rtk_path" "$@"; then
        write_install_log "RTK configuration completed after $(($(date +%s) - rtk_started))s"
        return 0
    else
        status=$?
    fi

    fail "RTK configuration failed with exit code $status. Correct the reported RTK error, then rerun the installer."
}

ensure_rtk_claude_config_directory() {
    if [ -n "${CLAUDE_CONFIG_DIR:-}" ]; then
        rtk_claude_config_directory=$CLAUDE_CONFIG_DIR
    else
        [ -n "${HOME:-}" ] || fail "HOME is required to configure RTK for Claude Code."
        rtk_claude_config_directory="$HOME/.claude"
    fi
    run mkdir -p "$rtk_claude_config_directory"
}

configure_rtk_for_selected_agents() {
    [ "$enable_rtk_headroom" -eq 1 ] || return 0

    step "Installing and configuring RTK token optimization"
    ensure_rtk

    if [ "$install_claude" -eq 1 ]; then
        ensure_rtk_claude_config_directory
        run_rtk_init init --global --auto-patch
    fi
    if [ "$install_codex" -eq 1 ]; then
        run_rtk_init init --global --codex
    fi
    if [ "$install_pi" -eq 1 ] && [ "$pi_available" -eq 1 ]; then
        run_rtk_init init --global --agent pi
    fi
    if [ "$install_cline" -eq 1 ]; then
        printf 'Optional for each project: cd <project> && RTK_TELEMETRY_DISABLED=1 rtk init --agent cline\n'
    fi
}

ensure_headroom() {
    if command -v headroom >/dev/null 2>&1; then
        headroom_ownership=external
        headroom_path=$(command -v headroom)
        printf 'Headroom already found on PATH; verifying it without updating it.\n'
    else
        headroom_ownership=modelglot-managed
        run uv tool install --python "$PYTHON_VERSION" "$HEADROOM_PACKAGE"
        if [ "$dry_run" -eq 1 ]; then
            headroom_path="<uv-tool-bin>/headroom"
        else
            add_uv_tool_bin_directory
            headroom_path="$tool_bin/headroom"
            [ -x "$headroom_path" ] || fail "Headroom installation did not create $headroom_path."
        fi
    fi
    run "$headroom_path" --version
    run "$headroom_path" mcp install --help
}

install_cua_driver() {
    if [ "$dry_run" -eq 1 ]; then
        print_command /bin/bash -c "$(curl -fsSL "$CUA_INSTALL_URL")" \
            cua-driver-install --no-connect --no-test
        return 0
    fi
    download_and_run "$CUA_INSTALL_URL" bash "Cua Driver" 0 --no-connect --no-test
}

ensure_cua_driver() {
    if command -v cua-driver >/dev/null 2>&1; then
        cua_ownership=external
        install_step_outcome=Reused
        printf 'Cua Driver already found on PATH; verifying it without updating it.\n'
    else
        cua_ownership=modelglot-managed
        install_cua_driver
        add_known_bin_directories
    fi

    verify_command cua-driver "Cua Driver"
    cua_path=$(command -v cua-driver 2>/dev/null) || cua_path=""
}

register_component_record() {
    register_tool=$1
    register_method=$2
    register_path=$3
    register_ownership=$4
    shift 4
    if [ "$dry_run" -eq 1 ]; then
        print_command "<uv-tool-bin>/modelglot-optimizers" register \
            --tool "$register_tool" \
            --ownership "$register_ownership" \
            --path "$register_path" \
            --method "$register_method" "$@"
        return 0
    fi
    if [ -z "$tool_bin" ]; then
        add_uv_tool_bin_directory
    fi
    register_manager="$tool_bin/modelglot-optimizers"
    if [ ! -x "$register_manager" ]; then
        printf 'warning: The ModelGlot component manager is unavailable; %s ownership was not recorded.\n' "$register_tool"
        return 0
    fi
    run "$register_manager" register \
        --tool "$register_tool" \
        --ownership "$register_ownership" \
        --path "$register_path" \
        --method "$register_method" "$@"
}

rtk_configured_agents() {
    rtk_agents=""
    [ "$install_claude" -eq 0 ] || rtk_agents="$rtk_agents claude"
    [ "$install_codex" -eq 0 ] || rtk_agents="$rtk_agents codex"
    if [ "$install_pi" -eq 1 ] && [ "$pi_available" -eq 1 ]; then
        rtk_agents="$rtk_agents pi"
    fi
    printf '%s' "$rtk_agents"
}

headroom_configured_agents() {
    headroom_agents=""
    [ "$install_claude" -eq 0 ] || headroom_agents="$headroom_agents claude"
    [ "$install_codex" -eq 0 ] || headroom_agents="$headroom_agents codex"
    [ "$install_grok" -eq 0 ] || headroom_agents="$headroom_agents grok"
    printf '%s' "$headroom_agents"
}

register_rtk_record() {
    [ "$enable_rtk_headroom" -eq 1 ] || return 0
    if [ "$dry_run" -eq 1 ]; then
        register_component_record rtk github-release "${rtk_path:-<path-to-rtk>}" \
            "$rtk_ownership" --sha256 <sha256-of-rtk> --config $(rtk_configured_agents)
        return 0
    fi
    if command -v sha256sum >/dev/null 2>&1; then
        rtk_record_sha256=$(sha256sum "$rtk_path") || fail "Could not hash the installed RTK executable."
    else
        rtk_record_sha256=$(shasum -a 256 "$rtk_path") || fail "Could not hash the installed RTK executable."
    fi
    rtk_record_sha256=${rtk_record_sha256%% *}
    register_component_record rtk github-release "$rtk_path" "$rtk_ownership" \
        --sha256 "$rtk_record_sha256" --config $(rtk_configured_agents)
}

register_headroom_record() {
    [ "$enable_rtk_headroom" -eq 1 ] || return 0
    register_component_record headroom uv-tool "${headroom_path:-<path-to-headroom>}" \
        "$headroom_ownership" \
        --python "$PYTHON_VERSION" \
        --config $(headroom_configured_agents)
}

register_cua_record() {
    [ "$enable_cua_driver" -eq 1 ] || return 0
    register_component_record cua_driver cua-installer "${cua_path:-<path-to-cua-driver>}" \
        "$cua_ownership" \
        --home "${CUA_DRIVER_RS_HOME:-${HOME:-}/.cua-driver}"
}

configure_headroom_for_selected_agents() {
    # OpenCode registration remains outside this bundle's supported agent scope.
    printf 'Headroom setup supports Claude Code, Codex, and Grok. Other selected agents are skipped.\n'
    set --
    [ "$install_claude" -eq 0 ] || set -- "$@" claude
    [ "$install_codex" -eq 0 ] || set -- "$@" codex
    [ "$install_grok" -eq 0 ] || set -- "$@" grok
    if [ "$#" -eq 0 ]; then
        printf 'Headroom registration skipped: no supported agents selected.\n'
        return 0
    fi
    for headroom_agent in "$@"; do
        # Upstream resolves the server executable from PATH.
        run env "PATH=$(dirname "$headroom_path"):$PATH" "$headroom_path" mcp install --agent "$headroom_agent"
    done
}

ensure_claude() {
    if command -v claude >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Claude Code already found on PATH; verifying it.\n'
        record_install_component claude-code external vendor-installer - -
    else
        download_and_run "$CLAUDE_INSTALL_URL" bash "Claude Code"
        add_known_bin_directories
        record_installed_command_component claude-code vendor-installer claude "Claude Code"
    fi

    verify_command claude "Claude Code"
}

ensure_codex() {
    codex_standalone_dir=""
    codex_standalone_preexisting=0
    if [ -n "${HOME:-}" ]; then
        codex_standalone_dir="$HOME/.codex/packages/standalone"
        [ ! -e "$codex_standalone_dir" ] || codex_standalone_preexisting=1
    fi
    if command -v codex >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Codex already found on PATH; verifying it.\n'
        record_install_component codex external vendor-installer - -
    else
        download_and_run "$CODEX_INSTALL_URL" sh "Codex" 1
        add_known_bin_directories
        record_installed_command_component codex vendor-installer codex "Codex"
        if [ -n "$codex_standalone_dir" ] && [ "$codex_standalone_preexisting" -eq 0 ] &&
            [ -e "$codex_standalone_dir" ]; then
            record_install_component codex modelglot-managed vendor-installer delete-path "$codex_standalone_dir"
        fi
    fi

    verify_command codex "Codex"
}

ensure_pi() {
    pi_available=0
    pi_installed=0
    add_npm_bin_directories
    existing_pi_path=$(command -v pi 2>/dev/null || true)
    pi_node_dir=""
    pi_node_preexisting=0
    pi_agent_dir=""
    pi_agent_preexisting=0
    if [ -n "${HOME:-}" ]; then
        pi_node_dir="${XDG_DATA_HOME:-$HOME/.local/share}/pi-node"
        [ ! -e "$pi_node_dir" ] || pi_node_preexisting=1
        pi_agent_dir="$HOME/.pi/agent"
        [ ! -e "$pi_agent_dir" ] || pi_agent_preexisting=1
    fi
    if [ "$dry_run" -eq 1 ] && command -v pi >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Pi already found on PATH; verifying it.\n'
        record_install_component pi external vendor-installer - -
    elif pi_command_is_compatible; then
        install_step_outcome=Reused
        printf 'Pi already found on PATH; verifying it.\n'
        record_install_component pi external vendor-installer - -
    else
        if [ -n "$existing_pi_path" ]; then
            printf "The existing 'pi' command at %s is not Pi Coding Agent; installing Pi.\n" "$existing_pi_path"
        fi
        download_and_run "$PI_INSTALL_URL" sh "Pi"
        add_npm_bin_directories

        if [ "$dry_run" -eq 0 ]; then
            current_pi_path=$(command -v pi 2>/dev/null || true)
            if [ -z "$current_pi_path" ] ||
                { [ -n "$existing_pi_path" ] &&
                    [ "$current_pi_path" = "$existing_pi_path" ] &&
                    ! pi_command_is_compatible; }; then
                install_step_outcome=Skipped
                printf 'Pi was not installed; continuing without it.\n'
                return 0
            fi
        fi
        pi_installed=1
    fi

    verify_pi_command
    pi_available=1

    if [ "$pi_installed" -eq 1 ]; then
        record_installed_command_component pi vendor-installer pi "Pi"
        if [ -n "$pi_node_dir" ] && [ "$pi_node_preexisting" -eq 0 ] &&
            [ -e "$pi_node_dir" ]; then
            record_install_component pi modelglot-managed vendor-installer delete-path "$pi_node_dir"
        fi
        if [ -n "$pi_agent_dir" ] && [ "$pi_agent_preexisting" -eq 0 ]; then
            for pi_program_path in "$pi_agent_dir/install" "$pi_agent_dir/bin"; do
                [ -e "$pi_program_path" ] || continue
                record_install_component pi modelglot-managed vendor-installer \
                    delete-path "$pi_program_path"
            done
        fi
    fi
}

opencode_version() {
    opencode_output=$("$1" --version) || return 1
    printf '%s\n' "$opencode_output" | sed -nE 's/^[[:space:]]*(opencode([[:space:]]+version)?[[:space:]]+)?v?([0-9]+\.[0-9]+\.[0-9]+)(\+[0-9A-Za-z.-]+)?[[:space:]]*$/\3\4/p'
}

opencode_rtk_plugin() {
    opencode_plugin_path="$HOME/.config/opencode/plugins/rtk.ts"
    if [ ! -e "$opencode_plugin_path" ] && [ ! -L "$opencode_plugin_path" ]; then
        return 0
    fi
    [ -f "$opencode_plugin_path" ] && [ ! -L "$opencode_plugin_path" ] ||
        fail "Disable or migrate the RTK plugin at $opencode_plugin_path manually, then rerun the installer."
    # The backup lives in .config/opencode; check its parents as well as the
    # plugin directory so a linked parent cannot redirect either mutation.
    for opencode_parent in "$HOME/.config" "$HOME/.config/opencode" "$HOME/.config/opencode/plugins"; do
        [ ! -L "$opencode_parent" ] ||
            fail "The RTK plugin directory is linked: $opencode_parent. Disable or migrate it manually, then rerun the installer."
    done
    if command -v sha256sum >/dev/null 2>&1; then
        opencode_plugin_hash=$(sha256sum "$opencode_plugin_path") || return 1
    elif command -v shasum >/dev/null 2>&1; then
        opencode_plugin_hash=$(shasum -a 256 "$opencode_plugin_path") || return 1
    else
        fail "Checking the old OpenCode RTK plugin requires sha256sum or shasum."
    fi
    [ "${opencode_plugin_hash%% *}" = "6530c131946c84892f9522abd68d4e513e1e658d8ddbad1f59388c86ebbcb6bb" ] ||
        fail "The RTK plugin at $opencode_plugin_path was modified or is unrecognized. Disable or migrate it manually, then rerun the installer."
    printf '%s\n' "$opencode_plugin_path"
}

assert_no_opencode_processes_running() {
    [ -z "$(modelglot_process_ids opencode)$(modelglot_process_ids opencode2)" ] ||
        fail "Close OpenCode before replacing its executable or RTK plugin, then rerun the installer."
}

run_opencode_installer() {
    # Recheck after the script download. Upstream owns the actual installation.
    assert_no_opencode_processes_running
    VERSION= bash "$@"
}

latest_opencode_v1() {
    tags=$(curl -fsSL --max-time 10 "https://registry.npmjs.org/-/package/opencode-ai/dist-tags") ||
        fail "Could not discover the latest OpenCode 1 release. Upgrade OpenCode manually, then rerun the installer."
    latest=$(printf '%s' "$tags" | tr '\r\n' '  ' | tr ',{}' '\n' | sed -n 's/^[[:space:]]*"latest"[[:space:]]*:[[:space:]]*//p' | sed 's/[[:space:]]*$//')
    version=$(printf '%s' "$latest" | sed -n 's/^"\(1\.[0-9][0-9]*\.[0-9][0-9]*\)"$/\1/p')
    if [ "$latest" != "\"$version\"" ] ||
        ! printf '%s\n' "$version" | grep -Eq '^1\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$' ||
        ! stable_version_is_supported "$version" "1.19.0"; then
        fail "The OpenCode registry did not return one stable v1 release at or above 1.19.0. Upgrade OpenCode manually, then rerun the installer."
    fi
    printf '%s\n' "$version"
}

run_opencode_upgrade() {
    opencode_upgrade_target=$1
    assert_no_opencode_processes_running
    opencode_saved_path=$PATH
    if [ -n "${original_opencode_path:-}" ] && [ -n "${original_opencode_search_path:-}" ]; then
        # Installer-added directories must not hide a failed upgrade behind another copy.
        PATH=$original_opencode_search_path
        export PATH
    fi
    print_command "$opencode_path" upgrade "$opencode_upgrade_target"
    write_install_log "$(print_command "$opencode_path" upgrade "$opencode_upgrade_target")"
    if VERSION= "$opencode_path" upgrade "$opencode_upgrade_target"; then
        :
    else
        status=$?
        fail "OpenCode upgrade $opencode_upgrade_target failed (exit code $status). Finish the official upgrade manually, then rerun the installer."
    fi
    hash -r 2>/dev/null || true
    opencode_path=$(command -v opencode || true)
    [ -n "$opencode_path" ] || fail "OpenCode is missing from PATH after upgrade $opencode_upgrade_target. Finish the official upgrade manually, then rerun the installer."
    opencode_current=$(opencode_version "$opencode_path") ||
        fail "Could not read OpenCode at $opencode_path after upgrade $opencode_upgrade_target. Finish the official upgrade manually, then rerun the installer."
    PATH=$opencode_saved_path
    export PATH
    if [ "$opencode_upgrade_target" = --major ]; then
        case "$opencode_current" in
            2.*) ;;
            *) fail "OpenCode upgrade --major left '$opencode_current' at $opencode_path. Finish the official upgrade manually, then rerun the installer." ;;
        esac
    fi
}

check_opencode_install() {
    [ -n "${HOME:-}" ] || fail "HOME is required to install OpenCode."
    opencode_native="$HOME/.opencode/bin/opencode"
    opencode_path=${original_opencode_path:-$(command -v opencode || true)}
    opencode_action=install
    if [ -n "$opencode_path" ]; then
        opencode_current=$(opencode_version "$opencode_path") ||
            fail "Could not read OpenCode version at $opencode_path. Correct that installation, then rerun the installer."
        case "$opencode_current" in
            2.*) opencode_action=reuse ;;
            1.*) opencode_action=upgrade ;;
            *) fail "OpenCode at $opencode_path is not a recognized stable v1 or v2. Correct that installation, then rerun the installer. See https://opencode.ai/v2/docs/migrate-v1/" ;;
        esac
    fi
    opencode_plugin=$(opencode_rtk_plugin) || return $?
    if [ "$opencode_action" != reuse ] || [ -n "$opencode_plugin" ]; then
        assert_no_opencode_processes_running
    fi
    if [ "$opencode_action" = install ]; then
        for opencode_target in "$HOME/.opencode" "$HOME/.opencode/bin" "$opencode_native"; do
            [ ! -L "$opencode_target" ] || fail "OpenCode installation path is linked: $opencode_target. Migrate it manually."
        done
    fi
}

ensure_opencode() {
    [ -n "${HOME:-}" ] || fail "HOME is required to install OpenCode."
    opencode_native="$HOME/.opencode/bin/opencode"
    opencode_path=${original_opencode_path:-$(command -v opencode || true)}
    if [ "$dry_run" -eq 1 ]; then
        print_command opencode --version
        printf 'Install stable OpenCode CLI version 2 if absent; retain stable v2.\n'
        printf 'For v1 below 1.19.0: discover latest stable v1 and run opencode upgrade <latest-v1>, then verify.\n'
        printf 'For remaining stable v1 at or above 1.19.0: run opencode upgrade --major, then verify stable v2.\n'
        printf 'Check and back up the recognized old OpenCode RTK plugin if present.\n'
        if [ -z "$opencode_path" ]; then
            download_and_run "$OPENCODE_INSTALL_URL" bash "OpenCode"
            record_install_component opencode modelglot-managed vendor-installer delete-path "$HOME/.opencode/bin"
            record_install_component opencode modelglot-managed vendor-installer path-entry "$HOME/.opencode/bin"
        else
            record_install_component opencode external vendor-installer - -
        fi
        return 0
    fi

    check_opencode_install
    if [ "$opencode_action" = install ]; then
        download_and_run "$OPENCODE_INSTALL_URL" run_opencode_installer "OpenCode"
        add_known_bin_directories
        hash -r 2>/dev/null || true
        opencode_installed=$(opencode_version "$opencode_native") || fail "Could not verify installed OpenCode at $opencode_native."
        case "$opencode_installed" in
            2.*) ;;
            *) fail "The OpenCode installer did not install stable OpenCode CLI version 2. See https://opencode.ai/v2/docs/" ;;
        esac
        record_install_component opencode modelglot-managed vendor-installer delete-path "$HOME/.opencode/bin"
        record_install_component opencode modelglot-managed vendor-installer path-entry "$HOME/.opencode/bin"
    elif [ "$opencode_action" = upgrade ]; then
        if ! stable_version_is_supported "$opencode_current" "1.19.0"; then
            opencode_v1_target=$(latest_opencode_v1) || return $?
            run_opencode_upgrade "$opencode_v1_target"
            case "$opencode_current" in
                2.*) ;;
                *)
                    [ "${opencode_current%%+*}" = "$opencode_v1_target" ] ||
                        fail "OpenCode upgrade $opencode_v1_target left '$opencode_current' at $opencode_path. Finish the official upgrade manually, then rerun the installer."
                    ;;
            esac
        fi
        case "$opencode_current" in
            1.*) run_opencode_upgrade --major ;;
        esac
        record_install_component opencode external vendor-installer - -
    else
        record_install_component opencode external vendor-installer - -
    fi
    if [ "$opencode_action" = reuse ] && [ -z "$opencode_plugin" ]; then
        install_step_outcome=Reused
    fi
    # Check the command selected after the installer's PATH additions.
    hash -r 2>/dev/null || true
    opencode_path=$(command -v opencode || true)
    [ -n "$opencode_path" ] || fail "OpenCode is not available on PATH after installation."
    opencode_current=$(opencode_version "$opencode_path") || fail "Could not verify OpenCode at $opencode_path."
    case "$opencode_current" in
        2.*) printf 'Verified OpenCode %s at %s.\n' "$opencode_current" "$opencode_path" ;;
        *) fail "OpenCode CLI at $opencode_path is not version 2 (found '$opencode_current'). Correct PATH or finish the official upgrade manually, then rerun the installer." ;;
    esac
    if [ -n "$opencode_plugin" ]; then
        opencode_plugin=$(opencode_rtk_plugin) || return $?
        [ -n "$opencode_plugin" ] || return 0
        assert_no_opencode_processes_running
        opencode_backup=$(mktemp "$HOME/.config/opencode/rtk-v1-XXXXXX") || fail "Could not create an RTK plugin backup."
        if mv "$opencode_plugin" "$opencode_backup"; then
            printf 'OpenCode CLI version 2 RTK support is unavailable; the old plugin was saved at %s.\n' "$opencode_backup"
        else
            rm -f "$opencode_backup"
            fail "Could not disable the old RTK plugin at $opencode_plugin."
        fi
    fi
}

ensure_cline() {
    add_npm_bin_directories

    if command -v cline >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Cline already found on PATH; verifying it.\n'
        record_install_component cline external npm-global - -
    else
        command -v npm >/dev/null 2>&1 || fail "Cline installation requires npm. Install Node.js from https://nodejs.org/en/download, then rerun the installer."
        run npm install -g cline
        add_npm_bin_directories
        record_install_component cline modelglot-managed npm-global npm-global cline
    fi

    verify_command cline "Cline"
}

hermes_platform_is_supported() {
    hermes_platform=$(uname -s)
    hermes_architecture=$(uname -m)
    case "$hermes_platform:$hermes_architecture" in
        Linux:x86_64|Linux:amd64|Linux:aarch64|Linux:arm64|Darwin:aarch64|Darwin:arm64)
            return 0
            ;;
        *)
            return 1
            ;;
    esac
}

confirm_hermes_platform() {
    if hermes_platform_is_supported; then
        return 0
    fi
    fail "Hermes Agent does not provide a supported release for $hermes_platform $hermes_architecture."
}

install_hermes() {
    confirm_hermes_platform
    download_and_run "$HERMES_INSTALL_URL" bash "Hermes Agent" 0 --non-interactive --skip-setup
    add_known_bin_directories
}

ensure_hermes() {
    hermes_program_dir=""
    hermes_tools_dir=""
    hermes_program_preexisting=0
    if [ -n "${HOME:-}" ]; then
        hermes_program_dir="$HOME/.hermes/hermes-agent"
        hermes_tools_dir="$HOME/.hermes/tools"
        if [ -e "$hermes_program_dir" ] || [ -e "$hermes_tools_dir" ]; then
            hermes_program_preexisting=1
        fi
    fi
    if command -v hermes >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Hermes Agent already found on PATH; verifying it.\n'
        record_install_component hermes external vendor-installer - -
    else
        install_hermes
        record_installed_command_component hermes vendor-installer hermes "Hermes Agent"
        if [ "$hermes_program_preexisting" -eq 0 ]; then
            for hermes_program_path in "$hermes_program_dir" "$hermes_tools_dir"; do
                [ -n "$hermes_program_path" ] || continue
                [ -e "$hermes_program_path" ] || continue
                record_install_component hermes modelglot-managed vendor-installer \
                    delete-path "$hermes_program_path"
            done
        fi
    fi

    verify_command hermes "Hermes Agent"
}

current_dsh_version() {
    if output=$(dsh --version 2>/dev/null); then
        :
    else
        return 1
    fi

    version=$(printf '%s\n' "$output" | awk '
        { sub(/^[[:space:]]*(dsh[[:space:]]+)?v?/, ""); sub(/[[:space:]]*$/, "") }
        /^[0-9]+\.[0-9]+\.[0-9]+(-[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?(\+[0-9A-Za-z-]+(\.[0-9A-Za-z-]+)*)?$/ { print; exit }
    ')
    [ -n "$version" ] || return 1
    printf '%s\n' "$version"
}

dsh_version_is_supported() {
    LC_ALL=C awk -v version="$1" -v minimum="$MIN_DSH_VERSION" '
        function numeric(value) { return value ~ /^[0-9]+$/ }
        function compare(left, right) {
            if (left == right) return 0
            if (numeric(left) && numeric(right)) {
                if (length(left) != length(right)) return length(left) > length(right) ? 1 : -1
            } else if (numeric(left) != numeric(right)) return numeric(left) ? -1 : 1
            return ("x" left) > ("x" right) ? 1 : -1
        }
        BEGIN {
            sub(/\+.*/, "", version)
            dash = index(version, "-")
            core = dash ? substr(version, 1, dash - 1) : version
            count = dash ? split(substr(version, dash + 1), preview, ".") : 0
            if (split(core, release, ".") != 3) exit 1
            for (i = 1; i <= 3; i++) if (release[i] !~ /^(0|[1-9][0-9]*)$/) exit 1
            for (i = 1; i <= count; i++) {
                if (preview[i] !~ /^[0-9A-Za-z-]+$/ || preview[i] ~ /^0[0-9]+$/) exit 1
            }
            split(minimum, parts, "-")
            split(parts[1], base, ".")
            for (i = 1; i <= 3; i++) {
                diff = compare(release[i], base[i])
                if (diff) exit (diff < 0)
            }
            if (!count) exit 0
            floorCount = split(parts[2], floor, ".")
            for (i = 1; i <= count && i <= floorCount; i++) {
                diff = compare(preview[i], floor[i])
                if (diff) exit (diff < 0)
            }
            exit (count < floorCount)
        }
    '
}

current_node_version() {
    if output=$(node --version 2>/dev/null); then
        :
    else
        return 1
    fi

    version=$(printf '%s\n' "$output" | awk '
        match($0, /[0-9]+\.[0-9]+\.[0-9]+/) {
            print substr($0, RSTART, RLENGTH)
            exit
        }
    ')
    [ -n "$version" ] || return 1
    printf '%s\n' "$version"
}

dsh_node_version_is_supported() {
    version=$1
    major=${version%%.*}
    rest=${version#*.}
    [ "$rest" != "$version" ] || return 1
    minor=${rest%%.*}
    case "$major:$minor" in
        *[!0-9:]*|:*) return 1 ;;
    esac
    if [ "$major" -eq 22 ]; then
        [ "$minor" -ge 19 ]
        return
    fi
    [ "$major" -ge 24 ]
}

dsh_toolchain_is_supported() {
    command -v node >/dev/null 2>&1 || return 1
    command -v npm >/dev/null 2>&1 || return 1
    version=$(current_node_version) || return 1
    dsh_node_version_is_supported "$version"
}

require_dsh_toolchain() {
    command -v node >/dev/null 2>&1 || fail "DeepSeek Harness requires Node.js ^22.19.0 or >=24.0.0 and npm. Install Node.js, then rerun the installer."
    command -v npm >/dev/null 2>&1 || fail "DeepSeek Harness requires npm. Install npm, then rerun the installer."
    version=$(current_node_version) || fail "DeepSeek Harness requires a readable Node.js version."
    dsh_node_version_is_supported "$version" || fail "DeepSeek Harness requires Node.js ^22.19.0 or >=24.0.0; found Node.js $version."
}

verify_dsh_command() {
    if [ "$dry_run" -eq 1 ]; then
        print_command dsh --version
        return 0
    fi

    command -v dsh >/dev/null 2>&1 || fail "DeepSeek Harness was installed, but 'dsh' is not available on PATH."
    version=$(current_dsh_version) || fail "DeepSeek Harness is present, but 'dsh --version' did not return a semantic version."
    dsh_version_is_supported "$version" || fail "DeepSeek Harness requires >=$MIN_DSH_VERSION; found $version after installation."
    printf 'Verified DeepSeek Harness %s.\n' "$version"
}

install_dsh_package() {
    require_dsh_toolchain
    run npm install -g "$DSH_PACKAGE"
    add_npm_bin_directories
}

ensure_dsh() {
    add_npm_bin_directories

    if [ "$dry_run" -eq 1 ]; then
        if command -v dsh >/dev/null 2>&1; then
            print_command dsh --version
            printf 'DeepSeek Harness >=%s will be preserved; an older version will be upgraded to latest.\n' "$MIN_DSH_VERSION"
            record_install_component dsh external npm-global - -
        else
            command -v node >/dev/null 2>&1 || fail "DeepSeek Harness requires Node.js ^22.19.0 or >=24.0.0 and npm. Install Node.js from https://nodejs.org/en/download, then rerun the installer."
            command -v npm >/dev/null 2>&1 || fail "DeepSeek Harness requires Node.js ^22.19.0 or >=24.0.0 and npm. Install Node.js from https://nodejs.org/en/download, then rerun the installer."
            print_command npm install -g "$DSH_PACKAGE"
            record_install_component dsh modelglot-managed npm-global npm-global "@deepseek-ai/dsh"
        fi
        verify_dsh_command
        return 0
    fi

    require_dsh_toolchain
    if command -v dsh >/dev/null 2>&1; then
        version=$(current_dsh_version) || fail "DeepSeek Harness is present, but 'dsh --version' did not return a semantic version."
        if dsh_version_is_supported "$version"; then
            install_step_outcome=Reused
            printf 'DeepSeek Harness %s already satisfies >=%s; leaving it unchanged.\n' "$version" "$MIN_DSH_VERSION"
            record_install_component dsh external npm-global - -
            return 0
        fi
        printf 'DeepSeek Harness requires >=%s; upgrading %s to latest.\n' "$MIN_DSH_VERSION" "$version"
        record_install_component dsh external npm-global - -
    else
        install_dsh_package
        record_install_component dsh modelglot-managed npm-global npm-global "@deepseek-ai/dsh"
    fi

    verify_dsh_command
}

install_grok_build() {
    download_and_run "$GROK_INSTALL_URL" bash "Grok Build"
    add_known_bin_directories
}

ensure_grok() {
    grok_bin_dir=""
    grok_bin_preexisting=0
    if [ -n "${GROK_BIN_DIR:-}" ]; then
        grok_bin_dir=$GROK_BIN_DIR
    elif [ -n "${HOME:-}" ]; then
        grok_bin_dir="$HOME/.grok/bin"
    fi
    if [ -n "$grok_bin_dir" ] && [ -e "$grok_bin_dir" ]; then
        grok_bin_preexisting=1
    fi

    if command -v grok >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Grok Build already found on PATH; verifying it.\n'
        record_install_component grok external vendor-installer - -
    else
        install_grok_build
        record_installed_command_component grok vendor-installer grok "Grok Build"
        if [ -n "$grok_bin_dir" ]; then
            if [ "$grok_bin_preexisting" -eq 0 ] && [ -e "$grok_bin_dir" ]; then
                record_install_component grok modelglot-managed vendor-installer delete-path "$grok_bin_dir"
            fi
            record_install_component grok modelglot-managed vendor-installer path-entry "$grok_bin_dir"
        fi
    fi

    verify_command grok "Grok Build"
}

install_muse_code() {
    case "$(uname -s)" in
        Darwin|Linux) ;;
        *) fail "Meta's official Muse Code installer supports macOS, Linux, and WSL only." ;;
    esac
    download_and_run "$MUSE_INSTALL_URL" bash "Muse Code"
    add_known_bin_directories
}

ensure_muse() {
    if command -v muse >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Muse Code already found on PATH; verifying it.\n'
        record_install_component muse external vendor-installer - -
    else
        install_muse_code
        record_installed_command_component muse vendor-installer muse "Muse Code"
    fi

    verify_command muse "Muse Code"
}

install_aider_cli() {
    run uv tool install --force --python python3.12 --with pip aider-chat@latest
}

ensure_aider() {
    if ! command -v aider >/dev/null 2>&1 && [ "$dry_run" -eq 0 ]; then
        add_uv_tool_bin_directory
    fi

    if command -v aider >/dev/null 2>&1; then
        install_step_outcome=Reused
        printf 'Aider already found on PATH; verifying it.\n'
        record_install_component aider external uv-tool - -
    else
        install_aider_cli
        record_install_component aider modelglot-managed uv-tool uv-tool aider-chat
    fi

    verify_command aider "Aider"
}

current_agy_version() {
    output=$(agy --version) || return 1
    version=$(printf '%s\n' "$output" | awk '
        { sub(/^[[:space:]]*/, ""); sub(/[[:space:]]*$/, "") }
        /^[0-9]+\.[0-9]+\.[0-9]+(\+[0-9A-Za-z.-]+)?$/ { print; exit }
    ')
    [ -n "$version" ] || return 1
    printf '%s\n' "$version"
}

ensure_agy() {
    add_known_bin_directories
    agy_preexisting=0
    command -v agy >/dev/null 2>&1 && agy_preexisting=1
    if [ "$dry_run" -eq 1 ]; then
        if [ "$agy_preexisting" -eq 1 ]; then
            print_command agy --version
            printf 'Antigravity CLI >=%s will be preserved; an older version will be upgraded with agy update.\n' "$MIN_AGY_VERSION"
            record_install_component agy external vendor-installer - -
        else
            download_and_run "$AGY_INSTALL_URL" bash "Antigravity CLI"
            print_command agy --version
            record_installed_command_component agy vendor-installer agy "Antigravity CLI"
        fi
        return 0
    fi
    if command -v agy >/dev/null 2>&1; then
        version=$(current_agy_version) || fail "Antigravity CLI is present, but 'agy --version' did not return a stable semantic version."
        if stable_version_is_supported "$version" "$MIN_AGY_VERSION"; then
            install_step_outcome=Reused
            printf 'Antigravity CLI %s already satisfies >=%s; leaving it unchanged.\n' "$version" "$MIN_AGY_VERSION"
            record_install_component agy external vendor-installer - -
            return 0
        fi
    fi
    [ -z "$(modelglot_process_ids agy)" ] || fail "Close Antigravity CLI before replacing its executable, then rerun the installer."
    if command -v agy >/dev/null 2>&1; then
        run agy update
        record_install_component agy external vendor-installer - -
    else
        download_and_run "$AGY_INSTALL_URL" bash "Antigravity CLI"
        add_known_bin_directories
        record_installed_command_component agy vendor-installer agy "Antigravity CLI"
    fi
    command -v agy >/dev/null 2>&1 || fail "Antigravity CLI was installed, but 'agy' is not available on PATH."
    version=$(current_agy_version) || fail "Antigravity CLI did not return a stable semantic version after installation."
    stable_version_is_supported "$version" "$MIN_AGY_VERSION" || fail "Antigravity CLI requires >=$MIN_AGY_VERSION; found $version after installation."
    printf 'Verified Antigravity CLI %s.\n' "$version"
}

ensure_selected_coding_agents() {
    if [ "$install_claude" -eq 1 ]; then
        start_install_step "Claude Code" "Ensuring Claude Code is installed"
        ensure_claude
    fi

    if [ "$install_codex" -eq 1 ]; then
        start_install_step "Codex" "Ensuring Codex is installed"
        ensure_codex
    fi

    if [ "$install_pi" -eq 1 ]; then
        start_install_step "Pi" "Checking or installing Pi"
        ensure_pi
    fi

    if [ "$install_opencode" -eq 1 ]; then
        start_install_step "OpenCode" "Ensuring OpenCode is installed"
        ensure_opencode
    fi

    if [ "$install_cline" -eq 1 ]; then
        start_install_step "Cline" "Ensuring Cline CLI is installed"
        ensure_cline
    fi

    if [ "$install_hermes" -eq 1 ]; then
        start_install_step "Hermes" "Ensuring Hermes Agent is installed"
        ensure_hermes
    fi

    if [ "$install_dsh" -eq 1 ]; then
        start_install_step "DeepSeek Harness" "Ensuring DeepSeek Harness is installed"
        ensure_dsh
    fi

    if [ "$install_grok" -eq 1 ]; then
        start_install_step "Grok" "Ensuring Grok Build is installed"
        ensure_grok
    fi

    if [ "$install_muse" -eq 1 ]; then
        start_install_step "Muse" "Ensuring Muse Code is installed"
        ensure_muse
    fi

    if [ "$install_aider" -eq 1 ]; then
        start_install_step "Aider" "Ensuring Aider is installed"
        ensure_aider
    fi

    if [ "$install_agy" -eq 1 ]; then
        start_install_step "Antigravity CLI" "Ensuring Antigravity CLI is installed"
        ensure_agy
    fi

    if [ "$modelglot_only" -eq 0 ] && [ "$install_claude" -eq 0 ] && [ "$install_codex" -eq 0 ] && [ "$pi_available" -eq 0 ] && [ "$install_opencode" -eq 0 ] && [ "$install_cline" -eq 0 ] && [ "$install_hermes" -eq 0 ] && [ "$install_dsh" -eq 0 ] && [ "$install_grok" -eq 0 ] && [ "$install_muse" -eq 0 ] && [ "$install_aider" -eq 0 ] && [ "$install_agy" -eq 0 ]; then
        fail "No selected coding agent was installed. Re-run the installer and choose at least one."
    fi
}

current_uv_version() {
    if output=$(uv --version); then
        :
    else
        return 1
    fi

    case "$output" in
        uv\ *) version=${output#uv } ;;
        *) version=$output ;;
    esac
    version=${version%% *}

    case "$version" in
        [0-9]*.[0-9]*.[0-9]*) printf '%s\n' "$version" ;;
        *) return 1 ;;
    esac
}

stable_version_is_supported() {
    case "$1" in
        *-*) return 1 ;;
    esac

    current=${1%%+*}
    minimum=${2%%+*}

    old_ifs=$IFS
    IFS=.
    set -- $current
    current_major=${1:-0}
    current_minor=${2:-0}
    current_patch=${3:-0}
    set -- $minimum
    minimum_major=${1:-0}
    minimum_minor=${2:-0}
    minimum_patch=${3:-0}
    IFS=$old_ifs

    case "$current_major$current_minor$current_patch$minimum_major$minimum_minor$minimum_patch" in
        *[!0-9]*) return 1 ;;
    esac

    [ "$current_major" -gt "$minimum_major" ] && return 0
    [ "$current_major" -lt "$minimum_major" ] && return 1
    [ "$current_minor" -gt "$minimum_minor" ] && return 0
    [ "$current_minor" -lt "$minimum_minor" ] && return 1
    [ "$current_patch" -ge "$minimum_patch" ]
}

verify_uv() {
    if [ "$dry_run" -eq 1 ]; then
        print_command uv --version
        return 0
    fi

    command -v uv >/dev/null 2>&1 || fail "uv was installed, but it is not available on PATH."
    version=$(current_uv_version) || fail "uv is present, but 'uv --version' did not return a valid version."
    if ! stable_version_is_supported "$version" "$MIN_UV_VERSION"; then
        fail "Stable uv $MIN_UV_VERSION or newer is required; found uv $version after installation."
    fi

    printf 'Verified uv %s.\n' "$version"
}

uv_installer_home_directory() {
    if [ -n "${HOME:-}" ]; then
        printf '%s\n' "$HOME"
        return 0
    fi

    if [ -n "${USER:-}" ]; then
        user_name=$USER
    else
        user_name=$(id -un) || fail "Could not determine the current user for uv installation."
    fi
    home_directory=$(getent passwd "$user_name" | cut -d: -f6)
    [ -n "$home_directory" ] || fail "Could not determine the home directory for uv installation."
    printf '%s\n' "$home_directory"
}

uv_install_bin_directory() {
    force_install_directory=""
    if [ -n "${UV_INSTALL_DIR:-}" ]; then
        force_install_directory=$UV_INSTALL_DIR
    elif [ -n "${UV_UNMANAGED_INSTALL:-}" ]; then
        force_install_directory=$UV_UNMANAGED_INSTALL
    fi

    if [ -n "$force_install_directory" ]; then
        inferred_home=$(uv_installer_home_directory)
        cargo_home=${CARGO_HOME:-$inferred_home/.cargo}
        if [ "$force_install_directory" = "$cargo_home" ]; then
            printf '%s/bin\n' "$force_install_directory"
        else
            printf '%s\n' "$force_install_directory"
        fi
    elif [ -n "${XDG_BIN_HOME:-}" ]; then
        printf '%s\n' "$XDG_BIN_HOME"
    elif [ -n "${XDG_DATA_HOME:-}" ]; then
        printf '%s/../bin\n' "$XDG_DATA_HOME"
    else
        inferred_home=$(uv_installer_home_directory)
        printf '%s/.local/bin\n' "$inferred_home"
    fi
}

ensure_uv() {
    if [ "$dry_run" -eq 1 ]; then
        if command -v uv >/dev/null 2>&1; then
            print_command uv --version
            ui_paint dim "A compatible existing uv will be left unchanged; an obsolete one will be replaced by the standalone installer."
            record_install_component uv external standalone-installer - -
        else
            ui_paint dim "uv is not installed; the current standalone uv would be installed."
            download_and_run "$UV_INSTALL_URL" sh "uv"
            record_uv_component modelglot-managed
            verify_uv
        fi
        return 0
    fi

    if command -v uv >/dev/null 2>&1; then
        version=$(current_uv_version) || fail "uv is present, but 'uv --version' did not return a valid version."
        if stable_version_is_supported "$version" "$MIN_UV_VERSION"; then
            install_step_outcome=Reused
            printf 'uv %s already satisfies >=%s; leaving it unchanged.\n' "$version" "$MIN_UV_VERSION"
            record_install_component uv external standalone-installer - -
            return 0
        fi
        printf 'uv %s does not satisfy stable >=%s; installing the current standalone uv.\n' "$version" "$MIN_UV_VERSION"
    else
        printf 'uv is not installed; installing the current standalone uv.\n'
    fi

    download_and_run "$UV_INSTALL_URL" sh "uv"
    uv_bin=$(uv_install_bin_directory) || return $?
    prioritize_path_entry "$uv_bin"
    record_uv_component modelglot-managed
    verify_uv
}

parse_args() {
    while [ "$#" -gt 0 ]; do
        case "$1" in
            --ref)
                shift
                [ "$#" -gt 0 ] || fail "--ref requires a value."
                modelglot_install_ref=$1
                [ -n "$modelglot_install_ref" ] || fail "--ref requires a non-empty value."
                ;;
            --ref=*)
                modelglot_install_ref=${1#*=}
                [ -n "$modelglot_install_ref" ] || fail "--ref requires a non-empty value."
                ;;
            --voice-local)
                voice_local=1
                ;;
            --torch-backend)
                shift
                [ "$#" -gt 0 ] || fail "--torch-backend requires a value."
                torch_backend=$1
                [ -n "$torch_backend" ] || fail "--torch-backend requires a non-empty value."
                ;;
            --torch-backend=*)
                torch_backend=${1#*=}
                [ -n "$torch_backend" ] || fail "--torch-backend requires a non-empty value."
                ;;
            --rtk-headroom)
                enable_rtk_headroom=1
                ;;
            --cua-driver)
                enable_cua_driver=1
                ;;
            --dry-run)
                dry_run=1
                ;;
            --wizard)
                wizard_mode=1
                ;;
            --update)
                update_only=1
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

validate_args() {
    if [ -n "$modelglot_install_ref" ]; then
        case "$modelglot_install_ref" in
            *[!A-Za-z0-9._/-]*|*..*|*//*|/*|*/|*@\{*) fail "--ref must be a valid Git branch or tag name." ;;
        esac
        if [ -n "$modelglot_install_version" ]; then
            fail "--ref and MODELGLOT_INSTALL_VERSION cannot be used together."
        fi
    fi
    if [ -n "$modelglot_install_version" ]; then
        case "$modelglot_install_version" in
            *[!0-9.]*) fail "MODELGLOT_INSTALL_VERSION must be a canonical major.minor.patch release." ;;
        esac
        printf '%s\n' "$modelglot_install_version" | grep -Eq '^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$' ||
            fail "MODELGLOT_INSTALL_VERSION must be a canonical major.minor.patch release."
    fi
    if [ -n "$torch_backend" ] && [ "$voice_local" -ne 1 ]; then
        fail "--torch-backend requires --voice-local."
    fi
}

package_spec() {
    if [ "$voice_local" -eq 1 ]; then
        printf '%s' 'modelglot[voice_local]'
    else
        printf '%s' 'modelglot'
    fi
    if [ -n "$modelglot_install_ref" ]; then
        printf ' @ git+%s@%s' "$MODELGLOT_GIT_BASE" "$modelglot_install_ref"
        return 0
    fi
    if [ -n "$modelglot_install_version" ]; then
        printf '==%s' "$modelglot_install_version"
    elif [ "$dry_run" -eq 1 ]; then
        printf '%s' '==<selected-release>'
    fi
}

install_modelglot() {
    assert_no_modelglot_processes_running
    spec=$(package_spec)

    set -- uv tool install --refresh-package modelglot
    if [ "$(uname -s)" = "Darwin" ]; then
        # Keep interpreter discovery outside the caller's project. uv can select
        # an installed +gil build but needs the plain version to download it.
        if [ "$dry_run" -eq 1 ] || ! env -u UV_PYTHON_PREFERENCE uv python find \
            --project / --system --managed-python --no-python-downloads "$PYTHON_VERSION+gil" >/dev/null 2>&1; then
            run env -u UV_PYTHON_PREFERENCE uv python install --project / --no-bin "$PYTHON_VERSION"
        fi
        set -- env -u UV_PYTHON_PREFERENCE "$@" --managed-python --python "$PYTHON_VERSION+gil"
    else
        set -- "$@" --python "$PYTHON_VERSION"
    fi
    if [ -n "$torch_backend" ]; then
        set -- "$@" --torch-backend "$torch_backend"
    fi
    run "$@" "$spec"
}

configure_and_verify_modelglot() {
    start_install_step "PATH configuration"
    run uv tool update-shell

    if [ "$dry_run" -eq 1 ]; then
        print_command uv tool dir --bin
        printf '+ verify modelglot-desktop, modelglot-server, modelglot-claude, modelglot-codex, modelglot-pi, modelglot-opencode, modelglot-cline, modelglot-hermes, modelglot-dsh, modelglot-grok, modelglot-muse, modelglot-aider, and modelglot-agy in the uv tool bin directory\n'
        print_command modelglot-server --version
        return 0
    fi

    add_uv_tool_bin_directory
    start_install_step "ModelGlot verification"

    for command_name in modelglot-desktop modelglot-server modelglot-claude modelglot-codex modelglot-pi modelglot-opencode modelglot-cline modelglot-hermes modelglot-dsh modelglot-grok modelglot-muse modelglot-aider modelglot-agy modelglot-doctor modelglot-update; do
        [ -x "$tool_bin/$command_name" ] || fail "ModelGlot installation did not create $tool_bin/$command_name."
    done

    run "$tool_bin/modelglot-server" --version
    modelglot_verified=1
}

initialize_optimizer_state() {
    if [ "$dry_run" -eq 1 ]; then
        print_command "<uv-tool-bin>/modelglot-optimizers" init
        return 0
    fi
    if [ -z "$tool_bin" ]; then
        add_uv_tool_bin_directory
    fi
    optimizers_manager="$tool_bin/modelglot-optimizers"
    if [ ! -x "$optimizers_manager" ]; then
        printf 'warning: The ModelGlot component manager is unavailable; the optimizer ownership record was not created.\n'
        return 0
    fi
    print_command "$optimizers_manager" init
    optimizers_init_status=0
    "$optimizers_manager" init || optimizers_init_status=$?
    if [ "$optimizers_init_status" -ne 0 ]; then
        printf 'warning: Could not create the ModelGlot optimizer ownership record (exit code %s). The installation continues.\n' "$optimizers_init_status"
    fi
    return 0
}

shell_quote() {
    escaped=$(printf '%s' "$1" | sed "s/'/'\\\\''/g")
    printf "'%s'" "$escaped"
}

install_macos_desktop_app() {
    [ "$(uname -s)" = "Darwin" ] || return 0
    if [ "$dry_run" -eq 1 ]; then
        print_command modelglot-desktop --install-macos-app
        return 0
    fi
    run "$tool_bin/modelglot-desktop" --install-macos-app
}

show_installer_next_steps() {
    if [ "$desktop_ready" -eq 1 ]; then
        printf '\nModelGlot is installed and verified. Open ModelGlot from Applications or the desktop to run it in the background.\n'
        printf 'For terminal use, start the proxy with: modelglot-server\n'
    else
        printf '\nModelGlot is installed and verified. Start the proxy with: modelglot-server\n'
    fi
    if [ "$install_claude" -eq 1 ]; then
        printf 'Run Claude Code CLI with: modelglot-claude\n'
    fi
    if [ "$install_codex" -eq 1 ]; then
        printf 'Run Codex CLI with: modelglot-codex\n'
    fi
    if [ "$pi_available" -eq 1 ]; then
        printf 'Run Pi CLI with: modelglot-pi\n'
    fi
    if [ "$install_opencode" -eq 1 ]; then
        printf 'Run OpenCode CLI with: modelglot-opencode\n'
    fi
    if [ "$install_cline" -eq 1 ]; then
        printf 'Run Cline CLI with: modelglot-cline\n'
    fi
    if [ "$install_hermes" -eq 1 ]; then
        printf 'Run Hermes Agent CLI with: modelglot-hermes\n'
    fi
    if [ "$install_dsh" -eq 1 ]; then
        printf 'Run DeepSeek Harness CLI with: modelglot-dsh\n'
    fi
    if [ "$install_grok" -eq 1 ]; then
        printf 'Run Grok Build TUI with: modelglot-grok\n'
    fi
    if [ "$install_muse" -eq 1 ]; then
        printf 'Run Muse Code CLI with: modelglot-muse\n'
    fi
    if [ "$install_aider" -eq 1 ]; then
        printf 'Run Aider with: modelglot-aider\n'
    fi
    if [ "$install_agy" -eq 1 ]; then
        printf 'Run Antigravity CLI with: modelglot-agy\n'
    fi
}

installed_modelglot_version() {
    # Look where uv usually lives without changing the PATH the installer preserves.
    listing=$(
        add_known_bin_directories
        command -v uv >/dev/null 2>&1 || exit 1
        uv tool list 2>/dev/null
    ) || return 1
    version=$(printf '%s\n' "$listing" | awk '
        $1 == "modelglot" && $2 ~ /^v/ { current = substr($2, 2) }
        END {
            if (current != "") print current
        }
    ')
    [ -n "$version" ] || return 1
    printf '%s\n' "$version"
}

compare_modelglot_versions() {
    # Prints older, current, or newer for an installed version against a release.
    printf '%s %s\n' "$1" "$2" | awk '
        function parse(value, parts) {
            if (!match(value, /^[0-9]+[.][0-9]+[.][0-9]+/)) return 0
            split(substr(value, 1, RLENGTH), parts, ".")
            parts[4] = substr(value, RLENGTH + 1)
            return 1
        }
        {
            if (!parse($1, installed) || !parse($2, release) || release[4] != "") exit 1
            for (i = 1; i <= 3; i++) {
                if (installed[i] + 0 > release[i] + 0) { print "newer"; exit }
                if (installed[i] + 0 < release[i] + 0) { print "older"; exit }
            }
            # Local and post builds follow the release; dev and pre-releases precede it.
            if (installed[4] == "") print "current"
            else if (installed[4] ~ /^([+]|[.]post)/) print "newer"
            else print "older"
        }
    '
}

modelglot_update_is_needed() {
    if [ -n "$modelglot_install_ref" ]; then
        printf 'Refreshing ModelGlot from %s.\n' "$modelglot_install_ref"
        return 0
    fi
    installed=$(installed_modelglot_version) || return 0
    comparison=$(compare_modelglot_versions "$installed" "$modelglot_install_version") || return 0
    case "$comparison" in
        current)
            printf 'ModelGlot %s is already up to date.\n' "$installed"
            return 1
            ;;
        newer)
            printf 'ModelGlot %s is newer than the published version %s. No update needed.\n' "$installed" "$modelglot_install_version"
            return 1
            ;;
    esac
    printf 'ModelGlot update available: %s -> %s.\n' "$installed" "$modelglot_install_version"
}

dispatch_release() {
    release_base="$MODELGLOT_REPOSITORY/releases"
    if [ -z "$modelglot_install_version" ]; then
        selected_url=$(curl -fsSL --max-time 10 --max-redirs 5 -o /dev/null -w '%{url_effective}' "$release_base/latest") ||
            fail "Could not resolve the latest completed ModelGlot release."
        case "$selected_url" in
            "$release_base/tag/v"[0-9]*) modelglot_install_version=${selected_url#"$release_base/tag/v"} ;;
            *) fail "GitHub returned an unexpected ModelGlot release URL." ;;
        esac
        if [ "$(compare_modelglot_versions "$modelglot_install_version" "$MODELGLOT_MINIMUM_RELEASE")" = older ]; then
            fail "GitHub's latest release is legacy v$modelglot_install_version. No ModelGlot release is available yet; install from --ref main."
        fi
        validate_args
    fi
    if ! selected_installer=$(curl -fsSL --max-time 10 --max-redirs 5 "$MODELGLOT_RAW_BASE/v$modelglot_install_version/scripts/install.sh") ||
        [ -z "$selected_installer" ] || ! sh -n -c "$selected_installer"; then
        print_installer_retry >&2
        fail "Could not load the installer for ModelGlot $modelglot_install_version."
    fi
    MODELGLOT_INSTALL_VERSION=$modelglot_install_version _MODELGLOT_INSTALLER_RELEASE=$modelglot_install_version exec sh -c "$selected_installer" sh "$@"
}

parse_toolchain_requirements() {
    # Only the two supported scalar requirements in our own pyproject schema.
    awk -v single_quote="'" '
        BEGIN { number = "(0|[1-9][0-9]*)"; version = number "[.]" number "[.]" number }
        {
            line = $0
            sub(/^[ \t]+/, "", line)
            sub(/[ \t\r]+$/, "", line)
            if (line ~ /^\[/) {
                section = ""
                if (line ~ /^\[project\][ \t]*(#.*)?$/) section = "project"
                if (line ~ /^\[tool\.uv\][ \t]*(#.*)?$/) section = "uv"
                if (section != "" && ++sections[section] != 1) invalid = 1
                next
            }
            if ((section == "project" && line ~ /^requires-python[ \t]*=/) ||
                (section == "uv" && line ~ /^required-version[ \t]*=/)) {
                if (++keys[section] != 1) invalid = 1
                sub(/^[^=]*=[ \t]*/, "", line)
                quote = substr(line, 1, 1)
                operator = section == "project" ? "==" : ">="
                if ((quote != "\"" && quote != single_quote) ||
                    line !~ ("^" quote operator version quote "[ \t]*(#.*)?$")) {
                    invalid = 1
                    next
                }
                value = substr(line, 4)
                sub(quote ".*$", "", value)
                values[section] = value
            }
        }
        END {
            if (invalid || keys["project"] != 1 || keys["uv"] != 1) exit 1
            print values["project"], values["uv"]
        }
    '
}

load_toolchain() {
    if [ -n "$modelglot_install_ref" ]; then
        metadata_ref=$modelglot_install_ref
        metadata_label=$modelglot_install_ref
    else
        metadata_ref="v$modelglot_install_version"
        metadata_label=$modelglot_install_version
    fi
    metadata_url="$MODELGLOT_RAW_BASE/$metadata_ref/pyproject.toml"
    if ! toolchain_text=$(curl -fsSL --max-time 10 --max-redirs 5 "$metadata_url"); then
        print_installer_retry >&2
        fail "Could not fetch toolchain requirements for ModelGlot $metadata_label."
    fi
    if ! toolchain_versions=$(printf '%s\n' "$toolchain_text" | parse_toolchain_requirements); then
        print_installer_retry >&2
        fail "Invalid Python or uv requirement in ModelGlot $metadata_label pyproject.toml."
    fi
    PYTHON_VERSION=${toolchain_versions%% *}
    MIN_UV_VERSION=${toolchain_versions#* }
}

parse_args "$@"
validate_args
core_only=${MODELGLOT_INSTALLER_CORE_ONLY:-0}
if [ "$core_only" = "1" ]; then
    if [ "$enable_rtk_headroom" -eq 1 ] || [ "$enable_cua_driver" -eq 1 ] ||
        [ "$voice_local" -eq 1 ] || [ -n "$torch_backend" ]; then
        fail "Core-only updates cannot install optional components. Run the installer without --update to change components."
    fi
fi
if [ "$dry_run" -eq 0 ]; then
    # Consume this invocation's handoff before any prerequisite processes run.
    installer_release=${_MODELGLOT_INSTALLER_RELEASE:-}
    [ -z "$installer_release" ] || [ "$installer_release" = "$modelglot_install_version" ] || fail "Invalid ModelGlot release handoff."
    unset _MODELGLOT_INSTALLER_RELEASE
    [ -n "$modelglot_install_ref" ] || [ -n "$installer_release" ] || dispatch_release "$@"
    if [ "$update_only" -eq 1 ] && ! modelglot_update_is_needed; then
        exit 0
    fi
    load_toolchain
fi
initialize_install_log
if [ "$dry_run" -eq 0 ]; then install_report_started=1; fi
ui_banner
start_install_step Preflight
# Preserve the user's winning command before adding installer search paths.
original_opencode_path=$(command -v opencode || true)
original_opencode_search_path=$PATH
add_known_bin_directories
if command -v cline >/dev/null 2>&1 || command -v npm >/dev/null 2>&1; then
    install_cline=1
fi
if ! command -v hermes >/dev/null 2>&1 && ! hermes_platform_is_supported; then
    install_hermes=0
fi
step "Checking for running ModelGlot processes"
assert_no_modelglot_processes_running

if ! installer_is_interactive && ! command -v dsh >/dev/null 2>&1; then
    if [ "$dry_run" -eq 1 ] && command -v node >/dev/null 2>&1 && command -v npm >/dev/null 2>&1; then
        install_dsh=1
    elif ! dsh_toolchain_is_supported; then
        install_dsh=0
    fi
fi

if installer_is_interactive && [ "$core_only" != "1" ]; then
    step "Choosing coding agents"
    choose_coding_agents /dev/tty /dev/tty
fi

if [ "$core_only" = "1" ]; then
    ui_paint accent "Installation plan:"
    ui_paint dim "  Install or update ModelGlot (core only)."
    ui_paint dim "Press Ctrl+C to cancel. You can rerun the installer afterward."
    pending_steps="uv
ModelGlot package
PATH configuration
ModelGlot verification
"
    [ "$(uname -s)" != Darwin ] || pending_steps="${pending_steps}Desktop integration
"
else
pending_steps=$(
    [ "$install_claude" -eq 0 ] || printf 'Claude Code CLI\n'
    [ "$install_codex" -eq 0 ] || printf 'Codex CLI\n'
    [ "$install_pi" -eq 0 ] || printf 'Pi CLI\n'
    [ "$install_opencode" -eq 0 ] || printf 'OpenCode CLI\n'
    [ "$install_cline" -eq 0 ] || printf 'Cline CLI\n'
    [ "$install_hermes" -eq 0 ] || printf 'Hermes Agent CLI\n'
    [ "$install_dsh" -eq 0 ] || printf 'DeepSeek Harness CLI\n'
    [ "$install_grok" -eq 0 ] || printf 'Grok Build TUI\n'
    [ "$install_muse" -eq 0 ] || printf 'Muse Code CLI\n'
    [ "$install_aider" -eq 0 ] || printf 'Aider\n'
    [ "$install_agy" -eq 0 ] || printf 'Antigravity CLI\n'
)
printf '\n'
ui_paint accent "Installation plan:"
ui_paint dim "  Install or update ModelGlot."
selected_agents=$(printf '%s\n' "$pending_steps" | while IFS= read -r agent; do
    [ -n "$agent" ] || continue
    if [ -n "${separator:-}" ]; then printf '%s' "$separator"; fi
    printf '%s' "$agent"
    separator=', '
done)
if [ -n "$selected_agents" ]; then
    ui_paint dim "  Verify or install: $selected_agents"
else
    ui_paint dim "  Nessun coding agent: installerai solo ModelGlot."
fi
[ "$voice_local" -eq 0 ] || ui_paint dim "  Include local voice support."
[ -z "$torch_backend" ] || ui_paint dim "  PyTorch backend: $torch_backend"
[ "$enable_rtk_headroom" -eq 0 ] || ui_paint dim "  Run RTK + Headroom setup for supported selected agents."
[ "$enable_cua_driver" -eq 0 ] || ui_paint dim "  Install the recommended Cua Driver computer use component."
ui_paint dim "Press Ctrl+C to cancel. You can rerun the installer afterward."
pending_steps=$(printf 'uv\n%s\nModelGlot package\nPATH configuration\nModelGlot verification\n' "$pending_steps"
    [ "$(uname -s)" != Darwin ] || printf 'Desktop integration\n'
    [ "$enable_cua_driver" -eq 0 ] || printf 'Cua Driver\n'
    [ "$enable_rtk_headroom" -eq 0 ] || printf 'Headroom verification\nRTK configuration\nHeadroom configuration\n'
)
fi
install_stage_count=$(printf '%s\n' "$pending_steps" | wc -l)

step "Checking installation prerequisites"
require_command curl
if [ "$core_only" != "1" ]; then
    if [ "$install_claude" -eq 1 ] || [ "$install_opencode" -eq 1 ] || [ "$install_hermes" -eq 1 ] || [ "$install_grok" -eq 1 ] || [ "$install_muse" -eq 1 ] || [ "$install_agy" -eq 1 ]; then
        require_command bash
    fi
fi
require_command sh
require_command mktemp
if [ "$enable_rtk_headroom" -eq 1 ] && ! command -v rtk >/dev/null 2>&1; then
    require_command tar
    if [ "$dry_run" -eq 0 ] &&
        ! command -v sha256sum >/dev/null 2>&1 &&
        ! command -v shasum >/dev/null 2>&1; then
        fail "RTK installation requires sha256sum or shasum for checksum verification."
    fi
fi

if [ "$dry_run" -eq 0 ] && [ "$core_only" != "1" ]; then
    # Pi can bootstrap Node/npm before the dependent agents are installed.
    if [ "$install_pi" -eq 0 ] || find_installed_coding_agent pi >/dev/null; then
        if [ "$install_dsh" -eq 1 ]; then require_dsh_toolchain; fi
        if [ "$install_cline" -eq 1 ] && ! command -v cline >/dev/null 2>&1; then
            command -v npm >/dev/null 2>&1 || fail "Cline installation requires npm. Install Node.js from https://nodejs.org/en/download, then rerun the installer."
        fi
    fi
    if [ "$install_hermes" -eq 1 ] && ! command -v hermes >/dev/null 2>&1; then confirm_hermes_platform; fi
    if [ "$install_opencode" -eq 1 ]; then check_opencode_install; fi
    if [ "$enable_rtk_headroom" -eq 1 ] && ! command -v rtk >/dev/null 2>&1; then select_rtk_release; fi
fi

start_install_step uv "Ensuring uv $MIN_UV_VERSION or newer is installed"
ensure_uv

if [ "$core_only" != "1" ]; then
    ensure_selected_coding_agents
fi

start_install_step "ModelGlot package" "Installing or updating ModelGlot"
install_modelglot

configure_and_verify_modelglot

initialize_optimizer_state

if [ "$(uname -s)" = "Darwin" ]; then
    start_install_step "Desktop integration" "Installing the ModelGlot desktop launcher"
    install_macos_desktop_app
    desktop_ready=1
fi
if [ "$enable_cua_driver" -eq 1 ]; then
    start_install_step "Cua Driver" "Installing or verifying Cua Driver"
    ensure_cua_driver
    register_cua_record
fi
if [ "$enable_rtk_headroom" -eq 1 ]; then
    start_install_step "Headroom verification"
    ensure_headroom
    register_headroom_record
    start_install_step "RTK configuration"
    configure_rtk_for_selected_agents
    register_rtk_record
    start_install_step "Headroom configuration"
    configure_headroom_for_selected_agents
fi
complete_install_step

if [ "$dry_run" -eq 1 ]; then
    printf '\n'
    ui_paint warn "Dry run complete. No changes were made."
fi
