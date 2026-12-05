#!/usr/bin/env bash
# ==============================================================================
# Obsidian LLM-Wiki OS -- macOS / Linux Bootstrap & Polyglot Toolchain Verifier
# ==============================================================================
# Usage:
#   ./bootstrap-unix.sh [--vault <path>] [--build-native] [--install-shims]
#                       [--check-ai] [--repatch-dry-run]
#
# Notes:
#   - Uses UTF-8 and disables Python bytecode (.pyc) generation.
#   - Rust vault-rs builds to external ${TMPDIR:-/tmp}/pub-vault-rs-target.
#   - Go vault-hub (912-003.go) uses Windows Win32 CIM APIs (Windows x64 only),
#     so it is skipped gracefully on macOS/Linux.
# ==============================================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_VAULT="$(cd "${SCRIPT_DIR}/../../../.." && pwd)"

VAULT_PATH="${OBSIDIAN_VAULT_ROOT:-${VAULT_ROOT:-$DEFAULT_VAULT}}"
BUILD_NATIVE=0
INSTALL_SHIMS=0
CHECK_AI=0
REPATCH_DRY_RUN=0

usage() {
  cat <<'EOF'
Obsidian LLM-Wiki OS -- Unix (macOS/Linux) Bootstrap

Options:
  --vault <path>       Target Obsidian vault root (default: OBSIDIAN_VAULT_ROOT, VAULT_ROOT, or auto-detected)
  --build-native       Build Rust vault-rs (vault-cli) into external tmp target and deploy to 914.data/_runtime/vault-rs/
  --install-shims      Install vaultcli/tcheck/token-tools shims into ${XDG_BIN_HOME:-$HOME/.local/bin}
  --check-ai           Run packages/ai-stack/bootstrap-ai-stack.py --check-only (read-only probe)
  --repatch-dry-run    Preview non-destructive repatch plan via scripts/repatch_existing_vault.py --dry-run
  -h, --help           Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --vault)
      [[ $# -ge 2 ]] || { echo "[ERROR] --vault requires a path argument" >&2; exit 2; }
      VAULT_PATH="$2"
      shift 2
      ;;
    --build-native)
      BUILD_NATIVE=1
      shift
      ;;
    --install-shims)
      INSTALL_SHIMS=1
      shift
      ;;
    --check-ai)
      CHECK_AI=1
      shift
      ;;
    --repatch-dry-run)
      REPATCH_DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "[ERROR] Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ ! -d "$VAULT_PATH" ]]; then
  echo "[ERROR] Vault directory does not exist: $VAULT_PATH" >&2
  exit 1
fi

VAULT_PATH="$(cd "$VAULT_PATH" && pwd)"
export VAULT_ROOT="$VAULT_PATH"
export OBSIDIAN_VAULT_ROOT="$VAULT_PATH"
export PYTHONUTF8=1
export PYTHONDONTWRITEBYTECODE=1

echo "=== Obsidian LLM-Wiki OS :: Unix Bootstrap ($(uname -s)/$(uname -m)) ==="
echo "VAULT_ROOT : $VAULT_ROOT"

PY_BIN=""
if [[ -n "${VAULT_PYTHON:-}" && -x "${VAULT_PYTHON}" ]]; then
  PY_BIN="$VAULT_PYTHON"
elif command -v python3 >/dev/null 2>&1; then
  PY_BIN="$(command -v python3)"
elif command -v python >/dev/null 2>&1; then
  PY_BIN="$(command -v python)"
fi

probe_tool() {
  local label="$1"
  local cmd="$2"
  shift 2
  if command -v "$cmd" >/dev/null 2>&1; then
    local ver
    ver="$("$cmd" "$@" 2>&1 | head -n 1 || true)"
    printf "[OK]      %-10s : %s\n" "$label" "${ver:-installed}"
    return 0
  else
    printf "[MISSING] %-10s : not found in PATH\n" "$label"
    return 1
  fi
}

HAS_PY=0
HAS_CARGO=0
HAS_NODE=0
HAS_OLLAMA=0

if [[ -n "$PY_BIN" ]]; then
  printf "[OK]      %-10s : %s (%s)\n" "Python" "$("$PY_BIN" --version 2>&1 | head -n 1)" "$PY_BIN"
  HAS_PY=1
else
  printf "[MISSING] %-10s : python3 not found in PATH\n" "Python"
