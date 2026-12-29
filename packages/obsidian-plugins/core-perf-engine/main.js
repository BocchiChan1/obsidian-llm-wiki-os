'use strict';

const obsidian = require('obsidian');
const { Plugin, PluginSettingTab, Modal, Setting, Notice } = obsidian;

let nodeFs = null;
let nodePath = null;
try {
  nodeFs = require('fs');
  nodePath = require('path');
} catch (_) {
  try {
    if (typeof window !== 'undefined' && typeof window.require === 'function') {
      nodeFs = window.require('fs');
      nodePath = window.require('path');
    }
  } catch (_2) {
    // Mobile / browser environment without Node fs
  }
}

const DEFAULT_SETTINGS = {
  enableInstanceOfGuard: true,
  enableFileIdIndex: true,
  enableFrontmatterHydration: true,
  enableRenameSync: true,
  enablePathFirewall: true,
  enableGraphFastPath: true,
  enableFidSearchTools: true,
  enableCompositorOpt: true,
  enableBlurThrottle: true,
  enableLongTaskWatchdog: true,
  graphTextCullScale: 0.38,
  graphArrowCullScale: 0.25,
  longTaskThresholdMs: 100,
  exportTelemetryJson: true,
};

const FID_TOKEN_RE = /^[a-z0-9][a-z0-9-]{6,15}$/i;
const FM_LINK_ID_RE = /^[a-z0-9][a-z0-9_-]{7,23}$/i;
const FM_ID_KEYS = ['ids_outlink', 'rule_id', 'skill_id', 'code_id', 'folder_id'];
const MAX_IDS_OUTLINK_HUB = 64;

// R-FID-EXEMPT: metadataCache heavy binary/cache/log path firewall pattern
const FIREWALL_REGEX = /(?:^|\/)(?:914\.data|919\.logs|490\.logs|node_modules|\.git|__pycache__|\.venv|\.pytest_cache|\.mypy_cache|\.ruff_cache|\.brat-backup)(?:\/|$)|\.(?:safetensors|ckpt|onnx|pt|pth|bin|gguf|wasm|sqlite|sqlite3|db-wal|db-shm|jsonl|log|zip|7z|rar|tar|gz|mp4|mkv|avi|mov|wav|flac|psd|blend)$/i; // R-FID-EXEMPT: metadataCache path firewall pattern

function normalizePath(p) {
  return String(p || '').replace(/\\/g, '/').replace(/^\/+/, '');
}

function fidRank(filePath) {
  const segs = normalizePath(filePath).toLowerCase().split('/');
  for (let i = 0; i < segs.length; i++) {
    const s = segs[i];
    if (s === '480.publish' || s === '470.finals' || s === '490.logs') return 3; // R-FID-EXEMPT: archive duplicate rank
  }
  for (let i = 0; i < segs.length; i++) {
    const s = segs[i];
    if (s === '911.test' || s === '932.tasks') return 2; // R-FID-EXEMPT: staging/task duplicate rank
  }
  for (let i = 0; i < segs.length; i++) {
    if (segs[i] === '941.raw') return 1; // R-FID-EXEMPT: raw note canonical rank
  }
  return 0;
}

function cleanFidCandidate(raw) {
  if (typeof raw !== 'string') return '';
  let s = raw.trim();
  if (s.startsWith('[[') && s.endsWith(']]')) {
    s = s.slice(2, -2).trim();
  }
  const pipeIdx = s.indexOf('|');
  if (pipeIdx >= 0) s = s.slice(0, pipeIdx).trim();
  const hashIdx = s.indexOf('#');
  if (hashIdx >= 0) s = s.slice(0, hashIdx).trim();
  return s;
}

function extractFrontmatterIdLinks(fm) {
  if (!fm || typeof fm !== 'object') return [];
  const results = [];
  const seen = new Set();

  for (let kIdx = 0; kIdx < FM_ID_KEYS.length; kIdx++) {
    const key = FM_ID_KEYS[kIdx];
    const val = fm[key];
    if (val === undefined || val === null) continue;

    if (key === 'ids_outlink' && Array.isArray(val) && val.length > MAX_IDS_OUTLINK_HUB) {
      continue;
    }

    const items = Array.isArray(val) ? val : [val];
    for (let i = 0; i < items.length; i++) {
      const cleaned = cleanFidCandidate(String(items[i] || ''));
      if (!cleaned || !FM_LINK_ID_RE.test(cleaned)) continue;
      const lower = cleaned.toLowerCase();
      if (seen.has(lower)) continue;
      seen.add(lower);
      results.push({
        key,
        link: cleaned,
        original: `[[${cleaned}]]`,
        displayText: cleaned,
      });
    }
  }
  return results;
}

function resolveFolderFidToken(app, rawToken) {
  const tokenStr = String(rawToken || '').trim();
  if (!tokenStr) return null;
  let shallow = false;
  let fid = tokenStr;
  if (fid.toLowerCase().endsWith(':shallow')) {
    shallow = true;
    fid = fid.slice(0, -8);
  } else if (fid.endsWith('/.')) {
    shallow = true;
    fid = fid.slice(0, -2);
  }
  const clean = fid.trim().toLowerCase();
  if (!FID_TOKEN_RE.test(clean)) return null;

  let file = null;
  const mc = app && app.metadataCache;
  if (mc && mc.__cpeFileIdLookup instanceof Map) {
    file = mc.__cpeFileIdLookup.get(clean) || null;
  }
  if (!file && mc && typeof mc.getLinkpathDest === 'function') {
    const dests = mc.getLinkpathDest(clean, '');
    if (Array.isArray(dests) && dests.length > 0) file = dests[0];
  }
  if (!file || !file.path) return null;

  const norm = normalizePath(file.path);
  const lastSlash = norm.lastIndexOf('/');
  const parentDir = lastSlash >= 0 ? norm.slice(0, lastSlash) : '';
  if (!parentDir) return null;

  if (app && app.vault && typeof app.vault.getAbstractFileByPath === 'function') {
    const folderObj = app.vault.getAbstractFileByPath(parentDir);
    if (!folderObj) return null;
  }
  return { dir: parentDir, shallow };
}

function expandFidSearchQuery(app, rawQuery) {
  const src = String(rawQuery || '');
  if (!src) return { query: '', expandedCount: 0 };

  let expandedCount = 0;
  const out = src.replace(/\b(folder|path|file):([a-z0-9][a-z0-9-]{6,15}(?::shallow)?)\b/gi, (match, kind, tok) => {
    const kLower = String(kind).toLowerCase();
    if (kLower === 'file') {
      const fid = String(tok).split(':')[0].toLowerCase();
      const mc = app && app.metadataCache;
      let f = mc && mc.__cpeFileIdLookup instanceof Map ? mc.__cpeFileIdLookup.get(fid) : null;
      if (!f && mc && typeof mc.getLinkpathDest === 'function') {
        const dests = mc.getLinkpathDest(fid, '');
        if (Array.isArray(dests) && dests.length > 0) f = dests[0];
      }
      if (f && f.path) {
        expandedCount += 1;
        return `path:"${normalizePath(f.path)}"`;
      }
      return match;
    }
    const resolved = resolveFolderFidToken(app, tok);
    if (!resolved) return match;
    expandedCount += 1;
    return `path:"${resolved.dir}/"`;
  });

  return { query: out, expandedCount };
}

