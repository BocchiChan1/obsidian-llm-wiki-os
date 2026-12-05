package main

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"syscall"
)

// createNoWindow is the Windows CREATE_NO_WINDOW process creation flag (0x08000000).
const createNoWindow uint32 = 0x08000000

// execCommandHidden creates an *exec.Cmd configured to run silently on Windows
// without flashing a console window.
func execCommandHidden(ctx context.Context, name string, args ...string) *exec.Cmd {
	cmd := exec.CommandContext(ctx, name, args...)
	cmd.SysProcAttr = &syscall.SysProcAttr{
		HideWindow:    true,
		CreationFlags: createNoWindow,
	}
	return cmd
}

// isVaultRootDir checks whether dir is a valid vault anchor directory:
// base name is "space" (case-insensitive) and contains a regular AGENTS.md file.
func isVaultRootDir(dir string) bool {
	if dir == "" {
		return false
	}
	clean := filepath.Clean(dir)
	if !strings.EqualFold(filepath.Base(clean), "space") {
		return false
	}
	info, err := os.Stat(filepath.Join(clean, "AGENTS.md"))
	return err == nil && !info.IsDir()
}

// walkUpForVaultRoot walks upward from startDir looking for a directory whose
// base name is "space" and which contains AGENTS.md.
func walkUpForVaultRoot(startDir string) (string, bool) {
	if startDir == "" {
		return "", false
	}
	dir, err := filepath.Abs(startDir)
	if err != nil {
		return "", false
	}
	info, err := os.Stat(dir)
	if err == nil && !info.IsDir() {
		dir = filepath.Dir(dir)
	}
	for {
		if isVaultRootDir(dir) {
			return dir, true
		}
		parent := filepath.Dir(dir)
		if parent == dir {
			return "", false
		}
		dir = parent
	}
}

// findVaultRoot discovers the Obsidian vault root directory anchored by
// folder name "space" + "AGENTS.md".
func findVaultRoot(startDir string) (string, error) {
	if envRoot := strings.TrimSpace(os.Getenv("VAULT_ROOT")); envRoot != "" {
		if isVaultRootDir(envRoot) {
			return filepath.Clean(envRoot), nil
		}
		// Also accept VAULT_ROOT directly if it contains AGENTS.md even in custom test roots.
		if info, err := os.Stat(filepath.Join(envRoot, "AGENTS.md")); err == nil && !info.IsDir() {
			return filepath.Clean(envRoot), nil
		}
	}

	if startDir == "" {
		if cwd, err := os.Getwd(); err == nil {
			startDir = cwd
		}
	}
	if root, ok := walkUpForVaultRoot(startDir); ok {
		return root, nil
	}

	if exePath, err := os.Executable(); err == nil {
		if root, ok := walkUpForVaultRoot(filepath.Dir(exePath)); ok {
			return root, nil
		}
	}

	// Fallback: check current directory if it contains AGENTS.md + 900.maintenance
	if cwd, err := os.Getwd(); err == nil && cwd != "" {
		if info, err := os.Stat(filepath.Join(cwd, "AGENTS.md")); err == nil && !info.IsDir() {
			return filepath.Clean(cwd), nil
		}
	}

	return "", errors.New("vault root (space/AGENTS.md) not found")
}

// isRegularFile checks that path exists and is not a directory.
func isRegularFile(path string) bool {
	if path == "" {
		return false
	}
	info, err := os.Stat(path)
	return err == nil && !info.IsDir()
}

// findVaultRs locates vault-rs.exe inside the vault runtime directory,
// %LOCALAPPDATA%\VaultCli\bin, or PATH.
func findVaultRs(vaultRoot string) (string, error) {
	if envBin := strings.TrimSpace(os.Getenv("VAULT_RS_BIN")); envBin != "" {
		if isRegularFile(envBin) {
			return filepath.Clean(envBin), nil
		}
	}

	var candidates []string
	if vaultRoot != "" {
		candidates = append(candidates,
			filepath.Join(DirByID(vaultRoot, "8rhnifpzxq", "900.maintenance/910.codey/914.data"), "_runtime", "vault-rs", "vault-rs.exe"),
		)
	}
	if localAppData := strings.TrimSpace(os.Getenv("LOCALAPPDATA")); localAppData != "" {
		candidates = append(candidates,
			filepath.Join(localAppData, "VaultCli", "bin", "vault-rs.exe"),
		)
	}

	for _, c := range candidates {
		if isRegularFile(c) {
			return filepath.Clean(c), nil
		}
	}

	if looked, err := exec.LookPath("vault-rs.exe"); err == nil && isRegularFile(looked) {
		return filepath.Clean(looked), nil
	}
	if looked, err := exec.LookPath("vault-rs"); err == nil && isRegularFile(looked) {
		return filepath.Clean(looked), nil
	}

	return "", errors.New("vault-rs.exe not found in vault runtime, %LOCALAPPDATA%\\VaultCli\\bin, or PATH")
}

// runVaultRs executes vault-rs.exe with a hidden console window, capturing
// stdout and stderr separately so warnings never corrupt JSON stdout.
func runVaultRs(ctx context.Context, vaultRoot, vaultRsPath string, args ...string) ([]byte, error) {
	if vaultRsPath == "" {
		return nil, errors.New("vault-rs.exe path is empty")
	}
	cmd := execCommandHidden(ctx, vaultRsPath, args...)
	if vaultRoot != "" {
		cmd.Dir = vaultRoot
	}
	var stdout, stderr bytes.Buffer
	cmd.Stdout = &stdout
	cmd.Stderr = &stderr

	err := cmd.Run()
	out := bytes.TrimSpace(stdout.Bytes())
	if err != nil {
		errMsg := strings.TrimSpace(stderr.String())
		if len(errMsg) > 400 {
			errMsg = errMsg[:400] + "..."
		}
		if errMsg != "" {
			return nil, fmt.Errorf("vault-rs %s failed: %w (%s)", strings.Join(args, " "), err, errMsg)
		}
		return nil, fmt.Errorf("vault-rs %s failed: %w", strings.Join(args, " "), err)
	}
	return out, nil
}
