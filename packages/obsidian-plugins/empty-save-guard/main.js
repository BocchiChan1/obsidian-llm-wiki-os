'use strict';

const obsidian = require('obsidian');

const MIN_BYTES = 32;
const BODY_GUARD_MIN_EXISTING_BYTES = 1500;
const BODY_COLLAPSE_KEEP_RATIO = 0.15; // Block if >85% of markdown body vanishes in a single save
const BODY_COLLAPSE_MAX_NEW_BYTES = 220;
const BODY_COLLAPSE_MAX_NEW_LINES = 3;
const NOTICE_THROTTLE_MS = 5000;
const BYPASS_WINDOW_MS = 15000;
const GUARD_LOG_FILENAME = 'blocked-saves.jsonl';

function utf8ByteLength(str) {
  if (typeof str !== 'string') return 0;
  if (typeof Buffer !== 'undefined' && typeof Buffer.byteLength === 'function') {
    return Buffer.byteLength(str, 'utf8');
  }
  if (typeof TextEncoder !== 'undefined') {
    return new TextEncoder().encode(str).length;
  }
  return str.length;
}

function isProtectedMarkdownPath(path) {
  if (typeof path !== 'string') return false;
  const norm = path.replace(/\\/g, '/').toLowerCase();
  if (!norm.endsWith('.md')) return false;
  if (norm.startsWith('.obsidian/') || norm.startsWith('.trash/') || norm.includes('/.trash/')) {
    return false;
  }
  return true;
}

function splitFrontmatterAndBody(text) {
  if (typeof text !== 'string') return { frontmatter: '', body: '' };
  const m = text.match(/^---\r?\n[\s\S]*?\r?\n---(?:\r?\n|$)/);
  if (!m) {
    return { frontmatter: '', body: text };
  }
  return {
    frontmatter: m[0],
    body: text.slice(m[0].length),
  };
}

function countNonEmptyLines(text) {
  if (typeof text !== 'string' || !text) return 0;
  let count = 0;
  const lines = text.split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    if (lines[i].trim().length > 0) count++;
  }
  return count;
}

/**
 * Pure deterministic guard evaluator (testable outside Obsidian).
 * Returns { block: boolean, reason: string, existingBodyBytes, newBodyBytes, dropPct }.
 */
function evaluateMarkdownWriteGuard(path, existingText, newData, opts = {}) {
  if (typeof newData !== 'string') {
    return { block: false, reason: 'non_string' };
  }
  const existingBytes = utf8ByteLength(existingText);
  const newBytes = utf8ByteLength(newData);

  // Guard 1: Zero-byte total wipe on any non-trivial file
  if (newData.length === 0 && existingBytes >= MIN_BYTES) {
    return {
      block: true,
      reason: 'zero_byte_wipe',
      existingBytes,
      newBytes: 0,
      existingBodyBytes: existingBytes,
      newBodyBytes: 0,
      dropPct: 100.0,
    };
  }

  // Guard 2: Catastrophic >85% markdown body collapse (even when YAML frontmatter remains intact)
  if (!isProtectedMarkdownPath(path)) {
    return { block: false, reason: 'not_markdown' };
  }
  if (opts && opts.bypassBodyGuard) {
    return { block: false, reason: 'user_bypass_active' };
  }

  const prev = splitFrontmatterAndBody(existingText);
  const next = splitFrontmatterAndBody(newData);
  const existingBodyBytes = utf8ByteLength(prev.body.trim());
  const newBodyBytes = utf8ByteLength(next.body.trim());

  if (existingBodyBytes < BODY_GUARD_MIN_EXISTING_BYTES) {
    return { block: false, reason: 'below_min_existing_body', existingBodyBytes, newBodyBytes };
  }

  const keepRatio = existingBodyBytes > 0 ? newBodyBytes / existingBodyBytes : 1.0;
  const newBodyLines = countNonEmptyLines(next.body);
  const isCollapsedBody =
    keepRatio < BODY_COLLAPSE_KEEP_RATIO &&
    (newBodyBytes <= BODY_COLLAPSE_MAX_NEW_BYTES || newBodyLines <= BODY_COLLAPSE_MAX_NEW_LINES);

  if (isCollapsedBody) {
    const dropPct = Math.round((1 - keepRatio) * 1000) / 10;
    return {
      block: true,
      reason: 'catastrophic_body_collapse',
      existingBytes,
      newBytes,
      existingBodyBytes,
      newBodyBytes,
      newBodyLines,
      dropPct,
    };
  }

  return { block: false, reason: 'ok', existingBodyBytes, newBodyBytes };
}