function resolveLogsDir(app) {
  if (!nodeFs || !nodePath) return null;
  try {
    const adapter = app && app.vault && app.vault.adapter;
    const base = adapter
      ? typeof adapter.getBasePath === 'function'
        ? adapter.getBasePath()
        : adapter.basePath || ''
      : '';
    if (!base) return null;

    const canonical = nodePath.join(base, '900.Maintenance', '910.Codey', '919.logs'); // R-FID-EXEMPT: telemetry log dir
    if (nodeFs.existsSync(canonical)) return canonical;

    if (app && app.vault && typeof app.vault.getAllLoadedFiles === 'function') {
      const all = app.vault.getAllLoadedFiles() || [];
      for (let i = 0; i < all.length; i++) {
        const entry = all[i];
        if (entry && entry.children && String(entry.name || '').toLowerCase() === '919.logs') { // R-FID-EXEMPT: dynamic folder scan
          const candidate = nodePath.join(base, entry.path);
          if (nodeFs.existsSync(candidate)) return candidate;
        }
      }
    }
  } catch (_) {}
  return null;
}

class FidQuickJumpModal extends Modal {
  constructor(app, plugin) {
    super(app);
    this.plugin = plugin;
    this.queryValue = '';
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.createEl('h3', { text: 'Core Perf Engine — Jump / Expand by file_id' });
    const desc = contentEl.createEl('p', {
      text: 'Enter a 10-char file_id to open the note immediately, or folder:<fid> / file:<fid> to expand into Obsidian Search.',
    });
    desc.classList.add('cpe-card-meta');

    new Setting(contentEl)
      .setName('file_id or query')
      .addText((t) => {
        t.setPlaceholder('e.g. eooqqmlbhb or folder:bh4ikicacv').onChange((v) => {
          this.queryValue = String(v || '').trim();
        });
      })
      .addButton((b) => {
        b.setButtonText('Go').setCta().onClick(() => {
          this.executeJump();
        });
      });
  }

  executeJump() {
    const q = String(this.queryValue || '').trim();
    if (!q) {
      new Notice('Core Perf Engine: enter a file_id or folder:<fid>.');
      return;
    }
    const lower = q.toLowerCase();
    if (FID_TOKEN_RE.test(lower)) {
      const f = this.plugin.fileIdMap.get(lower);
      if (f && this.app.workspace && typeof this.app.workspace.getLeaf === 'function') {
        this.app.workspace.getLeaf(false).openFile(f);
        this.close();
        return;
      }
      new Notice(`Core Perf Engine: file_id "${lower}" not found.`);
      return;
    }

    const expanded = expandFidSearchQuery(this.app, q);
    if (expanded.expandedCount > 0) {
      const searchPlugin =
        this.app.internalPlugins &&
        typeof this.app.internalPlugins.getPluginById === 'function' &&
        this.app.internalPlugins.getPluginById('global-search');
      if (searchPlugin && searchPlugin.instance && typeof searchPlugin.instance.openGlobalSearch === 'function') {
        searchPlugin.instance.openGlobalSearch(expanded.query);
      } else {
        new Notice(`Expanded query: ${expanded.query}`);
      }
      this.close();
    } else {
      new Notice(`Core Perf Engine: no file_id tokens matched in "${q}".`);
    }
  }

  onClose() {
    this.contentEl.empty();
  }
}

class CorePerfEngineSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl('h2', { text: 'Core Perf Engine — Runtime Performance & Kernel Status' });

    const snap = this.plugin.getStatusSnapshot();
    const banner = containerEl.createEl('div', { cls: 'cpe-banner' });
    banner.textContent =
      `Obsidian ASAR Native Patch: ${snap.asarNativeDetected ? 'DETECTED (Coexist Mode)' : 'ABSENT (Plugin Runtime Kernel ACTIVE)'} | ` +
      `Indexed file_id: ${snap.fileIdCount} | ` +
      `Firewall Blocks: ${snap.metrics.firewallBlocks} | ` +
      `Graph Culls (sort/text/arrow): ${snap.metrics.graphSortSkipped}/${snap.metrics.graphTextCulled}/${snap.metrics.graphArrowCulled} | ` +
      `Long Tasks (>=${this.plugin.settings.longTaskThresholdMs}ms): ${snap.metrics.longTaskCount} (max ${snap.metrics.maxLongTaskMs}ms)`;

    const grid = containerEl.createEl('div', { cls: 'cpe-grid' });
    const entries = [
      ['1. Event instanceOf Guard', snap.engines.instanceOfGuard],
      ['2. O(1) file_id Index', snap.engines.fileIdIndex],
      ['3. Frontmatter ids_outlink', snap.engines.frontmatterHydration],
      ['4. Rename Live Sync', snap.engines.renameSync],
      ['5. Heavy Path Firewall', snap.engines.pathFirewall],
      ['6. Graph PIXI Fast-Path', snap.engines.graphFastPath],
      ['7. FID Search & Jump', snap.engines.fidSearchTools],
      ['8. Compositor + Idle Guard', snap.engines.compositorOpt && snap.engines.blurThrottle],
    ];
    for (let i = 0; i < entries.length; i++) {
      const [label, active] = entries[i];
      const card = grid.createEl('div', { cls: 'cpe-card' });
      card.createEl('div', { cls: 'cpe-card-title', text: label });
      card.createEl('div', {
        cls: active ? 'cpe-badge-active' : 'cpe-badge-off',
        text: active ? 'ACTIVE (Version-Independent)' : 'DISABLED',
      });
    }

    const note = containerEl.createEl('div', { cls: 'cpe-electron-note' });
    note.textContent =
      'Electron Main-Process Boundary: V8 heap cap (--max-old-space-size=8192), disk cache cap (--disk-cache-size=268435456), ' +
      'and pre-boot BrowserWindow color cannot run inside any renderer plugin; pass V8/disk flags via Obsidian launch shortcut if desired. ' +
      'All 8 renderer/graph/metadata/compositor engines run natively here and survive Obsidian upgrades with zero ASAR surgery.';

    new Setting(containerEl)
      .setName('Run Live Micro-Benchmark & Export Telemetry')
      .setDesc('Measures O(1) file_id lookup, path firewall throughput, V8 heap, and updates live status JSON.')
      .addButton((b) =>
        b.setButtonText('Run Benchmark').setCta().onClick(() => {
          const res = this.plugin.runMicroBenchmark();
          this.plugin.writeTelemetryFile(res);
          new Notice(
            `Core Perf Engine: ${res.fileIdCount} IDs | 1k lookup ${res.lookup1kMs}ms | 1k firewall ${res.firewall1kMs}ms | Heap ${res.heapUsedMb}/${res.heapLimitMb} MB`
          );
          this.display();
        })
      );

    new Setting(containerEl)
      .setName('Rebuild O(1) file_id Index')
      .setDesc('Rescans Markdown frontmatter file_id tags with canonical path ranking.')
      .addButton((b) =>
        b.setButtonText('Rebuild Index').onClick(() => {
          const count = this.plugin.rebuildFileIdIndex();
          new Notice(`Core Perf Engine: indexed ${count} canonical file_id entries.`);
          this.display();
        })
      );

    const toggleDefs = [
      ['enableFileIdIndex', 'O(1) file_id Link Resolution', 'Resolves [[file_id]] wikilinks in O(1) with canonical rank priority.'],
      ['enableFrontmatterHydration', 'Frontmatter ids_outlink Hydration', 'Hydrates ids_outlink/rule_id/skill_id/code_id/folder_id with >64 hub cap.'],
      ['enablePathFirewall', 'Heavy Path Metadata Firewall', 'Blocks model weights, caches, and log dirs from MetadataCache scans.'],
      ['enableGraphFastPath', 'Graph View PIXI Fast-Path', 'Skips clean sortChildren & culls zoomed-out node labels and arrows dynamically.'],
      ['enableCompositorOpt', 'CSS Compositor Containment', 'Applies contain: layout style on sidebar/search/backlink scroll containers.'],
      ['enableBlurThrottle', 'Background Window Animation Throttling', 'Pauses CSS animations/transitions while Obsidian is unfocused to reduce idle draw.'],
      ['enableLongTaskWatchdog', 'Long-Task Lag Watchdog', 'Observes Chromium UI main-thread stalls >= threshold via PerformanceObserver.'],
    ];
    for (let i = 0; i < toggleDefs.length; i++) {
      const [key, name, descText] = toggleDefs[i];
      new Setting(containerEl)
        .setName(name)
        .setDesc(descText)
        .addToggle((tg) =>
          tg.setValue(Boolean(this.plugin.settings[key])).onChange(async (val) => {
            this.plugin.settings[key] = Boolean(val);
            await this.plugin.saveSettings();
            new Notice('Core Perf Engine: setting saved (reload plugin to reapply core wrappers).');
          })
        );
    }
  }
}

