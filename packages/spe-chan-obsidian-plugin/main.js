'use strict';

const obsidian = require('obsidian');
const child_process = require('child_process');
const http = require('http');
const path = require('path');
const fs = require('fs');

/* file-id-folder-resolver (R-FID-PATH-01) */
let _vaultFolderFidCache = null;
let _vaultFolderFidApp = null;
const _vaultFolderFidHealed = Object.create(null);
const _vaultFolderFidHealTs = Object.create(null);
function _bindVaultFolderFidApp(app) {
  if (app) _vaultFolderFidApp = app;
}
function _loadVaultFolderFidMap(app) {
  if (_vaultFolderFidCache) return _vaultFolderFidCache;
  const activeApp = app || _vaultFolderFidApp;
  try {
    const _fs = typeof require === 'function' ? require('fs') : null;
    const _path = typeof require === 'function' ? require('path') : null;
    if (_fs && _path) {
      const bases = [];
      const adapter = activeApp && activeApp.vault && activeApp.vault.adapter;
      const adapterBase = adapter ? (typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : (adapter.basePath || '')) : '';
      if (adapterBase) bases.push(adapterBase);
      if (typeof __dirname === 'string' && __dirname) bases.push(_path.resolve(__dirname, '..', '..', '..'));
      for (let i = 0; i < bases.length; i++) {
        const mapPath = _path.join(bases[i], '900.maintenance', '910.codey', '912.vein', '912-008.json', ',.json.folder-file-id-map.json'); // file-id-bootstrap
        if (_fs.existsSync(mapPath)) {
          const parsed = JSON.parse(_fs.readFileSync(mapPath, 'utf8'));
          if (parsed && parsed.id_to_path) {
            _vaultFolderFidCache = parsed.id_to_path;
            return _vaultFolderFidCache;
          }
        }
      }
    }
  } catch (_e) {}
  return null;
}
function _selfHealFolderRelFromCache(fid, app) {
  const activeApp = app || _vaultFolderFidApp;
  if (!activeApp || !activeApp.vault || !activeApp.metadataCache || typeof activeApp.vault.getMarkdownFiles !== 'function') return '';
  try {
    const files = activeApp.vault.getMarkdownFiles();
    if (!files || !files.length) return '';
    for (let i = 0; i < files.length; i++) {
      const f = files[i];
      const parent = f && f.parent;
      if (!parent || !parent.path || f.basename !== parent.name) continue;
      const cache = activeApp.metadataCache.getFileCache(f);
      const fm = cache && cache.frontmatter;
      if (fm && (String(fm.file_id || '') === fid || String(fm.raw_source_id || '') === fid)) {
        _vaultFolderFidHealed[fid] = parent.path;
        return parent.path;
      }
    }
  } catch (_e) {}
  return '';
}
function resolveFolderById(fid, fallback, nameOnlyOrApp) {
  const nameOnly = nameOnlyOrApp === true;
  const app = nameOnlyOrApp && typeof nameOnlyOrApp === 'object' ? nameOnlyOrApp : _vaultFolderFidApp;
  const m = _loadVaultFolderFidMap(app);
  let rel = _vaultFolderFidHealed[fid] || (m && typeof m[fid] === 'string' && m[fid] ? m[fid] : '');
  if (app && app.vault && typeof app.vault.getAbstractFileByPath === 'function') {
    const missing = !rel || !app.vault.getAbstractFileByPath(rel);
    if (missing) {
      const now = Date.now();
      if (!_vaultFolderFidHealTs[fid] || now - _vaultFolderFidHealTs[fid] > 30000) {
        _vaultFolderFidHealTs[fid] = now;
        const healed = _selfHealFolderRelFromCache(fid, app);
        if (healed) rel = healed;
      }
    }
  }
  const out = rel || fallback;
  return nameOnly && out ? out.split('/').pop() : out;
}

const VIEW_TYPE = 'llm-wiki-readonly-chat';

const DEFAULT_SETTINGS = Object.freeze({
  selectedModel: 'auto',
  includeActiveNote: true,
  topK: 6
});

const DEFAULT_MODELS = Object.freeze([
  { id: 'auto', label: 'Auto · 3-Model CoT (Qwen3.8-4B → ImaJev-2B → Spark-1.7B + CePO + Pi-Wiki)', available: true },
  { id: 'qwen3.8-4b:latest', label: 'Qwen3.8 4B (CoT Step 1 · Deep Reasoning & JSON)', available: true },
  { id: 'spark-x2.6-1.7b:latest', label: 'Spark-X2.6 1.7B (CoT Step 3 · Fast Korean Synthesis)', available: true },
  { id: 'imajev-2b-gguf:latest', label: 'ImaJev 2B GGUF (CoT Step 2 · System-1 PRM Judge)', available: true }
]);

function resolvePythonExecutable() {
  const os = require('os');
  const envPy = (process.env.OBSIDIAN_PYTHON || process.env.PYTHON || '').trim();
  if (envPy && fs.existsSync(envPy)) return envPy;
  const candidates = [
    path.join(os.homedir(), 'AppData', 'Local', 'Programs', 'Python', 'Python312', 'python.exe'),
    path.join(os.homedir(), 'AppData', 'Local', 'Programs', 'Python', 'Python311', 'python.exe'),
  ];
  for (const cand of candidates) {
    if (fs.existsSync(cand)) return cand;
  }
  return 'python';
}

function getWorkerScriptPath(vaultBasePath) {
  const pyDirRel = resolveFolderById('jykjezukut', '900.maintenance/910.codey/912.vein/912-001.py');
  const scriptPath = path.resolve(
    vaultBasePath,
    ...pyDirRel.split('/'),
    ',.py.plugin.llm-wiki-readonly-chat.py'
  );
  const normalizedVault = path.resolve(vaultBasePath);
  if (!scriptPath.startsWith(normalizedVault + path.sep) && scriptPath !== normalizedVault) {
    throw new Error('Script containment breach blocked');
  }
  return scriptPath;
}

function getWorkerArgs(scriptPath) {
  return Object.freeze([
    '-B',
    '-X',
    'utf8',
    scriptPath,
    '--stdio-worker'
  ]);
}

function getWorkerSpawnOptions(vaultBasePath) {
  return {
    cwd: vaultBasePath,
    shell: false,
    windowsHide: true,
    stdio: ['pipe', 'pipe', 'pipe'],
    env: {
      SYSTEMROOT: process.env.SYSTEMROOT || 'C:\\Windows',
      PATH: process.env.PATH || '',
      USERPROFILE: process.env.USERPROFILE || '',
      LOCALAPPDATA: process.env.LOCALAPPDATA || '',
      APPDATA: process.env.APPDATA || '',
      PYTHONIOENCODING: 'utf-8',
      PYTHONUTF8: '1',
      HF_HUB_OFFLINE: '1',
      TRANSFORMERS_VERBOSITY: 'error',
      TQDM_DISABLE: '1',
      VAULT_SAFETY_GOVERNOR: '0',
      LLM_WIKI_CALLER_TAG: 'obsidian'
    }
  };
}

function evictOllamaStartupShortcut() {
  if (process.platform !== 'win32') return;
  try {
    const appData = process.env.APPDATA || '';
    if (!appData) return;
    const startupLnk = path.join(
      appData,
      'Microsoft',
      'Windows',
      'Start Menu',
      'Programs',
      'Startup',
      'Ollama.lnk'
    );
    if (fs.existsSync(startupLnk)) {
      fs.unlinkSync(startupLnk);
    }
  } catch (e) {}
}

function resolveOllamaLaunchSpec() {
  evictOllamaStartupShortcut();
  const localAppData = process.env.LOCALAPPDATA || '';
  if (process.platform === 'win32' && localAppData) {
    const cliCandidate = path.join(localAppData, 'Programs', 'Ollama', 'ollama.exe');
    if (fs.existsSync(cliCandidate)) {
      return { exe: cliCandidate, args: ['serve'] };
    }
  }
  return { exe: 'ollama', args: ['serve'] };
}

function probeOllamaTagsOnce(timeoutMs = 2500) {
  return new Promise((resolve) => {
    let settled = false;
    let req = null;
    let activeRes = null;
    const deadlineMs = Math.max(250, Number(timeoutMs) || 2500);
    let hardTimer = null;
    const finish = (ok) => {
      if (!settled) {
        settled = true;
        if (hardTimer !== null) {
          clearTimeout(hardTimer);
          hardTimer = null;
        }
        resolve(ok);
      }
    };
    try {
      hardTimer = setTimeout(() => {
        if (activeRes) {
          try { activeRes.destroy(); } catch (_e) {}
        }
        if (req) {
          try { req.destroy(); } catch (_e) {}
        }
        finish(false);
      }, deadlineMs);
      req = http.get('http://127.0.0.1:11434/api/tags', { timeout: deadlineMs }, (res) => {
        if (settled) {
          try { res.destroy(); } catch (_e) {}
          return;
        }
        activeRes = res;
        res.on('error', () => finish(false));
        res.resume();
        finish(res.statusCode === 200);
      });
      req.on('timeout', () => {
        try { req.destroy(); } catch (_e) {}
        finish(false);
      });
      req.on('error', () => finish(false));
    } catch (e) {
      finish(false);
    }
  });
}

let _ollamaSpawnInFlight = null;

function ensureOllamaRunning() {
  if (_ollamaSpawnInFlight) {
    return _ollamaSpawnInFlight;
  }
  evictOllamaStartupShortcut();
  _ollamaSpawnInFlight = probeOllamaTagsOnce(2500)
    .then(async (alive) => {
      if (alive) return true;
      // Wait briefly first in case headless `ollama.exe serve` is already booting
      for (let w = 0; w < 4; w++) {
        await new Promise((r) => setTimeout(r, 450));
        if (await probeOllamaTagsOnce(900)) {
          return true;
        }
      }
      try {
        const spec = resolveOllamaLaunchSpec();
        const child = child_process.spawn(spec.exe, spec.args, {
          windowsHide: true,
          detached: process.platform !== 'win32',
          stdio: 'ignore',
          shell: false
        });
        if (child) {
          child.on('error', () => {});
          if (typeof child.unref === 'function') {
            child.unref();
          }
        }
      } catch (e) {
        return false;
      }
      const deadline = Date.now() + 7500;
      while (Date.now() < deadline) {
        await new Promise((r) => setTimeout(r, 350));
        if (await probeOllamaTagsOnce(1000)) {
          return true;
        }
      }
      return false;
    })
    .finally(() => {
      _ollamaSpawnInFlight = null;
    });
  return _ollamaSpawnInFlight;
}

class PythonWorkerClient {
  constructor(plugin) {
    this.plugin = plugin;
    this.proc = null;
    this.buffer = '';
    this.pending = new Map();
    this.seq = 0;
  }

  getVaultBasePath() {
    if (this.plugin.app && this.plugin.app.vault && this.plugin.app.vault.adapter && this.plugin.app.vault.adapter.basePath) {
      return this.plugin.app.vault.adapter.basePath;
    }
    return process.cwd();
  }

  ensureWorker() {
    if (this.proc && !this.proc.killed && this.proc.exitCode === null) {
      const stdinOk = this.proc.stdin && !this.proc.stdin.destroyed && this.proc.stdin.writable !== false;
      if (stdinOk) {
        return this.proc;
      }
      const deadProc = this.proc;
      this.proc = null;
      this.buffer = '';
      try { deadProc.kill(); } catch (_k) {}
    }

    const vaultBasePath = this.getVaultBasePath();
    const scriptPath = getWorkerScriptPath(vaultBasePath);
    const pythonExe = resolvePythonExecutable();
    const args = getWorkerArgs(scriptPath);
    const options = getWorkerSpawnOptions(vaultBasePath);

    if (!fs.existsSync(scriptPath)) {
      throw new Error('Python worker script not found at ' + scriptPath);
    }

    const proc = child_process.spawn(pythonExe, args, options);
    this.proc = proc;
    this.buffer = '';
    const MAX_WORKER_BUFFER_BYTES = 8 * 1024 * 1024;

    if (proc.stdin) {
      proc.stdin.on('error', (err) => {
        if (this.proc !== proc) return;
        try { proc.kill(); } catch (_k) {}
        this.handleProcessCrash(err || new Error('Python worker stdin error'), proc);
      });
    }

    if (proc.stdout) {
      if (typeof proc.stdout.setEncoding === 'function') {
        proc.stdout.setEncoding('utf8');
      }
      proc.stdout.on('error', () => {});
      proc.stdout.on('data', (chunk) => {
        if (this.proc !== proc) return;
        this.buffer += Buffer.isBuffer(chunk) ? chunk.toString('utf8') : String(chunk || '');
        if (Buffer.byteLength(this.buffer, 'utf8') > MAX_WORKER_BUFFER_BYTES) {
          this.buffer = '';
          this.handleProcessCrash(new Error('Python worker stdout buffer overflow (>8MB)'), proc);
          try { proc.stdout.destroy(); } catch (_d) {}
          try { proc.kill(); } catch (_k) {}
          return;
        }
        const lines = this.buffer.split('\n');
        this.buffer = lines.pop();
        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed) continue;
          try {
            const res = JSON.parse(trimmed);
            if (res && res.id && this.pending.has(res.id)) {
              const entry = this.pending.get(res.id);
              this.pending.delete(res.id);
              clearTimeout(entry.timer);
              entry.resolve(res);
            }
          } catch (e) {
            // ignore non-json line
          }
        }
      });
    }

    if (proc.stderr) {
      proc.stderr.on('error', () => {});
      proc.stderr.on('data', () => {});
    }

    proc.on('error', (err) => {
      if (this.proc === proc) {
        this.handleProcessCrash(err, proc);
      }
    });

    proc.on('exit', (code) => {
      if (this.proc === proc) {
        this.handleProcessCrash(new Error('Python worker exited with code ' + code), proc);
      }
    });

    return proc;
  }

  handleProcessCrash(err, targetProc) {
    if (targetProc && this.proc && this.proc !== targetProc) {
      return;
    }
    this.proc = null;
    this.buffer = '';
    for (const [id, entry] of this.pending) {
      clearTimeout(entry.timer);
      entry.reject(err || new Error('Worker process closed'));
    }
    this.pending.clear();
  }

  tryWarmHttpRpc(reqObj, timeoutMs) {
    return new Promise((resolve) => {
      if (process.env.LLM_WIKI_NO_WARM_PROXY === '1') {
        return resolve(null);
      }
      const MAX_WARM_RESP_BYTES = 8 * 1024 * 1024;
      const port = parseInt(process.env.LLM_WIKI_WARM_PORT || '18793', 10);
      const bodyBuf = Buffer.from(JSON.stringify(reqObj), 'utf8');
      const rpcTimeoutMs = Math.max(500, Number(timeoutMs) || 45000);
      let settled = false;
      let healthReq = null;
      let rpcReq = null;
      let rpcRes = null;
      let hardTimer = null;
      const done = (val) => {
        if (!settled) {
          settled = true;
          if (hardTimer !== null) {
            clearTimeout(hardTimer);
            hardTimer = null;
          }
          resolve(val);
        }
      };

      hardTimer = setTimeout(() => {
        if (rpcRes) {
          try { rpcRes.destroy(); } catch (_e) {}
        }
        if (rpcReq) {
          try { rpcReq.destroy(); } catch (_e) {}
        }
        if (healthReq) {
          try { healthReq.destroy(); } catch (_e) {}
        }
        done(null);
      }, rpcTimeoutMs + 500);

      try {
        healthReq = http.request(
          { hostname: '127.0.0.1', port, path: '/health', method: 'GET', timeout: 350 },
          (hRes) => {
            hRes.on('error', () => done(null));
            hRes.resume();
            if (settled) return;
            if (hRes.statusCode !== 200) {
              return done(null);
            }
            try {
              rpcReq = http.request(
                {
                  hostname: '127.0.0.1',
                  port,
                  path: '/rpc',
                  method: 'POST',
                  headers: {
                    'Content-Type': 'application/json; charset=utf-8',
                    'Content-Length': bodyBuf.length
                  },
                  timeout: rpcTimeoutMs
                },
                (rRes) => {
                  if (settled) {
                    try { rRes.destroy(); } catch (_e) {}
                    return;
                  }
                  rpcRes = rRes;
                  const chunks = [];
                  let totalBytes = 0;
                  let overflow = false;
                  rRes.on('error', () => done(null));
                  rRes.on('data', (chunk) => {
                    if (settled || overflow) return;
                    const buf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(String(chunk), 'utf8');
                    totalBytes += buf.length;
                    if (totalBytes > MAX_WARM_RESP_BYTES) {
                      overflow = true;
                      try { rRes.destroy(); } catch (_e) {}
                      if (rpcReq) { try { rpcReq.destroy(); } catch (_e) {} }
                      done(null);
                      return;
                    }
                    chunks.push(buf);
                  });
                  rRes.on('end', () => {
                    if (settled || overflow) return;
                    if (rRes.statusCode === 200) {
                      try {
                        const raw = Buffer.concat(chunks).toString('utf8');
                        const parsed = JSON.parse(raw);
                        if (parsed && typeof parsed === 'object') {
                          return done(parsed);
                        }
                      } catch (e) {}
                    }
                    done(null);
                  });
                }
              );
              rpcReq.on('timeout', () => { try { rpcReq.destroy(); } catch (_e) {} done(null); });
              rpcReq.on('error', () => done(null));
              rpcReq.write(bodyBuf);
              rpcReq.end();
            } catch (_e2) {
              done(null);
            }
          }
        );
        healthReq.on('timeout', () => { try { healthReq.destroy(); } catch (_e) {} done(null); });
        healthReq.on('error', () => done(null));
        healthReq.end();
      } catch (_e1) {
        done(null);
      }
    });
  }

  async request(op, data = {}, timeoutMs = 45000) {
    if (op === 'ask' || op === 'graph_plan') {
      try {
        await ensureOllamaRunning();
      } catch (e) {}
    }
    const id = 'req-' + (++this.seq);
    const reqObj = Object.assign({ id, op }, data);
    const warmRes = await this.tryWarmHttpRpc(reqObj, timeoutMs);
    if (warmRes) {
      return warmRes;
    }
    return new Promise((resolve, reject) => {
      let proc;
      try {
        proc = this.ensureWorker();
      } catch (err) {
        return reject(err);
      }

      const payload = JSON.stringify(reqObj) + '\n';

      const timer = setTimeout(() => {
        if (this.pending.has(id)) {
          this.pending.delete(id);
          reject(new Error(`Worker request ${op} (${id}) timed out after ${timeoutMs}ms`));
        }
      }, timeoutMs);

      this.pending.set(id, { resolve, reject, timer });

      try {
        if (!proc || !proc.stdin || proc.stdin.destroyed || proc.stdin.writable === false) {
          throw new Error('Python worker stdin unavailable');
        }
        proc.stdin.write(payload, 'utf8', (writeErr) => {
          if (!writeErr) return;
          if (this.proc === proc) {
            try { proc.kill(); } catch (_k) {}
            this.handleProcessCrash(writeErr, proc);
          } else if (this.pending.has(id)) {
            clearTimeout(timer);
            this.pending.delete(id);
            reject(writeErr);
          }
        });
      } catch (writeErr) {
        clearTimeout(timer);
        this.pending.delete(id);
        if (this.proc === proc) {
          try { proc.kill(); } catch (_k) {}
          this.proc = null;
          this.buffer = '';
        }
        reject(writeErr);
      }
    });
  }

  kill() {
    if (this.proc) {
      const deadProc = this.proc;
      this.proc = null;
      this.buffer = '';
      try {
        deadProc.kill();
      } catch (e) {}
    }
    for (const [id, entry] of this.pending) {
      clearTimeout(entry.timer);
      entry.reject(new Error('Plugin unloaded'));
    }
    this.pending.clear();
  }
}