fi

probe_tool "Node.js" "node" --version && HAS_NODE=1 || true
probe_tool "Rust"    "cargo" --version && HAS_CARGO=1 || true
probe_tool "Ollama"  "ollama" --version && HAS_OLLAMA=1 || true

if [[ "$BUILD_NATIVE" -eq 1 ]]; then
  RS_DIR="$VAULT_ROOT/900.maintenance/910.codey/912.vein/912-002.rs"
  RT_RS="$VAULT_ROOT/900.maintenance/910.codey/914.data/_runtime/vault-rs"
  if [[ "$HAS_CARGO" -eq 1 && -f "$RS_DIR/Cargo.toml" ]]; then
    RS_TARGET="${TMPDIR:-/tmp}/pub-vault-rs-target"
    echo ""
    echo "[BUILD] Rust vault-rs (external target: $RS_TARGET)..."
    cargo build --release --manifest-path "$RS_DIR/Cargo.toml" --target-dir "$RS_TARGET" -p vault-cli
    mkdir -p "$RT_RS"
    cp -f "$RS_TARGET/release/vault-rs" "$RT_RS/vault-rs"
    chmod +x "$RT_RS/vault-rs"
    echo "[OK] Deployed $RT_RS/vault-rs"
  else
    echo "[SKIP] Rust build skipped (cargo missing or $RS_DIR/Cargo.toml absent)."
  fi
  echo "[INFO] Go vault-hub (912-003.go) is Windows x64 only (Win32 CIM); skipped on $(uname -s)."
fi

if [[ "$INSTALL_SHIMS" -eq 1 ]]; then
  SHIM_DIR="${XDG_BIN_HOME:-$HOME/.local/bin}"
  mkdir -p "$SHIM_DIR"
  VAULTCLI_SH="$SCRIPT_DIR/vaultcli.sh"
  chmod +x "$SCRIPT_DIR/bootstrap-unix.sh" "$VAULTCLI_SH" 2>/dev/null || true

  install_shim() {
    local name="$1"
    local subcmd="$2"
    local target="$SHIM_DIR/$name"
    cat >"$target" <<EOF
#!/usr/bin/env bash
set -euo pipefail
export VAULT_ROOT="${VAULT_ROOT}"
export OBSIDIAN_VAULT_ROOT="${VAULT_ROOT}"
exec "${VAULTCLI_SH}" ${subcmd} "\$@"
EOF
    chmod +x "$target"
  }

  install_shim "vaultcli" ""
  install_shim "tcheck" "tcheck"
  install_shim "token-tools" "token-tools"
  install_shim "tsha" "sha"
  install_shim "tskeleton" "skeleton"
  install_shim "tslice" "slice"
  install_shim "tid" "id"
  install_shim "tlinks" "links"

  echo "[OK] Installed Unix shims in $SHIM_DIR"
  case ":$PATH:" in
    *":$SHIM_DIR:"*) echo "[OK] $SHIM_DIR is already in PATH." ;;
    *) echo "[HINT] Add to your shell profile: export PATH=\"$SHIM_DIR:\$PATH\"" ;;
  esac
fi

if [[ "$CHECK_AI" -eq 1 && "$HAS_PY" -eq 1 ]]; then
  AI_BOOT="$VAULT_ROOT/packages/ai-stack/bootstrap-ai-stack.py"
  if [[ -f "$AI_BOOT" ]]; then
    echo ""
    echo "[CHECK] Running packages/ai-stack/bootstrap-ai-stack.py --check-only..."
    "$PY_BIN" -B -X utf8 "$AI_BOOT" --check-only || true
  fi
fi

if [[ "$REPATCH_DRY_RUN" -eq 1 && "$HAS_PY" -eq 1 ]]; then
  REPATCH_PY="$VAULT_ROOT/scripts/repatch_existing_vault.py"
  if [[ -f "$REPATCH_PY" ]]; then
    echo ""
    echo "[DRY-RUN] Previewing repatch_existing_vault.py..."
    "$PY_BIN" -B -X utf8 "$REPATCH_PY" --target "$VAULT_ROOT" --dry-run
  fi
fi

echo ""
echo "Unix bootstrap check complete (python=${HAS_PY}, node=${HAS_NODE}, rust=${HAS_CARGO}, ollama=${HAS_OLLAMA})."