class CorePerfEnginePlugin extends Plugin {
  constructor(app, manifest) {
    super(app, manifest);
    this.settings = Object.assign({}, DEFAULT_SETTINGS);
    this.asarNativeDetected = false;
    this.fileIdMap = new Map();
    this.pathToFid = new Map();
    this._injectedResolvedEdges = new Map();
    this._hydratedCacheMap = new WeakMap();
    this._installedInstanceOfProtos = [];
    this._restorers = [];
    this._eventRefs = [];
    this._patchedProtos = new Set();
    this._patchedHangers = new WeakSet();
    this._patchedRenderers = new WeakSet();
    this._perfObserver = null;
    this._boundBlur = null;
    this._boundFocus = null;
    this._boundVisibility = null;
    this._loadedAt = new Date().toISOString();
    this.metrics = {
      indexBuilds: 0,
      indexBuildMs: 0,
      fidLookupsHit: 0,
      frontmatterHydrated: 0,
      resolvedEdgesHydrated: 0,
      resolvedSourcesHydrated: 0,
      unresolvedCleaned: 0,
      resolvedHydrateMs: 0,
      renameSynced: 0,
      firewallBlocks: 0,
      graphViewsPatched: 0,
      graphSortSkipped: 0,
      graphTextCulled: 0,
      graphArrowCulled: 0,
      longTaskCount: 0,
      maxLongTaskMs: 0,
      totalLongTaskMs: 0,
      recentLongTasks: [],
    };
  }

  async loadSettings() {
    try {
      const saved = await this.loadData();
      const merged = Object.assign({}, DEFAULT_SETTINGS);
      if (saved && typeof saved === 'object' && !Array.isArray(saved)) {
        for (const key of Object.keys(DEFAULT_SETTINGS)) {
          if (!Object.prototype.hasOwnProperty.call(saved, key)) continue;
          const defVal = DEFAULT_SETTINGS[key];
          const rawVal = saved[key];
          if (typeof defVal === 'boolean') {
            merged[key] = typeof rawVal === 'boolean' ? rawVal : defVal;
          } else if (typeof defVal === 'number') {
            const num = Number(rawVal);
            if (Number.isFinite(num) && num > 0) merged[key] = num;
          }
        }
      }
      merged.graphTextCullScale = Math.min(2.0, Math.max(0.05, merged.graphTextCullScale));
      merged.graphArrowCullScale = Math.min(2.0, Math.max(0.05, merged.graphArrowCullScale));
      merged.longTaskThresholdMs = Math.min(5000, Math.max(50, merged.longTaskThresholdMs));
      this.settings = merged;
    } catch (_) {
      this.settings = Object.assign({}, DEFAULT_SETTINGS);
    }
  }

  async saveSettings() {
    try {
      await this.saveData(this.settings);
    } catch (_) {}
  }

  getFileIdCount() {
    return this.fileIdMap.size;
  }

  _detectNativeAsarPatch() {
    try {
      const mc = this.app && this.app.metadataCache;
      if (!mc) return false;
      if (mc.fileIdLookup instanceof Map) return true;
      const fnSrc = typeof mc.getLinkpathDest === 'function' ? String(mc.getLinkpathDest) : '';
      if (fnSrc.includes('fileIdLookup') || fnSrc.includes('__agy')) return true;
    } catch (_) {}
    return false;
  }

  async onload() {
    await this.loadSettings();
    this.asarNativeDetected = this._detectNativeAsarPatch();

    if (this.settings.enableInstanceOfGuard) this._installInstanceOfGuard();
    if (this.settings.enablePathFirewall) this._installPathFirewall();
    if (this.settings.enableFileIdIndex) this._installFileIdWrappers();
    if (this.settings.enableFrontmatterHydration) this._installFrontmatterHydration();
    if (this.settings.enableCompositorOpt) this._installCompositorOpt();
    if (this.settings.enableBlurThrottle) this._installBlurThrottle();
    if (this.settings.enableLongTaskWatchdog) this._installLongTaskWatchdog();

    this._installGlobalHelpers();
    this._registerEvents();
    this._registerCommands();
    this.addSettingTab(new CorePerfEngineSettingTab(this.app, this));

    const finishStartup = () => {
      if (this.settings.enableFileIdIndex) {
        this.rebuildFileIdIndex();
      }
      if (this.settings.enableFileIdIndex && this.settings.enableFrontmatterHydration) {
        this.hydrateResolvedLinksFromFrontmatter();
      }
      if (this.settings.enableGraphFastPath) {
        this.patchAllOpenGraphs();
      }
      const bm = this.runMicroBenchmark();
      if (this.settings.exportTelemetryJson) {
        this.writeTelemetryFile(bm);
      }
    };

    if (this.app && this.app.workspace && typeof this.app.workspace.onLayoutReady === 'function') {
      this.app.workspace.onLayoutReady(finishStartup);
    } else {
      finishStartup();
    }
  }

