'use strict';
// Custom Plugin Manager (custom-plugin-manager) — Auto-built bundle
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const { execFileSync, execFile } = require('child_process');
const obsidian = require('obsidian');
const { Plugin, PluginSettingTab, ItemView, Modal, Setting, Notice } = obsidian;

// ===== MODULE: src/01_security_and_fs.js =====
// ============================================================================
// 01 · Security, Path-Jail, Atomic I/O, Manifest & Safety Gates
// ============================================================================

const CPM_PLUGIN_ID = 'custom-plugin-manager';
const CPM_VIEW_TYPE = 'custom-plugin-manager-view';
const CPM_BACKUP_DIR = '.cpm-backup';
const CPM_SAFE_FILES = ['main.js', 'manifest.json', 'styles.css'];
const CPM_FORBIDDEN_ID_NAMES = new Set([
  'con', 'prn', 'aux', 'nul',
  'com1', 'com2', 'com3', 'com4', 'com5', 'com6', 'com7', 'com8', 'com9',
  'lpt1', 'lpt2', 'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9',
]);
const CPM_VALID_ID_RE = /^[a-z0-9][a-z0-9_-]{1,63}$/i;
const CPM_SEMVER_RE = /^(\d+)\.(\d+)\.(\d+)(?:-[0-9A-Za-z.-]+)?$/;
const CPM_PROTO_KEYS = new Set(['__proto__', 'constructor', 'prototype']);
const CPM_DEAD_OLLAMA_RE = new RegExp(':' + '114' + '34\\b');
const CPM_MAX_JSON_BYTES = 16 * 1024 * 1024;
const CPM_MAX_MAIN_JS_BYTES = 25 * 1024 * 1024;

const DEFAULT_CPM_SETTINGS = {
  autoScanOnStartup: true,
  runTestsBeforeDeploy: true,
  hotReloadAfterUpdate: true,
  exportTelemetryJson: true,
  maxBackupsPerPlugin: 5,
  buildTimeoutMs: 60000,
  testTimeoutMs: 45000,
  customAuthors: ['gemini'],
  lastFleetScanAt: null,
  history: [],
};

function validatePluginId(rawId) {
  if (typeof rawId !== 'string') {
    return { ok: false, error: 'Plugin ID must be a string' };
  }
  const id = rawId.trim();
  if (!id || id !== rawId) {
    return { ok: false, error: 'Plugin ID contains leading/trailing whitespace or is empty' };
  }
  if (id.includes('\0') || id.includes('/') || id.includes('\\') || id.includes('..')) {
    return { ok: false, error: `Unsafe path traversal token in plugin ID: "${id}"` };
  }
  if (!CPM_VALID_ID_RE.test(id)) {
    return { ok: false, error: `Invalid plugin ID characters: "${id}"` };
  }
  if (CPM_FORBIDDEN_ID_NAMES.has(id.toLowerCase())) {
    return { ok: false, error: `Reserved OS filename cannot be plugin ID: "${id}"` };
  }
  return { ok: true, id };
}

function assertWithinRoot(rootDir, targetPath) {
  const absRoot = path.resolve(String(rootDir || ''));
  const absTarget = path.resolve(String(targetPath || ''));
  const normRoot = process.platform === 'win32' ? absRoot.toLowerCase() : absRoot;
  const normTarget = process.platform === 'win32' ? absTarget.toLowerCase() : absTarget;
  const prefix = normRoot.endsWith(path.sep) ? normRoot : normRoot + path.sep;
  if (normTarget !== normRoot && !normTarget.startsWith(prefix)) {
    throw new Error(`Path jail escape blocked: "${absTarget}" is outside "${absRoot}"`);
  }
  // Defeat symlink escape when path exists on disk
  if (fs.existsSync(absRoot) && fs.existsSync(absTarget)) {
    const realRoot = fs.realpathSync(absRoot);
    const realTarget = fs.realpathSync(absTarget);
    const rRoot = process.platform === 'win32' ? realRoot.toLowerCase() : realRoot;
    const rTarget = process.platform === 'win32' ? realTarget.toLowerCase() : realTarget;
    const rPrefix = rRoot.endsWith(path.sep) ? rRoot : rRoot + path.sep;
    if (rTarget !== rRoot && !rTarget.startsWith(rPrefix)) {
      throw new Error(`Symlink escape blocked: "${realTarget}" escapes "${realRoot}"`);
    }
  }
  return absTarget;
}

function sha256File(filePath) {
  if (!filePath || !fs.existsSync(filePath)) return null;
  const buf = fs.readFileSync(filePath);
  return crypto.createHash('sha256').update(buf).digest('hex');
}

function sha12File(filePath) {
  const full = sha256File(filePath);
  return full ? full.slice(0, 12) : null;
}

function safeJsonParse(rawText) {
  const clean = String(rawText || '').replace(/^\uFEFF/, '');
  return JSON.parse(clean, (key, val) => {
    if (CPM_PROTO_KEYS.has(key)) return undefined;
    return val;
  });
}

function safeJsonRead(filePath) {
  if (!filePath || !fs.existsSync(filePath)) return { ok: false, error: 'File not found', data: null };
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const st = fs.statSync(filePath);
      if (st.size > CPM_MAX_JSON_BYTES) return { ok: false, error: `JSON exceeds safety cap (${st.size} bytes)`, data: null };
      const data = safeJsonParse(fs.readFileSync(filePath, 'utf8'));
      return { ok: true, error: null, data };
    } catch (e) {
      const msg = String((e && e.message) || e);
      if (attempt === 0 && /Unexpected end of JSON|Unexpected token/i.test(msg)) {
        const until = Date.now() + 30;
        while (Date.now() < until) {}
        continue;
      }
      return { ok: false, error: `JSON parse failed: ${msg}`, data: null };
    }
  }
  return { ok: false, error: 'JSON read failed', data: null };
}

function atomicWriteBuffer(targetPath, buf, opsOverride) {
  const ops = opsOverride || fs;
  const dir = path.dirname(targetPath);
  if (!fs.existsSync(dir)) fs.mkdirSync(dir, { recursive: true });
  const rand = crypto.randomBytes(4).toString('hex');
  const tmpPath = `${targetPath}.cpm-tmp-${process.pid || 0}-${rand}`;
  try {
    ops.writeFileSync(tmpPath, buf);
    let lastErr = null;
    for (let attempt = 0; attempt < 3; attempt++) {
      try {
        ops.renameSync(tmpPath, targetPath);
        lastErr = null;
        break;
      } catch (renErr) {
        lastErr = renErr;
        const code = renErr && renErr.code;
        if (code !== 'EPERM' && code !== 'EBUSY' && code !== 'EACCES') break;
        const until = Date.now() + 25 * (attempt + 1);
        while (Date.now() < until) {}
      }
    }
    if (lastErr) throw lastErr;
  } catch (err) {
    try {
      if (fs.existsSync(tmpPath)) fs.unlinkSync(tmpPath);
    } catch (_) {}
    throw err;
  }
}

function atomicWriteText(targetPath, text, opsOverride) {
  const lf = String(text).replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  atomicWriteBuffer(targetPath, Buffer.from(lf, 'utf8'), opsOverride);
}

function sanitizeSettings(raw) {
  const out = Object.assign({}, DEFAULT_CPM_SETTINGS, {
    customAuthors: DEFAULT_CPM_SETTINGS.customAuthors.slice(),
    history: [],
  });
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return out;

  const boolKeys = ['autoScanOnStartup', 'runTestsBeforeDeploy', 'hotReloadAfterUpdate', 'exportTelemetryJson'];
  for (let i = 0; i < boolKeys.length; i++) {
    const k = boolKeys[i];
    if (typeof raw[k] === 'boolean') out[k] = raw[k];
  }
  const numRanges = {
    maxBackupsPerPlugin: [1, 20],
    buildTimeoutMs: [5000, 180000],
    testTimeoutMs: [5000, 180000],
  };
  for (const [k, [lo, hi]] of Object.entries(numRanges)) {
    const v = Number(raw[k]);
    if (Number.isFinite(v)) out[k] = Math.min(hi, Math.max(lo, Math.round(v)));
  }
  if (Array.isArray(raw.customAuthors)) {
    const clean = raw.customAuthors
      .filter((x) => typeof x === 'string' && x.trim().length > 0 && x.trim().length <= 40)
      .map((x) => x.trim().toLowerCase());
    if (clean.length > 0) out.customAuthors = Array.from(new Set(clean));
  }
  if (typeof raw.lastFleetScanAt === 'string' && raw.lastFleetScanAt.length <= 64) {
    out.lastFleetScanAt = raw.lastFleetScanAt;
  }
  if (Array.isArray(raw.history)) {
    out.history = raw.history
      .filter((x) => x && typeof x === 'object' && !Array.isArray(x))
      .slice(-60)
      .map((x) => ({
        at: String(x.at || '').slice(0, 40),
        action: String(x.action || '').slice(0, 40),
        pluginId: String(x.pluginId || '').slice(0, 64),
        ok: Boolean(x.ok),
        detail: String(x.detail || '').slice(0, 200),
      }));
  }
  return out;
}

function validateManifestObject(mf, expectedId, allowedAuthors) {
  const errors = [];
  if (!mf || typeof mf !== 'object' || Array.isArray(mf)) {
    return { ok: false, errors: ['manifest.json is not a plain JSON object'] };
  }
  const idCheck = validatePluginId(mf.id);
  if (!idCheck.ok) errors.push(idCheck.error);
  if (expectedId && mf.id !== expectedId) {
    errors.push(`manifest.id "${mf.id}" does not match folder "${expectedId}"`);
  }
  if (!CPM_SEMVER_RE.test(String(mf.version || ''))) {
    errors.push(`Invalid SemVer version "${mf.version}"`);
  }
  const name = String(mf.name || '').trim();
  if (!name) errors.push('manifest.name is empty');
  if (/^Vault\s+/i.test(name)) errors.push(`Forbidden "Vault " prefix in display name "${name}"`);
  if (/[가-힣]/.test(name) && !/\(모바일 버전\)$/.test(name)) {
    errors.push(`Hangul not allowed in PC display name "${name}"`);
  }
  const author = String(mf.author || '').trim().toLowerCase();
  const allowSet = new Set((allowedAuthors || ['gemini']).map((x) => String(x).toLowerCase()));
  if (!allowSet.has(author)) {
    errors.push(`manifest.author "${mf.author}" is not in allowed custom authors (${Array.from(allowSet).join(',')})`);
  }
  return { ok: errors.length === 0, errors };
}