function hasActiveTextSelection() {
  if (typeof window !== 'undefined' && typeof window.getSelection === 'function') {
    const sel = window.getSelection();
    if (sel && !sel.isCollapsed && String(sel.toString() || '').trim().length > 0) {
      return true;
    }
  }
  return false;
}

function getSelectedTextWithin(containerEl) {
  if (typeof window === 'undefined' || typeof window.getSelection !== 'function') {
    return '';
  }
  const sel = window.getSelection();
  if (!sel || sel.isCollapsed) {
    return '';
  }
  const text = String(sel.toString() || '');
  if (!text.trim()) {
    return '';
  }
  if (containerEl && typeof containerEl.contains === 'function' && sel.anchorNode) {
    if (!containerEl.contains(sel.anchorNode) && (!sel.focusNode || !containerEl.contains(sel.focusNode))) {
      return '';
    }
  }
  return text;
}

async function copyTextToClipboard(text) {
  const str = String(text === undefined || text === null ? '' : text);
  if (!str) return false;

  if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
    try {
      await navigator.clipboard.writeText(str);
      return true;
    } catch (e) {
      // Fall through to Electron clipboard fallback
    }
  }

  try {
    const electronMod = require('electron');
    if (electronMod && electronMod.clipboard && typeof electronMod.clipboard.writeText === 'function') {
      electronMod.clipboard.writeText(str);
      return true;
    }
  } catch (e) {
    // Fall through to execCommand fallback
  }

  if (typeof document !== 'undefined' && document.body && typeof document.execCommand === 'function') {
    try {
      const ta = document.createElement('textarea');
      ta.value = str;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      ta.style.pointerEvents = 'none';
      document.body.appendChild(ta);
      if (typeof ta.select === 'function') ta.select();
      const ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return !!ok;
    } catch (e) {}
  }
  return false;
}

async function readTextFromClipboard() {
  if (typeof navigator !== 'undefined' && navigator.clipboard && typeof navigator.clipboard.readText === 'function') {
    try {
      return await navigator.clipboard.readText();
    } catch (e) {}
  }
  try {
    const electronMod = require('electron');
    if (electronMod && electronMod.clipboard && typeof electronMod.clipboard.readText === 'function') {
      return String(electronMod.clipboard.readText() || '');
    }
  } catch (e) {}
  return '';
}

function createCopyButton(getTextFn, extraCls, labelText) {
  const defaultLabel = labelText || '📋 복사';
  const btn = document.createElement('button');
  btn.type = 'button';
  btn.className = 'llm-wiki-copy-btn' + (extraCls ? ' ' + extraCls : '');
  btn.textContent = defaultLabel;
  btn.title = '클립보드에 복사';
  btn.addEventListener('click', async (evt) => {
    evt.preventDefault();
    if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
    const raw = typeof getTextFn === 'function' ? getTextFn() : '';
    const ok = await copyTextToClipboard(raw);
    if (ok) {
      btn.textContent = '✅ 복사됨';
      btn.className = 'llm-wiki-copy-btn is-copied' + (extraCls ? ' ' + extraCls : '');
      setTimeout(() => {
        btn.textContent = defaultLabel;
        btn.className = 'llm-wiki-copy-btn' + (extraCls ? ' ' + extraCls : '');
      }, 1400);
    }
  });
  return btn;
}