  _installInstanceOfGuard() {
    const candidates = [];
    const safePush = (ctor) => {
      if (ctor && ctor.prototype && ctor.prototype !== Object.prototype) {
        candidates.push(ctor.prototype);
      }
    };
    safePush(String);
    safePush(Number);
    safePush(Boolean);
    safePush(Array);
    if (typeof Event !== 'undefined') safePush(Event);
    if (typeof EventTarget !== 'undefined') safePush(EventTarget);
    if (typeof Node !== 'undefined') safePush(Node);

    const instanceOfFn = function instanceOf(type) {
      if (typeof type !== 'function') return false;
      if (this instanceof type) return true;
      if (typeof this === 'object' && this !== null) {
        const expected = type.name;
        if (!expected) return false;
        let proto = Object.getPrototypeOf(this);
        while (proto && proto !== Object.prototype) {
          if (proto.constructor && proto.constructor.name === expected) return true;
          proto = Object.getPrototypeOf(proto);
        }
      }
      return false;
    };

    for (let i = 0; i < candidates.length; i++) {
      const proto = candidates[i];
      if (!Object.prototype.hasOwnProperty.call(proto, 'instanceOf')) {
        try {
          Object.defineProperty(proto, 'instanceOf', {
            value: instanceOfFn,
            configurable: true,
            writable: true,
            enumerable: false,
          });
          this._installedInstanceOfProtos.push(proto);
        } catch (_) {}
      }
    }
  }

  _installPathFirewall() {
    const mc = this.app && this.app.metadataCache;
    if (!mc || typeof mc.isUserIgnored !== 'function') return;
    const orig = mc.isUserIgnored;
    const self = this;

    mc.isUserIgnored = function cpeIsUserIgnored(filePath) {
      if (typeof filePath === 'string' && FIREWALL_REGEX.test(filePath)) {
        self.metrics.firewallBlocks += 1;
        return true;
      }
      return orig.apply(this, arguments);
    };

    this._restorers.push(() => {
      mc.isUserIgnored = orig;
    });
  }

  _installFileIdWrappers() {
    const mc = this.app && this.app.metadataCache;
    if (!mc) return;
    mc.__cpeFileIdLookup = this.fileIdMap;
    this._restorers.push(() => {
      delete mc.__cpeFileIdLookup;
    });

    // Drop-in ASAR parity: expose mc.fileIdLookup / mc.pathFileId / mc._fidRank when ASAR patch is absent
    if (!mc.fileIdLookup) {
      mc.fileIdLookup = this.fileIdMap;
      this._restorers.push(() => {
        if (mc.fileIdLookup === this.fileIdMap) delete mc.fileIdLookup;
      });
    }
    if (!mc.pathFileId) {
      mc.pathFileId = this.pathToFid;
      this._restorers.push(() => {
        if (mc.pathFileId === this.pathToFid) delete mc.pathFileId;
      });
    }
    if (typeof mc._fidRank !== 'function') {
      mc._fidRank = fidRank;
      this._restorers.push(() => {
        if (mc._fidRank === fidRank) delete mc._fidRank;
      });
    }

    // Tune linkResolverQueue for faster batch resolution with zero main-thread stutter
    const lrq = mc.linkResolverQueue;
    if (lrq && typeof lrq === 'object') {
      const prevLrq = {
        batchSize: lrq.batchSize,
        duration: lrq.duration,
        maxDelay: lrq.maxDelay,
        opts: lrq.options && typeof lrq.options === 'object'
          ? { batchSize: lrq.options.batchSize, duration: lrq.options.duration, maxDelay: lrq.options.maxDelay }
          : null,
      };
      lrq.batchSize = 250;
      lrq.duration = 12;
      lrq.maxDelay = 16;
      if (lrq.options && typeof lrq.options === 'object') {
        lrq.options.batchSize = 250;
        lrq.options.duration = 12;
        lrq.options.maxDelay = 16;
      }
      this._restorers.push(() => {
        lrq.batchSize = prevLrq.batchSize;
        lrq.duration = prevLrq.duration;
        lrq.maxDelay = prevLrq.maxDelay;
        if (lrq.options && prevLrq.opts) {
          lrq.options.batchSize = prevLrq.opts.batchSize;
          lrq.options.duration = prevLrq.opts.duration;
          lrq.options.maxDelay = prevLrq.opts.maxDelay;
        }
      });
    }

    if (typeof mc.getLinkpathDest === 'function') {
      const origDest = mc.getLinkpathDest;
      const self = this;
      const wrappedDest = function cpeGetLinkpathDest(linkpath, sourcePath) {
        const res = origDest.apply(this, arguments);
        if (self._unloaded) return res;
        if (Array.isArray(res) && res.length > 0) return res;
        if (typeof linkpath === 'string') {
          const clean = cleanFidCandidate(linkpath).toLowerCase();
          if (FID_TOKEN_RE.test(clean)) {
            const hit = self.fileIdMap.get(clean);
            if (hit && !hit.deleted) {
              self.metrics.fidLookupsHit += 1;
              return [hit];
            }
          }
        }
        return res;
      };
      mc.getLinkpathDest = wrappedDest;
      this._restorers.push(() => {
        if (mc.getLinkpathDest === wrappedDest) {
          mc.getLinkpathDest = origDest;
        }
      });
    }

    if (typeof mc.getFirstLinkpathDest === 'function') {
      const origFirst = mc.getFirstLinkpathDest;
      const self = this;
      const wrappedFirst = function cpeGetFirstLinkpathDest(linkpath, sourcePath) {
        const res = origFirst.apply(this, arguments);
        if (self._unloaded || res) return res;
        if (typeof linkpath === 'string') {
          const clean = cleanFidCandidate(linkpath).toLowerCase();
          if (FID_TOKEN_RE.test(clean)) {
            const hit = self.fileIdMap.get(clean);
            if (hit && !hit.deleted) {
              self.metrics.fidLookupsHit += 1;
              return hit;
            }
          }
        }
        return res;
      };
      mc.getFirstLinkpathDest = wrappedFirst;
      this._restorers.push(() => {
        if (mc.getFirstLinkpathDest === wrappedFirst) {
          const restoreFirst = origFirst;
          mc.getFirstLinkpathDest = restoreFirst;
        }
      });
    }
  }

  _installFrontmatterHydration() {
    const mc = this.app && this.app.metadataCache;
    if (!mc || typeof mc.getFileCache !== 'function') return;
    const origGetCache = mc.getFileCache;
    const self = this;

    mc.getFileCache = function cpeGetFileCache(file) {
      const cache = origGetCache.apply(this, arguments);
      if (!cache || !cache.frontmatter) return cache;
      if (self._hydratedCacheMap.has(cache)) return cache;

      self._hydratedCacheMap.set(cache, true);
      const extra = extractFrontmatterIdLinks(cache.frontmatter);
      if (extra.length > 0) {
        if (!Array.isArray(cache.frontmatterLinks)) {
          cache.frontmatterLinks = [];
        }
        const existing = new Set(cache.frontmatterLinks.map((x) => String((x && x.link) || '').toLowerCase()));
        for (let i = 0; i < extra.length; i++) {
          const item = extra[i];
          if (!existing.has(item.link.toLowerCase())) {
            cache.frontmatterLinks.push(item);
            existing.add(item.link.toLowerCase());
            self.metrics.frontmatterHydrated += 1;
          }
        }
      }
      return cache;
    };

    this._restorers.push(() => {
      mc.getFileCache = origGetCache;
    });
  }