function resolveNodeExecutable() {
  if (process.execPath && /(?:^|[\\/])node(?:\.exe)?$/i.test(process.execPath)) {
    return process.execPath;
  }
  return 'node';
}

function validateMainJsSafety(mainJsPath) {
  const errors = [];
  if (!mainJsPath || !fs.existsSync(mainJsPath)) {
    return { ok: false, errors: ['main.js does not exist'] };
  }
  const st = fs.statSync(mainJsPath);
  if (st.size < 64) errors.push(`main.js suspiciously small (${st.size} bytes < 64B)`);
  if (st.size > CPM_MAX_MAIN_JS_BYTES) errors.push(`main.js exceeds size safety limit (${st.size} bytes)`);

  let code = '';
  try {
    code = fs.readFileSync(mainJsPath, 'utf8');
  } catch (e) {
    return { ok: false, errors: [`Cannot read main.js: ${e && e.message || e}`] };
  }

  if (/Object\.prototype\.[A-Za-z_$][A-Za-z0-9_$]*\s*=/.test(code) || /defineProperty\s*\(\s*Object\.prototype\b/.test(code)) {
    errors.push('Blocked Object.prototype pollution pattern in main.js');
  }
  if (CPM_DEAD_OLLAMA_RE.test(code)) {
    errors.push('Blocked dead Ollama local port endpoint in main.js');
  }

  // V8 syntax verification (zero CMD flash via windowsHide: true)
  try {
    execFileSync(resolveNodeExecutable(), ['--check', mainJsPath], { stdio: 'pipe', timeout: 10000, windowsHide: true });
  } catch (e) {
    const msg = String((e && e.stderr) || (e && e.message) || e).trim().slice(0, 220);
    errors.push(`V8 syntax parse failed: ${msg}`);
  }
  return { ok: errors.length === 0, errors, sizeBytes: st.size };
}

function validateStylesCssSafety(cssPath) {
  const warnings = [];
  if (!cssPath || !fs.existsSync(cssPath)) return { ok: true, warnings };
  try {
    const css = fs.readFileSync(cssPath, 'utf8').replace(/\/\*[\s\S]*?\*\//g, '');
    if (/transition\s*:\s*all\b/i.test(css)) warnings.push('CSS anti-pattern: transition: all');
    if (new RegExp('backdrop-' + 'filter\\s*:\\s*blur\\s*\\(', 'i').test(css)) warnings.push('CSS anti-pattern: backdrop-' + 'filter blur()');
  } catch (_) {}
  return { ok: warnings.length === 0, warnings };
}

function validateMobileProjection(mobileDir, pluginId) {
  const issues = [];
  if (!mobileDir || !fs.existsSync(mobileDir)) return { exists: false, ok: true, issues: [], version: null, sizeBytes: 0 };
  const mfRes = safeJsonRead(path.join(mobileDir, 'manifest.json'));
  const mainPath = path.join(mobileDir, 'main.js');
  const version = mfRes.ok && mfRes.data ? String(mfRes.data.version || '') : null;

  if (!mfRes.ok) issues.push(`mobile manifest.json invalid: ${mfRes.error}`);
  if (!fs.existsSync(mainPath)) {
    issues.push('mobile main.js missing');
    return { exists: true, ok: false, issues, version, sizeBytes: 0 };
  }
  const st = fs.statSync(mainPath);
  const code = fs.readFileSync(mainPath, 'utf8');
  const badNode = code.match(/require\s*\(\s*['"](?:fs|child_process|electron|http|https|net|os)['"]\s*\)/g);
  if (badNode) {
    issues.push(`desktop-only Node require in mobile: ${Array.from(new Set(badNode)).join(', ')}`);
  }
  if (pluginId === 'vault-file-tree' && st.size >= 102400) {
    issues.push(`mobile vault-file-tree >= 100KB (${st.size}B)`);
  }
  try {
    execFileSync(resolveNodeExecutable(), ['--check', mainPath], {
      stdio: 'pipe',
      timeout: 10000,
      windowsHide: true,
    });
  } catch (e) {
    issues.push(`mobile V8 parse failed: ${String(e && e.message || e).slice(0, 120)}`);
  }
  return { exists: true, ok: issues.length === 0, issues, version, sizeBytes: st.size };
}

async function validateMainJsSafetyAsync(mainJsPath) {
  const errors = [];
  if (!mainJsPath || !fs.existsSync(mainJsPath)) {
    return { ok: false, errors: ['main.js does not exist'] };
  }
  const st = fs.statSync(mainJsPath);
  if (st.size < 64) errors.push(`main.js suspiciously small (${st.size} bytes < 64B)`);
  if (st.size > CPM_MAX_MAIN_JS_BYTES) errors.push(`main.js exceeds size safety limit (${st.size} bytes)`);

  let code = '';
  try {
    code = fs.readFileSync(mainJsPath, 'utf8');
  } catch (e) {
    return { ok: false, errors: [`Cannot read main.js: ${(e && e.message) || e}`] };
  }
  if (/Object\.prototype\.[A-Za-z_$][A-Za-z0-9_$]*\s*=/.test(code) || /defineProperty\s*\(\s*Object\.prototype\b/.test(code)) {
    errors.push('Blocked Object.prototype pollution pattern in main.js');
  }
  if (CPM_DEAD_OLLAMA_RE.test(code)) {
    errors.push('Blocked dead Ollama local port endpoint in main.js');
  }

  const checkRes = await runProcessSafe(resolveNodeExecutable(), ['--check', mainJsPath], path.dirname(mainJsPath), 10000);
  if (!checkRes.ok) {
    errors.push(`V8 syntax parse failed: ${(checkRes.stderr || checkRes.stdout || 'parse error').slice(0, 220)}`);
  }
  return { ok: errors.length === 0, errors, sizeBytes: st.size };
}

async function validateMobileProjectionAsync(mobileDir, pluginId) {
  const issues = [];
  if (!mobileDir || !fs.existsSync(mobileDir)) return { exists: false, ok: true, issues: [], version: null, sizeBytes: 0 };
  const mfRes = safeJsonRead(path.join(mobileDir, 'manifest.json'));
  const mainPath = path.join(mobileDir, 'main.js');
  const version = mfRes.ok && mfRes.data ? String(mfRes.data.version || '') : null;

  if (!mfRes.ok) issues.push(`mobile manifest.json invalid: ${mfRes.error}`);
  if (!fs.existsSync(mainPath)) {
    issues.push('mobile main.js missing');
    return { exists: true, ok: false, issues, version, sizeBytes: 0 };
  }
  const st = fs.statSync(mainPath);
  const code = fs.readFileSync(mainPath, 'utf8');
  const badNode = code.match(/require\s*\(\s*['"](?:fs|child_process|electron|http|https|net|os)['"]\s*\)/g);
  if (badNode) {
    issues.push(`desktop-only Node require in mobile: ${Array.from(new Set(badNode)).join(', ')}`);
  }
  if (pluginId === 'vault-file-tree' && st.size >= 102400) {
    issues.push(`mobile vault-file-tree >= 100KB (${st.size}B)`);
  }
  const checkRes = await runProcessSafe(resolveNodeExecutable(), ['--check', mainPath], mobileDir, 10000);
  if (!checkRes.ok) {
    issues.push(`mobile V8 parse failed: ${(checkRes.stderr || 'parse error').slice(0, 120)}`);
  }
  return { exists: true, ok: issues.length === 0, issues, version, sizeBytes: st.size };
}

function bumpSemverString(ver, part) {
  const m = String(ver || '').trim().match(/^(\d+)\.(\d+)\.(\d+)(.*)$/);
  if (!m) return null;
  let maj = parseInt(m[1], 10);
  let min = parseInt(m[2], 10);
  let pat = parseInt(m[3], 10);
  const suffix = m[4] || '';
  if (part === 'major') { maj += 1; min = 0; pat = 0; }
  else if (part === 'minor') { min += 1; pat = 0; }
  else { pat += 1; }
  return `${maj}.${min}.${pat}${suffix}`;
}

function runProcessSafe(cmd, args, cwd, timeoutMs) {
  return new Promise((resolve) => {
    const t0 = Date.now();
    try {
      execFile(
        cmd,
        args,
        {
          cwd,
          timeout: Math.max(2000, Number(timeoutMs) || 45000),
          maxBuffer: 4 * 1024 * 1024,
          windowsHide: true,
          shell: process.platform === 'win32' && /\.(?:cmd|bat)$/i.test(cmd),
        },
        (err, stdout, stderr) => {
          const durationMs = Date.now() - t0;
          const outText = String(stdout || '').trim();
          const errText = String(stderr || '').trim();
          if (err) {
            resolve({
              ok: false,
              code: typeof err.code === 'number' ? err.code : 1,
              killed: Boolean(err.killed),
              durationMs,
              stdout: outText.slice(-1500),
              stderr: (errText || err.message || String(err)).slice(-1500),
            });
          } else {
            resolve({
              ok: true,
              code: 0,
              killed: false,
              durationMs,
              stdout: outText.slice(-1500),
              stderr: errText.slice(-1500),
            });
          }
        }
      );
    } catch (e) {
      resolve({
        ok: false,
        code: 1,
        killed: false,
        durationMs: Date.now() - t0,
        stdout: '',
        stderr: String(e && e.message || e),
      });
    }
  });
}

// ===== MODULE: src/02_fleet_scanner.js =====
// ============================================================================
// 02 · Global Custom (gemini) Plugin Fleet Scanner & SHA-256 Parity Analyzer
// ============================================================================

function resolveVaultPaths(app, overrideVaultRoot) {
  let vaultRoot = overrideVaultRoot || '';
  if (!vaultRoot && app && app.vault && app.vault.adapter) {
    const ad = app.vault.adapter;
    vaultRoot = typeof ad.getBasePath === 'function' ? ad.getBasePath() : ad.basePath || '';
  }
  if (!vaultRoot) return null;
  const absVault = path.resolve(vaultRoot);
  const livePluginsDir = path.join(absVault, '.obsidian', 'plugins');
  const communityPath = path.join(absVault, '.obsidian', 'community-plugins.json');

  // Discover 916.Tools & 919.logs dynamically under 900.Maintenance/910.Codey
  const codeyDir = path.join(absVault, '900.Maintenance', '910.Codey'); // R-FID-EXEMPT: runtime vault layout discovery
  const toolsDir = path.join(codeyDir, '916.Tools'); // R-FID-EXEMPT: runtime vault layout discovery
  const logsDir = path.join(codeyDir, '919.logs'); // R-FID-EXEMPT: runtime vault layout discovery
  let srcPluginsDir = path.join(toolsDir, '916-002.obsidian-plugins'); // R-FID-EXEMPT: source plugins root
  let mobilePluginsDir = path.join(toolsDir, '916-008.mobile-plugins'); // R-FID-EXEMPT: mobile plugins root

  if (fs.existsSync(toolsDir)) {
    try {
      for (const ent of fs.readdirSync(toolsDir, { withFileTypes: true })) {
        if (!ent.isDirectory()) continue;
        if (/obsidian-plugins$/i.test(ent.name)) srcPluginsDir = path.join(toolsDir, ent.name);
        if (/mobile-plugins$/i.test(ent.name)) mobilePluginsDir = path.join(toolsDir, ent.name);
      }
    } catch (_) {}
  }

  return {
    vaultRoot: absVault,
    livePluginsDir,
    communityPath,
    toolsDir,
    srcPluginsDir,
    mobilePluginsDir,
    logsDir,
  };
}

function discoverSourceMap(paths) {
  const byId = new Map();
  if (!paths || !fs.existsSync(paths.srcPluginsDir)) return byId;

  const scanContainer = (containerDir) => {
    if (!fs.existsSync(containerDir)) return;
    for (const ent of fs.readdirSync(containerDir, { withFileTypes: true })) {
      if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
      const dir = path.join(containerDir, ent.name);
      const mfPath = path.join(dir, 'manifest.json');
      if (!fs.existsSync(mfPath)) continue;
      const mfRes = safeJsonRead(mfPath);
      if (mfRes.ok && mfRes.data && mfRes.data.id) {
        byId.set(String(mfRes.data.id), dir);
      } else {
        // Preserve mapping by folder name even when source manifest.json is corrupt so alerts & rollback still catch it!
        byId.set(ent.name, dir);
      }
    }
  };

  scanContainer(paths.srcPluginsDir);
  return byId;
}

function findNewestSourceMtimeMs(dir) {
  let newest = 0;
  let newestFile = null;
  const subSrc = path.join(dir, 'src');
  if (!fs.existsSync(subSrc)) return { newestMs: 0, newestFile: null };

  const walk = (d, depth) => {
    if (depth > 4) return;
    for (const ent of fs.readdirSync(d, { withFileTypes: true })) {
      if (ent.name === 'node_modules' || ent.name.startsWith('.')) continue;
      const fp = path.join(d, ent.name);
      if (ent.isDirectory()) {
        walk(fp, depth + 1);
      } else if (/\.(?:js|ts|mjs|cjs|css|json)$/i.test(ent.name)) {
        const m = fs.statSync(fp).mtimeMs;
        if (m > newest) {
          newest = m;
          newestFile = path.relative(dir, fp).replace(/\\/g, '/');
        }
      }
    }
  };
  walk(subSrc, 0);
  return { newestMs: newest, newestFile };
}

function detectBuildAndTestTools(srcDir) {
  if (!srcDir || !fs.existsSync(srcDir)) {
    return { buildKind: null, buildFile: null, testFile: null };
  }
  let buildKind = null;
  let buildFile = null;
  if (fs.existsSync(path.join(srcDir, 'build.mjs'))) {
    buildKind = 'node-build-mjs';
    buildFile = 'build.mjs';
  } else if (fs.existsSync(path.join(srcDir, 'build.cjs'))) {
    buildKind = 'node-build-cjs';
    buildFile = 'build.cjs';
  } else if (fs.existsSync(path.join(srcDir, 'package.json'))) {
    const pkgRes = safeJsonRead(path.join(srcDir, 'package.json'));
    if (pkgRes.ok && pkgRes.data && pkgRes.data.scripts && pkgRes.data.scripts.build) {
      buildKind = 'npm-build';
      buildFile = 'package.json';
    }
  }

  let testFile = null;
  try {
    const entries = fs.readdirSync(srcDir).sort();
    for (let i = 0; i < entries.length; i++) {
      if (/^test_.*\.(?:cjs|mjs|js)$/i.test(entries[i])) {
        testFile = entries[i];
        break;
      }
    }
  } catch (_) {}

  return { buildKind, buildFile, testFile };
}

function listBackupsForPlugin(livePluginDir) {
  const bkRoot = path.join(livePluginDir, CPM_BACKUP_DIR);
  if (!fs.existsSync(bkRoot)) return [];
  const list = [];
  try {
    for (const ent of fs.readdirSync(bkRoot, { withFileTypes: true })) {
      if (!ent.isDirectory()) continue;
      const snapDir = path.join(bkRoot, ent.name);
      const metaRes = safeJsonRead(path.join(snapDir, 'meta.json'));
      const mtimeMs = fs.statSync(snapDir).mtimeMs;
      list.push({
        name: ent.name,
        dir: snapDir,
        mtimeMs,
        createdAt: (metaRes.ok && metaRes.data && metaRes.data.createdAt) || new Date(mtimeMs).toISOString(),
        version: (metaRes.ok && metaRes.data && metaRes.data.version) || '?',
        reason: (metaRes.ok && metaRes.data && metaRes.data.reason) || 'backup',
      });
    }
  } catch (_) {}
  list.sort((a, b) => b.mtimeMs - a.mtimeMs);
  return list;
}

function scanCustomPluginFleet(app, settings, overrideVaultRoot) {
  const paths = resolveVaultPaths(app, overrideVaultRoot);
  if (!paths || !fs.existsSync(paths.livePluginsDir)) {
    return { ok: false, error: 'Live .obsidian/plugins directory not found', scannedAt: new Date().toISOString(), entries: [], summary: {} };
  }

  const allowAuthors = new Set((settings && settings.customAuthors ? settings.customAuthors : ['gemini']).map((x) => x.toLowerCase()));
  const commRes = safeJsonRead(paths.communityPath);
  const enabledSet = new Set(commRes.ok && Array.isArray(commRes.data) ? commRes.data : []);
  const loadedPlugins = (app && app.plugins && app.plugins.plugins) || {};
  const sourceMap = discoverSourceMap(paths);

  const entries = [];
  const dirEntries = fs.readdirSync(paths.livePluginsDir, { withFileTypes: true });
  for (let i = 0; i < dirEntries.length; i++) {
    const ent = dirEntries[i];
    if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
    const id = ent.name;
    const liveDir = path.join(paths.livePluginsDir, id);
    const mfPath = path.join(liveDir, 'manifest.json');
    if (!fs.existsSync(mfPath)) continue;

    const mfRes = safeJsonRead(mfPath);
    const srcDir = sourceMap.get(id) || null;
    const author = mfRes.ok && mfRes.data ? String(mfRes.data.author || '').trim().toLowerCase() : '';
    if (!allowAuthors.has(author) && !srcDir) continue;

    const mf = mfRes.ok && mfRes.data ? mfRes.data : {};
    const liveMain = path.join(liveDir, 'main.js');
    const liveCss = path.join(liveDir, 'styles.css');
    const liveData = path.join(liveDir, 'data.json');
    const liveMainSha12 = sha12File(liveMain);
    const liveMfSha12 = sha12File(mfPath);
    const liveCssSha12 = sha12File(liveCss);
    const liveMainSizeKb = fs.existsSync(liveMain) ? Math.round((fs.statSync(liveMain).size / 1024) * 10) / 10 : 0;

    const alerts = [];
    if (!mfRes.ok) {
      alerts.push(`manifest.json parse error: ${mfRes.error}`);
    } else {
      const mVal = validateManifestObject(mf, id, Array.from(allowAuthors));
      if (!mVal.ok) alerts.push(...mVal.errors);
    }
    if (!fs.existsSync(liveMain)) alerts.push('main.js missing in live folder');
    if (fs.existsSync(liveData)) {
      const dRes = safeJsonRead(liveData);
      if (!dRes.ok) alerts.push(`live data.json corrupt: ${dRes.error}`);
    }

    // Source parity & unbuilt source detection
    let srcVersion = null;
    let srcMainSha12 = null;
    let srcMfSha12 = null;
    let srcCssSha12 = null;
    let unbuiltSourceNewer = false;
    let newestSourceFile = null;
    let driftFiles = [];
    const buildInfo = detectBuildAndTestTools(srcDir);

    if (srcDir) {
      const sMfPath = path.join(srcDir, 'manifest.json');
      const sMainPath = path.join(srcDir, 'main.js');
      const sCssPath = path.join(srcDir, 'styles.css');
      const sMfRes = safeJsonRead(sMfPath);
      if (!sMfRes.ok) {
        alerts.push(`source manifest.json corrupt: ${sMfRes.error}`);
      }
      srcVersion = sMfRes.ok && sMfRes.data ? String(sMfRes.data.version || '') : null;
      srcMainSha12 = sha12File(sMainPath);
      srcMfSha12 = sha12File(sMfPath);
      srcCssSha12 = sha12File(sCssPath);

      if (srcMainSha12 && liveMainSha12 && srcMainSha12 !== liveMainSha12) driftFiles.push('main.js');
      if (srcMfSha12 && liveMfSha12 && srcMfSha12 !== liveMfSha12) driftFiles.push('manifest.json');
      if (srcCssSha12 && liveCssSha12 && srcCssSha12 !== liveCssSha12) driftFiles.push('styles.css');

      const newest = findNewestSourceMtimeMs(srcDir);
      const refMtime = fs.existsSync(sMainPath)
        ? fs.statSync(sMainPath).mtimeMs
        : (fs.existsSync(liveMain) ? fs.statSync(liveMain).mtimeMs : 0);
      if (newest.newestMs > refMtime + 2000) {
        unbuiltSourceNewer = true;
        newestSourceFile = newest.newestFile;
      }
    }

    // Mobile projection check
    const mobileDir = path.join(paths.mobilePluginsDir, id);
    const mobileExists = fs.existsSync(mobileDir) && fs.existsSync(path.join(mobileDir, 'manifest.json'));
    const mobileMfRes = mobileExists ? safeJsonRead(path.join(mobileDir, 'manifest.json')) : { ok: false, data: null };
    const mobileVersion = mobileMfRes.ok && mobileMfRes.data ? String(mobileMfRes.data.version || '') : null;

    let status = 'STANDALONE';
    if (alerts.length > 0) status = 'ALERT';
    else if (srcDir && unbuiltSourceNewer) status = 'NEEDS_BUILD';
    else if (srcDir && driftFiles.length > 0) status = 'NEEDS_DEPLOY';
    else if (srcDir) status = 'SYNCED';

    const backups = listBackupsForPlugin(liveDir);

    entries.push({
      id,
      name: String(mf.name || id),
      version: String(mf.version || '?'),
      author: String(mf.author || '?'),
      enabled: enabledSet.has(id),
      loaded: Boolean(loadedPlugins[id]),
      status,
      liveDir,
      liveMainSha12,
      liveMfSha12,
      liveCssSha12,
      liveMainSizeKb,
      hasDataJson: fs.existsSync(liveData),
      srcDir,
      srcVersion,
      srcMainSha12,
      driftFiles,
      unbuiltSourceNewer,
      newestSourceFile,
      buildKind: buildInfo.buildKind,
      buildFile: buildInfo.buildFile,
      testFile: buildInfo.testFile,
      mobileDir: mobileExists ? mobileDir : null,
      mobileVersion,
      backupCount: backups.length,
      latestBackup: backups[0] ? backups[0].name : null,
      alerts,
    });
  }

  entries.sort((a, b) => a.id.localeCompare(b.id));

  const summary = {
    total: entries.length,
    enabled: entries.filter((e) => e.enabled).length,
    synced: entries.filter((e) => e.status === 'SYNCED').length,
    needsUpdate: entries.filter((e) => e.status === 'NEEDS_BUILD' || e.status === 'NEEDS_DEPLOY').length,
    standalone: entries.filter((e) => e.status === 'STANDALONE').length,
    alerts: entries.filter((e) => e.status === 'ALERT').length,
    withSource: entries.filter((e) => Boolean(e.srcDir)).length,
    withMobile: entries.filter((e) => Boolean(e.mobileDir)).length,
  };

  return {
    ok: true,
    scannedAt: new Date().toISOString(),
    paths,
    entries,
    summary,
  };
}

// ===== MODULE: src/03_update_engine.js =====
// ============================================================================
// 03 · Mutex-Protected Build, Test-Gate, Atomic Deploy, Rollback & Fleet Audit
// ============================================================================

class CustomFleetUpdateEngine {
  constructor(app, getSettings, onLog, overrideVaultRoot) {
    this.app = app;
    this.getSettings = typeof getSettings === 'function' ? getSettings : () => DEFAULT_CPM_SETTINGS;
    this.onLog = typeof onLog === 'function' ? onLog : () => {};
    this.overrideVaultRoot = overrideVaultRoot || null;
    this._locks = new Set();
    this._batchActive = false;
    this._lastScan = null;
    this._deferredTimers = new Set();
  }

  _log(msg) {
    const line = `[${new Date().toISOString().slice(11, 19)}] ${msg}`;
    try { this.onLog(line); } catch (_) {}
  }

  dispose() {
    for (const h of this._deferredTimers) {
      try { clearTimeout(h); } catch (_) {}
    }
    this._deferredTimers.clear();
  }

  isLocked(pluginId) {
    return this._locks.has(pluginId);
  }

  scanFleet() {
    const res = scanCustomPluginFleet(this.app, this.getSettings(), this.overrideVaultRoot);
    if (res.ok) this._lastScan = res;
    return res;
  }

  _getEntry(pluginId) {
    const idCheck = validatePluginId(pluginId);
    if (!idCheck.ok) return { ok: false, error: idCheck.error, entry: null, paths: null };
    const scan = this.scanFleet();
    if (!scan.ok) return { ok: false, error: scan.error, entry: null, paths: null };
    const entry = scan.entries.find((e) => e.id === idCheck.id) || null;
    if (!entry) return { ok: false, error: `Custom plugin "${idCheck.id}" not found in fleet`, entry: null, paths: scan.paths };
    // Enforce path jail strictly
    assertWithinRoot(scan.paths.livePluginsDir, entry.liveDir);
    if (entry.srcDir) assertWithinRoot(scan.paths.toolsDir, entry.srcDir);
    return { ok: true, error: null, entry, paths: scan.paths };
  }

  backupPlugin(pluginId, reason) {
    const idCheck = validatePluginId(pluginId);
    if (!idCheck.ok) return { ok: false, error: idCheck.error };
    const found = this._getEntry(idCheck.id);
    if (!found.ok) return { ok: false, error: found.error };

    const { entry } = found;
    const liveDir = entry.liveDir;
    const bkRoot = path.join(liveDir, CPM_BACKUP_DIR);
    assertWithinRoot(liveDir, bkRoot);
    fs.mkdirSync(bkRoot, { recursive: true });

    const ts = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
    const verSlug = String(entry.version || '0.0.0').replace(/[^0-9A-Za-z._-]/g, '_');
    const rand = crypto.randomBytes(2).toString('hex');
    const snapName = `${verSlug}_${ts}_${rand}`;
    const snapDir = path.join(bkRoot, snapName);
    assertWithinRoot(bkRoot, snapDir);
    fs.mkdirSync(snapDir, { recursive: true });

    const backedFiles = {};
    for (let i = 0; i < CPM_SAFE_FILES.length; i++) {
      const rel = CPM_SAFE_FILES[i];
      const src = path.join(liveDir, rel);
      if (fs.existsSync(src)) {
        const buf = fs.readFileSync(src);
        atomicWriteBuffer(path.join(snapDir, rel), buf);
        backedFiles[rel] = crypto.createHash('sha256').update(buf).digest('hex');
      }
    }

    const dataJsonSha = sha256File(path.join(liveDir, 'data.json'));
    const meta = {
      pluginId: entry.id,
      version: entry.version,
      createdAt: new Date().toISOString(),
      reason: String(reason || 'manual-backup'),
      files: backedFiles,
      dataJsonSha256: dataJsonSha,
    };
    atomicWriteText(path.join(snapDir, 'meta.json'), JSON.stringify(meta, null, 2) + '\n');

    // Prune older snapshots beyond maxBackupsPerPlugin
    const maxBk = Math.max(1, Number(this.getSettings().maxBackupsPerPlugin) || 5);
    const allSnaps = listBackupsForPlugin(liveDir);
    for (let i = maxBk; i < allSnaps.length; i++) {
      try {
        assertWithinRoot(bkRoot, allSnaps[i].dir);
        fs.rmSync(allSnaps[i].dir, { recursive: true, force: true });
      } catch (_) {}
    }

    this._log(`BACKUP ${entry.id} v${entry.version} -> ${snapName}`);
    return { ok: true, pluginId: entry.id, snapshotName: snapName, snapDir, files: backedFiles, dataJsonSha };
  }

  async runBuild(entry) {
    if (!entry || !entry.srcDir) return { ok: false, error: 'No source directory registered for plugin' };
    if (!entry.buildKind) return { ok: true, skipped: true, reason: 'No build script (direct JS source)' };

    const timeoutMs = Number(this.getSettings().buildTimeoutMs) || 60000;
    const nodeBin = resolveNodeExecutable();
    this._log(`BUILD ${entry.id} (${entry.buildKind})...`);
    let res;
    if (entry.buildKind === 'node-build-mjs' || entry.buildKind === 'node-build-cjs') {
      res = await runProcessSafe(nodeBin, [entry.buildFile], entry.srcDir, timeoutMs);
    } else if (entry.buildKind === 'npm-build') {
      const npmCmd = process.platform === 'win32' ? 'npm.cmd' : 'npm';
      res = await runProcessSafe(npmCmd, ['run', 'build'], entry.srcDir, timeoutMs);
    } else {
      return { ok: false, error: `Unsupported buildKind: ${entry.buildKind}` };
    }
    this._log(`BUILD ${entry.id} ${res.ok ? 'PASS' : 'FAIL'} (${res.durationMs}ms)`);
    return res;
  }

  async runTests(entry) {
    if (!entry || !entry.srcDir || !entry.testFile) {
      return { ok: true, skipped: true, reason: 'No local unit test script found' };
    }
    const timeoutMs = Number(this.getSettings().testTimeoutMs) || 45000;
    const nodeBin = resolveNodeExecutable();
    this._log(`TEST ${entry.id} (${entry.testFile})...`);
    const res = await runProcessSafe(nodeBin, [entry.testFile], entry.srcDir, timeoutMs);
    this._log(`TEST ${entry.id} ${res.ok ? 'PASS' : 'FAIL'} (${res.durationMs}ms)`);
    return res;
  }

  async hotReloadPlugin(pluginId) {
    const pluginsMgr = this.app && this.app.plugins;
    if (!pluginsMgr || typeof pluginsMgr.disablePlugin !== 'function' || typeof pluginsMgr.enablePlugin !== 'function') {
      return { ok: false, skipped: true, reason: 'Obsidian plugin manager unavailable' };
    }
    if (pluginId === CPM_PLUGIN_ID) {
      const h = setTimeout(async () => {
        this._deferredTimers.delete(h);
        try {
          await pluginsMgr.disablePlugin(pluginId);
          await pluginsMgr.enablePlugin(pluginId);
        } catch (_) {}
      }, 150);
      this._deferredTimers.add(h);
      return { ok: true, deferredSelfReload: true };
    }
    try {
      const wasEnabled = pluginsMgr.enabledPlugins && pluginsMgr.enabledPlugins.has(pluginId);
      if (typeof pluginsMgr.loadManifests === 'function') {
        await pluginsMgr.loadManifests();
      }
      if (wasEnabled) {
        await pluginsMgr.disablePlugin(pluginId);
        await pluginsMgr.enablePlugin(pluginId);
      }
      return { ok: true, reloaded: Boolean(wasEnabled) };
    } catch (e) {
      return { ok: false, error: String(e && e.message || e) };
    }
  }

  async deployFromSource(pluginId, opts) {
    const options = opts || {};
    const idCheck = validatePluginId(pluginId);
    if (!idCheck.ok) return { ok: false, error: idCheck.error };
    if (this._locks.has(idCheck.id)) {
      return { ok: false, locked: true, error: `Operation already in progress for "${idCheck.id}"` };
    }

    this._locks.add(idCheck.id);
    let backupRes = null;
    try {
      const found = this._getEntry(idCheck.id);
      if (!found.ok) return { ok: false, error: found.error };
      const { entry } = found;
      if (!entry.srcDir) {
        return { ok: false, error: `Plugin "${entry.id}" has no mapped 916.Tools source directory` };
      }

      const settings = this.getSettings();
      const dataPath = path.join(entry.liveDir, 'data.json');
      const dataShaBefore = sha256File(dataPath);

      // Step 1: Always backup live BEFORE running build or touching any files!
      backupRes = this.backupPlugin(entry.id, 'pre-deploy');
      if (!backupRes.ok) return { ok: false, error: `Pre-deploy backup failed: ${backupRes.error}` };

      // Step 2: Optional build step (dry build first so we validate BEFORE touching live)
      if (options.runBuild !== false && entry.buildKind) {
        const buildRes = await this.runBuild(entry);
        if (!buildRes.ok) {
          // If a custom build script mutated live files before failing, auto-rollback immediately!
          let buildRolledBack = false;
          for (let i = 0; i < CPM_SAFE_FILES.length; i++) {
            const rel = CPM_SAFE_FILES[i];
            const prevSha = backupRes.files[rel] || null;
            const curSha = sha256File(path.join(entry.liveDir, rel));
            if (prevSha && curSha !== prevSha) {
              this._restoreSnapshotFiles(entry.liveDir, backupRes.snapDir);
              buildRolledBack = true;
              break;
            }
          }
          return {
            ok: false,
            stage: 'build',
            rolledBack: buildRolledBack,
            error: `Build failed: ${buildRes.stderr || buildRes.stdout}`,
            backup: backupRes.snapshotName,
          };
        }
      }

      // Step 3: Validate source manifest.json & main.js safety BEFORE touching live
      const srcManifestPath = path.join(entry.srcDir, 'manifest.json');
      const srcMainPath = path.join(entry.srcDir, 'main.js');
      assertWithinRoot(entry.srcDir, srcManifestPath);
      const mfRead = safeJsonRead(srcManifestPath);
      if (!mfRead.ok) {
        return { ok: false, stage: 'validate-manifest', error: `Source manifest.json invalid: ${mfRead.error}` };
      }
      const mfVal = validateManifestObject(mfRead.data, entry.id, settings.customAuthors);
      if (!mfVal.ok) {
        return { ok: false, stage: 'validate-manifest', error: `Manifest gate blocked deploy: ${mfVal.errors.join('; ')}` };
      }

      const hasSrcMain = fs.existsSync(srcMainPath);
      if (hasSrcMain) assertWithinRoot(entry.srcDir, srcMainPath);
      const mainToValidate = hasSrcMain ? srcMainPath : path.join(entry.liveDir, 'main.js');
      const jsVal = validateMainJsSafety(mainToValidate);
      if (!jsVal.ok) {
        if (!hasSrcMain) this._restoreSnapshotFiles(entry.liveDir, backupRes.snapDir);
        return { ok: false, stage: 'validate-main-js', error: `Safety gate blocked deploy: ${jsVal.errors.join('; ')}`, rolledBack: !hasSrcMain };
      }

      // Step 4: Pre-deploy automated unit test gate (blocks deploy on ANY test failure!)
      const shouldRunTests = options.runTests !== undefined ? Boolean(options.runTests) : Boolean(settings.runTestsBeforeDeploy);
      if (shouldRunTests && entry.testFile) {
        const testRes = await this.runTests(entry);
        if (!testRes.ok) {
          if (!hasSrcMain) this._restoreSnapshotFiles(entry.liveDir, backupRes.snapDir);
          return {
            ok: false,
            stage: 'test',
            error: `Pre-deploy tests failed (${entry.testFile}): ${testRes.stderr || testRes.stdout}`,
            rolledBack: !hasSrcMain,
          };
        }
      }

      // Step 5: Atomic deploy of CPM_SAFE_FILES ONLY (NEVER touch data.json!)
      const deployedFiles = [];
      try {
        for (let i = 0; i < CPM_SAFE_FILES.length; i++) {
          const rel = CPM_SAFE_FILES[i];
          const srcFile = path.join(entry.srcDir, rel);
          if (!fs.existsSync(srcFile)) continue;
          assertWithinRoot(entry.srcDir, srcFile);
          const destFile = path.join(entry.liveDir, rel);
          assertWithinRoot(entry.liveDir, destFile);
          const buf = fs.readFileSync(srcFile);
          atomicWriteBuffer(destFile, buf, options._fsOpsOverride);
          deployedFiles.push(rel);
        }
      } catch (writeErr) {
        // Automatic atomic rollback on ANY mid-deploy I/O error!
        this._restoreSnapshotFiles(entry.liveDir, backupRes.snapDir);
        this._log(`DEPLOY ${entry.id} FAILED mid-write -> AUTO-ROLLED BACK (${writeErr && writeErr.message})`);
        return {
          ok: false,
          stage: 'deploy-write',
          rolledBack: true,
          backup: backupRes.snapshotName,
          error: `Mid-deploy write error (rolled back cleanly): ${writeErr && writeErr.message || writeErr}`,
        };
      }

      // Step 6: Verify data.json remained 100% untouched byte-for-byte
      const dataShaAfter = sha256File(dataPath);
      if (dataShaBefore !== dataShaAfter) {
        return { ok: false, stage: 'data-integrity', error: 'Unexpected data.json mutation detected!' };
      }

      // Step 7: Optional Obsidian hot-reload
      let reloadRes = { ok: true, skipped: true };
      const shouldReload = options.hotReload !== undefined ? Boolean(options.hotReload) : Boolean(settings.hotReloadAfterUpdate);
      if (shouldReload) {
        reloadRes = await this.hotReloadPlugin(entry.id);
      }

      this._log(`DEPLOY ${entry.id} v${mfRead.data.version} OK (${deployedFiles.join(', ')})`);
      return {
        ok: true,
        pluginId: entry.id,
        version: mfRead.data.version,
        deployedFiles,
        backup: backupRes.snapshotName,
        reload: reloadRes,
        dataJsonUntouched: true,
      };
    } finally {
      this._locks.delete(idCheck.id);
    }
  }

  _restoreSnapshotFiles(liveDir, snapDir) {
    for (let i = 0; i < CPM_SAFE_FILES.length; i++) {
      const rel = CPM_SAFE_FILES[i];
      const bkFile = path.join(snapDir, rel);
      if (fs.existsSync(bkFile)) {
        const destFile = path.join(liveDir, rel);
        assertWithinRoot(liveDir, destFile);
        atomicWriteBuffer(destFile, fs.readFileSync(bkFile));
      }
    }
  }

  async rollbackPlugin(pluginId, snapshotName, opts) {
    const options = opts || {};
    const idCheck = validatePluginId(pluginId);
    if (!idCheck.ok) return { ok: false, error: idCheck.error };
    if (this._locks.has(idCheck.id)) {
      return { ok: false, locked: true, error: `Operation already in progress for "${idCheck.id}"` };
    }

    this._locks.add(idCheck.id);
    try {
      const found = this._getEntry(idCheck.id);
      if (!found.ok) return { ok: false, error: found.error };
      const { entry } = found;
      const bkRoot = path.join(entry.liveDir, CPM_BACKUP_DIR);
      const snaps = listBackupsForPlugin(entry.liveDir);
      if (snaps.length === 0) return { ok: false, error: `No backup snapshots available for "${entry.id}"` };

      let targetSnap = snaps[0];
      if (snapshotName) {
        if (typeof snapshotName !== 'string' || /[/\\]|\.\.|\0/.test(snapshotName)) {
          return { ok: false, error: `Unsafe snapshot name rejected: "${snapshotName}"` };
        }
        targetSnap = snaps.find((s) => s.name === snapshotName) || null;
        if (!targetSnap) return { ok: false, error: `Snapshot "${snapshotName}" not found` };
      }

      assertWithinRoot(bkRoot, targetSnap.dir);
      // Cryptographic tamper check against snapshot meta.json SHA-256 digests
      const metaRead = safeJsonRead(path.join(targetSnap.dir, 'meta.json'));
      if (metaRead.ok && metaRead.data && metaRead.data.files && typeof metaRead.data.files === 'object') {
        for (const [rel, expectedSha] of Object.entries(metaRead.data.files)) {
          if (!CPM_SAFE_FILES.includes(rel)) continue;
          const bkFile = path.join(targetSnap.dir, rel);
          assertWithinRoot(targetSnap.dir, bkFile);
          const actualSha = sha256File(bkFile);
          if (!actualSha || actualSha !== expectedSha) {
            return {
              ok: false,
              tampered: true,
              error: `Backup snapshot integrity failure (${rel} SHA-256 mismatch) — rollback aborted`,
            };
          }
        }
      }
      const bkMain = path.join(targetSnap.dir, 'main.js');
      if (fs.existsSync(bkMain)) {
        const jsVal = validateMainJsSafety(bkMain);
        if (!jsVal.ok) return { ok: false, error: `Backup snapshot main.js failed safety check: ${jsVal.errors.join('; ')}` };
      }

      const dataShaBefore = sha256File(path.join(entry.liveDir, 'data.json'));
      this._restoreSnapshotFiles(entry.liveDir, targetSnap.dir);
      const dataShaAfter = sha256File(path.join(entry.liveDir, 'data.json'));
      if (dataShaBefore !== dataShaAfter) {
        return { ok: false, error: 'data.json checksum changed unexpectedly during rollback' };
      }

      const shouldReload = options.hotReload !== undefined ? Boolean(options.hotReload) : Boolean(this.getSettings().hotReloadAfterUpdate);
      const reloadRes = shouldReload ? await this.hotReloadPlugin(entry.id) : { ok: true, skipped: true };
      this._log(`ROLLBACK ${entry.id} -> ${targetSnap.name} OK`);
      return { ok: true, pluginId: entry.id, snapshotName: targetSnap.name, restoredVersion: targetSnap.version, reload: reloadRes };
    } finally {
      this._locks.delete(idCheck.id);
    }
  }

  bumpVersion(pluginId, part) {
    return _cpmBumpVersion(this, pluginId, part);
  }

  quickScanReport() {
    return _cpmQuickScanReport(this);
  }

  async updateAllStale(opts) {
    if (this._batchActive) {
      return { ok: false, locked: true, error: 'Fleet batch update already in progress' };
    }
    this._batchActive = true;
    try {
      const scan = this.scanFleet();
      if (!scan.ok) return scan;
      const targets = scan.entries.filter((e) => e.srcDir && (e.status === 'NEEDS_BUILD' || e.status === 'NEEDS_DEPLOY'));
      // Defer self-update (custom-plugin-manager) strictly to the very end!
      targets.sort((a, b) => (a.id === CPM_PLUGIN_ID ? 1 : b.id === CPM_PLUGIN_ID ? -1 : a.id.localeCompare(b.id)));

      const results = [];
      for (let i = 0; i < targets.length; i++) {
        const t = targets[i];
        const res = await this.deployFromSource(t.id, opts);
        results.push({ id: t.id, ok: res.ok, version: res.version || t.version, error: res.error || null, deferredSelfReload: Boolean(res.reload && res.reload.deferredSelfReload) });
      }
      const updatedCount = results.filter((r) => r.ok).length;
      const failedCount = results.filter((r) => !r.ok).length;
      return { ok: failedCount === 0, checked: scan.entries.length, staleCount: targets.length, updatedCount, failedCount, results };
    } finally {
      this._batchActive = false;
    }
  }

  auditFullFleet() {
    return _cpmAuditFullFleetSync(this);
  }

  async auditFullFleetAsync() {
    return _cpmAuditFullFleetAsync(this);
  }
}

// ===== MODULE: src/03b_fleet_audit_and_bump.js =====
// ============================================================================
// 03b · Transactional SemVer Bump, Zero-Lag Startup Scan & Non-Blocking Audit
// ============================================================================

function _cpmBumpVersion(engine, pluginId, part) {
  const idCheck = validatePluginId(pluginId);
  if (!idCheck.ok) return { ok: false, error: idCheck.error };
  if (engine._locks.has(idCheck.id)) {
    return { ok: false, locked: true, error: `Operation in progress for "${idCheck.id}"` };
  }

  engine._locks.add(idCheck.id);
  try {
    const found = engine._getEntry(idCheck.id);
    if (!found.ok) return { ok: false, error: found.error };
    const { entry } = found;

    const liveMfPath = path.join(entry.liveDir, 'manifest.json');
    const prevLiveBytes = fs.readFileSync(liveMfPath);
    const mfRead = safeJsonRead(liveMfPath);
    if (!mfRead.ok) return { ok: false, error: mfRead.error };
    const oldVer = String(mfRead.data.version || '1.0.0');
    const newVer = bumpSemverString(oldVer, part || 'patch');
    if (!newVer) return { ok: false, error: `Cannot bump invalid semver "${oldVer}"` };

    mfRead.data.version = newVer;
    atomicWriteText(liveMfPath, JSON.stringify(mfRead.data, null, 2) + '\n');

    let syncedSource = false;
    if (entry.srcDir) {
      const srcMfPath = path.join(entry.srcDir, 'manifest.json');
      if (fs.existsSync(srcMfPath)) {
        try {
          assertWithinRoot(entry.srcDir, srcMfPath);
          const sRead = safeJsonRead(srcMfPath);
          if (!sRead.ok || !sRead.data) throw new Error(sRead.error || 'invalid source manifest');
          sRead.data.version = newVer;
          atomicWriteText(srcMfPath, JSON.stringify(sRead.data, null, 2) + '\n');
          syncedSource = true;
        } catch (srcErr) {
          atomicWriteBuffer(liveMfPath, prevLiveBytes);
          return {
            ok: false,
            rolledBack: true,
            error: `Source manifest bump failed (live reverted): ${(srcErr && srcErr.message) || srcErr}`,
          };
        }
      }
    }
    engine._log(`BUMP ${entry.id}: ${oldVer} -> ${newVer} (source=${syncedSource})`);
    return { ok: true, pluginId: entry.id, oldVersion: oldVer, newVersion: newVer, syncedSource };
  } finally {
    engine._locks.delete(idCheck.id);
  }
}

function _cpmExportReport(settings, paths, report) {
  if (settings.exportTelemetryJson && paths && fs.existsSync(paths.logsDir)) {
    try {
      const outPath = path.join(paths.logsDir, ',.json.custom-plugin-manager-status.json');
      atomicWriteText(outPath, JSON.stringify(report, null, 2) + '\n');
      report.telemetryPath = outPath;
    } catch (_) {}
  }
}

function _cpmQuickScanReport(engine) {
  const scan = engine.scanFleet();
  if (!scan.ok) return scan;
  const settings = engine.getSettings();
  const items = scan.entries.map((e) => {
    const cssVal = validateStylesCssSafety(path.join(e.liveDir, 'styles.css'));
    return {
      id: e.id,
      name: e.name,
      version: e.version,
      status: e.alerts.length > 0 ? 'FAIL' : e.status,
      liveMainSha12: e.liveMainSha12,
      liveMainSizeKb: e.liveMainSizeKb,
      hasSource: Boolean(e.srcDir),
      driftFiles: e.driftFiles,
      hasMobile: Boolean(e.mobileDir),
      mobileVersion: e.mobileVersion,
      backupCount: e.backupCount,
      issues: e.alerts.slice(),
      warnings: cssVal.warnings || [],
    };
  });
  const report = {
    pluginId: CPM_PLUGIN_ID,
    mode: 'quick-scan',
    auditedAt: new Date().toISOString(),
    vaultRoot: scan.paths.vaultRoot,
    summary: {
      total: items.length,
      passed: items.filter((x) => x.issues.length === 0).length,
      failed: items.filter((x) => x.issues.length > 0).length,
      needsUpdate: scan.summary.needsUpdate,
      synced: scan.summary.synced,
      standalone: scan.summary.standalone,
      withMobile: scan.summary.withMobile,
    },
    items,
  };
  _cpmExportReport(settings, scan.paths, report);
  engine._log(`QUICK-SCAN: ${report.summary.passed}/${report.summary.total} OK, ${report.summary.needsUpdate} stale`);
  return { ok: report.summary.failed === 0, report };
}

function _cpmAuditFullFleetSync(engine) {
  const scan = engine.scanFleet();
  if (!scan.ok) return scan;
  const settings = engine.getSettings();
  const auditItems = [];

  for (let i = 0; i < scan.entries.length; i++) {
    const e = scan.entries[i];
    const issues = e.alerts.slice();
    const jsVal = validateMainJsSafety(path.join(e.liveDir, 'main.js'));
    if (!jsVal.ok) issues.push(...jsVal.errors);
    const cssVal = validateStylesCssSafety(path.join(e.liveDir, 'styles.css'));

    let mobile = { exists: false, ok: true, issues: [], version: null, sizeBytes: 0 };
    if (e.mobileDir) {
      mobile = validateMobileProjection(e.mobileDir, e.id);
      if (!mobile.ok) issues.push(...mobile.issues.map((x) => `[mobile] ${x}`));
    }

    auditItems.push({
      id: e.id,
      name: e.name,
      version: e.version,
      status: issues.length > 0 ? 'FAIL' : e.status,
      liveMainSha12: e.liveMainSha12,
      liveMainSizeKb: e.liveMainSizeKb,
      hasSource: Boolean(e.srcDir),
      driftFiles: e.driftFiles,
      hasMobile: mobile.exists,
      mobileVersion: mobile.version,
      backupCount: e.backupCount,
      issues,
      warnings: cssVal.warnings || [],
    });
  }

  const report = {
    pluginId: CPM_PLUGIN_ID,
    mode: 'full-audit',
    auditedAt: new Date().toISOString(),
    vaultRoot: scan.paths.vaultRoot,
    summary: {
      total: auditItems.length,
      passed: auditItems.filter((x) => x.issues.length === 0).length,
      failed: auditItems.filter((x) => x.issues.length > 0).length,
      needsUpdate: scan.summary.needsUpdate,
      synced: scan.summary.synced,
      standalone: scan.summary.standalone,
      withMobile: scan.summary.withMobile,
    },
    items: auditItems,
  };
  _cpmExportReport(settings, scan.paths, report);
  engine._log(`AUDIT complete: ${report.summary.passed}/${report.summary.total} PASS, ${report.summary.needsUpdate} stale`);
  return { ok: report.summary.failed === 0, report };
}

async function _cpmAuditFullFleetAsync(engine) {
  const scan = engine.scanFleet();
  if (!scan.ok) return scan;
  const settings = engine.getSettings();
  const auditItems = [];

  for (let i = 0; i < scan.entries.length; i++) {
    const e = scan.entries[i];
    const issues = e.alerts.slice();
    const jsVal = await validateMainJsSafetyAsync(path.join(e.liveDir, 'main.js'));
    if (!jsVal.ok) issues.push(...jsVal.errors);
    const cssVal = validateStylesCssSafety(path.join(e.liveDir, 'styles.css'));

    let mobile = { exists: false, ok: true, issues: [], version: null, sizeBytes: 0 };
    if (e.mobileDir) {
      mobile = await validateMobileProjectionAsync(e.mobileDir, e.id);
      if (!mobile.ok) issues.push(...mobile.issues.map((x) => `[mobile] ${x}`));
    }

    auditItems.push({
      id: e.id,
      name: e.name,
      version: e.version,
      status: issues.length > 0 ? 'FAIL' : e.status,
      liveMainSha12: e.liveMainSha12,
      liveMainSizeKb: e.liveMainSizeKb,
      hasSource: Boolean(e.srcDir),
      driftFiles: e.driftFiles,
      hasMobile: mobile.exists,
      mobileVersion: mobile.version,
      backupCount: e.backupCount,
      issues,
      warnings: cssVal.warnings || [],
    });
  }

  const report = {
    pluginId: CPM_PLUGIN_ID,
    mode: 'full-audit-async',
    auditedAt: new Date().toISOString(),
    vaultRoot: scan.paths.vaultRoot,
    summary: {
      total: auditItems.length,
      passed: auditItems.filter((x) => x.issues.length === 0).length,
      failed: auditItems.filter((x) => x.issues.length > 0).length,
      needsUpdate: scan.summary.needsUpdate,
      synced: scan.summary.synced,
      standalone: scan.summary.standalone,
      withMobile: scan.summary.withMobile,
    },
    items: auditItems,
  };
  _cpmExportReport(settings, scan.paths, report);
  engine._log(`ASYNC-AUDIT complete: ${report.summary.passed}/${report.summary.total} PASS, ${report.summary.needsUpdate} stale`);
  return { ok: report.summary.failed === 0, report };
}

// ===== MODULE: src/04_ui_and_plugin.js =====
// ============================================================================
// 04 · Obsidian Workspace Dashboard (ItemView), Settings Tab & Plugin Entry
// ============================================================================

class CustomPluginManagerView extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.filterMode = 'all';
    this.searchQuery = '';
    this.busy = false;
  }

  getViewType() { return CPM_VIEW_TYPE; }
  getDisplayText() { return 'Custom Plugin Manager'; }
  getIcon() { return 'package-check'; }

  async onOpen() {
    this.render();
  }

  async onClose() {
    if (this.contentEl) this.contentEl.empty();
  }

  _filterEntries(entries) {
    const q = this.searchQuery.trim().toLowerCase();
    return entries.filter((e) => {
      if (this.filterMode === 'update' && e.status !== 'NEEDS_BUILD' && e.status !== 'NEEDS_DEPLOY') return false;
      if (this.filterMode === 'synced' && e.status !== 'SYNCED') return false;
      if (this.filterMode === 'standalone' && e.status !== 'STANDALONE') return false;
      if (this.filterMode === 'mobile' && !e.mobileDir) return false;
      if (this.filterMode === 'alerts' && e.status !== 'ALERT') return false;
      if (q && !e.id.toLowerCase().includes(q) && !e.name.toLowerCase().includes(q)) return false;
      return true;
    });
  }

  render() {
    const root = this.contentEl;
    if (!root) return;
    root.empty();
    root.addClass('cpm-root');

    const scan = this.plugin.engine.scanFleet();
    const entries = scan.ok ? scan.entries : [];
    const sum = scan.ok ? scan.summary : { total: 0, synced: 0, needsUpdate: 0, standalone: 0, withMobile: 0, alerts: 0 };

    // Header
    const header = root.createEl('div', { cls: 'cpm-header' });
    const titleWrap = header.createEl('div', { cls: 'cpm-title-wrap' });
    titleWrap.createEl('h2', { text: 'Custom Plugin Manager' });
    titleWrap.createEl('div', {
      cls: 'cpm-subtitle',
      text: `Global Update, SHA-256 Parity, Test Gate & Rollback Hub for author="gemini" Fleet (${sum.total} plugins)`,
    });

    const actions = header.createEl('div', { cls: 'cpm-actions' });
    const addActionBtn = (label, cls, handler) => {
      const btn = actions.createEl('button', { cls: `cpm-btn ${cls || ''}`, text: label });
      btn.disabled = this.busy;
      btn.addEventListener('click', async () => {
        if (this.busy) return;
        this.busy = true;
        this.render();
        try { await handler(); } finally {
          this.busy = false;
          this.render();
        }
      });
    };

    addActionBtn('Scan Fleet', '', async () => {
      this.plugin.engine.scanFleet();
      new Notice(`Custom Plugin Manager: scanned ${sum.total} custom plugins.`);
    });
    addActionBtn(`Update All Stale (${sum.needsUpdate})`, 'cpm-btn-cta', async () => {
      const res = await this.plugin.runUpdateAllStale();
      new Notice(`Fleet Update: ${res.updatedCount || 0} updated, ${res.failedCount || 0} failed.`);
    });
    addActionBtn('Backup All', '', async () => {
      const n = this.plugin.backupAllCustomPlugins();
      new Notice(`Custom Plugin Manager: backed up ${n} custom plugins.`);
    });
    addActionBtn('Run Full Health Audit', '', async () => {
      const res = await this.plugin.runFullAuditAsync();
      const s = res.report && res.report.summary;
      new Notice(s ? `Fleet Audit: ${s.passed}/${s.total} PASS, ${s.failed} issues.` : 'Fleet Audit failed.');
    });

    // KPI Grid
    const kpis = root.createEl('div', { cls: 'cpm-kpi-grid' });
    const kpiData = [
      [String(sum.total), 'Total Custom'],
      [String(sum.synced), 'Source Synced'],
      [String(sum.needsUpdate), 'Needs Update'],
      [String(sum.standalone), 'Standalone'],
      [String(sum.withMobile), 'Mobile Projected'],
      [String(sum.alerts), 'Health Alerts'],
    ];
    for (let i = 0; i < kpiData.length; i++) {
      const card = kpis.createEl('div', { cls: 'cpm-kpi-card' });
      card.createEl('div', { cls: 'cpm-kpi-val', text: kpiData[i][0] });
      card.createEl('div', { cls: 'cpm-kpi-lbl', text: kpiData[i][1] });
    }

    // Toolbar (Search + Filter Pills)
    const toolbar = root.createEl('div', { cls: 'cpm-toolbar' });
    const searchInput = toolbar.createEl('input', { cls: 'cpm-search', attr: { type: 'text', placeholder: 'Filter custom plugins by name or id...' } });
    searchInput.value = this.searchQuery;
    searchInput.addEventListener('input', (ev) => {
      this.searchQuery = String((ev && ev.target && ev.target.value) || '');
      this.render();
    });

    const pills = toolbar.createEl('div', { cls: 'cpm-pills' });
    const pillDefs = [
      ['all', `All (${sum.total})`],
      ['update', `Needs Update (${sum.needsUpdate})`],
      ['synced', `Synced (${sum.synced})`],
      ['standalone', `Standalone (${sum.standalone})`],
      ['mobile', `Mobile (${sum.withMobile})`],
      ['alerts', `Alerts (${sum.alerts})`],
    ];
    for (let i = 0; i < pillDefs.length; i++) {
      const [mode, label] = pillDefs[i];
      const pBtn = pills.createEl('button', {
        cls: `cpm-pill${this.filterMode === mode ? ' is-active' : ''}`,
        text: label,
      });
      pBtn.addEventListener('click', () => {
        this.filterMode = mode;
        this.render();
      });
    }

    // Plugin Cards Grid
    const grid = root.createEl('div', { cls: 'cpm-fleet-list' });
    const filtered = this._filterEntries(entries);
    for (let i = 0; i < filtered.length; i++) {
      this._renderPluginCard(grid, filtered[i]);
    }

    // Operation Log
    const logLines = this.plugin.getRecentLogs();
    if (logLines.length > 0) {
      const logBox = root.createEl('div', { cls: 'cpm-log-box' });
      logBox.textContent = logLines.slice(-20).join('\n');
    }
  }

  _renderPluginCard(grid, entry) {
    const card = grid.createEl('div', { cls: 'cpm-card' });
    const top = card.createEl('div', { cls: 'cpm-card-top' });
    top.createEl('div', { cls: 'cpm-card-name', text: `${entry.name} v${entry.version}` });
    top.createEl('div', { cls: 'cpm-card-id', text: entry.id });

    const badges = card.createEl('div', { cls: 'cpm-badges' });
    const statusCls =
      entry.status === 'SYNCED' ? 'cpm-badge-ok'
        : (entry.status === 'NEEDS_BUILD' || entry.status === 'NEEDS_DEPLOY') ? 'cpm-badge-update'
          : entry.status === 'ALERT' ? 'cpm-badge-alert' : 'cpm-badge-info';
    badges.createEl('span', { cls: `cpm-badge ${statusCls}`, text: entry.status });
    badges.createEl('span', { cls: 'cpm-badge', text: entry.enabled ? 'ENABLED' : 'DISABLED' });
    if (entry.srcDir) badges.createEl('span', { cls: 'cpm-badge cpm-badge-info', text: entry.buildKind || 'DIRECT-SRC' });
    if (entry.testFile) badges.createEl('span', { cls: 'cpm-badge cpm-badge-ok', text: 'TEST-GATE' });
    if (entry.mobileDir) badges.createEl('span', { cls: 'cpm-badge cpm-badge-info', text: `MOBILE ${entry.mobileVersion || ''}` });

    const meta = card.createEl('div', { cls: 'cpm-meta' });
    const parts = [
      `main.js ${entry.liveMainSizeKb}KB (${entry.liveMainSha12 || '-'})`,
      `backups: ${entry.backupCount}`,
    ];
    if (entry.driftFiles.length > 0) parts.push(`drift: ${entry.driftFiles.join(',')}`);
    if (entry.unbuiltSourceNewer) parts.push(`newer src: ${entry.newestSourceFile}`);
    if (entry.alerts.length > 0) parts.push(`ALERTS: ${entry.alerts.join(' | ')}`);
    meta.textContent = parts.join(' · ');

    const btnRow = card.createEl('div', { cls: 'cpm-card-actions' });
    const mkBtn = (text, cls, fn) => {
      const b = btnRow.createEl('button', { cls: `cpm-btn ${cls || ''}`, text });
      b.disabled = this.busy;
      b.addEventListener('click', async () => {
        if (this.busy) return;
        this.busy = true;
        this.render();
        try { await fn(); } finally {
          this.busy = false;
          this.render();
        }
      });
    };

    if (entry.srcDir) {
      mkBtn('Build & Deploy', 'cpm-btn-cta', async () => {
        const res = await this.plugin.engine.deployFromSource(entry.id);
        this.plugin.recordHistory('deploy', entry.id, res.ok, res.ok ? `v${res.version}` : res.error);
        new Notice(res.ok ? `Updated ${entry.id} v${res.version}` : `Deploy blocked (${entry.id}): ${res.error}`);
      });
    }
    mkBtn('Backup', '', async () => {
      const res = this.plugin.engine.backupPlugin(entry.id, 'manual-ui');
      this.plugin.recordHistory('backup', entry.id, res.ok, res.ok ? res.snapshotName : res.error);
      new Notice(res.ok ? `Backed up ${entry.id}` : `Backup failed: ${res.error}`);
    });
    if (entry.backupCount > 0) {
      mkBtn('Rollback', 'cpm-btn-warn', async () => {
        const res = await this.plugin.engine.rollbackPlugin(entry.id);
        this.plugin.recordHistory('rollback', entry.id, res.ok, res.ok ? res.snapshotName : res.error);
        new Notice(res.ok ? `Rolled back ${entry.id} -> ${res.snapshotName}` : `Rollback failed: ${res.error}`);
      });
    }
    mkBtn('Reload', '', async () => {
      const res = await this.plugin.engine.hotReloadPlugin(entry.id);
      new Notice(res.ok ? `Reloaded ${entry.id}` : `Reload error: ${res.error}`);
    });
    mkBtn('Bump +Patch', '', async () => {
      const res = this.plugin.engine.bumpVersion(entry.id, 'patch');
      this.plugin.recordHistory('bump', entry.id, res.ok, res.ok ? `${res.oldVersion}->${res.newVersion}` : res.error);
      new Notice(res.ok ? `${entry.id}: ${res.oldVersion} -> ${res.newVersion}` : `Bump failed: ${res.error}`);
    });
  }
}

class CustomPluginManagerSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl('h2', { text: 'Custom Plugin Manager — Global Gemini Fleet Settings' });

    const scan = this.plugin.engine.scanFleet();
    const s = scan.ok ? scan.summary : { total: 0, synced: 0, needsUpdate: 0, standalone: 0, alerts: 0, withMobile: 0 };
    const banner = containerEl.createEl('div', { cls: 'cpm-settings-banner' });
    banner.textContent =
      `Fleet: ${s.total} custom plugins | Synced: ${s.synced} | Needs Update: ${s.needsUpdate} | ` +
      `Standalone: ${s.standalone} | Mobile: ${s.withMobile} | Alerts: ${s.alerts}`;

    new Setting(containerEl)
      .setName('Open Custom Plugin Manager Dashboard')
      .setDesc('Opens the interactive workspace view to build, test, deploy, backup, or rollback custom plugins.')
      .addButton((b) => b.setButtonText('Open Dashboard').setCta().onClick(() => this.plugin.activateDashboard()));

    new Setting(containerEl)
      .setName('Run Full Fleet Health Audit')
      .setDesc('Validates manifest contracts, V8 syntax, anti-pollution rules, data.json integrity, and mobile safety.')
      .addButton((b) =>
        b.setButtonText('Run Audit').onClick(async () => {
          const res = await this.plugin.runFullAuditAsync();
          const rs = res.report && res.report.summary;
          new Notice(rs ? `Audit: ${rs.passed}/${rs.total} PASS (${rs.failed} failed)` : 'Audit failed');
          this.display();
        })
      );

    const toggles = [
      ['autoScanOnStartup', 'Auto-Scan Fleet After Startup', 'Runs a lightweight background fleet scan and exports telemetry after layout ready.'],
      ['runTestsBeforeDeploy', 'Enforce Pre-Deploy Test Gate', 'Runs plugin test_*.cjs/mjs suites before deploying and aborts automatically on failure.'],
      ['hotReloadAfterUpdate', 'Hot-Reload After Deploy/Rollback', 'Automatically disables and re-enables updated plugins cleanly (defers self-reload).'],
      ['exportTelemetryJson', 'Export Live Telemetry JSON', 'Writes latest fleet audit snapshot into 919.logs/,.json.custom-plugin-manager-status.json.'],
    ];
    for (let i = 0; i < toggles.length; i++) {
      const [key, name, desc] = toggles[i];
      new Setting(containerEl)
        .setName(name)
        .setDesc(desc)
        .addToggle((tg) =>
          tg.setValue(Boolean(this.plugin.settings[key])).onChange(async (val) => {
            this.plugin.settings[key] = Boolean(val);
            await this.plugin.saveSettings();
          })
        );
    }

    new Setting(containerEl)
      .setName('Max Backup Snapshots Per Plugin')
      .setDesc('Number of .cpm-backup snapshots retained per custom plugin (1-20).')
      .addText((t) =>
        t.setValue(String(this.plugin.settings.maxBackupsPerPlugin)).onChange(async (v) => {
          const n = parseInt(String(v), 10);
          if (Number.isFinite(n) && n >= 1 && n <= 20) {
            this.plugin.settings.maxBackupsPerPlugin = n;
            await this.plugin.saveSettings();
          }
        })
      );
  }
}

class CustomPluginManagerPlugin extends Plugin {
  constructor(app, manifest) {
    super(app, manifest);
    this.settings = sanitizeSettings(null);
    this._logs = [];
    this.engine = new CustomFleetUpdateEngine(
      app,
      () => this.settings,
      (line) => {
        this._logs.push(line);
        if (this._logs.length > 100) this._logs.shift();
      }
    );
  }

  getRecentLogs() {
    return this._logs.slice();
  }

  async loadSettings() {
    try { this.settings = sanitizeSettings(await this.loadData()); } catch (_) { this.settings = sanitizeSettings(null); }
  }
  async saveSettings() {
    try { await this.saveData(this.settings); } catch (_) {}
  }

  recordHistory(action, pluginId, ok, detail) {
    this.settings.history.push({
      at: new Date().toISOString(),
      action: String(action || ''),
      pluginId: String(pluginId || ''),
      ok: Boolean(ok),
      detail: String(detail || '').slice(0, 200),
    });
    if (this.settings.history.length > 60) {
      this.settings.history = this.settings.history.slice(-60);
    }
    void this.saveSettings();
  }

  async activateDashboard() {
    const ws = this.app && this.app.workspace;
    if (!ws || typeof ws.getLeavesOfType !== 'function') return;
    const existing = ws.getLeavesOfType(CPM_VIEW_TYPE);
    const leaf = existing.length > 0 ? existing[0] : ws.getLeaf('tab');
    if (existing.length === 0 && leaf && typeof leaf.setViewState === 'function') {
      await leaf.setViewState({ type: CPM_VIEW_TYPE, active: true });
    }
    if (leaf && typeof ws.revealLeaf === 'function') ws.revealLeaf(leaf);
  }

  backupAllCustomPlugins() {
    const scan = this.engine.scanFleet();
    if (!scan.ok) return 0;
    let count = 0;
    for (let i = 0; i < scan.entries.length; i++) {
      const res = this.engine.backupPlugin(scan.entries[i].id, 'fleet-backup-all');
      if (res.ok) count += 1;
    }
    this.recordHistory('backup-all', '*', true, `${count}/${scan.entries.length} plugins`);
    return count;
  }

  async runUpdateAllStale(opts) {
    const res = await this.engine.updateAllStale(opts);
    this.recordHistory('update-all', '*', Boolean(res.ok), `updated=${res.updatedCount || 0} failed=${res.failedCount || 0}`);
    return res;
  }

  runQuickScan() {
    const res = this.engine.quickScanReport();
    if (res.report) this.settings.lastFleetScanAt = res.report.auditedAt;
    return res;
  }
  runFullAudit() {
    const res = this.engine.auditFullFleet();
    if (res.report) {
      this.settings.lastFleetScanAt = res.report.auditedAt;
      this.recordHistory('audit', '*', Boolean(res.ok), `${res.report.summary.passed}/${res.report.summary.total} PASS`);
    }
    return res;
  }
  async runFullAuditAsync() {
    const res = await this.engine.auditFullFleetAsync();
    if (res.report) {
      this.settings.lastFleetScanAt = res.report.auditedAt;
      this.recordHistory('audit', '*', Boolean(res.ok), `${res.report.summary.passed}/${res.report.summary.total} PASS`);
    }
    return res;
  }

  async onload() {
    await this.loadSettings();

    this.registerView(CPM_VIEW_TYPE, (leaf) => new CustomPluginManagerView(leaf, this));
    this.addRibbonIcon('package-check', 'Custom Plugin Manager', () => {
      void this.activateDashboard();
    });
    this.addSettingTab(new CustomPluginManagerSettingTab(this.app, this));

    const cmds = [
      ['open-dashboard', 'Open Custom Plugin Manager Dashboard', () => { void this.activateDashboard(); }],
      ['scan-fleet', 'Scan All Custom (gemini) Plugins & Export Telemetry', () => {
        const res = this.runQuickScan(); const s = res.report && res.report.summary;
        new Notice(s ? `Custom Fleet: ${s.total} plugins (${s.passed} PASS, ${s.needsUpdate} stale)` : 'Scan failed');
      }],
      ['update-all-stale', 'Build, Test & Deploy All Stale Custom Plugins', async () => {
        const res = await this.runUpdateAllStale();
        new Notice(`Custom Fleet Update: ${res.updatedCount || 0} updated, ${res.failedCount || 0} failed.`);
      }],
      ['backup-all', 'Backup All Custom (gemini) Plugins', () => {
        const n = this.backupAllCustomPlugins();
        new Notice(`Custom Plugin Manager: backed up ${n} custom plugins.`);
      }],
      ['audit-fleet', 'Run Full Health & Parity Audit Across All Custom Plugins', async () => {
        const res = await this.runFullAuditAsync(); const s = res.report && res.report.summary;
        new Notice(s ? `Custom Fleet Audit: ${s.passed}/${s.total} PASS, ${s.failed} issues.` : 'Audit failed');
      }],
    ];
    for (let i = 0; i < cmds.length; i++) {
      this.addCommand({ id: cmds[i][0], name: cmds[i][1], callback: cmds[i][2] });
    }

    const onReady = () => {
      if (this.settings.autoScanOnStartup) {
        this.runQuickScan();
      }
    };
    if (this.app && this.app.workspace && typeof this.app.workspace.onLayoutReady === 'function') {
      this.app.workspace.onLayoutReady(onReady);
    } else {
      onReady();
    }
  }

  onunload() {
    this.engine.dispose();
    try {
      if (this.app && this.app.workspace && typeof this.app.workspace.detachLeavesOfType === 'function') {
        this.app.workspace.detachLeavesOfType(CPM_VIEW_TYPE);
      }
    } catch (_) {}
  }
}

CustomPluginManagerPlugin._internals = {
  CPM_PLUGIN_ID, CPM_VIEW_TYPE, CPM_BACKUP_DIR, CPM_SAFE_FILES, DEFAULT_CPM_SETTINGS,
  validatePluginId, assertWithinRoot, sha256File, sha12File, safeJsonParse, safeJsonRead,
  atomicWriteBuffer, atomicWriteText, sanitizeSettings, validateManifestObject,
  validateMainJsSafety, validateStylesCssSafety, validateMobileProjection, bumpSemverString,
  resolveVaultPaths, listBackupsForPlugin, scanCustomPluginFleet, CustomFleetUpdateEngine,
};

module.exports = CustomPluginManagerPlugin;