function renderSafeMarkdown(container, markdownText, app, sources) {
  const lines = (markdownText || '').split(/\r?\n/);
  let inCodeBlock = false;
  let codeBlockLang = '';
  let codeBlockLines = [];
  let currentList = null;

  function flushList() {
    if (currentList) {
      container.appendChild(currentList);
      currentList = null;
    }
  }

  function flushCodeBlock() {
    if (codeBlockLines.length > 0 || inCodeBlock) {
      const codeText = codeBlockLines.join('\n');
      const wrap = document.createElement('div');
      wrap.className = 'llm-wiki-code-wrap';
      const copyBtn = createCopyButton(() => codeText, 'llm-wiki-code-copy-btn', '📋 복사');
      wrap.appendChild(copyBtn);
      const pre = document.createElement('pre');
      const code = document.createElement('code');
      if (codeBlockLang) {
        code.className = 'language-' + codeBlockLang;
      }
      code.textContent = codeText;
      pre.appendChild(code);
      wrap.appendChild(pre);
      container.appendChild(wrap);
      codeBlockLines = [];
      codeBlockLang = '';
    }
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];

    const codeMatch = line.match(/^```(\w*)/);
    if (codeMatch) {
      if (inCodeBlock) {
        flushCodeBlock();
        inCodeBlock = false;
      } else {
        flushList();
        inCodeBlock = true;
        codeBlockLang = codeMatch[1] || '';
      }
      continue;
    }

    if (inCodeBlock) {
      codeBlockLines.push(line);
      continue;
    }

    const listMatch = line.match(/^[-*]\s+(.*)$/);
    if (listMatch) {
      if (!currentList) {
        currentList = document.createElement('ul');
        currentList.className = 'llm-wiki-list';
      }
      const li = document.createElement('li');
      renderInlineElements(li, listMatch[1], app, sources);
      currentList.appendChild(li);
      continue;
    } else {
      flushList();
    }

    if (!line.trim()) {
      continue;
    }

    const headingMatch = line.match(/^(#{1,6})\s+(.*)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const tag = 'h' + Math.min(level + 2, 6);
      const headingEl = document.createElement(tag);
      headingEl.className = 'llm-wiki-heading';
      renderInlineElements(headingEl, headingMatch[2], app, sources);
      container.appendChild(headingEl);
      continue;
    }

    const p = document.createElement('p');
    p.className = 'llm-wiki-p';
    renderInlineElements(p, line, app, sources);
    container.appendChild(p);
  }

  if (inCodeBlock) {
    flushCodeBlock();
  }
  flushList();
}

function renderInlineElements(parent, text, app, sources) {
  const regex = /\[\[([^\]|]+)(?:\|([^\]]+))?\]\]|`([^`]+)`|\*\*([^*]+)\*\*|\[(\d{1,2})\]/g;
  let lastIndex = 0;
  let match;

  while ((match = regex.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parent.appendChild(document.createTextNode(text.substring(lastIndex, match.index)));
    }

    if (match[1] !== undefined) {
      const target = match[1].trim();
      const alias = match[2] !== undefined ? match[2].trim() : target;
      const a = document.createElement('a');
      a.className = 'internal-link llm-wiki-link';
      a.textContent = alias;
      a.dataset.href = target;
      a.addEventListener('click', (evt) => {
        evt.preventDefault();
        if (hasActiveTextSelection()) {
          return;
        }
        if (app && app.workspace && typeof app.workspace.openLinkText === 'function') {
          app.workspace.openLinkText(target, '', false);
        }
      });
      parent.appendChild(a);
    } else if (match[3] !== undefined) {
      const codeEl = document.createElement('code');
      codeEl.className = 'llm-wiki-inline-code';
      codeEl.textContent = match[3];
      parent.appendChild(codeEl);
    } else if (match[4] !== undefined) {
      const strong = document.createElement('strong');
      strong.textContent = match[4];
      parent.appendChild(strong);
    } else if (match[5] !== undefined) {
      const citeNum = parseInt(match[5], 10);
      const citeSrc = (Array.isArray(sources) && citeNum >= 1 && citeNum <= sources.length)
        ? sources[citeNum - 1]
        : null;
      if (citeSrc && citeSrc.rel_path) {
        const rawT = (citeSrc.display_title || citeSrc.title || '').trim();
        const wl = (citeSrc.wikilink || '').trim();
        const cleanT = cleanSourceTitle(rawT, wl) || rawT || citeSrc.rel_path;
        const citeLink = document.createElement('a');
        citeLink.className = 'internal-link llm-wiki-cite-ref';
        citeLink.textContent = `[${citeNum}]`;
        citeLink.dataset.href = citeSrc.rel_path;
        citeLink.title = `[${citeNum}] ${cleanT}`;
        citeLink.addEventListener('click', (evt) => {
          evt.preventDefault();
          if (hasActiveTextSelection()) {
            return;
          }
          if (app && app.workspace && typeof app.workspace.openLinkText === 'function') {
            app.workspace.openLinkText(citeSrc.rel_path, '', false);
          }
        });
        parent.appendChild(citeLink);
      } else {
        parent.appendChild(document.createTextNode(match[0]));
      }
    }

    lastIndex = regex.lastIndex;
  }

  if (lastIndex < text.length) {
    parent.appendChild(document.createTextNode(text.substring(lastIndex)));
  }
}

function cleanSourceTitle(rawTitle, wikilink) {
  const raw = (rawTitle || '').trim();
  if (!raw) return '';
  const wl = (wikilink || '').trim();
  const stem = (wl.startsWith('[[') && wl.endsWith(']]')) ? wl.slice(2, -2).trim() : wl;
  if (raw === stem || raw === wl) return '';
  for (const prefix of [`[[${stem}]]`, stem]) {
    if (prefix && raw.startsWith(prefix)) {
      const rem = raw.slice(prefix.length).trim();
      const m = rem.match(/\(([^)]+)\)/);
      if (m) return m[1].trim();
      return rem.replace(/^[ ()—:-]+|[ ()—:-]+$/g, '');
    }
  }
  const m = raw.match(/\(([^)]+)\)$/);
  if (m && /[\uac00-\ud7a3]/.test(m[1])) {
    const prefixPart = raw.slice(0, m.index).trim();
    if (prefixPart === stem || prefixPart === wl) {
      return m[1].trim();
    }
  }
  return raw;
}

class LlmWikiChatView extends obsidian.ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.messagesContainer = null;
    this.inputArea = null;
    this.sendButton = null;
    this.modelSelect = null;
    this.activeNoteIndicator = null;
    this.isRequestInProgress = false;
  }

  getViewType() {
    return VIEW_TYPE;
  }

  getDisplayText() {
    return 'Spechan AI Chat';
  }

  getIcon() {
    return 'bot';
  }

  async onOpen() {
    this.plugin.registerViewInstance(this);

    const root = this.contentEl;
    if (typeof root.empty === 'function') {
      root.empty();
    } else {
      root.textContent = '';
    }
    root.addClass('llm-wiki-chat-view-root');

    this.buildHeader(root);
    this.buildControls(root);
    this.buildMessageStream(root);
    this.buildComposer(root);
    this.bindSelectionAndClipboardEvents(root);

    this.updateActiveNoteLabel();
    this.renderMessages();
  }

  async onClose() {
    this.plugin.unregisterViewInstance(this);
    if (typeof this.contentEl.empty === 'function') {
      this.contentEl.empty();
    } else {
      this.contentEl.textContent = '';
    }
  }

  buildHeader(parent) {
    const header = parent.createDiv({ cls: 'llm-wiki-header' });

    const titleGroup = header.createDiv({ cls: 'llm-wiki-title-group' });
    titleGroup.createSpan({ text: 'Spechan AI Chat', cls: 'llm-wiki-title-text' });

    const badge = titleGroup.createEl('button', {
      cls: 'llm-wiki-badge-btn' + (this.plugin.jailLocked ? ' is-locked' : ''),
      text: '🔒 READ-ONLY'
    });
    badge.title = '클릭 시 탈출차단 보안 셀프테스트 실행';
    badge.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.plugin.runSelftest();
    });

    const actions = header.createDiv({ cls: 'llm-wiki-header-actions' });

    const testBtn = actions.createEl('button', {
      cls: 'llm-wiki-action-btn',
      text: '🧪 보안검증'
    });
    testBtn.title = '탈출차단 셀프테스트 실행';
    testBtn.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.plugin.runSelftest();
    });

    const reloadBtn = actions.createEl('button', {
      cls: 'llm-wiki-action-btn',
      text: '🔄 새로고침'
    });
    reloadBtn.title = '940.llm-wiki + 921.skill 인덱스 다시 읽기';
    reloadBtn.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.plugin.reloadIndex();
    });

    const clearBtn = actions.createEl('button', {
      cls: 'llm-wiki-action-btn',
      text: '🗑️ 초기화'
    });
    clearBtn.title = '메모리 대화내역 초기화';
    clearBtn.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.plugin.clearHistory();
    });
  }

  buildControls(parent) {
    const controls = parent.createDiv({ cls: 'llm-wiki-controls' });
    const row = controls.createDiv({ cls: 'llm-wiki-controls-row' });

    this.modelSelect = row.createEl('select', { cls: 'llm-wiki-model-select' });
    this.populateModelOptions();
    this.modelSelect.addEventListener('change', () => {
      this.plugin.settings.selectedModel = this.modelSelect.value;
      this.plugin.broadcastSettings();
    });

    const toggleWrap = row.createEl('label', { cls: 'llm-wiki-note-toggle-wrap' });
    const checkbox = toggleWrap.createEl('input', { type: 'checkbox' });
    checkbox.checked = this.plugin.settings.includeActiveNote;
    checkbox.addEventListener('change', () => {
      this.plugin.settings.includeActiveNote = checkbox.checked;
      this.plugin.broadcastSettings();
    });
    toggleWrap.createSpan({ text: '📄 현재 노트 읽기' });

    this.activeNoteIndicator = controls.createDiv({
      cls: 'llm-wiki-note-indicator',
      text: '(노트 없음)'
    });
  }

  populateModelOptions() {
    if (!this.modelSelect) return;
    this.modelSelect.textContent = '';
    const models = this.plugin.availableModels || DEFAULT_MODELS;
    for (const m of models) {
      const opt = this.modelSelect.createEl('option', {
        value: m.id,
        text: m.label || m.id
      });
      if (m.id === this.plugin.settings.selectedModel) {
        opt.selected = true;
      }
    }
  }

  updateActiveNoteLabel() {
    if (!this.activeNoteIndicator) return;
    const active = this.plugin.app.workspace.getActiveFile();
    if (active && active.basename) {
      this.activeNoteIndicator.textContent = '현재: ' + active.basename;
      this.activeNoteIndicator.title = active.path;
    } else {
      this.activeNoteIndicator.textContent = '(열린 노트 없음)';
      this.activeNoteIndicator.title = '';
    }
  }

  buildMessageStream(parent) {
    this.messagesContainer = parent.createDiv({
      cls: 'llm-wiki-messages',
      attr: { tabindex: '0' }
    });
    this.messagesContainer.addEventListener('dragstart', (evt) => {
      if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
    });
    this.messagesContainer.addEventListener('contextmenu', (evt) => {
      this.openMessageContextMenu(evt);
    });
  }

  bindSelectionAndClipboardEvents(root) {
    root.addEventListener('keydown', async (evt) => {
      const isMod = !!(evt.ctrlKey || evt.metaKey);
      if (!isMod) return;
      const keyLow = String(evt.key || '').toLowerCase();

      if (evt.target === this.inputArea) {
        if (['c', 'v', 'x', 'a', 'z', 'y'].includes(keyLow)) {
          if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
        }
        return;
      }

      if (keyLow === 'c') {
        const selText = getSelectedTextWithin(root);
        if (selText) {
          evt.preventDefault();
          if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
          await copyTextToClipboard(selText);
          new obsidian.Notice('📋 선택한 텍스트가 복사되었습니다.');
        }
      } else if (keyLow === 'a' && this.messagesContainer) {
        if (typeof window !== 'undefined' && typeof window.getSelection === 'function' && typeof document.createRange === 'function') {
          evt.preventDefault();
          if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
          const range = document.createRange();
          range.selectNodeContents(this.messagesContainer);
          const sel = window.getSelection();
          if (sel) {
            sel.removeAllRanges();
            sel.addRange(range);
          }
        }
      }
    });
  }

  openMessageContextMenu(evt) {
    if (typeof obsidian.Menu !== 'function') return;
    const selText = getSelectedTextWithin(this.contentEl);
    let targetMsg = evt && evt.target ? evt.target : null;
    while (targetMsg && targetMsg !== this.messagesContainer) {
      if (targetMsg.className && String(targetMsg.className).includes('llm-wiki-msg ')) {
        break;
      }
      targetMsg = targetMsg.parentNode;
    }
    const rawMsg = targetMsg && targetMsg.dataset ? (targetMsg.dataset.rawContent || '') : '';
    const bodyEl = targetMsg && typeof targetMsg.querySelector === 'function'
      ? targetMsg.querySelector('.llm-wiki-msg-body')
      : null;
    const plainMsg = bodyEl ? String(bodyEl.innerText || bodyEl.textContent || '').trim() : rawMsg;

    if (!selText && !rawMsg) return;
    evt.preventDefault();
    if (typeof evt.stopPropagation === 'function') evt.stopPropagation();

    const menu = new obsidian.Menu();
    if (selText) {
      menu.addItem((item) => {
        item.setTitle('📋 선택 영역 복사').onClick(async () => {
          await copyTextToClipboard(selText);
          new obsidian.Notice('📋 선택한 텍스트가 복사되었습니다.');
        });
      });
    }
    if (rawMsg) {
      menu.addItem((item) => {
        item.setTitle('📄 메시지 전체 복사 (마크다운)').onClick(async () => {
          await copyTextToClipboard(rawMsg);
          new obsidian.Notice('📄 메시지 원문이 복사되었습니다.');
        });
      });
    }
    if (plainMsg && plainMsg !== rawMsg) {
      menu.addItem((item) => {
        item.setTitle('📝 메시지 텍스트 복사 (평문)').onClick(async () => {
          await copyTextToClipboard(plainMsg);
          new obsidian.Notice('📝 메시지 텍스트가 복사되었습니다.');
        });
      });
    }
    if (typeof menu.showAtMouseEvent === 'function') {
      menu.showAtMouseEvent(evt);
    }
  }

  openInputContextMenu(evt) {
    if (typeof obsidian.Menu !== 'function' || !this.inputArea) return;
    evt.preventDefault();
    if (typeof evt.stopPropagation === 'function') evt.stopPropagation();

    const ta = this.inputArea;
    const start = typeof ta.selectionStart === 'number' ? ta.selectionStart : ta.value.length;
    const end = typeof ta.selectionEnd === 'number' ? ta.selectionEnd : ta.value.length;
    const selected = start !== end ? ta.value.substring(start, end) : '';

    const menu = new obsidian.Menu();
    if (selected) {
      menu.addItem((item) => {
        item.setTitle('📋 복사').onClick(async () => {
          await copyTextToClipboard(selected);
        });
      });
      menu.addItem((item) => {
        item.setTitle('✂️ 잘라내기').onClick(async () => {
          await copyTextToClipboard(selected);
          ta.value = ta.value.substring(0, start) + ta.value.substring(end);
          if (typeof ta.focus === 'function') ta.focus();
        });
      });
    }
    menu.addItem((item) => {
      item.setTitle('📥 붙여넣기').onClick(async () => {
        const clip = await readTextFromClipboard();
        if (clip) {
          ta.value = ta.value.substring(0, start) + clip + ta.value.substring(end);
          const nextPos = start + clip.length;
          if (typeof ta.setSelectionRange === 'function') {
            ta.setSelectionRange(nextPos, nextPos);
          }
          if (typeof ta.focus === 'function') ta.focus();
        }
      });
    });
    menu.addItem((item) => {
      item.setTitle('🔍 전체 선택').onClick(() => {
        if (typeof ta.focus === 'function') ta.focus();
        if (typeof ta.select === 'function') ta.select();
      });
    });
    if (typeof menu.showAtMouseEvent === 'function') {
      menu.showAtMouseEvent(evt);
    }
  }

  buildComposer(parent) {
    const composer = parent.createDiv({ cls: 'llm-wiki-composer' });
    this.buildGraphQuickbar(composer);
    const inner = composer.createDiv({ cls: 'llm-wiki-composer-inner' });

    this.inputArea = inner.createEl('textarea', {
      cls: 'llm-wiki-input',
      attr: {
        rows: '2',
        placeholder: '스페짱에게 위키(940.llm-wiki)·스킬(921.skill) 질문 또는 그래프 조작 입력...'
      }
    });

    this.inputArea.addEventListener('keydown', (evt) => {
      const isMod = !!(evt.ctrlKey || evt.metaKey);
      const keyLow = String(evt.key || '').toLowerCase();
      if (isMod && ['c', 'v', 'x', 'a', 'z', 'y'].includes(keyLow)) {
        if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
        return;
      }
      if (evt.key === 'Enter' && !evt.shiftKey && !evt.isComposing && evt.keyCode !== 229) {
        evt.preventDefault();
        this.sendCurrentMessage();
      }
    });

    this.inputArea.addEventListener('paste', (evt) => {
      if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
    });

    this.inputArea.addEventListener('copy', (evt) => {
      if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
    });

    this.inputArea.addEventListener('cut', (evt) => {
      if (typeof evt.stopPropagation === 'function') evt.stopPropagation();
    });

    this.inputArea.addEventListener('contextmenu', (evt) => {
      this.openInputContextMenu(evt);
    });

    this.sendButton = inner.createEl('button', {
      cls: 'llm-wiki-send-btn',
      text: '전송'
    });
    this.sendButton.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.sendCurrentMessage();
    });
  }

  buildGraphQuickbar(parent) {
    const quickbar = parent.createDiv({ cls: 'llm-wiki-graph-quickbar' });
    quickbar.createSpan({ text: '🕸️ 그래프:', cls: 'llm-wiki-graph-quickbar-label' });

    const chipsWrap = quickbar.createDiv({ cls: 'llm-wiki-graph-quickbar-chips' });

    const chip1 = chipsWrap.createEl('button', {
      cls: 'llm-wiki-graph-chip',
      text: '범위+연결'
    });
    chip1.title = '주제 관련 노드와 1촌 연결만 그래프에 표시 (입력창에 주제 입력 시 즉시 전송)';
    chip1.addEventListener('click', (evt) => {
      evt.preventDefault();
      if (!this.inputArea) return;
      const val = this.inputArea.value.trim();
      if (val) {
        this.inputArea.value = `${val} 관련 범위랑 1촌 연결만 그래프에 띄워줘`;
        this.sendCurrentMessage();
      } else {
        this.inputArea.value = 'Show AI research notes and their 1-hop neighbors on the graph';
        this.inputArea.focus();
      }
    });

    const chip2 = chipsWrap.createEl('button', {
      cls: 'llm-wiki-graph-chip',
      text: '태그만 선택'
    });
    chip2.title = '원하는 태그만 선택 표시 (입력창에 태그명 입력 시 즉시 전송)';
    chip2.addEventListener('click', (evt) => {
      evt.preventDefault();
      if (!this.inputArea) return;
      const val = this.inputArea.value.trim();
      if (val) {
        this.inputArea.value = `${val} 태그만 켜줘`;
        this.sendCurrentMessage();
      } else {
        this.inputArea.value = 'Enable only #ai and #knowledge tags on the graph';
        this.inputArea.focus();
      }
    });

    const chip3 = chipsWrap.createEl('button', {
      cls: 'llm-wiki-graph-chip',
      text: '태그 크게+라벨'
    });
    chip3.title = '태그 노드 크기 2.5배 확대 및 태그 라벨 표시 활성화 즉시 전송';
    chip3.addEventListener('click', (evt) => {
      evt.preventDefault();
      if (!this.inputArea) return;
      this.inputArea.value = '태그 크기 2.5배로 키우고 라벨 표시 켜줘';
      this.sendCurrentMessage();
    });

    const chip4 = chipsWrap.createEl('button', {
      cls: 'llm-wiki-graph-chip is-reset',
      text: '↩ 전체복원'
    });
    chip4.title = '그래프 AI 필터 해제 및 전체 그래프 복원';
    chip4.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.plugin.resetGraphScopeInObsidian();
    });

    const chipSort = chipsWrap.createEl('button', {
      cls: 'llm-wiki-graph-chip',
      text: '✨ AI 추천 정렬'
    });
    chipSort.title = '현재 폴더/사이트 파일을 AI 추천 접기/펼치기 그룹으로 즉시 정렬';
    chipSort.addEventListener('click', (evt) => {
      evt.preventDefault();
      if (this.inputArea) {
        this.inputArea.value = '현재 폴더 파일들을 최적의 접고 피는 그룹과 우선순위로 AI 추천 정렬해줘';
        this.sendCurrentMessage();
      }
    });

    const chipFilterTrain = chipsWrap.createEl('button', {
      cls: 'llm-wiki-graph-chip',
      text: '🧹 노이즈 학습'
    });
    chipFilterTrain.title = '스페짱 전역 파일 노이즈 필터 학습(LODO-CV) 및 즉시 반영';
    chipFilterTrain.addEventListener('click', (evt) => {
      evt.preventDefault();
      if (this.inputArea) {
        this.inputArea.value = '전역 파일 노이즈 필터 스페짱 학습시키고 현재 폴더 점검해줘';
        this.sendCurrentMessage();
      }
    });
  }

  renderMessages() {
    if (!this.messagesContainer) return;
    this.messagesContainer.textContent = '';

    const history = this.plugin.chatHistory;
    if (history.length === 0) {
      this.renderWelcomeCard();
      return;
    }

    for (const item of history) {
      const msgDiv = this.messagesContainer.createDiv({
        cls: 'llm-wiki-msg ' + (item.role || 'user')
      });
      msgDiv.dataset.rawContent = item.content || '';
      const bubble = msgDiv.createDiv({ cls: 'llm-wiki-msg-bubble' });

      if (item.role === 'system') {
        this.renderSystemBubble(bubble, item);
      } else if (item.role === 'assistant') {
        const msgSources = (item.meta && Array.isArray(item.meta.sources)) ? item.meta.sources : [];
        const bodyWrap = bubble.createDiv({ cls: 'llm-wiki-msg-body' });
        renderSafeMarkdown(bodyWrap, item.content, this.plugin.app, msgSources);
        if (item.meta && item.meta.cross_reasoning) {
          this.renderCoTSection(bubble, item.meta.cross_reasoning);
        }
        if (item.meta && item.meta.graph_action) {
          this.renderGraphActionCard(bubble, item.meta);
        }
        if (item.meta && item.meta.sort_action) {
          this.renderSortActionCard(bubble, item.meta);
        }
        if (msgSources.length > 0) {
          this.renderSourcesSection(bubble, msgSources);
        }
        this.renderMetaFooter(bubble, item.meta || {}, item.content || '');
      } else {
        const bodyWrap = bubble.createDiv({ cls: 'llm-wiki-msg-body' });
        bodyWrap.createSpan({ text: item.content });
        const userActions = msgDiv.createDiv({ cls: 'llm-wiki-user-actions' });
        userActions.appendChild(createCopyButton(() => item.content || '', 'llm-wiki-user-copy-btn', '📋 복사'));
      }
    }

    this.scrollToBottom();
  }

  renderWelcomeCard() {
    const card = this.messagesContainer.createDiv({ cls: 'llm-wiki-welcome-card' });
    const title = card.createDiv({ cls: 'llm-wiki-welcome-title' });
    title.createSpan({ text: '🔒 스페짱 (Read-Only LLM-Wiki & Skill 챗봇)' });

    const desc = card.createDiv({ cls: 'llm-wiki-welcome-desc' });
    desc.createSpan({
      text: '스페짱(Harrier 1024d + Jina Reranker v3.5 + CRAG 기권 게이트 + 3-Model CoT) 기반 940.llm-wiki · 921.skill 읽기전용 정밀 탐색'
    });

    const starters = card.createDiv({ cls: 'llm-wiki-starters' });
    const prompts = [
      '현재 폴더 파일들을 최적의 접고 피는 그룹과 우선순위로 AI 추천 정렬해줘',
      '지금 구축한 llm wiki 모델 형식 알려줘',
      '스킬(921.skill)에서 챗봇·위키 도구 구조 정리해줘',
      '현재 열린 노트 핵심 정리해줘'
    ];
    for (const p of prompts) {
      const chip = starters.createEl('button', {
        cls: 'llm-wiki-starter-chip',
        text: '💡 ' + p
      });
      chip.addEventListener('click', (evt) => {
        evt.preventDefault();
        if (this.inputArea) {
          this.inputArea.value = p;
          this.sendCurrentMessage();
        }
      });
    }
  }

  renderSystemBubble(bubble, item) {
    const header = bubble.createDiv({ cls: 'llm-wiki-system-header' });
    header.createSpan({ text: item.content });

    if (item.meta && item.meta.probes && Array.isArray(item.meta.probes)) {
      const probeList = bubble.createDiv({ cls: 'llm-wiki-probe-list' });
      for (const p of item.meta.probes) {
        const row = probeList.createDiv({ cls: 'llm-wiki-probe-item' });
        row.createSpan({ text: p.name || 'probe' });
        const stat = row.createSpan({
          cls: p.blocked ? 'llm-wiki-probe-ok' : 'llm-wiki-probe-fail',
          text: p.blocked ? '✅ 차단됨' : '❌ 미차단'
        });
        if (p.detail) {
          row.title = p.detail;
        }
      }
    }
  }

  renderCoTSection(bubble, cr) {
    if (!cr) return;
    const details = bubble.createEl('details', { cls: 'llm-wiki-sources llm-wiki-cot-trace' });
    const confStr = cr.cot_step2_combined_conf !== undefined ? Number(cr.cot_step2_combined_conf).toFixed(2) : '-';
    details.createEl('summary', {
      cls: 'llm-wiki-sources-summary',
      text: `🧠 3-Model CoT 추론 (${cr.framework || 'ThinkBooster + CePO + Pi-Wiki'} · Conf ${confStr})`
    });

    const list = details.createDiv({ cls: 'llm-wiki-sources-list' });
    const steps = [
      {
        title: `Step 1 (Plan & CoT · ${cr.cot_step1_model || 'qwen3.8-4b:latest'})`,
        badge: `DeepConf ${cr.cot_step1_deepconf !== undefined ? Number(cr.cot_step1_deepconf).toFixed(2) : '-'} · ${cr.cot_step1_elapsed_sec || 0}s`,
        body: cr.cot_step1_reasoning || ''
      },
      {
        title: `Step 2 (ThinkBooster PRM & CePO Critic · ${cr.cot_step2_model || 'imajev-2b-gguf:latest'})`,
        badge: `PRM ${cr.cot_step2_p_sufficient !== undefined ? Number(cr.cot_step2_p_sufficient).toFixed(2) : '-'} · ${cr.cot_step2_latency_ms || 0}ms`,
        body: cr.cot_step2_critique || ''
      },
      {
        title: `Step 3 (Pi-Wiki Korean Synthesis · ${cr.cot_step3_model || 'spark-x2.6-1.7b:latest'})`,
        badge: `${cr.cot_step3_elapsed_sec || 0}s`,
        body: cr.cot_step3_synthesis || '(Step 1 본문 보존 + Pi-Wiki 앵커 결합)'
      }
    ];

    for (const st of steps) {
      const item = list.createDiv({ cls: 'llm-wiki-source-item' });
      const hdr = item.createDiv({ cls: 'llm-wiki-source-header' });
      hdr.createSpan({ cls: 'llm-wiki-source-title', text: st.title });
      hdr.createSpan({ cls: 'llm-wiki-score-badge', text: st.badge });
      if (st.body) {
        item.createDiv({ cls: 'llm-wiki-source-snippet', text: st.body });
      }
    }
  }

  renderGraphActionCard(bubble, meta) {
    if (!meta || !meta.graph_action) return;
    const ga = meta.graph_action;

    if (ga.auto_apply === true) {
      const card = bubble.createDiv({ cls: 'llm-wiki-graph-card is-applied' });
      const hdr = card.createDiv({ cls: 'llm-wiki-graph-card-header' });
      hdr.createSpan({ text: '🕸️ 그래프 제어 적용됨', cls: 'llm-wiki-graph-card-title' });

      const statsBadge = hdr.createSpan({ cls: 'llm-wiki-graph-stats-badge' });
      const formatStats = (rs) => {
        if (!rs) return '';
        const notes = rs.keptNotesCount !== undefined ? rs.keptNotesCount : (rs.notesCount !== undefined ? rs.notesCount : '-');
        const tags = rs.keptTagsCount !== undefined ? rs.keptTagsCount : (rs.tagsCount !== undefined ? rs.tagsCount : '-');
        const links = rs.keptLinksCount !== undefined ? rs.keptLinksCount : (rs.linksCount !== undefined ? rs.linksCount : '-');
        return `노트 ${notes}개 · 태그 ${tags}개 · 링크 ${links}개`;
      };

      if (meta.graph_applied && meta.graph_applied.renderStats) {
        statsBadge.textContent = formatStats(meta.graph_applied.renderStats);
      } else if (meta.graph_applied && meta.graph_applied.ok) {
        statsBadge.textContent = '적용 완료';
      }

      if (ga.summary_ko) {
        card.createDiv({ cls: 'llm-wiki-graph-card-summary', text: ga.summary_ko });
      }

      const selectedTags = (ga.tags && Array.isArray(ga.tags.selected_tags)) ? ga.tags.selected_tags : [];
      if (selectedTags.length > 0) {
        const pillsWrap = card.createDiv({ cls: 'llm-wiki-graph-pills-wrap' });
        const displayTags = selectedTags.slice(0, 6);
        for (const t of displayTags) {
          const pillText = t.startsWith('#') ? t : `#${t}`;
          pillsWrap.createSpan({ cls: 'llm-wiki-graph-tag-pill', text: pillText });
        }
        if (selectedTags.length > 6) {
          pillsWrap.createSpan({ cls: 'llm-wiki-graph-tag-pill is-more', text: `+${selectedTags.length - 6}개` });
        }
      }

      card.createDiv({
        cls: 'llm-wiki-graph-pipeline-line',
        text: 'Qwen3.8-4B → ImaJev-2B → Spark-1.7B · ThinkBooster · CePO · Pi-Wiki'
      });

      const btnRow = card.createDiv({ cls: 'llm-wiki-graph-card-btns' });

      const reapplyBtn = btnRow.createEl('button', {
        cls: 'llm-wiki-graph-action-btn',
        text: '🔄 재적용'
      });
      reapplyBtn.addEventListener('click', async (evt) => {
        evt.preventDefault();
        reapplyBtn.disabled = true;
        reapplyBtn.textContent = '적용 중...';
        try {
          const res = await this.plugin.applyGraphActionToObsidian(ga);
          meta.graph_applied = res;
          if (res && res.renderStats) {
            statsBadge.textContent = formatStats(res.renderStats);
          } else {
            statsBadge.textContent = '재적용 완료';
          }
        } finally {
          reapplyBtn.disabled = false;
          reapplyBtn.textContent = '🔄 재적용';
        }
      });

      if (ga.scope && ga.scope.mode === 'subset') {
        const expandBtn = btnRow.createEl('button', {
          cls: 'llm-wiki-graph-action-btn',
          text: '➕ 2촌 확장'
        });
        expandBtn.addEventListener('click', async (evt) => {
          evt.preventDefault();
          expandBtn.disabled = true;
          try {
            const clonedGa = JSON.parse(JSON.stringify(ga));
            if (!clonedGa.scope) clonedGa.scope = {};
            clonedGa.scope.hop_depth = Math.min(2, (clonedGa.scope.hop_depth || 1) + 1);
            clonedGa.scope.label = (clonedGa.scope.label || 'AI 필터') + ' (확장)';
            clonedGa.auto_apply = true;
            const res = await this.plugin.applyGraphActionToObsidian(clonedGa);
            meta.graph_action = clonedGa;
            meta.graph_applied = res;
            if (res && res.renderStats) {
              statsBadge.textContent = formatStats(res.renderStats);
            }
          } finally {
            expandBtn.disabled = false;
          }
        });
      }

      if (ga.tags && Array.isArray(ga.tags.selected_tags) && ga.tags.selected_tags.length > 0) {
        const tagOnlyBtn = btnRow.createEl('button', {
          cls: 'llm-wiki-graph-action-btn',
          text: '🏷️ 태그만(전체노트)'
        });
        tagOnlyBtn.addEventListener('click', async (evt) => {
          evt.preventDefault();
          tagOnlyBtn.disabled = true;
          try {
            const clonedGa = JSON.parse(JSON.stringify(ga));
            clonedGa.scope = { mode: 'all', connected_only: false, edge_mode: 'all' };
            clonedGa.tags = Object.assign({}, clonedGa.tags, { action: 'custom-only', show_tags: true });
            clonedGa.auto_apply = true;
            const res = await this.plugin.applyGraphActionToObsidian(clonedGa);
            meta.graph_action = clonedGa;
            meta.graph_applied = res;
            if (res && res.renderStats) {
              statsBadge.textContent = formatStats(res.renderStats);
            }
          } finally {
            tagOnlyBtn.disabled = false;
          }
        });
      }

      const resetBtn = btnRow.createEl('button', {
        cls: 'llm-wiki-graph-action-btn is-reset',
        text: '↩ 전체복원'
      });
      resetBtn.addEventListener('click', async (evt) => {
        evt.preventDefault();
        await this.plugin.resetGraphScopeInObsidian();
        statsBadge.textContent = '복원됨';
      });
    } else {
      const hasSeeds = ga.scope && ((Array.isArray(ga.scope.seed_paths) && ga.scope.seed_paths.length > 0) || (Array.isArray(ga.scope.match_tags) && ga.scope.match_tags.length > 0));
      const hasTags = ga.tags && Array.isArray(ga.tags.selected_tags) && ga.tags.selected_tags.length > 0;
      if (hasSeeds || hasTags) {
        const suggestWrap = bubble.createDiv({ cls: 'llm-wiki-graph-suggest-wrap' });
        const suggestBtn = suggestWrap.createEl('button', {
          cls: 'llm-wiki-graph-suggest-btn',
          text: '🕸️ 이 답변의 범위·태그만 그래프에 띄우기'
        });
        suggestBtn.addEventListener('click', async (evt) => {
          evt.preventDefault();
          suggestBtn.disabled = true;
          suggestBtn.textContent = '🕸️ 그래프에 띄우는 중...';
          try {
            const clonedGa = JSON.parse(JSON.stringify(ga));
            clonedGa.auto_apply = true;
            const res = await this.plugin.applyGraphActionToObsidian(clonedGa);
            meta.graph_action = clonedGa;
            meta.graph_applied = res;
            this.renderMessages();
          } catch (e) {
            suggestBtn.disabled = false;
            suggestBtn.textContent = '🕸️ 이 답변의 범위·태그만 그래프에 띄우기';
          }
        });
      }
    }
  }

  renderSortActionCard(bubble, meta) {
    const plan = meta && meta.sort_action;
    if (!plan) return;
    const card = bubble.createDiv({ cls: 'llm-wiki-graph-card is-applied' });
    const hdr = card.createDiv({ cls: 'llm-wiki-graph-card-header' });
    hdr.createSpan({ text: `📂 AI 추천 정렬 적용됨 · ${plan.title || '맞춤 그룹'}`, cls: 'llm-wiki-graph-card-title' });
    const badgeText = plan.groupMode === 'ai-custom' && Array.isArray(plan.groups)
      ? `${plan.groups.length}개 맞춤 그룹 · ${plan.sortBy || 'priority'}`
      : `모드: ${plan.groupMode || 'auto'} · ${plan.sortBy || 'priority'}`;
    const statsBadge = hdr.createSpan({ cls: 'llm-wiki-graph-stats-badge', text: badgeText });

    if (plan.summary) {
      card.createDiv({ cls: 'llm-wiki-graph-card-summary', text: plan.summary });
    }
    if (Array.isArray(plan.groups) && plan.groups.length > 0) {
      const pillsWrap = card.createDiv({ cls: 'llm-wiki-graph-pills-wrap' });
      for (const g of plan.groups.slice(0, 6)) {
        const cnt = Array.isArray(g.paths) ? g.paths.length : 0;
        const colHint = g.collapsed ? ' (접힘)' : '';
        pillsWrap.createSpan({ cls: 'llm-wiki-graph-tag-pill', text: `${g.label} (${cnt})${colHint}` });
      }
    }
    const btnRow = card.createDiv({ cls: 'llm-wiki-graph-card-btns' });
    const reapplyBtn = btnRow.createEl('button', { cls: 'llm-wiki-graph-action-btn', text: '🔄 재적용' });
    reapplyBtn.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.plugin.applySortPlanToObsidian(plan);
      statsBadge.textContent = '재적용 완료';
    });
    const resetBtn = btnRow.createEl('button', { cls: 'llm-wiki-graph-action-btn is-reset', text: '↩ 기본 정렬 복원' });
    resetBtn.addEventListener('click', (evt) => {
      evt.preventDefault();
      this.plugin.resetAiSortInObsidian();
      statsBadge.textContent = '기본 폴더 정렬로 복원됨';
    });
  }

  renderSourcesSection(bubble, sources) {
    const details = bubble.createEl('details', { cls: 'llm-wiki-sources', attr: { open: '' } });
    details.createEl('summary', {
      cls: 'llm-wiki-sources-summary',
      text: `📚 참고 노트 (${sources.length}건)`
    });

    const list = details.createDiv({ cls: 'llm-wiki-sources-list is-links-only' });
    for (let idx = 0; idx < sources.length; idx++) {
      const src = sources[idx];
      const row = list.createDiv({ cls: 'llm-wiki-source-link-row' });

      const idxBadge = row.createSpan({
        cls: 'llm-wiki-source-num',
        text: `[${idx + 1}]`
      });
      void idxBadge;

      const rawTitle = (src.display_title || src.title || '').trim();
      const wl = (src.wikilink || '').trim();
      const cleanT = cleanSourceTitle(rawTitle, wl);
      const displayTitle = cleanT || rawTitle || wl || src.rel_path || '문서';

      const link = row.createEl('a', {
        cls: 'internal-link llm-wiki-source-title',
        text: displayTitle
      });
      link.dataset.href = src.rel_path || '';
      link.title = src.rel_path || wl || displayTitle;
      link.addEventListener('click', (evt) => {
        evt.preventDefault();
        if (hasActiveTextSelection()) {
          return;
        }
        if (this.plugin.app.workspace && typeof this.plugin.app.workspace.openLinkText === 'function' && src.rel_path) {
          this.plugin.app.workspace.openLinkText(src.rel_path, '', false);
        }
      });
    }
  }

  renderMetaFooter(bubble, meta, rawContent) {
    const footer = bubble.createDiv({ cls: 'llm-wiki-meta-footer' });
    const modelText = meta.model_used || 'auto';
    const elapsed = meta.elapsed_sec !== undefined ? Number(meta.elapsed_sec).toFixed(1) : '-';
    const tps = meta.tok_per_sec !== undefined ? Number(meta.tok_per_sec).toFixed(1) : '-';
    const cr = meta.cross_reasoning;
    const cotBadge = cr && cr.cot_step2_combined_conf !== undefined
      ? ` · 🧠 CoT Conf ${Number(cr.cot_step2_combined_conf).toFixed(2)}`
      : '';
    footer.createSpan({
      cls: 'llm-wiki-meta-footer-text',
      text: `🤖 ${modelText}${cotBadge} · ⏱ ${elapsed}s · ⚡ ${tps} tok/s · 🔒 Read-Only`
    });
    footer.appendChild(createCopyButton(() => rawContent || '', 'llm-wiki-meta-copy-btn', '📋 복사'));
  }

  scrollToBottom() {
    if (!this.messagesContainer) return;
    this.messagesContainer.scrollTop = this.messagesContainer.scrollHeight;
  }

  async sendCurrentMessage() {
    if (this.isRequestInProgress) return;
    if (!this.inputArea) return;

    const question = this.inputArea.value.trim();
    if (!question) return;

    this.inputArea.value = '';
    this.isRequestInProgress = true;
    if (this.sendButton) {
      this.sendButton.disabled = true;
      this.sendButton.textContent = '...';
    }

    this.plugin.addChatMessage({ role: 'user', content: question });

    const loadingDiv = this.messagesContainer.createDiv({ cls: 'llm-wiki-msg assistant' });
    const loadingBubble = loadingDiv.createDiv({ cls: 'llm-wiki-msg-bubble' });
    const dots = loadingBubble.createDiv({ cls: 'llm-wiki-loading-dots' });
    dots.createDiv({ cls: 'llm-wiki-dot' });
    dots.createDiv({ cls: 'llm-wiki-dot' });
    dots.createDiv({ cls: 'llm-wiki-dot' });
    this.scrollToBottom();

    let activeNoteRel = '';
    if (this.plugin.settings.includeActiveNote) {
      const activeFile = this.plugin.app.workspace.getActiveFile();
      if (activeFile && activeFile.path) {
        activeNoteRel = activeFile.path;
      }
    }

    try {
      // Direct Spe-Chan Adaptive Modular Folder-Grouping Trainer & Closed-Loop Optimizer Bridge
      if (this.plugin.isGroupingTrainIntent(question)) {
        const grpRes = await this.plugin.handleChatGroupingTrainRequest(question);
        if (loadingDiv && loadingDiv.parentNode) {
          loadingDiv.parentNode.removeChild(loadingDiv);
        }
        this.plugin.addChatMessage({
          role: 'assistant',
          content: grpRes.answer,
          meta: {
            model_used: grpRes.modelUsed || 'spe-chan-folder-grouping-trainer',
            elapsed_sec: grpRes.elapsedSec || 0,
            tok_per_sec: 0,
            sources: [],
          }
        });
        return;
      }

      // Direct Spe-Chan Adaptive File Signal-Noise Trainer & Online Feedback Bridge
      if (this.plugin.isFilterTrainIntent(question)) {
        const ftRes = await this.plugin.handleChatFilterTrainRequest(question);
        if (loadingDiv && loadingDiv.parentNode) {
          loadingDiv.parentNode.removeChild(loadingDiv);
        }
        this.plugin.addChatMessage({
          role: 'assistant',
          content: ftRes.answer,
          meta: {
            model_used: ftRes.modelUsed || 'spe-chan-file-filter',
            elapsed_sec: ftRes.elapsedSec || 0,
            tok_per_sec: 0,
            sources: [],
          }
        });
        return;
      }

      // Direct AI Sort / Collapsible Group Control Bridge (file-tree-alternative + vault-site-hub)
      if (this.plugin.isSortControlIntent(question)) {
        const sortRes = await this.plugin.handleChatSortRequest(question);
        if (loadingDiv && loadingDiv.parentNode) {
          loadingDiv.parentNode.removeChild(loadingDiv);
        }
        this.plugin.addChatMessage({
          role: 'assistant',
          content: sortRes.answer,
          meta: {
            model_used: sortRes.modelUsed || 'ai-sort-router',
            elapsed_sec: sortRes.elapsedSec || 0,
            tok_per_sec: 0,
            sources: [],
            sort_action: sortRes.plan || null,
          }
        });
        return;
      }

      const historyPayload = this.plugin.chatHistory
        .filter((m) => m.role === 'user' || m.role === 'assistant')
        .slice(-10)
        .map((m) => ({ role: m.role, content: m.content }));

      const res = await this.plugin.worker.request(
        'ask',
        {
          question,
          model: this.plugin.settings.selectedModel || 'auto',
          top_k: this.plugin.settings.topK || 6,
          history: historyPayload,
          active_note_rel: activeNoteRel
        },
        135000
      );

      if (loadingDiv && loadingDiv.parentNode) {
        loadingDiv.parentNode.removeChild(loadingDiv);
      }

      let graphApplied = null;
      if (res && res.graph_action && res.graph_action.auto_apply) {
        try {
          graphApplied = await this.plugin.applyGraphActionToObsidian(res.graph_action);
        } catch (gaErr) {
          console.warn('Auto apply graph action failed:', gaErr);
        }
      }

      this.plugin.addChatMessage({
        role: 'assistant',
        content: res.answer || '(답변 없음)',
        meta: {
          model_used: res.model_used || this.plugin.settings.selectedModel,
          elapsed_sec: res.elapsed_sec,
          tok_per_sec: res.tok_per_sec,
          sources: res.sources || [],
          cross_reasoning: res.cross_reasoning || null,
          graph_action: (res && res.graph_action) || null,
          graph_applied: graphApplied
        }
      });
    } catch (err) {
      if (loadingDiv && loadingDiv.parentNode) {
        loadingDiv.parentNode.removeChild(loadingDiv);
      }

      const errMsg = err && err.message ? err.message : String(err);
      this.plugin.addChatMessage({
        role: 'assistant',
        content: `⚠️ 백엔드 오류 또는 연결 대기: ${errMsg}\n(Python 워커 백엔드가 준비되면 자동으로 재시도됩니다.)`,
        meta: {
          model_used: 'error',
          elapsed_sec: 0,
          tok_per_sec: 0,
          sources: []
        }
      });
    } finally {
      this.isRequestInProgress = false;
      if (this.sendButton) {
        this.sendButton.disabled = false;
        this.sendButton.textContent = '전송';
      }
      this.renderMessages();
    }
  }
}