  _installGlobalHelpers() {
    if (typeof window === 'undefined') return;
    const prevResolver = window.__agyResolveFolderFid;
    const hasPrev = Object.prototype.hasOwnProperty.call(window, '__agyResolveFolderFid');
    const app = this.app;

    window.__agyResolveFolderFid = (tok) => {
      const hit = resolveFolderFidToken(app, tok);
      if (hit) return hit;
      if (typeof prevResolver === 'function') return prevResolver(tok);
      return null;
    };
    this._restorers.push(() => {
      if (hasPrev) {
        window.__agyResolveFolderFid = prevResolver;
      } else {
        delete window.__agyResolveFolderFid;
      }
    });
  }

  _installCompositorOpt() {
    if (typeof document === 'undefined' || !document.body) return;
    document.body.classList.add('cpe-compositor-opt');
    this._restorers.push(() => {
      if (typeof document !== 'undefined' && document.body) {
        document.body.classList.remove('cpe-compositor-opt');
      }
    });
  }

  _installBlurThrottle() {
    if (typeof document === 'undefined' || !document.body || typeof window === 'undefined') return;
    document.body.classList.add('cpe-blur-throttle');

    const applyBlurState = (blurred) => {
      if (!document || !document.body) return;
      if (blurred) {
        document.body.classList.add('cpe-window-blurred');
      } else {
        document.body.classList.remove('cpe-window-blurred');
      }
    };

    this._boundBlur = () => applyBlurState(true);
    this._boundFocus = () => applyBlurState(false);
    this._boundVisibility = () => applyBlurState(Boolean(document.hidden));

    window.addEventListener('blur', this._boundBlur);
    window.addEventListener('focus', this._boundFocus);
    document.addEventListener('visibilitychange', this._boundVisibility);

    this._restorers.push(() => {
      window.removeEventListener('blur', this._boundBlur);
      window.removeEventListener('focus', this._boundFocus);
      document.removeEventListener('visibilitychange', this._boundVisibility);
      if (document && document.body) {
        document.body.classList.remove('cpe-blur-throttle');
        document.body.classList.remove('cpe-window-blurred');
      }
    });
  }

  _installLongTaskWatchdog() {
    if (typeof PerformanceObserver === 'undefined') return;
    try {
      const supported = PerformanceObserver.supportedEntryTypes;
      if (Array.isArray(supported) && !supported.includes('longtask')) return;

      const threshold = Number(this.settings.longTaskThresholdMs) || 100;
      const obs = new PerformanceObserver((list) => {
        const entries = list.getEntries();
        for (let i = 0; i < entries.length; i++) {
          const dur = Number(entries[i].duration || 0);
          if (dur >= threshold) {
            this.metrics.longTaskCount += 1;
            this.metrics.totalLongTaskMs = Math.round((this.metrics.totalLongTaskMs + dur) * 10) / 10;
            if (dur > this.metrics.maxLongTaskMs) {
              this.metrics.maxLongTaskMs = Math.round(dur * 10) / 10;
            }
            this.metrics.recentLongTasks.push({
              at: new Date().toISOString(),
              durationMs: Math.round(dur * 10) / 10,
              name: String(entries[i].name || 'self'),
            });
            if (this.metrics.recentLongTasks.length > 10) {
              this.metrics.recentLongTasks.shift();
            }
          }
        }
      });
      obs.observe({ entryTypes: ['longtask'] });
      this._perfObserver = obs;
      this._restorers.push(() => {
        try {
          obs.disconnect();
        } catch (_) {}
        this._perfObserver = null;
      });
    } catch (_) {}
  }

  _registerEvents() {
    const addRef = (emitter, name, cb) => {
      if (!emitter || typeof emitter.on !== 'function') return;
      const ref = emitter.on(name, cb);
      this._eventRefs.push({ emitter, ref });
    };

    if (this.settings.enableFileIdIndex) {
      addRef(this.app.metadataCache, 'changed', (file, _data, cache) => {
        this._upsertFileId(file, cache);
        if (this.settings.enableFrontmatterHydration && file && file.path) {
          this._syncFileResolvedLinks(file, cache);
        }
      });
      addRef(this.app.vault, 'delete', (file) => {
        const p = file && file.path;
        this._removeFileIdByPath(p);
        if (p) this._clearInjectedResolvedEdgesForPath(p);
      });
    }

    if (this.settings.enableRenameSync) {
      addRef(this.app.vault, 'rename', (file, oldPath) => {
        if (!file || !file.path) return;
        const prevFid = this.pathToFid.get(oldPath);
        if (prevFid) {
          this.pathToFid.delete(oldPath);
          this.pathToFid.set(file.path, prevFid);
          const cur = this.fileIdMap.get(prevFid);
          if (!cur || cur === file || cur.path === oldPath || fidRank(file.path) <= fidRank(cur.path)) {
            this.fileIdMap.set(prevFid, file);
          }
          this.metrics.renameSynced += 1;
        } else {
          this._upsertFileId(file, null);
        }
        if (this.settings.enableFrontmatterHydration) {
          this._clearInjectedResolvedEdgesForPath(oldPath);
          this._syncFileResolvedLinks(file, null);
        }
      });
    }

    if (this.settings.enableGraphFastPath) {
      addRef(this.app.workspace, 'layout-change', () => {
        this.patchAllOpenGraphs();
      });
      addRef(this.app.workspace, 'active-leaf-change', () => {
        this.patchAllOpenGraphs();
      });
    }
  }

  _registerCommands() {
    this.addCommand({
      id: 'run-benchmark',
      name: 'Run Live Lag & Kernel Benchmark',
      callback: () => {
        const res = this.runMicroBenchmark();
        this.writeTelemetryFile(res);
        new Notice(
          `Core Perf Engine: ${res.fileIdCount} IDs | 1k lookup ${res.lookup1kMs}ms | Heap ${res.heapUsedMb}/${res.heapLimitMb} MB`
        );
      },
    });

    this.addCommand({
      id: 'rebuild-fid-index',
      name: 'Rebuild O(1) file_id Index & Hydrate Graph Links',
      callback: () => {
        const cnt = this.rebuildFileIdIndex();
        const hyd = this.settings.enableFrontmatterHydration
          ? this.hydrateResolvedLinksFromFrontmatter()
          : { edgesAdded: 0, unresolvedCleaned: 0 };
        new Notice(
          `Core Perf Engine: indexed ${cnt} file_ids, hydrated ${hyd.edgesAdded} links (cleaned ${hyd.unresolvedCleaned} unresolved).`
        );
      },
    });

    if (this.settings.enableFidSearchTools) {
      this.addCommand({
        id: 'open-by-fid',
        name: 'Open / Search by file_id',
        callback: () => {
          new FidQuickJumpModal(this.app, this).open();
        },
      });
    }

    this.addCommand({
      id: 'patch-active-graphs',
      name: 'Attach PIXI Fast-Path to Open Graphs',
      callback: () => {
        const patched = this.patchAllOpenGraphs();
        new Notice(`Core Perf Engine: inspected graphs (total patched: ${patched}).`);
      },
    });
  }

