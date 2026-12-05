#!/usr/bin/env bash
# ==============================================================================
# Obsidian LLM-Wiki OS -- Cross-Platform Unix VaultCli Dispatcher (macOS/Linux)
# ==============================================================================
# Usage:
#   ./vaultcli.sh <subcommand> [args...]
#
# Subcommands:
#   tcheck [args...]      Run 10-Layer test protocol gate (,.py.test.protocol-gate.py)
#   repatch [args...]     Run non-destructive vault repatch/upgrade/rollback engine
#   rsi [args...]         Run Personal Spe-chan RSI engine (,.py.spe-chan.personal-rsi.py)
#   audit [args...]       Run 5-Layer public release auditor
#   bootstrap [args...]   Run packages/ai-stack/bootstrap-ai-stack.py
#   token-tools [args...] Run ,.py.cli.token-tools.py directly
#   sha|id|links|skeleton|slice|diff|twiki|tgrep|hsearch|hsolve|list [args...]
#                         Dispatch to Rust vault-rs (fast path) or token-tools.py
# ==============================================================================
set -euo pipefail

export PYTHONUTF8=1
export PYTHONDONTWRITEBYTECODE=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -n "${OBSIDIAN_VAULT_ROOT:-}" && -d "${OBSIDIAN_VAULT_ROOT}" ]]; then
  VAULT_ROOT="$(cd "${OBSIDIAN_VAULT_ROOT}" && pwd)"
elif [[ -n "${VAULT_ROOT:-}" && -d "${VAULT_ROOT}" ]]; then
  VAULT_ROOT="$(cd "${VAULT_ROOT}" && pwd)"
else
  VAULT_ROOT="$(cd "${SCRIPT_DIR}/../../../.." && pwd)"
fi
export VAULT_ROOT
export OBSIDIAN_VAULT_ROOT="$VAULT_ROOT"

resolve_python() {
  if [[ -n "${VAULT_PYTHON:-}" && -x "${VAULT_PYTHON}" ]]; then
    printf '%s\n' "$VAULT_PYTHON"
    return 0
  fi
  if command -v python3 >/dev/null 2>&1; then
    command -v python3
    return 0
  fi
  if command -v python >/dev/null 2>&1; then
    command -v python
    return 0
  fi
  echo "[vaultcli] ERROR: python3 not found in PATH (set VAULT_PYTHON or install Python 3.10+)." >&2
  exit 1
}

usage() {
  cat <<'EOF'
vaultcli.sh -- Obsidian LLM-Wiki OS Unix CLI Wrapper

Usage:
  vaultcli.sh <command> [args...]

Commands:
  tcheck [args...]       Run 912-001.py/,.py.test.protocol-gate.py
  repatch [args...]      Run scripts/repatch_existing_vault.py
  rsi [args...]          Run 912-001.py/,.py.spe-chan.personal-rsi.py
  audit [args...]        Run scripts/audit_public_release.py
  bootstrap [args...]    Run packages/ai-stack/bootstrap-ai-stack.py
  token-tools [args...]  Run 912-001.py/,.py.cli.token-tools.py
  sha|id|links|skeleton|slice|diff|twiki|tgrep|hsearch|hsolve|list [args...]
                         Token-saving CLI tools (uses Rust vault-rs if compiled)
  -h, --help             Show this help message
EOF
}

if [[ $# -lt 1 ]]; then
  usage
  exit 0
fi

CMD="$1"
shift

PY_DIR="$VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py"
RUST_BIN="$VAULT_ROOT/900.maintenance/910.codey/914.data/_runtime/vault-rs/vault-rs"

case "$CMD" in
  -h|--help|help)
    usage
    exit 0
    ;;
  tcheck)
    PY_EXE="$(resolve_python)"
    TARGET_PY="$PY_DIR/,.py.test.protocol-gate.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$@"
    ;;
  repatch)
    PY_EXE="$(resolve_python)"
    TARGET_PY="$VAULT_ROOT/scripts/repatch_existing_vault.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$@"
    ;;
  rsi)
    PY_EXE="$(resolve_python)"
    TARGET_PY="$PY_DIR/,.py.spe-chan.personal-rsi.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$@"
    ;;
  audit)
    PY_EXE="$(resolve_python)"
    TARGET_PY="$VAULT_ROOT/scripts/audit_public_release.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$@"
    ;;
  bootstrap)
    PY_EXE="$(resolve_python)"
    TARGET_PY="$VAULT_ROOT/packages/ai-stack/bootstrap-ai-stack.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$@"
    ;;
  token-tools)
    PY_EXE="$(resolve_python)"
    TARGET_PY="$PY_DIR/,.py.cli.token-tools.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$@"
    ;;
  sha|id|links|skeleton|slice)
    if [[ "${VAULT_NO_RUST:-0}" != "1" && -x "$RUST_BIN" ]]; then
      exec "$RUST_BIN" "$CMD" "$@"
    fi
    PY_EXE="$(resolve_python)"
    TARGET_PY="$PY_DIR/,.py.cli.token-tools.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$CMD" "$@"
    ;;
  *)
    PY_EXE="$(resolve_python)"
    TARGET_PY="$PY_DIR/,.py.cli.token-tools.py"
    [[ -f "$TARGET_PY" ]] || { echo "[vaultcli] ERROR: missing $TARGET_PY" >&2; exit 1; }
    exec "$PY_EXE" -B -X utf8 "$TARGET_PY" "$CMD" "$@"
    ;;
esac