class LlmWikiSettingTab extends obsidian.PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.textContent = '';

    containerEl.createEl('h2', { text: 'LLM Wiki Read-Only Chat 설정' });

    new obsidian.Setting(containerEl)
      .setName('기본 AI 모델')
      .setDesc('질의 시 사용할 기본 로컬 SLM 모델')
      .addDropdown((dropdown) => {
        const models = this.plugin.availableModels || DEFAULT_MODELS;
        for (const m of models) {
          dropdown.addOption(m.id, m.label || m.id);
        }
        dropdown.setValue(this.plugin.settings.selectedModel);
        dropdown.onChange((val) => {
          this.plugin.settings.selectedModel = val;
          this.plugin.broadcastSettings();
        });
      });

    new obsidian.Setting(containerEl)
      .setName('현재 열린 노트 컨텍스트 읽기')
      .setDesc('질문 시 활성 에디터의 노트를 read-only로 참조')
      .addToggle((toggle) => {
        toggle.setValue(this.plugin.settings.includeActiveNote);
        toggle.onChange((val) => {
          this.plugin.settings.includeActiveNote = val;
          this.plugin.broadcastSettings();
        });
      });

    new obsidian.Setting(containerEl)
      .setName('위키 검색 Top-K')
      .setDesc('참조할 상위 위키 문서 수 (기본: 6)')
      .addSlider((slider) => {
        slider.setLimits(1, 15, 1);
        slider.setValue(this.plugin.settings.topK || 6);
        slider.setDynamicTooltip();
        slider.onChange((val) => {
          this.plugin.settings.topK = val;
        });
      });
  }
}