  _extractFileIdFromCache(file, cache) {
    const c = cache || (this.app.metadataCache && this.app.metadataCache.getFileCache(file));
    const raw = c && c.frontmatter && c.frontmatter.file_id;
    if (typeof raw !== 'string') return '';
    const clean = raw.trim().toLowerCase();
    return FID_TOKEN_RE.test(clean) ? clean : '';
  }

  _upsertFileId(file, cache) {
    if (!file || !file.path || file.deleted) return;
    const oldFid = this.pathToFid.get(file.path);
    const newFid = this._extractFileIdFromCache(file, cache);

    if (oldFid && oldFid !== newFid) {
      this.pathToFid.delete(file.path);
      if (this.fileIdMap.get(oldFid) === file) {
        this.fileIdMap.delete(oldFid);
      }
    }
    if (!newFid) return;

    this.pathToFid.set(file.path, newFid);
    const existing = this.fileIdMap.get(newFid);
    if (!existing || existing.deleted || existing === file) {
      this.fileIdMap.set(newFid, file);
      return;
    }
    const newRank = fidRank(file.path);
    const oldRank = fidRank(existing.path);
    if (newRank < oldRank || (newRank === oldRank && file.path.length < existing.path.length)) {
      this.fileIdMap.set(newFid, file);
    }
  }

  _removeFileIdByPath(filePath) {
    if (!filePath) return;
    const fid = this.pathToFid.get(filePath);
    if (!fid) return;
    this.pathToFid.delete(filePath);
    const cur = this.fileIdMap.get(fid);
    if (cur && cur.path === filePath) {
      this.fileIdMap.delete(fid);
    }
  }

  rebuildFileIdIndex() {
    const t0 = typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now();
    this.fileIdMap.clear();
    this.pathToFid.clear();

    const files =
      this.app && this.app.vault && typeof this.app.vault.getMarkdownFiles === 'function'
        ? this.app.vault.getMarkdownFiles()
        : [];
    for (let i = 0; i < files.length; i++) {
      this._upsertFileId(files[i], null);
    }

    const t1 = typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now();
    this.metrics.indexBuilds += 1;
    this.metrics.indexBuildMs = Math.round((t1 - t0) * 100) / 100;
    return this.fileIdMap.size;
  }

  _clearInjectedResolvedEdgesForPath(filePath) {
    if (!filePath) return;
    const prevSet = this._injectedResolvedEdges.get(filePath);
    if (!prevSet) return;
    const mc = this.app && this.app.metadataCache;
    const srcMap = mc && mc.resolvedLinks && mc.resolvedLinks[filePath];
    if (srcMap && typeof srcMap === 'object') {
      for (const dstPath of prevSet) {
        if (Object.prototype.hasOwnProperty.call(srcMap, dstPath)) {
          delete srcMap[dstPath];
        }
      }
    }
    this._injectedResolvedEdges.delete(filePath);
  }

  _syncFileResolvedLinks(file, cache) {
    const mc = this.app && this.app.metadataCache;
    if (!mc || !file || !file.path || file.deleted) return { edgesAdded: 0, unresolvedCleaned: 0 };
    if (this.settings.enablePathFirewall && FIREWALL_REGEX.test(file.path)) {
      return { edgesAdded: 0, unresolvedCleaned: 0 };
    }
    if (!mc.resolvedLinks || typeof mc.resolvedLinks !== 'object') {
      mc.resolvedLinks = {};
    }

    const srcPath = file.path;
    const desiredTargets = new Map(); // dstPath -> weight
    const resolvedTokens = new Set();

    // 1. Collect frontmatter ID links (ids_outlink / rule_id / skill_id / code_id / folder_id)
    const c = cache || (typeof mc.getFileCache === 'function' ? mc.getFileCache(file) : null);
    if (c && c.frontmatter) {
      const fmLinks = extractFrontmatterIdLinks(c.frontmatter);
      for (let i = 0; i < fmLinks.length; i++) {
        const tok = fmLinks[i].link;
        const lower = tok.toLowerCase();
        const hit = this.fileIdMap.get(lower);
        if (hit && !hit.deleted && hit.path && hit.path !== srcPath) {
          desiredTargets.set(hit.path, Math.max(1, desiredTargets.get(hit.path) || 0));
          resolvedTokens.add(lower);
        }
      }
    }

    // 2. Promote any unresolved [[file_id]] body wikilinks left over from pre-plugin startup
    let unresolvedCleaned = 0;
    const unresMap = mc.unresolvedLinks && mc.unresolvedLinks[srcPath];
    if (unresMap && typeof unresMap === 'object') {
      const unresKeys = Object.keys(unresMap);
      for (let i = 0; i < unresKeys.length; i++) {
        const rawKey = unresKeys[i];
        const clean = cleanFidCandidate(rawKey).toLowerCase();
        if (!clean) continue;
        if (resolvedTokens.has(clean)) {
          delete unresMap[rawKey];
          unresolvedCleaned += 1;
          continue;
        }
        if (FID_TOKEN_RE.test(clean)) {
          const hit = this.fileIdMap.get(clean);
          if (hit && !hit.deleted && hit.path && hit.path !== srcPath) {
            const w = Number(unresMap[rawKey]) || 1;
            desiredTargets.set(hit.path, (desiredTargets.get(hit.path) || 0) + w);
            delete unresMap[rawKey];
            unresolvedCleaned += 1;
          }
        }
      }
    }

    // 3. Diff against previously plugin-injected edges so native Obsidian body edges are never stomped
    const prevInjected = this._injectedResolvedEdges.get(srcPath) || new Set();
    let srcMap = mc.resolvedLinks[srcPath];
    if (!srcMap || typeof srcMap !== 'object') {
      if (desiredTargets.size === 0) {
        if (prevInjected.size > 0) this._injectedResolvedEdges.delete(srcPath);
        return { edgesAdded: 0, unresolvedCleaned };
      }
      srcMap = {};
      mc.resolvedLinks[srcPath] = srcMap;
    }

    for (const oldDst of prevInjected) {
      if (!desiredTargets.has(oldDst) && Object.prototype.hasOwnProperty.call(srcMap, oldDst)) {
        delete srcMap[oldDst];
      }
    }

    const nextInjected = new Set();
    let edgesAdded = 0;
    for (const [dstPath, weight] of desiredTargets.entries()) {
      const hadNative = Object.prototype.hasOwnProperty.call(srcMap, dstPath) && !prevInjected.has(dstPath);
      if (!hadNative) {
        srcMap[dstPath] = weight;
        nextInjected.add(dstPath);
        edgesAdded += 1;
      }
    }

    if (nextInjected.size > 0) {
      this._injectedResolvedEdges.set(srcPath, nextInjected);
    } else {
      this._injectedResolvedEdges.delete(srcPath);
    }

    return { edgesAdded, unresolvedCleaned };
  }