class EmptySaveGuard extends obsidian.Plugin {
  async onload() {
    const vault = this.app && this.app.vault;
    const adapter = vault && vault.adapter;

    this._allowLargeDeleteUntil = 0;
    this._lastNoticeAt = new Map();
    const configDir = (vault && vault.configDir) || '.obsidian';
    const guardLogPath = `${configDir}/plugins/empty-save-guard/${GUARD_LOG_FILENAME}`;

    const safeStat = async (path) => {
      if (!adapter || typeof adapter.stat !== 'function') return null;
      return adapter.stat(path).catch(() => null);
    };

    const safeRead = async (path) => {
      if (!adapter || typeof adapter.read !== 'function') return null;
      return adapter.read(path).catch(() => null);
    };

    const notifyThrottled = (key, msg, duration = 7000) => {
      const now = Date.now();
      const prev = this._lastNoticeAt.get(key) || 0;
      if (now - prev < NOTICE_THROTTLE_MS) return;
      this._lastNoticeAt.set(key, now);
      try {
        new obsidian.Notice(msg, duration);
      } catch (_e) {
        // Ignore notice errors in headless/unmounted environments.
      }
    };

    const logBlockedEvent = async (source, path, verdict) => {
      try {
        const entry = JSON.stringify({
          timestamp: new Date().toISOString(),
          source,
          path,
          reason: verdict.reason,
          existing_bytes: verdict.existingBytes,
          new_bytes: verdict.newBytes,
          existing_body_bytes: verdict.existingBodyBytes,
          new_body_bytes: verdict.newBodyBytes,
          new_body_lines: verdict.newBodyLines,
          drop_pct: verdict.dropPct,
        }) + '\n';
        if (adapter && typeof adapter.append === 'function') {
          await adapter.append(guardLogPath, entry).catch(() => {});
        }
      } catch (_e) {
        // Never break Obsidian write lifecycle due to telemetry append errors.
      }
    };

    const inspectTextWrite = async (source, path, data) => {
      if (typeof data !== 'string' || !path) return { block: false };

      const stat = await safeStat(path);
      if (!stat) return { block: false };

      // Fast path 1: zero-byte wipe check (no disk read required)
      if (data.length === 0 && stat.size >= MIN_BYTES) {
        return {
          block: true,
          reason: 'zero_byte_wipe',
          existingBytes: stat.size,
          newBytes: 0,
          existingBodyBytes: stat.size,
          newBodyBytes: 0,
          dropPct: 100.0,
        };
      }

      // Fast path 2: only read existing markdown file if total size dropped sharply (< 45% of existing)
      if (!isProtectedMarkdownPath(path)) return { block: false };
      if (stat.size < BODY_GUARD_MIN_EXISTING_BYTES) return { block: false };
      const incomingBytes = utf8ByteLength(data);
      if (incomingBytes >= stat.size * 0.45) return { block: false };

      const existingText = await safeRead(path);
      if (typeof existingText !== 'string') return { block: false };

      const bypassActive = Date.now() < this._allowLargeDeleteUntil;
      return evaluateMarkdownWriteGuard(path, existingText, data, { bypassBodyGuard: bypassActive });
    };

    const handleBlocked = async (source, fileOrPath, verdict) => {
      const path = typeof fileOrPath === 'string' ? fileOrPath : (fileOrPath && fileOrPath.path) || '';
      const name = typeof fileOrPath === 'string' ? path.split('/').pop() : (fileOrPath && fileOrPath.name) || path;
      console.warn(
        `[empty-save-guard] BLOCKED ${source} (${verdict.reason}) on ${path}:`,
        `body ${verdict.existingBodyBytes}B -> ${verdict.newBodyBytes}B (-${verdict.dropPct}%)`
      );
      if (verdict.reason === 'catastrophic_body_collapse') {
        notifyThrottled(
          path,
          `Empty Save Guard: 본문 급감 저장 차단 (${name}: ${verdict.existingBodyBytes}B → ${verdict.newBodyBytes}B, -${verdict.dropPct}%). 의도적 삭제는 명령 팔레트 '15초 일시 해제' 후 저장하세요.`,
          8000
        );
      } else {
        notifyThrottled(path, `Empty Save Guard: blocked zero-byte wipe of ${name}`, 5000);
      }
      await logBlockedEvent(source, path, verdict);
    };

    // 1. Wrap vault.modify
    const inFlightModifyPaths = new Set();
    if (vault && typeof vault.modify === 'function') {
      this._origModifyRaw = vault.modify;
      const origModify = vault.modify.bind(vault);
      vault.modify = async (file, data, options) => {
        const fp = file && file.path ? String(file.path) : '';
        try {
          if (fp) {
            const verdict = await inspectTextWrite('vault.modify', fp, data);
            if (verdict.block) {
              await handleBlocked('vault.modify', file, verdict);
              return;
            }
            inFlightModifyPaths.add(fp);
          }
        } catch (_e) {
          // Keep original write path alive if guard inspection fails.
        }
        try {
          return await origModify(file, data, options);
        } finally {
          if (fp) inFlightModifyPaths.delete(fp);
        }
      };
    }

    // 2. Wrap vault.process (atomic read-modify-write used by Obsidian 1.1+ & plugins)
    if (vault && typeof vault.process === 'function') {
      this._origProcessRaw = vault.process;
      const origProcess = vault.process.bind(vault);
      vault.process = async (file, fn, options) => {
        if (!file || !file.path || typeof fn !== 'function') {
          return origProcess(file, fn, options);
        }
        const wrappedFn = (existingText) => {
          const nextText = fn(existingText);
          try {
            if (typeof existingText === 'string' && typeof nextText === 'string') {
              const bypassActive = Date.now() < this._allowLargeDeleteUntil;
              const verdict = evaluateMarkdownWriteGuard(file.path, existingText, nextText, {
                bypassBodyGuard: bypassActive,
              });
              if (verdict.block) {
                handleBlocked('vault.process', file, verdict);
                return existingText;
              }
            }
          } catch (_e) {
            // Fall through safely.
          }
          return nextText;
        };
        return origProcess(file, wrappedFn, options);
      };
    }

    // 3. Wrap vault.modifyBinary
    if (vault && typeof vault.modifyBinary === 'function') {
      this._origModifyBinaryRaw = vault.modifyBinary;
      const origModifyBinary = vault.modifyBinary.bind(vault);
      vault.modifyBinary = async (file, data, options) => {
        try {
          if (data && data.byteLength === 0 && file && file.path) {
            const stat = await safeStat(file.path);
            if (stat && stat.size >= MIN_BYTES) {
              console.warn('[empty-save-guard] BLOCKED empty binary write to', file.path);
              notifyThrottled(file.path, `Empty Save Guard: blocked binary wipe of ${file.name || file.path}`, 5000);
              return;
            }
          }
        } catch (_e) {
          // Fall through to the original method.
        }
        return origModifyBinary(file, data, options);
      };
    }

    // 4. Wrap adapter.write (lowest-level safeguard against editor/plugin direct adapter writes)
    if (adapter && typeof adapter.write === 'function') {
      this._origWriteRaw = adapter.write;
      const origWrite = adapter.write.bind(adapter);
      this._adapter = adapter;
      adapter.write = async (path, data, options) => {
        try {
          if (typeof path === 'string' && path !== guardLogPath && !inFlightModifyPaths.has(path)) {
            const verdict = await inspectTextWrite('adapter.write', path, data);
            if (verdict.block) {
              await handleBlocked('adapter.write', path, verdict);
              return;
            }
          }
        } catch (_e) {
          // Fall through to the original method.
        }
        return origWrite(path, data, options);
      };
    }

    // Command 1: Intentional 15-second escape hatch for deliberate large deletions
    if (typeof this.addCommand === 'function') {
      this.addCommand({
        id: 'allow-large-delete-15s',
        name: '본문 대량 삭제 15초 일시 해제 (Allow large body deletion for 15s)',
        callback: () => {
          this._allowLargeDeleteUntil = Date.now() + BYPASS_WINDOW_MS;
          new obsidian.Notice('Empty Save Guard: 15초간 본문 대량 삭제 보호를 일시 해제했습니다.', 4000);
        },
      });

      // Command 2: Reload active note editor buffer cleanly from intact disk file
      this.addCommand({
        id: 'reload-active-note-from-disk',
        name: '현재 노트를 디스크 원본으로 즉시 복원 (Reload active note from disk)',
        callback: async () => {
          const activeFile = this.app && this.app.workspace && this.app.workspace.getActiveFile && this.app.workspace.getActiveFile();
          if (!activeFile) {
            new obsidian.Notice('열려 있는 활성 노트가 없습니다.', 3000);
            return;
          }
          const diskText = await safeRead(activeFile.path);
          if (typeof diskText !== 'string') {
            new obsidian.Notice('디스크 파일을 읽지 못했습니다.', 3000);
            return;
          }
          const view = this.app.workspace.activeLeaf && this.app.workspace.activeLeaf.view;
          if (view && typeof view.setViewData === 'function') {
            view.setViewData(diskText, false);
            new obsidian.Notice(`디스크 원본으로 복원 완료 (${activeFile.name}, ${utf8ByteLength(diskText)}B)`, 4000);
          }
        },
      });
    }

    console.log(
      '[empty-save-guard] v1.1.0 loaded; blocking 0-byte wipes (>= ' +
        MIN_BYTES +
        'B) and >85% markdown body collapses (>= ' +
        BODY_GUARD_MIN_EXISTING_BYTES +
        'B)'
    );
  }

  onunload() {
    if (this._origModifyRaw) this.app.vault.modify = this._origModifyRaw;
    if (this._origProcessRaw) this.app.vault.process = this._origProcessRaw;
    if (this._origModifyBinaryRaw) this.app.vault.modifyBinary = this._origModifyBinaryRaw;
    if (this._origWriteRaw && this._adapter) this._adapter.write = this._origWriteRaw;
  }
}

EmptySaveGuard.splitFrontmatterAndBody = splitFrontmatterAndBody;
EmptySaveGuard.evaluateMarkdownWriteGuard = evaluateMarkdownWriteGuard;
EmptySaveGuard.isProtectedMarkdownPath = isProtectedMarkdownPath;

module.exports = EmptySaveGuard;