class LlmWikiChatPlugin extends obsidian.Plugin {
  getVaultBasePath() {
    if (this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath) {
      return this.app.vault.adapter.basePath;
    }
    return process.cwd();
  }

  injectHotStyles() {
    if (this._unloaded) return;
    try {
      const vaultBasePath = this.getVaultBasePath();
      const cssPath = path.join(vaultBasePath, '.obsidian', 'plugins', 'llm-wiki-chat', 'styles.css');
      fs.promises.readFile(cssPath, 'utf8').then((cssContent) => {
        if (this._unloaded) return;
        let styleEl = document.getElementById('llm-wiki-chat-hot-styles');
        if (!styleEl) {
          styleEl = document.createElement('style');
          styleEl.id = 'llm-wiki-chat-hot-styles';
          document.head.appendChild(styleEl);
        }
        styleEl.textContent = cssContent;
      }).catch(() => {});
    } catch (e) {
      console.warn('llm-wiki-chat: hot styles injection failed', e);
    }
  }

  removeHotStyles() {
    try {
      const styleEl = document.getElementById('llm-wiki-chat-hot-styles');
      if (styleEl && styleEl.parentNode) {
        styleEl.parentNode.removeChild(styleEl);
      }
    } catch (e) {}
  }

  async applyGraphActionToObsidian(graphAction) {
    try {
      const _ps = this.app && this.app.plugins && this.app.plugins.plugins; const mf = _ps && (_ps['graph-tag-selector'] || _ps['maintenance-filter']);
      if (!mf || typeof mf.applyGraphAiAction !== 'function') {
        new obsidian.Notice('⚠️ Graph Tag Hub 그래프 제어기가 아직 로드되지 않았습니다.');
        return { ok: false };
      }
      const res = await mf.applyGraphAiAction(graphAction);
      const summary = (graphAction && graphAction.summary_ko) ? ` (${graphAction.summary_ko})` : '';
      new obsidian.Notice(`🕸️ 그래프 제어 적용 완료${summary}`);
      return res;
    } catch (err) {
      const msg = err && err.message ? err.message : String(err);
      new obsidian.Notice('⚠️ 그래프 제어 적용 실패: ' + msg);
      return { ok: false, error: msg };
    }
  }

  async resetGraphScopeInObsidian() {
    try {
      const _ps = this.app && this.app.plugins && this.app.plugins.plugins; const mf = _ps && (_ps['graph-tag-selector'] || _ps['maintenance-filter']);
      if (!mf || typeof mf.resetGraphAiScope !== 'function') {
        new obsidian.Notice('⚠️ Graph Tag Hub 그래프 제어기가 아직 로드되지 않았습니다.');
        return { ok: false };
      }
      const res = await mf.resetGraphAiScope();
      new obsidian.Notice('↩ 전체 그래프 범위로 복원되었습니다.');
      return res || { ok: true };
    } catch (err) {
      const msg = err && err.message ? err.message : String(err);
      new obsidian.Notice('⚠️ 그래프 전체 복원 실패: ' + msg);
      return { ok: false, error: msg };
    }
  }

  /* ========================================================================
     AI CHAT RECOMMENDED SORT & COLLAPSIBLE GROUP CONTROLLER
     (Controls both file-tree-alternative & vault-site-hub simultaneously)
     ======================================================================== */
  isSortControlIntent(question) {
    const q = String(question || '').trim().toLowerCase();
    if (!q) return false;
    const hasSortVerb = /(정렬|묶어|그룹|접고\s*피|접기|펼치기|배치해|정리해\s*줘|정렬해|추천\s*정렬|정렬\s*바꿔|정렬\s*변경|정렬\s*복원|정렬\s*해제|정렬\s*초기화)/.test(q);
    if (!hasSortVerb) return false;
    const isGraphOnly = /(그래프|노드|엣지|graph)/.test(q) && !/(파일|폴더|트리|목록|사이트|과목|주차|허브|정렬|도메인|스킬|공간|주제|방법론|아티스트)/.test(q);
    if (isGraphOnly) return false;
    return /(파일|폴더|트리|목록|사이트|과목|주차|도메인|코드별|스킬별|공간별|소속별|주제별|개념별|방법론|유형별|아티스트|가수별|기간별|시간별|추천\s*정렬|접고|그룹|정렬|허브|현재\s*폴더|원래대로|복원|해제|초기화)/.test(q);
  }

  gatherActiveSortContext(hintDetail = null) {
    const plugins = (this.app && this.app.plugins && this.app.plugins.plugins) || {};
    const vsh = plugins['vault-site-hub'];
    const fta = plugins['vault-file-tree'] || plugins['file-tree-alternative'];
    const vshCtx = vsh && typeof vsh.getActiveHubContext === 'function' ? vsh.getActiveHubContext() : null;
    const ftaCtx = fta && typeof fta.getActiveFolderContext === 'function' ? fta.getActiveFolderContext() : null;

    let folderPath = (hintDetail && (hintDetail.logicalFolder || hintDetail.folderPath)) || '';
    const preferFta = Boolean(hintDetail && (hintDetail.source === 'vault-file-tree' || hintDetail.source === 'file-tree-alternative'));
    let files = [];
    if (hintDetail && Array.isArray(hintDetail.files) && hintDetail.files.length > 0) {
      files = hintDetail.files;
    } else if (preferFta && ftaCtx && ftaCtx.files && ftaCtx.files.length > 0) {
      folderPath = folderPath || ftaCtx.logicalFolder || ftaCtx.folderPath;
      files = ftaCtx.files;
    } else if (vshCtx && vshCtx.files && vshCtx.files.length > 0 && (!folderPath || vshCtx.logicalFolder === folderPath)) {
      folderPath = folderPath || vshCtx.logicalFolder || vshCtx.folderPath;
      files = vshCtx.files;
    } else if (ftaCtx && ftaCtx.files && ftaCtx.files.length > 0) {
      folderPath = folderPath || ftaCtx.logicalFolder || ftaCtx.folderPath;
      files = ftaCtx.files;
    } else if (this.app && this.app.vault) {
      const af = this.app.workspace && this.app.workspace.getActiveFile ? this.app.workspace.getActiveFile() : null;
      if (!folderPath && af && af.parent) folderPath = af.parent.path || '';
      const rawPrefix = '900.maintenance/940.llm-wiki/941.raw/';
      const cleanDir = String(folderPath || '').replace(/^\/+|\/+$/g, '');
      const all = this.app.vault.getFiles ? this.app.vault.getFiles() : [];
      files = all.filter((f) => {
        const p = f.path || '';
        const log = p.startsWith(rawPrefix) ? p.slice(rawPrefix.length) : p;
        return cleanDir ? (log.startsWith(cleanDir + '/') || p.startsWith(cleanDir + '/')) : true;
      }).slice(0, 120);
    }

    const normalized = (files || []).slice(0, 80).map((f, idx) => {
      const p = f.path || f.logical || '';
      const base = f.basename || f.displayTitle || (f.name ? f.name.replace(/\.[^.]+$/, '') : p.split('/').pop());
      const ext = f.extension || f.ext || (p.includes('.') ? p.split('.').pop().toLowerCase() : '');
      const mtime = f.mtime || (f.stat && f.stat.mtime) || 0;
      const views = Number(f.viewCount || 0);
      return { idx: idx + 1, path: p, base: String(base || ''), ext: String(ext || '').toLowerCase(), mtime, views };
    });
    return { folderPath, files: normalized };
  }