  hydrateResolvedLinksFromFrontmatter() {
    const mc = this.app && this.app.metadataCache;
    if (!mc) return { edgesAdded: 0, sourcesHydrated: 0, unresolvedCleaned: 0 };
    const t0 = typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now();

    const files =
      this.app && this.app.vault && typeof this.app.vault.getMarkdownFiles === 'function'
        ? this.app.vault.getMarkdownFiles()
        : [];
    let totalEdges = 0;
    let totalSources = 0;
    let totalUnresolvedCleaned = 0;

    for (let i = 0; i < files.length; i++) {
      const res = this._syncFileResolvedLinks(files[i], null);
      if (res.edgesAdded > 0) {
        totalEdges += res.edgesAdded;
        totalSources += 1;
      }
      totalUnresolvedCleaned += res.unresolvedCleaned;
    }

    const t1 = typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now();
    this.metrics.resolvedEdgesHydrated = totalEdges;
    this.metrics.resolvedSourcesHydrated = totalSources;
    this.metrics.unresolvedCleaned += totalUnresolvedCleaned;
    this.metrics.resolvedHydrateMs = Math.round((t1 - t0) * 100) / 100;

    if (totalEdges > 0 || totalUnresolvedCleaned > 0) {
      try {
        if (typeof mc.trigger === 'function') {
          mc.trigger('resolved');
        }
      } catch (_) {}
      this._refreshOpenGraphViews();
    }
    return {
      edgesAdded: totalEdges,
      sourcesHydrated: totalSources,
      unresolvedCleaned: totalUnresolvedCleaned,
    };
  }

  _refreshOpenGraphViews() {
    if (!this.app || !this.app.workspace || typeof this.app.workspace.getLeavesOfType !== 'function') return;
    const graphTypes = ['graph', 'localgraph'];
    for (let t = 0; t < graphTypes.length; t++) {
      const leaves = this.app.workspace.getLeavesOfType(graphTypes[t]) || [];
      for (let i = 0; i < leaves.length; i++) {
        const leaf = leaves[i];
        if (!leaf || leaf.isDeferred || !leaf.view) continue;
        const engine = leaf.view.dataEngine || leaf.view.engine;
        if (engine) {
          engine._agyRenderEpoch = (engine._agyRenderEpoch || 0) + 1;
          engine._agyLastRenderedOptSig = '';
          if (typeof engine.render === 'function') {
            try { engine.render(); } catch (_) {}
          }
        }
      }
    }
  }

  patchAllOpenGraphs() {
    if (!this.app || !this.app.workspace || typeof this.app.workspace.getLeavesOfType !== 'function') {
      return this.metrics.graphViewsPatched;
    }
    const graphTypes = ['graph', 'localgraph'];
    for (let t = 0; t < graphTypes.length; t++) {
      const leaves = this.app.workspace.getLeavesOfType(graphTypes[t]) || [];
      for (let i = 0; i < leaves.length; i++) {
        const leaf = leaves[i];
        if (!leaf || leaf.isDeferred || !leaf.view || !leaf.view.renderer) continue;
        this._patchGraphRenderer(leaf.view.renderer);
      }
    }
    return this.metrics.graphViewsPatched;
  }

  _patchGraphRenderer(renderer) {
    if (!renderer) return;
    const self = this;

    // 1. Dirty-guarded hanger.sortChildren (eliminates O(N log N) idle frame sorting)
    const hanger = renderer.hanger;
    if (hanger && typeof hanger.sortChildren === 'function' && !this._patchedHangers.has(hanger)) {
      const origSort = hanger.sortChildren;
      const wrappedSort = function cpeSortChildren() {
        if (!self._unloaded && this.sortDirty === false) {
          self.metrics.graphSortSkipped += 1;
          return;
        }
        return origSort.apply(this, arguments);
      };
      hanger.sortChildren = wrappedSort;
      this._patchedHangers.add(hanger);
      this._restorers.push(() => {
        if (hanger.sortChildren === wrappedSort) {
          hanger.sortChildren = origSort;
        }
      });
    }

    // 2. Dynamic prototype patching (zero minified symbol dependencies!)
    this._patchGraphPrototypesFromRenderer(renderer);

    // 3. Hook setData so lazy-loaded graphs get prototype patches immediately
    if (typeof renderer.setData === 'function' && !this._patchedRenderers.has(renderer)) {
      const origSetData = renderer.setData;
      const wrappedSetData = function cpeSetData() {
        const ret = origSetData.apply(this, arguments);
        if (!self._unloaded) {
          self._patchGraphPrototypesFromRenderer(this);
        }
        return ret;
      };
      renderer.setData = wrappedSetData;
      this._patchedRenderers.add(renderer);
      this.metrics.graphViewsPatched += 1;
      this._restorers.push(() => {
        if (renderer.setData === wrappedSetData) {
          const restoreSetData = origSetData;
          renderer.setData = restoreSetData;
        }
      });
    }
  }

  _patchGraphPrototypesFromRenderer(renderer) {
    const self = this;
    const nodes = renderer && Array.isArray(renderer.nodes) ? renderer.nodes : [];
    if (nodes.length > 0 && nodes[0]) {
      const nodeProto = Object.getPrototypeOf(nodes[0]);
      if (nodeProto && typeof nodeProto.render === 'function' && !this._patchedProtos.has(nodeProto)) {
        const origNodeRender = nodeProto.render;
        const wrappedNodeRender = function cpeNodeRender() {
          if (self._unloaded) return origNodeRender.apply(this, arguments);
          const r = this.renderer;
          const threshold = Number(self.settings.graphTextCullScale) || 0.38;
          // Preserve tag node labels (coexists cleanly with Space Engine graph-tag-selector beacons!)
          const shouldCull = Boolean(
            this.text && this.type !== 'tag' && r && typeof r.scale === 'number' && r.scale < threshold && r.highlightNode !== this
          );
          if (shouldCull) {
            this.text.visible = false;
          }
          const out = origNodeRender.apply(this, arguments);
          if (shouldCull && this.text) {
            this.text.visible = false;
            self.metrics.graphTextCulled += 1;
          }
          return out;
        };
        nodeProto.render = wrappedNodeRender;
        this._patchedProtos.add(nodeProto);
        this._restorers.push(() => {
          if (nodeProto.render === wrappedNodeRender) {
            nodeProto.render = origNodeRender;
          }
        });
      }
    }

    const links = renderer && Array.isArray(renderer.links) ? renderer.links : [];
    if (links.length > 0 && links[0]) {
      const linkProto = Object.getPrototypeOf(links[0]);
      if (linkProto && typeof linkProto.render === 'function' && !this._patchedProtos.has(linkProto)) {
        const origLinkRender = linkProto.render;
        const wrappedLinkRender = function cpeLinkRender() {
          if (self._unloaded) return origLinkRender.apply(this, arguments);
          const r = this.renderer;
          const threshold = Number(self.settings.graphArrowCullScale) || 0.25;
          const shouldCull = Boolean(
            this.arrow && r && (!r.fShowArrow || (typeof r.scale === 'number' && r.scale < threshold))
          );
          if (shouldCull) {
            this.arrow.visible = false;
          }
          const out = origLinkRender.apply(this, arguments);
          if (shouldCull && this.arrow) {
            this.arrow.visible = false;
            self.metrics.graphArrowCulled += 1;
          }
          return out;
        };
        linkProto.render = wrappedLinkRender;
        this._patchedProtos.add(linkProto);
        this._restorers.push(() => {
          if (linkProto.render === wrappedLinkRender) {
            linkProto.render = origLinkRender;
          }
        });
      }
    }
  }