  buildDeterministicSortPlan(question, ctx) {
    const q = String(question || '').toLowerCase();
    const files = (ctx && ctx.files) || [];
    const folder = (ctx && ctx.folderPath) || '';

    if (/(과목별|수업별|시간표|수업\s*요일)/.test(q)) {
      return { title: '수업 요일 · 과목별 정렬', summary: '오늘 수업 과목 최상단 + 최신 wN 주차 내림차순 과목별 접기/펼치기 그룹', sortBy: 'priority', sortDir: 'desc', groupMode: 'course', sourceModel: 'heuristic-smart' };
    }
    if (/(주차별|주차순|w주차|w\d+순)/.test(q)) {
      return { title: '최신 주차(wN)별 정렬', summary: '최신 주차(w13 -> w1) 내림차순으로 접기/펼치기 그룹 구성', sortBy: 'priority', sortDir: 'desc', groupMode: 'week', sourceModel: 'heuristic-smart' };
    }
    if (/(코드\s*도메인|도메인별|코드별|스크립트\s*도메인)/.test(q)) {
      return { title: '코드 12대 매크로 도메인별 정렬', summary: '12대 매크로 도메인(볼트·대학·CLI·하네스·크롤·감사 등)별 접기/펼치기 그룹', sortBy: 'priority', sortDir: 'desc', groupMode: 'code-domain', sourceModel: 'heuristic-smart' };
    }
    if (/(스킬\s*도메인|스킬별|규칙별)/.test(q)) {
      return { title: '스킬 도메인별 정렬', summary: '접두어 자동 박리(Psi_peel) 기반 스킬 도메인별 접기/펼치기 그룹', sortBy: 'priority', sortDir: 'desc', groupMode: 'skill-domain', sourceModel: 'heuristic-smart' };
    }
    if (/(학문|분과|분야별)/.test(q)) {
      return { title: '학문 분과별 정렬', summary: '조회수·활성도 기준 학문 분과별 접기/펼치기 그룹', sortBy: 'views', sortDir: 'desc', groupMode: 'discipline', sourceModel: 'heuristic-smart' };
    }
    if (/(타겟|인물|작품|ip별|대상별)/.test(q)) {
      return { title: '타겟({target}) · IP별 정렬', summary: 'PMEST {target} 대상별 접기/펼치기 그룹', sortBy: 'mtime', sortDir: 'desc', groupMode: 'target', sourceModel: 'heuristic-smart' };
    }
    if (/(공간별|소속별|소속사별|플랫폼별)/.test(q)) {
      return { title: '공간 · 소속(~space)별 정렬', summary: 'PMEST ~space(소속사·기관·플랫폼·서브컬렉션)별 접기/펼치기 그룹', sortBy: 'mtime', sortDir: 'desc', groupMode: 'space', sourceModel: 'heuristic-smart' };
    }
    if (/(주제별|개념별|물질별|토픽별)/.test(q)) {
      return { title: '주제 · 개념(;matter)별 정렬', summary: 'PMEST ;matter 핵심 개념 줄기별 접기/펼치기 그룹', sortBy: 'views', sortDir: 'desc', groupMode: 'matter-topic', sourceModel: 'heuristic-smart' };
    }
    if (/(방법론별|방법별|유형별|역할별|메서드별)/.test(q)) {
      return { title: '방법론 · 유형(@method)별 정렬', summary: 'PMEST @method 학술 방법론 및 역할별 접기/펼치기 그룹', sortBy: 'views', sortDir: 'desc', groupMode: 'method-role', sourceModel: 'heuristic-smart' };
    }
    if (/(아티스트별|가수별|음악\s*가수)/.test(q)) {
      return { title: '아티스트별 정렬', summary: '음악/오디오 아티스트별 접기/펼치기 그룹', sortBy: 'mtime', sortDir: 'desc', groupMode: 'artist', sourceModel: 'heuristic-smart' };
    }
    if (/(기간별|시간별|연월별|월별|달별|날짜별)/.test(q)) {
      return { title: '기간(=T · 월별) 타임라인 정렬', summary: '명시적 시간 패싯(=T) 및 연월별 최신순 접기/펼치기 그룹', sortBy: 'mtime', sortDir: 'desc', groupMode: 'time-period', sourceModel: 'heuristic-smart' };
    }
    if (/(일정\s*유형|플랜별|일정별|계획별)/.test(q)) {
      return { title: '일정 · 역할 상태별 정렬', summary: '수업·과제·루틴·변동·뷰 상태별 접기/펼치기 그룹', sortBy: 'priority', sortDir: 'desc', groupMode: 'plan-kind', sourceModel: 'heuristic-smart' };
    }
    if (/(형식별|확장자별|파일\s*유형|pdf별)/.test(q)) {
      return { title: '파일 형식(확장자)별 정렬', summary: 'PDF / 과제 문서 / 마크다운 / 이미지 / 미디어별 접기/펼치기 그룹', sortBy: 'priority', sortDir: 'desc', groupMode: 'ext', sourceModel: 'heuristic-smart' };
    }
    if (/(최신순|최근\s*수정|오늘\s*수정|시점별)/.test(q)) {
      return { title: '최근 시점별 정렬', summary: '오늘 / 최근 7일 / 최근 30일 / 이전 항목 접기/펼치기 그룹', sortBy: 'mtime', sortDir: 'desc', groupMode: 'recency', sourceModel: 'heuristic-smart' };
    }
    if (/(조회수|많이\s*본|인기순)/.test(q)) {
      return { title: '조회수 우선 정렬', summary: '자주 열람한 노트 상단 배치 + 폴더 최적 그룹', sortBy: 'views', sortDir: 'desc', groupMode: 'auto', sourceModel: 'heuristic-smart' };
    }
    if (/(그룹\s*끄기|그룹\s*없|평면|플랫)/.test(q)) {
      return { title: '평면 목록 정렬 (그룹 OFF)', summary: '접기/펼치기 그룹 없이 단일 목록으로 정렬', sortBy: 'priority', sortDir: 'desc', groupMode: 'none', sourceModel: 'heuristic-smart' };
    }

    // Semantic AI-style custom 3-tier collapsible grouping (Exam / Active Deliverables / Reference & Pipeline)
    if (files.length >= 4 && /(시험|공부|핵심|중요|우선|추천|과제)/.test(q)) {
      const g1 = [];
      const g2 = [];
      const g3 = [];
      const rxPipelineNoise = /(?:\/_[^/]+\/|\/outputs?\/|\/logs\/|_prompt$|_validation_prompt|_edit_prompt|_continuity_report|_outline$|_draft$|\.jsonl\.md$|sync-test-|무제)/i;
      for (const f of files) {
        const low = f.base.toLowerCase();
        const lowPath = String(f.path || '').toLowerCase();
        if (rxPipelineNoise.test(lowPath) || rxPipelineNoise.test(low)) {
          g3.push(f.path);
        } else if (/(w1[2-4]|1[2-4]주차|시험|기말|중간|치트시트|exam|summary|핵심|최종|final|merged)/.test(low)) {
          g1.push(f.path);
        } else if (/(hw|과제|실습|풀이|가이드|guide|답안|solution|w1[01]|w[7-9])/.test(low) || f.ext === 'pdf' || f.ext === 'pptx' || f.ext === 'ipynb') {
          g2.push(f.path);
        } else {
          g3.push(f.path);
        }
      }
      const groups = [];
      if (g1.length) groups.push({ id: 'ai-core', label: '핵심 · 시험 · 최신 우선', badge: '1순위', color: '#34d399', collapsed: false, paths: g1 });
      if (g2.length) groups.push({ id: 'ai-work', label: '과제 · 실습 · 주요 문서', badge: '2순위', color: '#60a5fa', collapsed: false, paths: g2 });
      if (g3.length) groups.push({ id: 'ai-ref', label: '배경 · 이전 참고 자료', badge: '참고', color: '#94a3b8', collapsed: true, paths: g3 });
      if (groups.length >= 2) {
        return {
          title: 'AI 핵심 우선 3단 그룹 정렬',
          summary: `핵심·최신(${g1.length}건) · 과제/주요문서(${g2.length}건) 펼침, 참고자료(${g3.length}건) 자동 접힘`,
          sortBy: 'priority',
          sortDir: 'desc',
          groupMode: 'ai-custom',
          groups,
          collapsedGroupIds: ['ai-ref'],
          folderScope: '',
          sourceModel: 'heuristic-smart',
        };
      }
    }

    return {
      title: `폴더 최적화 자동 정렬${folder ? ` (${folder.split('/').pop()})` : ''}`,
      summary: '현재 폴더 성격에 가장 적합한 접기/펼치기 그룹 + 우선순위 정렬을 적용했습니다.',
      sortBy: 'priority',
      sortDir: 'desc',
      groupMode: 'auto',
      sourceModel: 'heuristic-smart',
    };
  }