  runMicroBenchmark() {
    const now = () => (typeof performance !== 'undefined' && performance.now ? performance.now() : Date.now());
    const keys = Array.from(this.fileIdMap.keys());
    const sampleKey = keys.length > 0 ? keys[0] : 'eooqqmlbhb';

    const t0 = now();
    for (let i = 0; i < 1000; i++) {
      this.fileIdMap.get(sampleKey);
    }
    const t1 = now();

    const fwSample = 'node_modules/pkg/weight.safetensors';
    const t2 = now();
    for (let i = 0; i < 1000; i++) {
      FIREWALL_REGEX.test(fwSample);
    }
    const t3 = now();

    let heapUsedMb = null;
    let heapTotalMb = null;
    let heapLimitMb = null;
    try {
      if (typeof performance !== 'undefined' && performance.memory) {
        heapUsedMb = Math.round((performance.memory.usedJSHeapSize / 1048576) * 10) / 10;
        heapTotalMb = Math.round((performance.memory.totalJSHeapSize / 1048576) * 10) / 10;
        heapLimitMb = Math.round((performance.memory.jsHeapSizeLimit / 1048576) * 10) / 10;
      }
    } catch (_) {}

    let rssMb = null;
    try {
      if (typeof process !== 'undefined' && typeof process.memoryUsage === 'function') {
        rssMb = Math.round((process.memoryUsage().rss / 1048576) * 10) / 10;
      }
    } catch (_) {}

    return {
      benchmarkedAt: new Date().toISOString(),
      fileIdCount: this.fileIdMap.size,
      indexBuildMs: this.metrics.indexBuildMs,
      lookup1kMs: Math.round((t1 - t0) * 1000) / 1000,
      firewall1kMs: Math.round((t3 - t2) * 1000) / 1000,
      heapUsedMb,
      heapTotalMb,
      heapLimitMb,
      rssMb,
    };
  }

  getStatusSnapshot(benchmarkResult) {
    return {
      pluginId: (this.manifest && this.manifest.id) || 'core-perf-engine',
      version: (this.manifest && this.manifest.version) || '1.0.0',
      loadedAt: this._loadedAt,
      updatedAt: new Date().toISOString(),
      vaultName: this.app && this.app.vault && typeof this.app.vault.getName === 'function' ? this.app.vault.getName() : '',
      asarNativeDetected: this.asarNativeDetected,
      mode: this.asarNativeDetected ? 'coexist' : 'standalone-runtime-kernel',
      fileIdCount: this.fileIdMap.size,
      engines: {
        instanceOfGuard: Boolean(this.settings.enableInstanceOfGuard),
        fileIdIndex: Boolean(this.settings.enableFileIdIndex),
        frontmatterHydration: Boolean(this.settings.enableFrontmatterHydration),
        renameSync: Boolean(this.settings.enableRenameSync),
        pathFirewall: Boolean(this.settings.enablePathFirewall),
        graphFastPath: Boolean(this.settings.enableGraphFastPath),
        fidSearchTools: Boolean(this.settings.enableFidSearchTools),
        compositorOpt: Boolean(this.settings.enableCompositorOpt),
        blurThrottle: Boolean(this.settings.enableBlurThrottle),
        longTaskWatchdog: Boolean(this.settings.enableLongTaskWatchdog),
      },
      metrics: Object.assign({}, this.metrics),
      benchmark: benchmarkResult || null,
    };
  }

  writeTelemetryFile(benchmarkResult) {
    const snapshot = this.getStatusSnapshot(benchmarkResult);
    const payload = JSON.stringify(snapshot, null, 2) + '\n';
    if (nodeFs && nodePath) {
      try {
        const logsDir = resolveLogsDir(this.app);
        if (logsDir) {
          const outPath = nodePath.join(logsDir, ',.json.core-perf-engine-status.json');
          const tmpPath = `${outPath}.tmp-${process.pid || 0}`;
          nodeFs.writeFileSync(tmpPath, payload, 'utf8');
          nodeFs.renameSync(tmpPath, outPath);
          this.metrics.lastTelemetryPath = outPath;
          this.metrics.lastTelemetryError = null;
          return outPath;
        }
        this.metrics.lastTelemetryError = 'resolveLogsDir returned null';
      } catch (err) {
        this.metrics.lastTelemetryError = String((err && err.message) || err);
      }
    }
    return null;
  }

  onunload() {
    // 1. Unregister all Obsidian event listeners
    for (let i = 0; i < this._eventRefs.length; i++) {
      const { emitter, ref } = this._eventRefs[i];
      try {
        if (emitter && typeof emitter.offref === 'function') {
          emitter.offref(ref);
        }
      } catch (_) {}
    }
    this._eventRefs = [];

    // 2. Run all method/prototype/DOM/observer restorers in reverse order
    for (let i = this._restorers.length - 1; i >= 0; i--) {
      try {
        this._restorers[i]();
      } catch (_) {}
    }
    this._restorers = [];

    // 3. Remove only the instanceOf getters installed by this plugin
    for (let i = 0; i < this._installedInstanceOfProtos.length; i++) {
      try {
        delete this._installedInstanceOfProtos[i].instanceOf;
      } catch (_) {}
    }
    this._installedInstanceOfProtos = [];

    // 4. Clean up plugin-injected resolvedLinks edges cleanly
    for (const srcPath of Array.from(this._injectedResolvedEdges.keys())) {
      this._clearInjectedResolvedEdgesForPath(srcPath);
    }
    this._injectedResolvedEdges.clear();

    this._patchedProtos.clear();
    this.fileIdMap.clear();
    this.pathToFid.clear();
  }
}

CorePerfEnginePlugin._internals = {
  DEFAULT_SETTINGS,
  FIREWALL_REGEX,
  fidRank,
  extractFrontmatterIdLinks,
  resolveFolderFidToken,
  expandFidSearchQuery,
};

module.exports = CorePerfEnginePlugin;