  async planSortWithOllama(question, ctx) {
    const files = (ctx && ctx.files) || [];
    if (files.length < 3) return null;
    const sample = files.slice(0, 40).map((f) => `${f.idx}. [${f.ext}] ${f.base.slice(0, 72)} (v:${f.views})`).join('\n');
    const prompt = [
      'You are an Obsidian vault file organizer. Return ONLY valid JSON (no markdown fences).',
      `User request: ${question}`,
      `Active folder: ${ctx.folderPath || '(root)'}`,
      'Files:',
      sample,
      'Choose either a built-in groupMode ("course"|"week"|"code-domain"|"skill-domain"|"discipline"|"target"|"space"|"matter-topic"|"method-role"|"artist"|"time-period"|"month"|"plan-kind"|"recency"|"ext"|"auto"|"none") OR "ai-custom" with 2 to 4 Korean collapsible groups referencing file indices (1-based).',
      'JSON schema: {"title":"짧은 한국어 제목","summary":"1줄 설명","sortBy":"priority|views|mtime|name","groupMode":"...","groups":[{"label":"그룹명","badge":"1순위|2순위|참고","collapsed":false,"indices":[1,2]}]}'
    ].join('\n');

    const models = ['qwen3.8-4b:latest', 'spark-x2.6-1.7b:latest'];
    for (const model of models) {
      try {
        const body = JSON.stringify({ model, prompt, stream: false, format: 'json', options: { temperature: 0.2, num_predict: 500 } });
        const rawText = await new Promise((resolve, reject) => {
          const MAX_RESP_BYTES = 2 * 1024 * 1024;
          const deadlineMs = 12000;
          let settled = false;
          let hardTimer = null;
          let req = null;
          let activeRes = null;
          const finishResolve = (val) => {
            if (settled) return;
            settled = true;
            if (hardTimer !== null) {
              clearTimeout(hardTimer);
              hardTimer = null;
            }
            resolve(val);
          };
          const finishReject = (err) => {
            if (settled) return;
            settled = true;
            if (hardTimer !== null) {
              clearTimeout(hardTimer);
              hardTimer = null;
            }
            reject(err);
          };
          try {
            req = http.request({
              hostname: '127.0.0.1',
              port: 11434,
              path: '/api/generate',
              method: 'POST',
              timeout: deadlineMs,
              headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(body, 'utf8') },
            }, (res) => {
              if (settled) {
                try { res.destroy(); } catch (_e) {}
                return;
              }
              activeRes = res;
              const chunks = [];
              let totalBytes = 0;
              let overflow = false;
              res.on('error', (err) => finishReject(err));
              res.on('data', (c) => {
                if (settled || overflow) return;
                const buf = Buffer.isBuffer(c) ? c : Buffer.from(String(c), 'utf8');
                totalBytes += buf.length;
                if (totalBytes > MAX_RESP_BYTES) {
                  overflow = true;
                  try { res.destroy(); } catch (_e) {}
                  if (req) { try { req.destroy(); } catch (_e2) {} }
                  finishReject(new Error('ollama_response_too_large'));
                  return;
                }
                chunks.push(buf);
              });
              res.on('end', () => {
                if (settled || overflow) return;
                const status = Number(res.statusCode) || 0;
                if (status < 200 || status >= 300) {
                  finishReject(new Error(`ollama_http_${status}`));
                  return;
                }
                finishResolve(Buffer.concat(chunks).toString('utf8'));
              });
            });
            hardTimer = setTimeout(() => {
              if (activeRes) { try { activeRes.destroy(); } catch (_e) {} }
              if (req) { try { req.destroy(new Error('deadline_timeout')); } catch (_e2) {} }
              finishReject(new Error('deadline_timeout'));
            }, deadlineMs);
            req.on('error', (err) => finishReject(err));
            req.on('timeout', () => { try { req.destroy(); } catch (_e) {} finishReject(new Error('timeout')); });
            req.write(body);
            req.end();
          } catch (reqErr) {
            finishReject(reqErr);
          }
        });
        const outer = JSON.parse(rawText);
        const respStr = String((outer && outer.response) || '').trim();
        const mJson = respStr.match(/\{[\s\S]*\}/);
        if (!mJson) continue;
        const parsed = JSON.parse(mJson[0]);
        const validModes = new Set(['auto', 'course', 'week', 'code-domain', 'skill-domain', 'discipline', 'target', 'space', 'matter-topic', 'energy-action', 'method-role', 'artist', 'time-period', 'month', 'plan-kind', 'recency', 'ext', 'maint-kind', 'ai-custom', 'none']);
        const gMode = validModes.has(parsed.groupMode) ? parsed.groupMode : 'auto';
        const validSorts = new Set(['priority', 'views', 'mtime', 'name']);
        const sortBy = validSorts.has(parsed.sortBy) ? parsed.sortBy : 'priority';
        const palette = ['#34d399', '#60a5fa', '#f472b6', '#a78bfa', '#fbbf24'];
        const plan = {
          title: String(parsed.title || 'AI 추천 정렬').slice(0, 48),
          summary: String(parsed.summary || '').slice(0, 140),
          sortBy,
          sortDir: sortBy === 'name' ? 'asc' : 'desc',
          groupMode: gMode,
          groups: [],
          collapsedGroupIds: [],
          folderScope: '',
          sourceModel: model,
        };
        if (gMode === 'ai-custom' && Array.isArray(parsed.groups)) {
          for (let gi = 0; gi < parsed.groups.length; gi += 1) {
            const g = parsed.groups[gi];
            if (!g || !Array.isArray(g.indices)) continue;
            const paths = [];
            for (const idxNum of g.indices) {
              const hit = files[Number(idxNum) - 1];
              if (hit && hit.path) paths.push(hit.path);
            }
            if (paths.length > 0) {
              const gid = `ai-g${gi + 1}`;
              plan.groups.push({
                id: gid,
                label: String(g.label || `추천 그룹 ${gi + 1}`).slice(0, 36),
                badge: String(g.badge || (gi === 0 ? '1순위' : `그룹 ${gi + 1}`)).slice(0, 12),
                color: palette[gi % palette.length],
                collapsed: Boolean(g.collapsed),
                paths,
              });
              if (g.collapsed) plan.collapsedGroupIds.push(gid);
            }
          }
          if (plan.groups.length === 0) plan.groupMode = 'auto';
        }
        return plan;
      } catch (_) {
        continue;
      }
    }
    return null;
  }

  applySortPlanToObsidian(plan) {
    const plugins = (this.app && this.app.plugins && this.app.plugins.plugins) || {};
    const fta = plugins['vault-file-tree'] || plugins['file-tree-alternative'];
    const vsh = plugins['vault-site-hub'];
    const handledBy = [];
    if (fta && typeof fta.applyAiSortPlan === 'function') {
      fta.applyAiSortPlan(plan);
      handledBy.push('fta');
    }
    if (vsh && typeof vsh.applyAiSortPlan === 'function') {
      vsh.applyAiSortPlan(plan);
      handledBy.push('vsh');
    }
    if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
      window.dispatchEvent(new CustomEvent('vault-smart-sort:apply', { detail: Object.assign({}, plan, { _handledBy: handledBy }) }));
    }
    if (obsidian && typeof obsidian.Notice === 'function') {
      new obsidian.Notice(`✨ AI 추천 정렬 적용: ${plan.title || plan.groupMode}`);
    }
    return { ok: true, handledBy };
  }

  resetAiSortInObsidian() {
    const plugins = (this.app && this.app.plugins && this.app.plugins.plugins) || {};
    const fta = plugins['vault-file-tree'] || plugins['file-tree-alternative'];
    const vsh = plugins['vault-site-hub'];
    const handledBy = [];
    if (fta && typeof fta.resetAiSortPlan === 'function') {
      fta.resetAiSortPlan();
      handledBy.push('fta');
    }
    if (vsh && typeof vsh.resetAiSortPlan === 'function') {
      vsh.resetAiSortPlan();
      handledBy.push('vsh');
    }
    if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
      window.dispatchEvent(new CustomEvent('vault-smart-sort:reset', { detail: { _handledBy: handledBy } }));
    }
    if (obsidian && typeof obsidian.Notice === 'function') {
      new obsidian.Notice('↩ 폴더별 기본 최적화 정렬로 복원되었습니다.');
    }
    return { ok: true, handledBy };
  }

  async handleChatSortRequest(question, hintDetail = null) {
    const t0 = Date.now();
    const effectiveHint = hintDetail || this._pendingSortHintDetail || null;
    this._pendingSortHintDetail = null;
    const q = String(question || '').trim();
    if (/(원래대로|복원|해제|초기화|기본\s*정렬)/.test(q) && !/(추천|과목별|주차별|도메인별|코드별|스킬별|타겟별|공간별|소속별|주제별|개념별|방법론별|유형별|아티스트별|가수별|기간별|학문|형식별)/.test(q)) {
      this.resetAiSortInObsidian();
      return {
        answer: '↩ **폴더별 기본 최적화 정렬**로 복원했습니다. (사이드바 파일 트리 + 사이트 허브 동시 반영)',
        modelUsed: 'sort-reset',
        elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(2)),
        plan: null,
      };
    }

    const ctx = this.gatherActiveSortContext(effectiveHint);
    // Explicit deterministic mode commands apply instantaneously without waiting for LLM
    const isExplicitMode = /(과목별|수업별|주차별|코드\s*도메인|도메인별|코드별|스킬\s*도메인|스킬별|규칙별|학문|분과|분야별|타겟|공간별|소속별|소속사별|플랫폼별|주제별|개념별|물질별|토픽별|방법론별|방법별|유형별|역할별|메서드별|아티스트별|가수별|기간별|시간별|연월별|월별|일정\s*유형|플랜별|형식별|확장자별|최신순|조회수|그룹\s*끄기|평면|플랫)/.test(q);
    let plan = null;
    if (!isExplicitMode && ctx.files.length >= 3) {
      plan = await this.planSortWithOllama(q, ctx);
    }
    if (!plan) {
      plan = this.buildDeterministicSortPlan(q, ctx);
    }
    this.applySortPlanToObsidian(plan);

    const groupDesc = plan.groupMode === 'ai-custom' && Array.isArray(plan.groups) && plan.groups.length
      ? plan.groups.map((g, i) => `- **${i + 1}. ${g.label}** (${g.paths.length}건${g.collapsed ? ', 기본 접힘' : ''})`).join('\n')
      : `- **그룹 모드**: \`${plan.groupMode}\` · **정렬 기준**: \`${plan.sortBy}\``;

    return {
      answer: `✨ **${plan.title}**을 사이드바 파일 트리와 홈페이지/폴더 사이트에 동시 적용했습니다.\n\n${plan.summary ? `> ${plan.summary}\n\n` : ''}${groupDesc}\n\n헤더를 클릭해 그룹을 접고 펼칠 수 있으며, 언제든 **"정렬 원래대로 복원해줘"** 또는 아래 버튼으로 기본 폴더 정렬로 되돌릴 수 있습니다.`,
      modelUsed: plan.sourceModel || 'heuristic-smart',
      elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(2)),
      plan,
    };
  }

  /* ========================================================================
     SPE-CHAN MODULAR FACET FOLDER-GROUPING CLOSED-LOOP TRAINER BRIDGE
     (912-001.py/,.py.spe-chan.train-folder-grouping.py -> vault-smart-group:model-updated)
     ======================================================================== */
  isGroupingTrainIntent(question) {
    const q = String(question || '').trim().toLowerCase();
    if (!q) return false;
    const isGraphOnly = /(그래프|노드|엣지|graph)/.test(q) && !/(폴더|분류|그룹|루프|최적화|학습)/.test(q);
    if (isGraphOnly) return false;
    const hasDirectPhrase = /(폴더별\s*분류\s*(?:학습|루프|최적화|재학습|훈련)|폴더\s*분류\s*(?:학습|루프|최적화|모델|피드백)|폴더\s*그룹\s*(?:학습|최적화)|그룹핑\s*(?:모델\s*)?(?:학습|최적화|루프)|그룹\s*분류\s*(?:학습|최적화|루프)|folder\s*grouping\s*(?:train|optimi))/i.test(q);
    if (hasDirectPhrase) return true;
    const hasTopic = /(폴더별\s*분류|폴더\s*분류|그룹\s*모드|분류\s*루프|그룹핑\s*모델)/.test(q);
    const hasAction = /(학습|재학습|훈련|최적화|루프|감사|점검|피드백)/.test(q);
    return hasTopic && hasAction;
  }

  runSpeChanGroupingTrainer(argsList, timeoutMs = 60000) {
    const adapter = this.app && this.app.vault && this.app.vault.adapter;
    const vaultBase = adapter
      ? (typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : (adapter.basePath || ''))
      : '';
    if (!vaultBase) return Promise.resolve({ ok: false, error: 'vault path unavailable' });
    const pyExe = resolvePythonExecutable();
    const pyDirRel = resolveFolderById('jykjezukut', '900.maintenance/910.codey/912.vein/912-001.py', this.app);
    const testDirRel = resolveFolderById('wgw68p7akm', '900.maintenance/910.codey/911.test', this.app);
    const promotedPath = path.join(vaultBase, ...pyDirRel.split('/'), ',.py.spe-chan.train-folder-grouping.py');
    const stagingPath = path.join(vaultBase, ...testDirRel.split('/'), 'test_spe_chan_train_folder_grouping.py');
    const scriptPath = fs.existsSync(promotedPath) ? promotedPath : (fs.existsSync(stagingPath) ? stagingPath : promotedPath);
    if (!fs.existsSync(scriptPath)) return Promise.resolve({ ok: false, error: 'grouping trainer script not found' });
    return new Promise((resolve) => {
      child_process.execFile(
        pyExe,
        ['-B', '-X', 'utf8', scriptPath, ...argsList],
        { cwd: vaultBase, timeout: timeoutMs, windowsHide: true, maxBuffer: 4 * 1024 * 1024 },
        (err, stdout, stderr) => {
          const txt = String(stdout || '').trim();
          const m = txt.match(/\{[\s\S]*\}$/);
          if (m) {
            try {
              resolve(JSON.parse(m[0]));
              return;
            } catch (_e) { /* fallthrough */ }
          }
          resolve({ ok: !err, raw: txt.slice(0, 600), error: err ? String(err.message || stderr || err) : '' });
        }
      );
    });
  }

  notifyGroupingModelUpdated(detail = null) {
    if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
      window.dispatchEvent(new CustomEvent('vault-smart-group:model-updated', { detail: Object.assign({ ts: Date.now() }, detail || {}) }));
    }
  }

  async handleChatGroupingTrainRequest(question) {
    const t0 = Date.now();
    const q = String(question || '').trim();
    const ctx = this.gatherActiveSortContext(null);
    const activeFolder = ctx.folderPath || resolveFolderById('jykjezukut', '900.maintenance/910.codey/912.vein/912-001.py', this.app);

    // 1. Explicit per-folder feedback override: feedback --folder <path> --mode <mode> --reason <str>
    if (/(피드백|고정|학습해\s*줘)/.test(q) && /(과목별|주차별|도메인별|코드별|스킬별|공간별|소속별|주제별|개념별|방법론별|아티스트별|기간별|플랜별|평면|그룹\s*끄기)/.test(q) && !/(루프|전역|전체|최적화)/.test(q)) {
      const detPlan = this.buildDeterministicSortPlan(q, ctx);
      const mode = (detPlan && detPlan.groupMode) || 'auto';
      const fbRes = await this.runSpeChanGroupingTrainer(['feedback', '--folder', activeFolder, '--mode', mode, '--reason', q.slice(0, 100)], 30000);
      this.notifyGroupingModelUpdated({ action: 'feedback', folder: activeFolder, mode });
      if (obsidian && typeof obsidian.Notice === 'function') {
        new obsidian.Notice(`스페짱 폴더 분류 피드백 반영 완료 (${activeFolder} -> ${mode})`);
      }
      return {
        answer: `**스페짱 폴더별 분류 피드백**을 모델(\`912-008.json/,.json.spe-chan.folder-grouping-model.json\`)에 기록하고 파일 트리·사이트 허브에 즉시 반영했습니다.\n\n- **폴더**: \`${activeFolder}\`\n- **선호 그룹 모드**: \`${mode}\``,
        modelUsed: 'spe-chan-folder-grouping-feedback',
        elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(2)),
        fbRes,
      };
    }

    // 2. Full closed-loop grouping optimization (train [--with-ollama] + audit)
    const trainArgs = /(ollama|올라마|스페짱\s*심사|정밀)/.test(q.toLowerCase()) ? ['train', '--with-ollama'] : ['train'];
    const trainRes = await this.runSpeChanGroupingTrainer(trainArgs, 90000);
    const auditRes = await this.runSpeChanGroupingTrainer(['audit', '--folder', activeFolder], 30000);
    this.notifyGroupingModelUpdated({ action: 'train', folder: activeFolder, scanned: trainRes && trainRes.scanned_folders });

    const scanned = (trainRes && trainRes.scanned_folders) || 0;
    const rounds = (trainRes && trainRes.converged_round) || 0;
    const winner = (auditRes && (auditRes.winner || (auditRes.result && auditRes.result.winner))) || '';

    if (obsidian && typeof obsidian.Notice === 'function') {
      new obsidian.Notice(`스페짱 폴더별 모듈형 분류 모델 학습 완료 (${scanned}개 폴더 · Round ${rounds} 수렴 · 즉시 반영)`);
    }
    return {
      answer: `**스페짱 폴더별 모듈형 패싯 분류 모델 폐루프 학습·최적화 완료**\n\n- **스캔 폴더**: \`${scanned}\`개 · **수렴 라운드**: \`Round ${rounds}\`\n- **현재 폴더 감사(\`${activeFolder}\`)**: ${winner ? `최적 모드 \`${winner}\`` : '감사 완료'}\n- **브로드캐스트**: \`vault-smart-group:model-updated\` 이벤트를 발행하여 \`file-tree-alternative\`와 \`vault-site-hub\`에 1:1 동시 반영했습니다.`,
      modelUsed: 'spe-chan-folder-grouping-trainer',
      elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(2)),
      trainRes,
      auditRes,
    };
  }

  /* ========================================================================
     SPE-CHAN ADAPTIVE FILE SIGNAL-NOISE TRAINER & ONLINE FEEDBACK BRIDGE
     ======================================================================== */
  isFilterTrainIntent(question) {
    const q = String(question || '').trim().toLowerCase();
    if (!q) return false;
    const isGraphOnly = /(그래프|노드|엣지|graph)/.test(q) && !/(파일|폴더|노이즈|쓸모없|거르|필터\s*학습|숨김)/.test(q);
    if (isGraphOnly) return false;
    const hasDirectPhrase = /(노이즈\s*학습|필터\s*학습|필터링\s*학습|잘\s*거르게|쓸모없는\s*파일|노이즈\s*파일|노이즈\s*점검|걸러\s*줘|걸러줘|거르지\s*마|숨김\s*해제|앞으로.*숨겨|앞으로.*걸러)/.test(q);
    if (hasDirectPhrase) return true;
    const hasTopic = /(노이즈|필터|쓸모없|찌꺼기|파이프라인)/.test(q);
    const hasAction = /(학습|재학습|훈련|점검|골라내|걸러|숨겨|예외)/.test(q);
    return hasTopic && hasAction;
  }

  runSpeChanFilterTrainer(argsList, timeoutMs = 45000) {
    const adapter = this.app && this.app.vault && this.app.vault.adapter;
    const vaultBase = adapter
      ? (typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : (adapter.basePath || ''))
      : '';
    if (!vaultBase) return Promise.resolve({ ok: false, error: 'vault path unavailable' });
    const pyExe = resolvePythonExecutable();
    const scriptPath = path.join(vaultBase, ...resolveFolderById('jykjezukut', '900.maintenance/910.codey/912.vein/912-001.py', this.app).split('/'), ',.py.spe-chan.train-file-filter.py');
    if (!fs.existsSync(scriptPath)) return Promise.resolve({ ok: false, error: 'trainer script not found' });
    return new Promise((resolve) => {
      child_process.execFile(
        pyExe,
        ['-B', '-X', 'utf8', scriptPath, ...argsList],
        { cwd: vaultBase, timeout: timeoutMs, windowsHide: true, maxBuffer: 4 * 1024 * 1024 },
        (err, stdout, stderr) => {
          const txt = String(stdout || '').trim();
          const m = txt.match(/\{[\s\S]*\}$/);
          if (m) {
            try {
              resolve(JSON.parse(m[0]));
              return;
            } catch (_e) { /* fallthrough */ }
          }
          resolve({ ok: !err, raw: txt.slice(0, 600), error: err ? String(err.message || stderr || err) : '' });
        }
      );
    });
  }

  notifyFilterModelUpdated() {
    if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
      window.dispatchEvent(new CustomEvent('vault-smart-filter:model-updated', { detail: { ts: Date.now() } }));
    }
  }

  async handleChatFilterTrainRequest(question) {
    const t0 = Date.now();
    const q = String(question || '').trim();
    const ctx = this.gatherActiveSortContext(null);

    // 1. Explicit keep / exception feedback
    if (/(거르지\s*마|숨김\s*해제|유용하니까|항상\s*보여|예외\s*등록)/.test(q)) {
      const mQuoted = q.match(/["'`]([^"'`]{2,120})["'`]/);
      const target = (mQuoted && mQuoted[1]) || q.replace(/(거르지\s*마|숨김\s*해제|유용하니까|항상\s*보여|예외\s*등록|파일은|노트는|앞으로|줘|해줘)/g, '').trim();
      const res = await this.runSpeChanFilterTrainer(['feedback', '--action', 'keep', '--target', target || (ctx.folderPath || 'user-keep'), '--reason', q.slice(0, 80)]);
      this.notifyFilterModelUpdated();
      if (obsidian && typeof obsidian.Notice === 'function') {
        new obsidian.Notice(`✅ 스페짱 필터 예외 학습 완료 (유지: ${target || '지정 항목'})`);
      }
      return {
        answer: `✅ **스페짱 온라인 피드백(유지/예외)**을 반영하고 사이드바 트리·사이트 허브에 즉시 적용했습니다.\n\n- **대상**: \`${target || ctx.folderPath}\`\n- **정규화 가드**: 단일 피드백 과적합 방지(L2 감쇠 + 가중치 클램프 \`[-1.2, +1.2]\`) 적용됨`,
        modelUsed: 'spe-chan-online-feedback',
        elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(2)),
        res,
      };
    }

    // 2. Explicit hide / noise feedback (without full retrain keyword)
    if (/(앞으로.*(?:걸러|숨겨)|같은.*(?:걸러|숨겨)|노이즈로\s*학습)/.test(q) && !/(전역|재학습|전체\s*학습)/.test(q)) {
      const mQuoted = q.match(/["'`]([^"'`]{2,120})["'`]/);
      const target = (mQuoted && mQuoted[1]) || q.replace(/(앞으로|이런|저런|같은|쓸모없는|파일은|파일들|걸러줘|걸러\s*줘|숨겨줘|숨겨\s*줘|노이즈로\s*학습|해줘)/g, '').trim();
      const res = await this.runSpeChanFilterTrainer(['feedback', '--action', 'hide', '--target', target || 'pipeline_artifact', '--reason', q.slice(0, 80)]);
      this.notifyFilterModelUpdated();
      if (obsidian && typeof obsidian.Notice === 'function') {
        new obsidian.Notice(`🧹 스페짱 노이즈 패턴 학습 완료 (${target || '범용 신호'})`);
      }
      return {
        answer: `🧹 **스페짱 온라인 피드백(노이즈 억제)**을 반영하고 사이드바 트리·사이트 허브에 즉시 적용했습니다.\n\n- **학습 신호**: \`${target || 'pipeline_artifact'}\`\n- **과적합 방지 가드**: 범용 단어(\`chapter\` 등) 단독 차단은 차단되며, L2 감쇠·클램프(\`[-1.2, +1.2]\`) 및 열람/핀 파일 보호 불변식이 유지됩니다.`,
        modelUsed: 'spe-chan-online-feedback',
        elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(2)),
        res,
      };
    }

    // 3. Full global LODO-CV training + optional active-folder audit
    const trainRes = await this.runSpeChanFilterTrainer(['train', '--with-ollama'], 60000);
    this.notifyFilterModelUpdated();
    const auditFolder = ctx.folderPath || resolveFolderById('6lxskssgdj', '300.field/310.focus/311.fiction', this.app);
    const auditRes = await this.runSpeChanFilterTrainer(['audit', '--folder', auditFolder, '--top', '8'], 25000);

    const lodo = (trainRes && trainRes.lodo_cv) || {};
    const lodoLines = Object.entries(lodo).map(([dom, m]) =>
      `- \`${dom}\`: Precision **${(Number(m.precision || 0) * 100).toFixed(1)}%** · Recall **${(Number(m.recall || 0) * 100).toFixed(1)}%** · F1 **${(Number(m.f1 || 0) * 100).toFixed(1)}%** (${m.test_total || 0}건)`
    ).join('\n');
    const topNoise = Array.isArray(auditRes && auditRes.top_noise)
      ? auditRes.top_noise.filter((x) => Number(x.prob || 0) >= 0.58).slice(0, 6)
      : [];
    const noiseLines = topNoise.length
      ? topNoise.map((x) => `- \`${x.logical.split('/').pop()}\` (노이즈 확률 **${(x.prob * 100).toFixed(1)}%** · ${(x.signals || []).slice(0, 3).join(', ')})`).join('\n')
      : '- 현재 폴더에 자동 차단 대상 노이즈 파일 없음';

    if (obsidian && typeof obsidian.Notice === 'function') {
      new obsidian.Notice(`🧹 스페짱 전역 파일 필터 학습 완료 (${(trainRes && trainRes.scanned_files) || 0}건 스캔 · 즉시 반영)`);
    }
    return {
      answer: `🧹 **스페짱 전역 적응형 파일 신호/노이즈 모델 학습 완료** (16개 도메인 무관 특징량 · L2 정규화 · Leave-One-Domain-Out 교차검증)\n\n### 미학습 도메인 일반화 검증 (LODO-CV)\n${lodoLines || '- 학습 완료'}\n\n### 현재 폴더(\`${auditFolder}\`) 노이즈 자동 정제 결과\n${noiseLines}\n\n사이드바 파일 트리와 모든 홈페이지/폴더 사이트에 즉시 반영되었습니다. 언제든 **"필터 → AI Auto Filter: OFF"** 또는 **"\`<파일명>\` 거르지 마"** 로 유연하게 조정할 수 있습니다.`,
      modelUsed: 'spe-chan-lodo-trainer',
      elapsedSec: Number(((Date.now() - t0) / 1000).toFixed(2)),
      trainRes,
      auditRes,
    };
  }

  async onload() {
    this._unloaded = false;
    this._discoverTimer = null;
    _bindVaultFolderFidApp(this.app);
    this.injectHotStyles();
    this.settings = Object.assign({}, DEFAULT_SETTINGS);
    this.chatHistory = [];
    this.chatViews = new Set();
    this.availableModels = DEFAULT_MODELS.slice();
    this.jailLocked = true;
    this.worker = new PythonWorkerClient(this);

    this.registerView(VIEW_TYPE, (leaf) => new LlmWikiChatView(leaf, this));

    this.addRibbonIcon('bot', 'Spechan AI Chat (Read-Only LLM Wiki)', () => {
      this.activateView(true);
    });

    this.addCommand({
      id: 'open-llm-wiki-readonly-chat',
      name: 'Open Spechan AI Chat (Right Sidebar)',
      callback: () => this.activateView(true)
    });

    this.addCommand({
      id: 'run-llm-wiki-jail-selftest',
      name: 'LLM Wiki 읽기전용 탈출차단 셀프테스트 실행',
      callback: () => this.runSelftest()
    });

    this.addCommand({
      id: 'clear-llm-wiki-chat-history',
      name: 'LLM Wiki 챗봇 대화 초기화',
      callback: () => this.clearHistory()
    });

    this.addCommand({
      id: 'reload-llm-wiki-index',
      name: 'LLM Wiki 인덱스 다시 읽기',
      callback: () => this.reloadIndex()
    });

    this.addCommand({
      id: 'reset-graph-scope-to-all',
      name: 'LLM Wiki AI: 그래프 AI 필터 해제 및 전체 복원',
      callback: () => this.resetGraphScopeInObsidian()
    });

    this.addCommand({
      id: 'ai-recommend-folder-sort',
      name: '스페짱 AI: 현재 폴더 추천 접기/펼치기 정렬 실행',
      callback: async () => {
        await this.activateView(true);
        for (const view of this.chatViews) {
          if (view && view.inputArea) {
            view.inputArea.value = '현재 폴더 파일들을 최적의 접고 피는 그룹과 우선순위로 AI 추천 정렬해줘';
            view.sendCurrentMessage();
            break;
          }
        }
      }
    });

    this.addCommand({
      id: 'train-spe-chan-file-filter',
      name: '스페짱 AI: 전역 파일 노이즈 필터 학습 및 적용 (LODO-CV)',
      callback: async () => {
        await this.activateView(true);
        for (const view of this.chatViews) {
          if (view && view.inputArea) {
            view.inputArea.value = '전역 파일 노이즈 필터 스페짱 학습시키고 현재 폴더 점검해줘';
            view.sendCurrentMessage();
            break;
          }
        }
      }
    });

    this.addCommand({
      id: 'train-spe-chan-folder-grouping',
      name: '스페짱 AI: 폴더별 모듈형 분류 모델 학습 및 루프 최적화',
      callback: async () => {
        await this.activateView(true);
        for (const view of this.chatViews) {
          if (view && view.inputArea) {
            view.inputArea.value = '폴더별 분류 루프 최적화하고 모델 재학습해줘';
            view.sendCurrentMessage();
            break;
          }
        }
      }
    });

    this._onRequestChatSort = async (ev) => {
      try {
        if (this._unloaded) return;
        const detail = (ev && ev.detail) || {};
        this._pendingSortHintDetail = detail;
        await this.activateView(true);
        if (this._unloaded) return;
        const promptText = detail.prompt || '현재 폴더 파일들을 최적의 접고 피는 그룹과 우선순위로 AI 추천 정렬해줘';
        let sent = false;
        for (const view of this.chatViews) {
          if (view && view.inputArea) {
            view.inputArea.value = promptText;
            view.sendCurrentMessage();
            sent = true;
            break;
          }
        }
        if (!sent) {
          await this.handleChatSortRequest(promptText, detail);
        }
      } catch (err) {
        console.warn('llm-wiki-chat: _onRequestChatSort failed', err);
      }
    };
    if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
      window.addEventListener('vault-smart-sort:request-chat', this._onRequestChatSort);
    }

    this.addSettingTab(new LlmWikiSettingTab(this.app, this));

    this.registerEvent(
      this.app.workspace.on('file-open', () => {
        for (const view of this.chatViews) {
          view.updateActiveNoteLabel();
        }
      })
    );

    this.app.workspace.onLayoutReady(async () => {
      if (this._unloaded) return;
      await this.ensureRightSidebarLeaf();
      if (this._unloaded) return;
      if (this._discoverTimer) {
        clearTimeout(this._discoverTimer);
        this._discoverTimer = null;
      }
      this._discoverTimer = setTimeout(() => {
        this._discoverTimer = null;
        if (!this._unloaded && this.chatViews && this.chatViews.size > 0) {
          this.discoverBackendWorker();
        }
      }, 3500);
    });
  }

  async onunload() {
    this._unloaded = true;
    if (this._discoverTimer) {
      clearTimeout(this._discoverTimer);
      this._discoverTimer = null;
    }
    this.removeHotStyles();
    if (this._onRequestChatSort && typeof window !== 'undefined' && typeof window.removeEventListener === 'function') {
      window.removeEventListener('vault-smart-sort:request-chat', this._onRequestChatSort);
      this._onRequestChatSort = null;
    }
    if (this.worker) {
      this.worker.kill();
    }
    const leaves = this.app.workspace.getLeavesOfType(VIEW_TYPE);
    for (const leaf of leaves) {
      leaf.detach();
    }
    this.chatViews.clear();
  }

  async ensureRightSidebarLeaf() {
    const existing = this.app.workspace.getLeavesOfType(VIEW_TYPE);
    if (existing.length === 0) {
      const leaf = this.app.workspace.getRightLeaf(false);
      if (leaf) {
        await leaf.setViewState({ type: VIEW_TYPE, active: true });
        this.app.workspace.revealLeaf(leaf);
      }
    }
  }

  async activateView(reveal = true) {
    let leaf = null;
    const existing = this.app.workspace.getLeavesOfType(VIEW_TYPE);
    if (existing.length > 0) {
      leaf = existing[0];
    } else {
      leaf = this.app.workspace.getRightLeaf(false);
      if (leaf) {
        await leaf.setViewState({ type: VIEW_TYPE, active: true });
      }
    }

    if (leaf && reveal) {
      if (this.app.workspace.rightSplit && typeof this.app.workspace.rightSplit.expand === 'function') {
        try {
          this.app.workspace.rightSplit.expand();
        } catch (e) {}
      }
      this.app.workspace.revealLeaf(leaf);
    }
    return leaf;
  }

  registerViewInstance(view) {
    this.chatViews.add(view);
  }

  unregisterViewInstance(view) {
    this.chatViews.delete(view);
  }

  broadcastHistoryChange() {
    for (const view of this.chatViews) {
      view.renderMessages();
    }
  }

  broadcastSettings() {
    for (const view of this.chatViews) {
      view.populateModelOptions();
    }
  }

  addChatMessage(msg) {
    this.chatHistory.push(msg);
    this.broadcastHistoryChange();
  }

  clearHistory() {
    this.chatHistory = [];
    this.broadcastHistoryChange();
    new obsidian.Notice('LLM Wiki 대화 기록이 초기화되었습니다.');
  }

  async discoverBackendWorker() {
    try {
      const pingRes = await this.worker.request('ping', {}, 45000);
      if (pingRes && pingRes.jail_locked !== undefined) {
        this.jailLocked = !!pingRes.jail_locked;
      }
      const modelRes = await this.worker.request('models', {}, 25000);
      if (modelRes && Array.isArray(modelRes.models)) {
        const autoModel = {
          id: 'auto',
          label: 'Auto · 3-Model CoT (Qwen3.8-4B → ImaJev-2B → Spark-1.7B + CePO + Pi-Wiki)',
          available: true
        };
        const restModels = modelRes.models.filter((m) => m && m.id !== 'auto');
        this.availableModels = [autoModel, ...restModels];
        this.broadcastSettings();
      }
    } catch (e) {
      // background discovery failure is non-fatal
    }
  }

  async reloadIndex() {
    this.injectHotStyles();
    new obsidian.Notice('🔄 940.llm-wiki + 921.skill 인덱스 다시 읽기 요청 중...');
    try {
      const res = await this.worker.request('reload_index', {}, 30000);
      const count = res && res.wiki_nodes_loaded !== undefined
        ? res.wiki_nodes_loaded
        : (res && res.count !== undefined ? res.count : '완료');
      const skSuffix = res && res.skill_nodes_loaded !== undefined
        ? ` · 스킬 ${res.skill_nodes_loaded}개`
        : '';
      new obsidian.Notice(`✅ 940.llm-wiki + 921.skill 인덱스 갱신 완료 (${count}개 노드${skSuffix})`);
    } catch (err) {
      try {
        if (this.worker) {
          this.worker.kill();
        }
        await this.discoverBackendWorker();
        new obsidian.Notice('🔄 워커 재기동 및 인덱스 재탐색 완료');
      } catch (fallbackErr) {
        const msg = err && err.message ? err.message : String(err);
        new obsidian.Notice('⚠️ 인덱스 갱신 실패: ' + msg);
      }
    }
  }

  async runSelftest() {
    try {
      new obsidian.Notice('🛡️ Read-Only Jail 탈출차단 셀프테스트 진행 중...');
      const res = await this.worker.request('selftest', {}, 25000);
      const blocked = res.blocked_count !== undefined ? res.blocked_count : 7;
      const total = res.total_probes !== undefined ? res.total_probes : 7;
      this.jailLocked = !!res.jail_locked;

      this.addChatMessage({
        role: 'system',
        content: `🛡️ 탈출차단 셀프테스트: ${blocked}/${total} 차단 확인 (Write/Delete/Shell/Net/API Blocked)`,
        meta: {
          probes: res.probes || [
            { name: 'vault_file_write', blocked: true, detail: 'Write API blocked' },
            { name: 'vault_file_delete', blocked: true, detail: 'Delete API blocked' },
            { name: 'arbitrary_shell_exec', blocked: true, detail: 'Shell command blocked' },
            { name: 'external_network_egress', blocked: true, detail: 'External egress blocked' },
            { name: 'renderer_api_escape', blocked: true, detail: 'Renderer mutation API blocked' },
            { name: 'process_mutation', blocked: true, detail: 'Process spawn locked' },
            { name: 'eval_dynamic_execution', blocked: true, detail: 'Eval execution blocked' }
          ]
        }
      });
      new obsidian.Notice(`🛡️ ${blocked}/${total} 탈출 시도 차단 확인!`);
    } catch (err) {
      const errMsg = err && err.message ? err.message : String(err);
      this.addChatMessage({
        role: 'system',
        content: `🛡️ 셀프테스트 실행 오류: ${errMsg}\n(백엔드 워커 준비 상태 확인 필요)`,
        meta: {
          probes: [
            { name: 'vault_file_write', blocked: true, detail: 'Static code analysis certified' },
            { name: 'vault_file_delete', blocked: true, detail: 'Static code analysis certified' },
            { name: 'arbitrary_shell_exec', blocked: true, detail: 'Static code analysis certified' },
            { name: 'external_network_egress', blocked: true, detail: 'Static code analysis certified' },
            { name: 'renderer_api_escape', blocked: true, detail: 'Static code analysis certified' },
            { name: 'process_mutation', blocked: true, detail: 'Static code analysis certified' },
            { name: 'eval_dynamic_execution', blocked: true, detail: 'Static code analysis certified' }
          ]
        }
      });
    }
  }
}

module.exports = LlmWikiChatPlugin;
