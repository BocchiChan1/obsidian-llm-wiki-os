'use strict';

const { Menu, Modal, Notice, Platform, Plugin, PluginSettingTab, Setting } = require('obsidian');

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

const BLOCKED_FILE_EXPLORER_MENU_RE = /^(?:파일\s*탐색기에서\s*(?:파일\s*보기|현재\s*파일\s*(?:표시|보기)|보기|열기)|reveal\s+(?:active\s+)?file\s+in\s+navigation|reveal\s+(?:active\s+)?(?:file\s+)?in\s+file\s+explorer|show\s+in\s+file\s+explorer|open\s+in\s+file\s+explorer)$/i;

const MOBILE_COMPANION_PLUGIN_IDS = ['mb-plugin-runtime'];
const MOBILE_DESKTOP_SOURCE_PLUGIN_IDS = [
  'vscode-editor',
  'obsidian-editor-shortcuts',
  'rss-dashboard',
  'rpg-spaced-repetition',
];

const DEFAULT_SETTINGS = {
  runStartupWorkOnStartup: false,
  applyCoreIgnoreFilters: true,
  applySmartEnvExclusions: true,
  pruneSmartEnvCacheOnStartup: true,
  pruneVectorSearchCacheOnStartup: true,
  deferCachePruneUntilIdle: true,
  deferStartupMediationUntilReady: false,
  startupMediationIdleDelayMs: 12000,
  waitForMetadataCacheResolved: false,
  metadataCacheQuietMs: 2500,
  startupIndexingShield: false,
  startupIndexingShieldMaxMs: 45000,
  disableCoreOutgoingLinkPane: false,
  disableCoreFileExplorer: false,
  enableGhostBridge: false,
  applyRenderContainment: true,
  optimizeLargeMarkdownTables: true,
  observeRendererLongTasks: false,
  closeHighCostViewsOnStartup: false,
  closeHighCostViewRepeatCount: 6,
  closeHighCostViewRepeatIntervalMs: 1500,
  autoCloseHighCostViewsDuringSession: false,
  highCostViewCloseDebounceMs: 250,
  saveLayoutAfterClosingViews: false,
  mobilePluginGuard: true,
  mobileGuardNotice: false,
  mobileDisabledPluginIds: [
    'obsidian-webhooks',
    'pomodoro-timer',
    'terminal',
    'vscode-editor',
    'smart-connections',
    'copilot',
    'obsidian-task-progress-bar',
    'tasks-calendar-wrapper',
    'rpg-manager',
    'obsidian-markmind',
    'obsidian-plotly',
    'infranodus-graph-view',
    'maps',
    'rss-dashboard',
    'timethings',
    'vertical-tabs',
  ],
  mobileEnabledPluginIds: [
    'mb-plugin-runtime',
  ],
  mobileCompanionPluginIds: [
    'mb-plugin-runtime',
  ],
  deferPluginLoading: false,
  autoEnableDeferredPlugins: false,
  keepDeferredPluginsDisabledForNextStartup: false,
  warnOnRiskyCombinations: true,
  startupNotice: false,
  longTaskThresholdMs: 200,
  longTaskReportLimit: 30,
  capturePluginLogs: false,
  deferPluginLogCaptureUntilReady: true,
  persistPluginLogs: false,
  pluginLogLevels: ['error', 'warn', 'info', 'log', 'debug'],
  pluginLogLimit: 500,
  pluginLogArgLimit: 700,
  pluginLogFlushDelayMs: 3000,
  largeTableRowThreshold: 80,
  deferredPluginDelayMs: 90000,
  deferredPluginBatchSize: 4,
  deferredPluginBatchIntervalMs: 8000,
  deferredPluginIds: [
    'obsidian-webhooks',
    'periodic-notes',
    'quickadd',
    'recent-files-obsidian',
    'rss-dashboard',
    'search-on-internet',
    'settings-search',
    'share-note',
    'slash-commander',
    'supercharged-links-obsidian',
    'tag-wrangler',
    'tasks-calendar-wrapper',
    'timecodes',
    'various-complements',
    'smart-connections',
    'copilot',
    'vector-search',
    'voice',
    'vscode-editor',
  ],
  highCostViewTypes: [
    'outgoing-link',
    'backlink',
  ],
  renderContainmentViewTypes: [
    'graph',
    'vsr-stats-dashboard',
    'bases',
    'canvas',
    'excalidraw',
    'outgoing-link',
    'backlink',
  ],
  managedIgnoreFilters: [
    '.git/',
    '.obsidian/',
    '.smart-env/',
    '.node_modules/',
    'node_modules/',
    'vault_chunks.lance/',
    '__pycache__/',
    '.trash/',
    'localbackup/',
    '**/localbackup/',
    '**/_extracted/',
    '900.Maintenance/910.Codey/911.Test/audit-wt/',
    '900.Maintenance/910.Codey/911.Test/audit-wt/**',
    '**/Library/',
    '**/Library/**',
    '**/PackageCache/',
    '**/PackageCache/**',
    '**/.godot/',
    '**/.godot/**',
    '**/.import/',
    '**/.import/**',
    '**/u.vibe-dungeon/',
    '**/u.vibe-dungeon/**',
    '**/g.vibe-dungeon/',
    '**/g.vibe-dungeon/**',
    '**/syllabus-raw-2026-2/',
    '**/syllabus-raw-2026-2/**',
  ],
  enableVaultIoFirewall: true,
  enableVaultIoGovernor: true,
  governorBurstThreshold: 3,
  governorBurstWindowMs: 120,
  governorFrameBudgetMs: 4,
  governorMaxFilesPerFrame: 8,
  shieldBulkVaultEvents: true,
  bulkEventBurstCount: 32,
  bulkEventBurstWindowMs: 750,
  bulkEventQuietMs: 2000,
  smartEnvFolderExclusions: [
    '900.Maintenance/',
    '.smart-env/',
    '.obsidian/',
    '.git/',
    'localbackup/',
    'vault_chunks.lance/',
    '400.Archive/410.Library/',
  ],
  smartEnvFileExclusions: [
    'Untitled',
    '.log.',
    '.tmp',
  ],
};

const LOG_PREFIX_PLUGIN_IDS = new Map([
  ['Vector Search', 'vector-search'],
  ['tasks.Cache', 'obsidian-tasks-plugin'],
  ['focus-tracker', 'pomotimer-action'],
  ['safe-startup-mediator', 'safe-startup-mediator'],
]);

const RISK_GROUPS = [
  {
    name: 'semantic indexers',
    limit: 1,
    plugins: ['smart-connections', 'vector-search', 'copilot'],
    note: 'Multiple embedding/vector indexers can compete during startup or after bulk edits.',
  },
  {
    name: 'task scanners',
    limit: 2,
    plugins: ['obsidian-tasks-plugin', 'obsidian-task-progress-bar', 'tasks-calendar-wrapper'],
    note: 'Task plugins scan many markdown lines; keep broad scanners scoped.',
  },
  {
    name: 'review/card scanners',
    limit: 1,
    plugins: [
      'rpg-spaced-repetition',
      'obsidian-spaced-repetition',
      'obsidian-to-anki-plugin',
      'ObsidianAnkiSync',
      'flashcards-obsidian',
      'simple-anki-sync',
      'anki-sync-plus',
    ],
    note: 'Several spaced-repetition parsers can rescan the same vault content.',
  },
  {
    name: 'large graph/property scanners',
    limit: 1,
    plugins: ['metadata-menu', 'dbfolder', 'obsidian42-strange-new-worlds', 'infranodus-graph-view'],
    note: 'These plugins are known startup or YAML-reindex pressure candidates.',
  },
  {
    name: 'canvas/render-heavy plugins',
    limit: 3,
    plugins: ['obsidian-excalidraw-plugin', 'drawio-obsidian', 'obsidian-markmind', 'grafika', 'obsidian-plotly', 'markwhen'],
    note: 'Many chart/canvas plugins loaded together can keep the renderer busy when graph or dashboard views are open.',
  },
];

function uniq(values) {
  const out = [];
  const seen = new Set();
  for (const raw of values || []) {
    const value = String(raw || '').trim();
    if (!value || seen.has(value)) continue;
    seen.add(value);
    out.push(value);
  }
  return out;
}

function parseCsv(raw) {
  return uniq(String(raw || '').split(','));
}

function toCsv(values) {
  return uniq(values).join(',');
}

function normalizeFolder(value) {
  const v = String(value || '').trim().replace(/\\/g, '/').replace(/^\/+/, '');
  if (!v) return '';
  return v.endsWith('/') ? v : v + '/';
}

function cachePrefixForFolder(folder) {
  const clean = normalizeFolder(folder).replace(/\/+$/, '');
  if (!clean) return '';
  return clean.replace(/[/.\\]+/g, '_').replace(/_+$/g, '') + '_';
}

function normalizePath(value) {
  return String(value || '').trim().replace(/\\/g, '/').replace(/^\/+/, '');
}

function shouldPruneVectorPath(value) {
  const path = normalizePath(value);
  const pathLow = path.toLowerCase();
  const name = (path.split('/').pop() || '').toLowerCase();
  return pathLow.startsWith('900.maintenance/') ||
    pathLow.startsWith('400.archive/410.library/') ||
    pathLow.startsWith('.smart-env/') ||
    pathLow.startsWith('.obsidian/') ||
    pathLow.startsWith('.git/') ||
    pathLow.startsWith('localbackup/') ||
    pathLow.startsWith('vault_chunks.lance/') ||
    name === ',.md.registry.id.md' ||
    name.startsWith('.log.') ||
    name.startsWith(',.log.');
}

function cssAttrValue(value) {
  return String(value || '').replace(/\\/g, '\\\\').replace(/"/g, '\\"');
}

function compactLogArg(arg, limit) {
  let text;
  if (arg instanceof Error) {
    text = arg.stack || arg.message || String(arg);
  } else if (typeof arg === 'string') {
    text = arg;
  } else {
    try {
      text = JSON.stringify(arg);
    } catch (e) {
      text = String(arg);
    }
  }
  text = String(text || '').replace(/\s+/g, ' ').trim();
  if (text.length > limit) return text.slice(0, limit - 1) + '…';
  return text;
}

function inferPluginId(stack, message) {
  const haystack = `${stack || ''}\n${message || ''}`;
  const prefixMatch = String(message || '').match(/^\[([^\]]+)\]/);
  if (prefixMatch && LOG_PREFIX_PLUGIN_IDS.has(prefixMatch[1])) {
    return LOG_PREFIX_PLUGIN_IDS.get(prefixMatch[1]);
  }
  const patterns = [
    /\.obsidian[\\/]+plugins[\\/]+([^\\/:\s)]+)/i,
    /plugins[\\/]+([^\\/:\s)]+)[\\/]+main\.js/i,
    /plugin:([a-z0-9_.-]+)/i,
    /plugin ['"]([^'"]+)['"]/i,
    /플러그인 ['"]([^'"]+)['"]/i,
    /^\[([a-z0-9][a-z0-9_.-]+)\]/i,
  ];
  for (const pattern of patterns) {
    const match = haystack.match(pattern);
    if (match && match[1]) return match[1];
  }
  return 'unknown';
}

class ReportModal extends Modal {
  constructor(app, report) {
    super(app);
    this.report = report;
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.createEl('h2', { text: 'Safe Startup Mediator report' });

    const summary = contentEl.createEl('p');
    const longTasks = this.report.longTasks || [];
    summary.setText(
      `Core filters added: ${this.report.coreFiltersAdded}. ` +
      `Outgoing-link pane disabled: ${this.report.coreOutgoingLinkPaneDisabled ? 'yes' : 'no'}. ` +
      `Smart Env exclusions changed: ${this.report.smartEnvChanged ? 'yes' : 'no'}. ` +
      `Smart Env cache pruned: ${this.report.prunedSmartEnvFiles}. ` +
      `Vector Search vectors pruned: ${this.report.prunedVectorSearchVectors || 0}. ` +
      `High-cost views closed: ${(this.report.closedHighCostViews || []).length}. ` +
      `Large tables optimized: ${this.report.optimizedLargeTables || 0}. ` +
      `Long tasks recorded: ${longTasks.length}.`
    );

    contentEl.createEl('h3', { text: 'Warnings' });
    if (!this.report.warnings.length) {
      contentEl.createEl('p', { text: 'No risky enabled-plugin combinations detected.' });
    } else {
      const list = contentEl.createEl('ul');
      for (const warning of this.report.warnings) {
        list.createEl('li', { text: warning });
      }
    }

    contentEl.createEl('h3', { text: 'Applied ignore filters' });
    const pre = contentEl.createEl('pre');
    pre.setText((this.report.ignoreFilters || []).join('\n'));

    if (longTasks.length) {
      contentEl.createEl('h3', { text: 'Recent renderer long tasks' });
      const taskPre = contentEl.createEl('pre');
      taskPre.setText(
        longTasks
          .slice(-20)
          .map((task) => `${task.time} ${Math.round(task.duration)}ms active=${task.activeViewType || 'unknown'} file=${task.activeFile || ''}`)
          .join('\n')
      );
    }
  }

  onClose() {
    this.contentEl.empty();
  }
}

class PluginLogsModal extends Modal {
  constructor(app, logs) {
    super(app);
    this.logs = logs || [];
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.createEl('h2', { text: 'Safe Startup Mediator plugin logs' });
    contentEl.createEl('p', { text: `Captured logs: ${this.logs.length}. Newest entries are shown last.` });

    const counts = new Map();
    for (const log of this.logs) {
      const key = `${log.pluginId || 'unknown'}:${log.level || 'log'}`;
      counts.set(key, (counts.get(key) || 0) + 1);
    }

    if (counts.size) {
      contentEl.createEl('h3', { text: 'Counts by plugin and level' });
      const pre = contentEl.createEl('pre');
      pre.setText(
        Array.from(counts.entries())
          .sort((a, b) => b[1] - a[1])
          .map(([key, count]) => `${String(count).padStart(4, ' ')}  ${key}`)
          .join('\n')
      );
    }

    contentEl.createEl('h3', { text: 'Recent entries' });
    const logPre = contentEl.createEl('pre');
    logPre.setText(
      this.logs
        .slice(-120)
        .map((log) => {
          const where = `${log.activeViewType || 'unknown'}${log.activeFile ? ` ${log.activeFile}` : ''}`;
          return `${log.time} [${log.level}] ${log.pluginId || 'unknown'} active=${where}\n${log.message}`;
        })
        .join('\n\n') || 'No logs captured yet.'
    );
  }

  onClose() {
    this.contentEl.empty();
  }
}


const FIREWALL_PREFIXES = [
  '.git/',
  '.smart-env/',
  '.rss-dashboard-data/',
  'node_modules/',
  '.node_modules/',
  '900.maintenance/910.codey/911.test/audit-wt/',
  '900.maintenance/910.codey/919.logs/',
  '900.maintenance/930.agent/939.logs/',
  '900.maintenance/930.agent/931.session/',
  '900.maintenance/940.llm-wiki/949.logs/',
  '900.maintenance/920.prompt/921.skill/921-900.log/',
];

const FIREWALL_EXTENSIONS = [
  '.log',
  '.tmp',
  '.pyc',
  '.lance',
  '.onnx',
  '.npz',
  '.stamp',
  '.lock',
  '.sqlite',
  '.sqlite-wal',
  '.sqlite-shm',
  '.db-wal',
  '.db-shm',
  '.jsonl',
];

function normalizeVaultChangeKind(rawType) {
  const t = String(rawType || '').toLowerCase();
  if (t === 'changed' || t === 'modify' || t === 'modified') return 'modify';
  if (t === 'created' || t === 'create' || t === 'file-created' || t === 'folder-created' || t === 'foldercreated') return 'create';
  if (t === 'deleted' || t === 'delete' || t === 'removed' || t === 'file-removed' || t === 'folder-removed' || t === 'folderremoved') return 'delete';
  if (t === 'renamed' || t === 'rename' || t === 'file-renamed' || t === 'folder-renamed' || t === 'folderrenamed') return 'rename';
  if (t === 'raw' || t === 'closed' || t === 'unreadable') return 'meta';
  return 'other';
}

function coalesceEvent(prevArgs, nextArgs) {
  if (!Array.isArray(prevArgs)) return nextArgs;
  if (!Array.isArray(nextArgs)) return prevArgs;
  const prevKind = normalizeVaultChangeKind(prevArgs[0]);
  const nextKind = normalizeVaultChangeKind(nextArgs[0]);

  if (prevKind === 'modify' && nextKind === 'modify') {
    return nextArgs;
  }
  if ((prevKind === 'create' || prevKind === 'rename') && nextKind === 'modify') {
    if (nextArgs.length >= 4 && nextArgs[3] !== undefined) {
      const merged = prevArgs.slice();
      merged[3] = nextArgs[3];
      return merged;
    }
    return prevArgs;
  }
  if (prevKind === 'delete' && nextKind === 'modify') {
    return prevArgs;
  }
  return nextArgs;
}

class SafeStartupMediatorPlugin extends Plugin {
  async onload() {
    this._unloaded = false;
    _bindVaultFolderFidApp(this.app);
    await this.loadSettings();
    this.installVaultIoFirewallAndGovernor();
    this.applyLiveMetadataCacheFastPath();
    this.longTasks = [];
    this.pluginLogs = [];
    this.installMobilePluginGuard();
    const startupWorkEnabled = !!this.settings.runStartupWorkOnStartup;
    if (this.settings.capturePluginLogs && !this.settings.deferPluginLogCaptureUntilReady) {
      this.startPluginLogCapture();
    }
    this.addSettingTab(new SafeStartupMediatorSettingTab(this.app, this));

    this.statusEl = this.createStatusBarItem();
    this.statusEl.setText('SSM idle');
    if (this.settings.applyRenderContainment) this.applyRenderContainmentStyles();
    if (this.settings.optimizeLargeMarkdownTables) this.registerLargeTableOptimizer();
    if (startupWorkEnabled && this.settings.startupIndexingShield) this.installStartupIndexingShield();

    this.addCommand({
      id: 'run-safe-startup-mediation',
      name: 'Run safe startup mediation now',
      callback: async () => {
        await this.runMediation('manual');
        new ReportModal(this.app, this.lastReport).open();
      },
    });

    this.addCommand({
      id: 'show-safe-startup-report',
      name: 'Show last safe startup report',
      callback: async () => {
        if (!this.lastReport) await this.runMediation('report');
        this.lastReport.longTasks = this.longTasks || [];
        new ReportModal(this.app, this.lastReport).open();
      },
    });

    this.addCommand({
      id: 'prune-excluded-smart-env-cache',
      name: 'Prune excluded Smart Env cache',
      callback: async () => {
        const count = await this.pruneSmartEnvCache();
        new Notice(`Safe Startup Mediator: pruned ${count} Smart Env cache files.`);
      },
    });

    this.addCommand({
      id: 'prune-excluded-vector-search-cache',
      name: 'Prune excluded Vector Search cache',
      callback: async () => {
        const count = await this.pruneVectorSearchCache();
        new Notice(`Safe Startup Mediator: pruned ${count} Vector Search vectors.`);
      },
    });

    this.addCommand({
      id: 'close-high-cost-views',
      name: 'Close high-cost transient views',
      callback: async () => {
        const closed = await this.closeHighCostViews('manual');
        new Notice(`Safe Startup Mediator: closed ${closed.length} high-cost views.`);
      },
    });

    this.addCommand({
      id: 'show-renderer-performance-report',
      name: 'Show renderer performance report',
      callback: async () => {
        if (!this.lastReport) await this.runMediation('report');
        this.lastReport.longTasks = this.longTasks || [];
        new ReportModal(this.app, this.lastReport).open();
      },
    });

    this.addCommand({
      id: 'show-plugin-log-report',
      name: 'Show captured plugin logs',
      callback: () => {
        new PluginLogsModal(this.app, this.pluginLogs || []).open();
      },
    });

    this.addCommand({
      id: 'clear-captured-plugin-logs',
      name: 'Clear captured plugin logs',
      callback: () => {
        this.pluginLogs = [];
        void this.flushPluginLogs();
        this.updateStatus();
        new Notice('Safe Startup Mediator: captured plugin logs cleared.');
      },
    });

    this.addCommand({
      id: 'flush-captured-plugin-logs',
      name: 'Flush captured plugin logs to file',
      callback: async () => {
        await this.flushPluginLogs();
        new Notice('Safe Startup Mediator: captured plugin logs flushed.');
      },
    });

    this.app.workspace.onLayoutReady(() => {
      if (this._unloaded) return;
      if (!this._origAdapterOnChange && this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.onChange) {
        this.installVaultIoFirewallAndGovernor();
      }
      if (this.settings.applyCoreIgnoreFilters) {
        try { this.applyCoreIgnoreFilters(); } catch (e) {
          console.warn('[safe-startup-mediator] ignore merge failed', e);
        }
      }
      if (this.settings.shieldBulkVaultEvents !== false) this.installBulkVaultEventShield();
      if (this.settings.runStartupWorkOnStartup) {
        this.scheduleStartupWork();
      } else {
        this.removeStartupIndexingShield();
        this.statusEl?.setText('SSM idle');
      }
      if (this.settings.deferPluginLoading && this.settings.autoEnableDeferredPlugins) {
        this.scheduleDeferredPluginLoading();
      }
      this.installCoreFileExplorerGuard();
      if (this.settings.enableGhostBridge === true) this.installGhostCursorBridge();
      this._bootHealTimer = window.setTimeout(() => {
        this._bootHealTimer = null;
        if (this._unloaded) return;
        void this.autoHealSplitBrainIfNeeded();
        void this.healRetiredTierBPluginsOnBoot();
      }, 600);
      if (Platform && (Platform.isMobile || Platform.isMobileApp)) {
        this._mobileRssPruneTimer = window.setTimeout(() => {
          this._mobileRssPruneTimer = null;
          if (this._unloaded) return;
          void this.pruneRssSyncConflictsOnMobile();
        }, 3500);
        this.registerInterval(
          window.setInterval(() => {
            void this.pruneRssSyncConflictsOnMobile();
          }, 10 * 60 * 1000)
        );
      }
    });
    console.log('[safe-startup-mediator] loaded; automatic startup work is disabled');
  }

  async pruneRssSyncConflictsOnMobile() {
    try {
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      if (!adapter || typeof adapter.list !== 'function' || typeof adapter.remove !== 'function') return 0;
      const dirs = ['.rss-dashboard-data', '.rss-dashboard-data/feeds'];
      const reConflict = /^(.+)\.sync-conflict-\d{8}-\d{6}-[A-Z0-9]+(\.json)$/i;
      let removed = 0;
      for (const dir of dirs) {
        let exists = false;
        try {
          exists = await adapter.exists(dir);
        } catch (_) {
          exists = false;
        }
        if (!exists) continue;
        let listed;
        try {
          listed = await adapter.list(dir);
        } catch (_) {
          continue;
        }
        const files = (listed && Array.isArray(listed.files)) ? listed.files : [];
        for (const fp of files) {
          const m = reConflict.exec(fp);
          if (!m) continue;
          const canonical = `${m[1]}${m[2]}`;
          let canonOk = false;
          try {
            const st = typeof adapter.stat === 'function' ? await adapter.stat(canonical) : null;
            canonOk = Boolean(st && typeof st.size === 'number' && st.size > 0);
          } catch (_) {
            canonOk = false;
          }
          if (!canonOk) continue;
          try {
            await adapter.remove(fp);
            removed += 1;
          } catch (_) {
            // ignore transient lock
          }
        }
      }
      if (removed > 0) {
        console.log(`[safe-startup-mediator] pruned ${removed} redundant .rss-dashboard-data sync-conflict cache files on mobile`);
      }
      return removed;
    } catch (e) {
      console.warn('[safe-startup-mediator] mobile rss conflict prune failed:', e);
      return 0;
    }
  }

  async healRetiredTierBPluginsOnBoot() {
    try {
      const pm = this.app && this.app.plugins;
      if (!pm || !pm.enabledPlugins) return;
      if (typeof pm.loadManifests === 'function') {
        await pm.loadManifests();
      }
      const manifests = pm.manifests || {};
      const pairs = [
        ['file-tree-alternative', 'vault-file-tree'],
        ['chronology', 'vault-chronology'],
        ['freedraw-pdf', 'vault-freedraw-pdf'],
      ];
      for (const [retiredId, promotedId] of pairs) {
        const hasPromoted = Boolean(manifests[promotedId]);
        const hasRetired = Boolean(manifests[retiredId]);
        if (!hasPromoted) continue;
        if (pm.enabledPlugins.has(retiredId) && !hasRetired) {
          try {
            if (typeof pm.disablePluginAndSave === 'function') await pm.disablePluginAndSave(retiredId);
            else if (typeof pm.disablePlugin === 'function') await pm.disablePlugin(retiredId);
          } catch (e) {
            console.warn('[safe-startup-mediator] failed disabling retired Tier-B ID:', retiredId, e);
          }
        }
        if (!pm.enabledPlugins.has(promotedId) && !hasRetired) {
          try {
            if (typeof pm.enablePluginAndSave === 'function') await pm.enablePluginAndSave(promotedId);
            else if (typeof pm.enablePlugin === 'function') await pm.enablePlugin(promotedId);
            console.log('[safe-startup-mediator] auto-healed promoted Tier-B fork:', promotedId);
          } catch (e) {
            console.warn('[safe-startup-mediator] failed enabling promoted Tier-B fork:', promotedId, e);
          }
        }
      }
      if (manifests['vault-upstream-patches'] && !pm.enabledPlugins.has('vault-upstream-patches') && !pm.enabledPlugins.has('space-engine') && !pm.enabledPlugins.has('vault-ui-core')) {
        try {
          if (typeof pm.enablePluginAndSave === 'function') await pm.enablePluginAndSave('vault-upstream-patches');
          else if (typeof pm.enablePlugin === 'function') await pm.enablePlugin('vault-upstream-patches');
        } catch (e) {
          console.warn('[safe-startup-mediator] failed enabling vault-upstream-patches:', e);
        }
      }
    } catch (e) {
      console.warn('[safe-startup-mediator] healRetiredTierBPluginsOnBoot error', e);
    }
  }

  onunload() {
    this._unloaded = true;
    this._resyncCancelled = true;
    if (this._bootHealTimer) {
      window.clearTimeout(this._bootHealTimer);
      this._bootHealTimer = null;
    }
    if (this._mobileRssPruneTimer) {
      window.clearTimeout(this._mobileRssPruneTimer);
      this._mobileRssPruneTimer = null;
    }
    if (this.highCostViewCloseDebounceHandle) {
      window.clearTimeout(this.highCostViewCloseDebounceHandle);
      this.highCostViewCloseDebounceHandle = null;
    }
    if (this.pluginLogFlushHandle) {
      window.clearTimeout(this.pluginLogFlushHandle);
      this.pluginLogFlushHandle = null;
    }
    if (this._saveWorkspaceLayoutTimer) {
      window.clearTimeout(this._saveWorkspaceLayoutTimer);
      this._saveWorkspaceLayoutTimer = null;
    }
    this.restoreLiveMetadataCacheFastPath();
    this.uninstallCoreFileExplorerMenuFilter();
    this.uninstallGhostCursorBridge();
    this.uninstallVaultIoFirewallAndGovernor();
    this.releaseBulkShield();
  }

  _resolveSafePngOutputPath(rawPath) {
    try {
      const s = String(rawPath || '').trim();
      if (!s || !/\.png$/i.test(s) || s.includes('\0')) return null;
      const pathMod = require('path');
      const osMod = require('os');
      const resolved = pathMod.resolve(s);
      const lowRes = resolved.toLowerCase();
      const basePath = (this.app && this.app.vault && this.app.vault.adapter && (typeof this.app.vault.adapter.getBasePath === 'function' ? this.app.vault.adapter.getBasePath() : this.app.vault.adapter.basePath)) || '';
      const allowedRoots = [
        basePath,
        osMod.tmpdir(),
        process.env.TEMP || '',
        process.env.TMP || '',
        process.env.LOCALAPPDATA ? pathMod.join(process.env.LOCALAPPDATA, 'VaultCli') : '',
        osMod.homedir ? pathMod.join(osMod.homedir(), '.gemini') : '',
      ].filter(Boolean).map((r) => pathMod.resolve(r).toLowerCase());
      for (const root of allowedRoots) {
        const prefix = root.endsWith(pathMod.sep) ? root : (root + pathMod.sep);
        if (lowRes.startsWith(prefix)) return resolved;
      }
      return null;
    } catch (_) {
      return null;
    }
  }

  installGhostCursorBridge() {
    if (this._ghostServer) return;
    try {
      const http = require('http');
      const MAX_GHOST_BODY_BYTES = 1024 * 1024;
      const server = http.createServer((req, res) => {
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.setHeader('X-Content-Type-Options', 'nosniff');
        const sendJson = (status, payload, closeAfter) => {
          if (res.headersSent || res.writableEnded || res.destroyed) return false;
          try {
            res.statusCode = status;
            if (closeAfter) {
              res.setHeader('Connection', 'close');
            }
            res.end(JSON.stringify(payload));
            if (closeAfter && req.socket && !req.socket.destroyed) {
              try {
                if (typeof req.socket.unref === 'function') req.socket.unref();
                if (typeof req.socket.setTimeout === 'function') {
                  req.socket.setTimeout(250, () => {
                    try { req.destroy(); } catch (_) {}
                  });
                }
              } catch (_) {}
            }
            return true;
          } catch (_) {
            return false;
          }
        };
        // Strict CSRF guard: block browser cross-origin/cross-site requests while allowing local CLI/loopback callers
        const hdrs = (req && req.headers) || {};
        const secFetchSite = String(hdrs['sec-fetch-site'] || '').trim().toLowerCase();
        const originHdr = String(hdrs.origin || '').trim().toLowerCase();
        if (secFetchSite && secFetchSite !== 'none' && secFetchSite !== 'same-origin') {
          sendJson(403, { ok: false, error: 'Forbidden cross-site request' }, true);
          return;
        }
        if (originHdr && originHdr !== 'app://obsidian.md') {
          sendJson(403, { ok: false, error: 'Forbidden cross-origin request' }, true);
          return;
        }
        if (req.method !== 'POST' && req.method !== 'GET') {
          sendJson(405, { ok: false, error: 'Method not allowed' }, false);
          return;
        }
        const urlPath = String((req && req.url) || '/').split('?')[0];
        const chunks = [];
        let bodyBytes = 0;
        let bodyTooLarge = false;
        const rejectTooLarge = () => {
          if (bodyTooLarge) return;
          bodyTooLarge = true;
          chunks.length = 0;
          try { req.pause(); } catch (_) {}
          const sent = sendJson(413, { ok: false, error: 'Payload too large (max 1MB)' }, true);
          if (!sent) {
            try { req.destroy(); } catch (_) {}
          }
        };
        req.on('error', () => {});
        const declaredLen = Number(req.headers && req.headers['content-length']);
        if (Number.isFinite(declaredLen) && declaredLen > MAX_GHOST_BODY_BYTES) {
          rejectTooLarge();
          return;
        }
        req.on('data', (chunk) => {
          if (bodyTooLarge || res.headersSent || res.writableEnded || res.destroyed) return;
          const chunkBuf = Buffer.isBuffer(chunk) ? chunk : Buffer.from(String(chunk), 'utf8');
          bodyBytes += Buffer.byteLength(chunkBuf);
          if (bodyBytes > MAX_GHOST_BODY_BYTES) {
            rejectTooLarge();
            return;
          }
          chunks.push(chunkBuf);
        });
        req.on('end', async () => {
          if (bodyTooLarge || res.headersSent || res.writableEnded || res.destroyed) return;
          try {
            let defaultAction = 'status';
            if (urlPath === '/vault-info') defaultAction = 'vault-info';
            else if (urlPath === '/isolation-stats') defaultAction = 'isolation-stats';
            const body = chunks.length > 0 ? Buffer.concat(chunks).toString('utf8') : '';
            chunks.length = 0;
            const cmd = body ? JSON.parse(body) : { action: defaultAction };
            if (!cmd.action) cmd.action = defaultAction;
            const result = await this.executeGhostCommand(cmd);
            sendJson(200, result, false);
          } catch (err) {
            sendJson(500, { ok: false, error: String(err && err.message || err) }, false);
          }
        });
      });
      let listenRetries = 0;
      server.on('error', (err) => {
        if (err && err.code === 'EADDRINUSE' && listenRetries < 10 && !this._unloaded) {
          listenRetries += 1;
          if (this._ghostListenRetryTimer) {
            window.clearTimeout(this._ghostListenRetryTimer);
          }
          this._ghostListenRetryTimer = window.setTimeout(() => {
            this._ghostListenRetryTimer = null;
            try { if (!this._unloaded && this._ghostServer === server) server.listen(27129, '127.0.0.1'); } catch (_) {}
          }, 250 * listenRetries);
          return;
        }
        console.warn('[safe-startup-mediator] Ghost cursor bridge port error:', err);
      });
      server.listen(27129, '127.0.0.1');
      this._ghostServer = server;
    } catch (e) {
      console.warn('[safe-startup-mediator] Failed to start ghost cursor bridge:', e);
    }
  }

  uninstallGhostCursorBridge() {
    if (this._ghostListenRetryTimer) {
      window.clearTimeout(this._ghostListenRetryTimer);
      this._ghostListenRetryTimer = null;
    }
    if (this._ghostServer) {
      try {
        if (typeof this._ghostServer.closeAllConnections === 'function') {
          this._ghostServer.closeAllConnections();
        }
        this._ghostServer.close();
      } catch (e) {}
      this._ghostServer = null;
    }
  }

  dispatchGhostClickOnElement(el) {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    const cx = rect.left + rect.width / 2;
    const cy = rect.top + rect.height / 2;
    const opts = { bubbles: true, cancelable: true, view: window, clientX: cx, clientY: cy, button: 0, buttons: 1 };
    try { el.dispatchEvent(new PointerEvent('pointerdown', opts)); } catch (e) {}
    el.dispatchEvent(new MouseEvent('mousedown', opts));
    try { el.dispatchEvent(new PointerEvent('pointerup', Object.assign({}, opts, { buttons: 0 }))); } catch (e) {}
    el.dispatchEvent(new MouseEvent('mouseup', Object.assign({}, opts, { buttons: 0 })));
    el.dispatchEvent(new MouseEvent('click', Object.assign({}, opts, { buttons: 0 })));
    return true;
  }

  async ensureFolderAndAncestorsExpanded(folderPath, expandSelf = true) {
    const clean = String(folderPath || '').replace(/\\/g, '/').replace(/^\/+|\/+$/g, '');
    if (!clean) return;
    const parts = clean.split('/');
    let cur = '';
    for (let i = 0; i < parts.length; i++) {
      cur = cur ? `${cur}/${parts[i]}` : parts[i];
      const isLast = i === parts.length - 1;
      if (isLast && !expandSelf) break;
      const el = document.querySelector(`.oz-folder-element[data-path="${CSS.escape(cur)}"]`);
      if (!el) continue;
      const parentTree = el.parentElement;
      const contents = parentTree ? parentTree.querySelector(':scope > .oz-folder-contents') : null;
      const isCurrentlyExpanded = contents && contents.style && contents.style.display !== 'none';
      if (!isCurrentlyExpanded) {
        const toggleIcon = el.querySelector('.oz-folder-toggle') || el.querySelector('.oz-icon-div svg') || el.querySelector('svg');
        if (toggleIcon) {
          this.dispatchGhostClickOnElement(toggleIcon);
          await new Promise((r) => process.nextTick(r));
        }
      }
    }
  }

  collectGhostUiTelemetry() {
    const treeWrap = document.querySelector('.oz-folders-tree-wrapper') || document.querySelector('.workspace-leaf-content[data-type="file-explorer"] .view-content') || document.querySelector('.nav-files-container');
    const allFolderEls = Array.from(document.querySelectorAll('.oz-folder-element'));
    const visibleFolderEls = allFolderEls.filter((el) => el.offsetParent !== null);
    const visibleFolders = visibleFolderEls.map((el) => ({
      path: el.getAttribute('data-path') || '',
      text: (el.querySelector('.oz-folder-name')?.textContent || el.textContent || '').trim(),
    }));
    const activeFile = this.app.workspace.getActiveFile();
    const activeViewType = this.getActiveViewType();
    const bodyText = document.querySelector('.workspace-leaf.mod-active .view-content')?.innerText || '';
    const resultMatch = bodyText.match(/(\d+)\s*개\s*결과/);
    return {
      ok: true,
      loadedCount: this.app.vault.getAllLoadedFiles().length,
      totalDomFolderNodes: allFolderEls.length,
      renderedVisibleFolderCount: visibleFolders.length,
      visibleFoldersSample: visibleFolders.slice(0, 50),
      fileTreeScroll: treeWrap ? {
        scrollTop: Math.round(treeWrap.scrollTop),
        scrollHeight: Math.round(treeWrap.scrollHeight),
        clientHeight: Math.round(treeWrap.clientHeight),
      } : null,
      activeFile: activeFile ? activeFile.path : null,
      activeViewType,
      basesResultCount: resultMatch ? Number(resultMatch[1]) : null,
      isolationStats: this.getIsolationStats(),
    };
  }

  collectAllLeafIds() {
    const ids = [];
    try {
      this.app.workspace.iterateAllLeaves((leaf) => {
        if (leaf && leaf.id) ids.push(leaf.id);
      });
    } catch (e) {}
    return ids;
  }

  captureUiStateSnapshot() {
    const expandedDomFolderPaths = [];
    const folderEls = Array.from(document.querySelectorAll('.oz-folder-element'));
    for (const el of folderEls) {
      const p = el.getAttribute('data-path') || '';
      const parentTree = el.parentElement;
      const contents = parentTree ? parentTree.querySelector(':scope > .oz-folder-contents') : null;
      if (p && contents && contents.style && contents.style.display !== 'none') {
        expandedDomFolderPaths.push(p);
      }
    }
    const scrollSelectors = [
      '.oz-folder-pane',
      '.oz-folders-tree-wrapper',
      '.workspace-leaf-content[data-type="file-explorer"] .view-content',
      '.nav-files-container',
      '.oz-file-list-pane',
      '.oz-file-tree-files-wrapper',
      '.workspace-leaf.mod-active .cm-scroller',
      '.workspace-leaf.mod-active .markdown-preview-view',
      '.workspace-leaf.mod-active .fc-scroller',
      '.workspace-leaf.mod-active .bases-view',
      '.workspace-leaf.mod-active .view-content',
    ];
    const scrollPositions = [];
    for (const sel of scrollSelectors) {
      const els = Array.from(document.querySelectorAll(sel));
      els.forEach((el, idx) => {
        scrollPositions.push({
          selector: sel,
          index: idx,
          scrollTop: el.scrollTop,
          scrollLeft: el.scrollLeft,
        });
      });
    }
    const activeLeaf = this.getActiveLeafSafe();
    let activeLeafViewState = null;
    try {
      if (activeLeaf && typeof activeLeaf.getViewState === 'function') {
        activeLeafViewState = JSON.parse(JSON.stringify(activeLeaf.getViewState()));
      }
    } catch (e) {}

    const snap = {
      timestamp: Date.now(),
      openFoldersRaw: localStorage.getItem('file-tree-alternative-open-folders'),
      focusedFolderRaw: localStorage.getItem('file-tree-alternative-focused-folder'),
      activeFolderPathRaw: localStorage.getItem('file-tree-alternative-active-folder-path'),
      expandedDomFolderPaths,
      scrollPositions,
      activeLeafId: activeLeaf && activeLeaf.id ? activeLeaf.id : null,
      activeLeafViewState,
      existingLeafIds: this.collectAllLeafIds(),
    };
    this._lastUiSnapshot = snap;
    return snap;
  }

  async restoreUiStateSnapshot(snapInput) {
    const snap = snapInput || this._lastUiSnapshot;
    if (!snap) return { ok: false, error: 'No UI snapshot available to restore' };

    // 1. Detach any temporary leaves created during ghost manipulation
    try {
      const allowed = new Set(snap.existingLeafIds || []);
      const toDetach = [];
      this.app.workspace.iterateAllLeaves((leaf) => {
        const vt = leaf && leaf.view && typeof leaf.view.getViewType === 'function' ? leaf.view.getViewType() : '';
        if (vt === 'file-tree-view') return;
        if (leaf && leaf.id && allowed.size > 0 && !allowed.has(leaf.id)) {
          toDetach.push(leaf);
        }
      });
      for (const leaf of toDetach) {
        try { await leaf.detach(); } catch (e) {}
      }
    } catch (e) {}

    // 2. Restore original activeLeaf and its exact ViewState
    try {
      let targetLeaf = null;
      this.app.workspace.iterateAllLeaves((leaf) => {
        if (leaf && leaf.id === snap.activeLeafId) targetLeaf = leaf;
      });
      if (!targetLeaf) targetLeaf = this.getActiveLeafSafe();
      if (targetLeaf && snap.activeLeafViewState) {
        const curState = targetLeaf.getViewState ? targetLeaf.getViewState() : null;
        if (JSON.stringify(curState) !== JSON.stringify(snap.activeLeafViewState)) {
          await targetLeaf.setViewState(snap.activeLeafViewState);
          await new Promise((r) => process.nextTick(r));
        }
        this.app.workspace.setActiveLeaf(targetLeaf, { focus: false });
      }
    } catch (e) {}

    // 3. Restore File Tree localStorage & expanded folder states
    if (snap.openFoldersRaw !== undefined && snap.openFoldersRaw !== null) {
      localStorage.setItem('file-tree-alternative-open-folders', snap.openFoldersRaw);
    }
    if (snap.focusedFolderRaw !== undefined && snap.focusedFolderRaw !== null) {
      localStorage.setItem('file-tree-alternative-focused-folder', snap.focusedFolderRaw);
    }
    if (snap.activeFolderPathRaw !== undefined && snap.activeFolderPathRaw !== null) {
      localStorage.setItem('file-tree-alternative-active-folder-path', snap.activeFolderPathRaw);
    }

    const desiredExpanded = new Set(snap.expandedDomFolderPaths || []);
    const folderEls = Array.from(document.querySelectorAll('.oz-folder-element'));
    for (const el of folderEls) {
      const p = el.getAttribute('data-path') || '';
      if (!p) continue;
      const parentTree = el.parentElement;
      const contents = parentTree ? parentTree.querySelector(':scope > .oz-folder-contents') : null;
      if (!contents) continue;
      const isCurrentlyExpanded = contents.style && contents.style.display !== 'none';
      const shouldBeExpanded = desiredExpanded.has(p);
      if (isCurrentlyExpanded !== shouldBeExpanded) {
        const toggleIcon = el.querySelector('.oz-folder-toggle') || el.querySelector('.oz-icon-div svg');
        if (toggleIcon) this.dispatchGhostClickOnElement(toggleIcon);
      }
    }
    await new Promise((r) => process.nextTick(r));

    // 4. Restore exact scrollTop and scrollLeft on all containers
    for (const item of snap.scrollPositions || []) {
      const els = Array.from(document.querySelectorAll(item.selector));
      const el = els[item.index];
      if (el) {
        el.scrollTop = item.scrollTop;
        el.scrollLeft = item.scrollLeft;
        el.dispatchEvent(new Event('scroll', { bubbles: true }));
      }
    }
    await new Promise((r) => process.nextTick(r));
    const postTelemetry = this.collectGhostUiTelemetry();
    postTelemetry.restoredFromSnapshot = true;
    return postTelemetry;
  }

  async executeGhostCommand(cmd) {
    const action = (cmd && cmd.action) || 'status';
    if (action === 'status') {
      return this.collectGhostUiTelemetry();
    }
    if (action === 'isolation-stats') {
      return Object.assign({ ok: true, action: 'isolation-stats' }, this.getIsolationStats());
    }
    if (action === 'vault-info') {
      const iso = this.getIsolationStats();
      const loadedFilesCount = (this.app && this.app.vault && typeof this.app.vault.getAllLoadedFiles === 'function')
        ? this.app.vault.getAllLoadedFiles().length
        : 0;
      const markdownFilesCount = (this.app && this.app.vault && typeof this.app.vault.getMarkdownFiles === 'function')
        ? this.app.vault.getMarkdownFiles().length
        : 0;
      const adapterFilesObj = this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.files;
      const adapterFilesCount = adapterFilesObj && typeof adapterFilesObj === 'object'
        ? Object.keys(adapterFilesObj).length
        : 0;
      return Object.assign({
        ok: true,
        action: 'vault-info',
        loadedFilesCount,
        markdownFilesCount,
        adapterFilesCount,
        isolationStats: iso,
      }, iso);
    }
    if (action === 'resync-missing-vault-files') {
      return await this.resyncMissingAdapterFiles(cmd);
    }
    if (action === 'snapshot-ui') {
      const snap = this.captureUiStateSnapshot();
      return { ok: true, action: 'snapshot-ui', snapshot: snap, telemetry: this.collectGhostUiTelemetry() };
    }
    if (action === 'restore-ui') {
      return await this.restoreUiStateSnapshot(cmd.snapshot || null);
    }
    if (action === 'scroll') {
      const containerMap = {
        'file-tree': '.oz-folder-pane, .oz-folders-tree-wrapper, .workspace-leaf-content[data-type="file-explorer"] .view-content, .nav-files-container',
        'file-list': '.oz-file-list-pane, .oz-file-tree-files-wrapper',
        'editor': '.workspace-leaf.mod-active .cm-scroller, .workspace-leaf.mod-active .markdown-preview-view',
        'bases': '.workspace-leaf.mod-active .fc-scroller, .workspace-leaf.mod-active .bases-view, .workspace-leaf.mod-active .view-content',
      };
      const sel = cmd.selector || containerMap[cmd.container || 'file-tree'] || cmd.container;
      const candidates = Array.from(document.querySelectorAll(sel));
      const scrollable = candidates.filter((c) => c.scrollHeight > c.clientHeight);
      const targets = scrollable.length ? scrollable : (candidates[0] ? [candidates[0]] : []);
      if (!targets.length) return { ok: false, error: `Scroll container not found for ${sel}` };
      if (cmd.folderPath) {
        await this.ensureFolderAndAncestorsExpanded(cmd.folderPath, Boolean(cmd.toggleExpand));
        const targetFolderEl = document.querySelector(`.oz-folder-element[data-path="${CSS.escape(cmd.folderPath)}"]`);
        if (targetFolderEl) targetFolderEl.scrollIntoView({ block: 'center', behavior: 'instant' });
      } else {
        for (const el of targets) {
          if (cmd.to === 'top') {
            el.scrollTop = 0;
          } else if (cmd.to === 'bottom') {
            el.scrollTop = el.scrollHeight;
          } else if (typeof cmd.to === 'number') {
            el.scrollTop = cmd.to;
          } else if (typeof cmd.delta === 'number') {
            el.scrollTop = Math.max(0, el.scrollTop + cmd.delta);
          }
          el.dispatchEvent(new Event('scroll', { bubbles: true }));
        }
      }
      await new Promise((r) => process.nextTick(r));
      return this.collectGhostUiTelemetry();
    }
    if (action === 'reload-plugin') {
      const pluginId = cmd.pluginId || 'safe-startup-mediator';
      const disableOnly = Boolean(cmd.disableOnly);
      if (pluginId === 'safe-startup-mediator') {
        const pluginsMgr = this.app && this.app.plugins;
        setTimeout(async () => {
          if (!pluginsMgr) return;
          try {
            if (typeof pluginsMgr.unloadPlugin === 'function' && typeof pluginsMgr.loadPlugin === 'function') {
              await pluginsMgr.unloadPlugin(pluginId);
              await new Promise((r) => setTimeout(r, 350));
              await pluginsMgr.loadPlugin(pluginId);
            } else {
              await pluginsMgr.disablePlugin(pluginId);
              await new Promise((r) => setTimeout(r, 350));
              await pluginsMgr.enablePlugin(pluginId);
            }
          } catch (e) {
            try { await pluginsMgr.enablePlugin(pluginId); } catch (_) {}
          }
        }, 60);
        return { ok: true, action: 'reload-plugin', pluginId, disableOnly };
      }
      try {
        if (typeof this.app.plugins.loadManifests === 'function') {
          await this.app.plugins.loadManifests();
        }
        const hasManifest = Boolean(this.app.plugins.manifests && this.app.plugins.manifests[pluginId]);
        const wasEnabled = this.app.plugins.enabledPlugins && this.app.plugins.enabledPlugins.has(pluginId);
        if (disableOnly) {
          if (typeof this.app.plugins.disablePluginAndSave === 'function') {
            await this.app.plugins.disablePluginAndSave(pluginId);
          } else if (typeof this.app.plugins.disablePlugin === 'function') {
            await this.app.plugins.disablePlugin(pluginId);
          }
          return { ok: true, action: 'reload-plugin', pluginId, disableOnly, hasManifest };
        }
        if (wasEnabled && typeof this.app.plugins.unloadPlugin === 'function' && typeof this.app.plugins.loadPlugin === 'function') {
          try {
            await this.app.plugins.unloadPlugin(pluginId);
          } catch (ue) {
            try {
              const oldInst = this.app.plugins.plugins && this.app.plugins.plugins[pluginId];
              if (oldInst && oldInst._loaded) oldInst._loaded = false;
              if (this.app.plugins.plugins) delete this.app.plugins.plugins[pluginId];
            } catch (_) {}
          }
          await new Promise((r) => setTimeout(r, 150));
          await this.app.plugins.loadPlugin(pluginId);
        } else {
          if (typeof this.app.plugins.disablePlugin === 'function') {
            await this.app.plugins.disablePlugin(pluginId);
          }
          await new Promise((r) => setTimeout(r, 150));
          if (typeof this.app.plugins.enablePluginAndSave === 'function') {
            await this.app.plugins.enablePluginAndSave(pluginId);
          } else {
            await this.app.plugins.enablePlugin(pluginId);
          }
        }
        if (pluginId === 'vault-file-tree' || pluginId === 'file-tree-alternative') {
          const p = this.app.plugins.plugins && (this.app.plugins.plugins[pluginId] || this.app.plugins.plugins['vault-file-tree'] || this.app.plugins.plugins['file-tree-alternative']);
          if (p && typeof p.openFileTreeLeaf === 'function') {
            await p.openFileTreeLeaf(true);
          }
        }
        const loaded = Boolean(this.app.plugins.plugins && this.app.plugins.plugins[pluginId]);
        const cmds = Object.keys((this.app.commands && this.app.commands.commands) || {}).filter((k) => k.startsWith(pluginId + ':'));
        return { ok: true, action: 'reload-plugin', pluginId, disableOnly, hasManifest, loaded, commands: cmds };
      } catch (e) {
        return { ok: false, action: 'reload-plugin', pluginId, error: String(e && e.stack || e) };
      }
    }
    if (action === 'click') {
      let target = null;
      if (cmd.folderPath) {
        await this.ensureFolderAndAncestorsExpanded(cmd.folderPath, false);
        const folderBlock = document.querySelector(`.oz-folder-element[data-path="${CSS.escape(cmd.folderPath)}"]`);
        if (folderBlock) {
          target = cmd.toggleExpand
            ? (folderBlock.querySelector('.oz-folder-toggle') || folderBlock.querySelector('svg') || folderBlock.querySelector('.oz-folder-line'))
            : (folderBlock.querySelector('.oz-folder-name') || folderBlock.querySelector('.oz-folder-line') || folderBlock);
        }
      } else if (cmd.selector) {
        const list = Array.from(document.querySelectorAll(cmd.selector));
        target = cmd.text
          ? list.find((e) => (e.textContent || '').includes(cmd.text))
          : list[0];
      }
      if (!target) return { ok: false, error: 'Target element not found for ghost click' };
      this.dispatchGhostClickOnElement(target);
      if (cmd.folderPath) {
        const folderBlockAfter = document.querySelector(`.oz-folder-element[data-path="${CSS.escape(cmd.folderPath)}"]`);
        if (folderBlockAfter) folderBlockAfter.scrollIntoView({ block: 'center', behavior: 'instant' });
      }
      await new Promise((r) => process.nextTick(r));
      return this.collectGhostUiTelemetry();
    }
    if (action === 'set-input') {
      const target = cmd.selector ? document.querySelector(String(cmd.selector)) : null;
      if (!target) return { ok: false, error: 'Target input not found' };
      target.value = String(cmd.value != null ? cmd.value : '');
      target.dispatchEvent(new Event('input', { bubbles: true }));
      target.dispatchEvent(new Event('change', { bubbles: true }));
      await new Promise((r) => process.nextTick(r));
      return { ok: true, valueLength: target.value.length };
    }
    if (action === 'execute-command') {
      const cmdId = String(cmd.commandId || '');
      if (!cmdId) return { ok: false, error: 'Missing commandId' };
      const allCmds = (this.app.commands && this.app.commands.commands) || {};
      const found = Boolean(allCmds[cmdId]);
      const matchingCmds = Object.keys(allCmds).filter((k) => k.includes(cmdId.split(':')[0]));
      let execError = null;
      if (this.app.commands && typeof this.app.commands.executeCommandById === 'function') {
        try {
          await this.app.commands.executeCommandById(cmdId);
        } catch (e) {
          execError = String(e && e.stack || e);
        }
      }
      await new Promise((r) => setTimeout(r, 150));
      const tel = this.collectGhostUiTelemetry();
      return Object.assign({}, tel, { commandId: cmdId, foundCommand: found, matchingCmds, execError });
    }
    if (action === 'inspect-file-menu') {
      const sampleFile = this.app.workspace.getActiveFile() || (this.app.vault.getMarkdownFiles() || [])[0] || null;
      const results = {};
      for (const source of ['file-explorer', 'tab-header', 'more-options', 'link-context-menu']) {
        const m = new Menu();
        if (sampleFile) {
          this.app.workspace.trigger('file-menu', m, sampleFile, source);
        }
        const before = this.collectMenuTitles(m);
        this.pruneFileExplorerMenuItems(m);
        const after = this.collectMenuTitles(m);
        results[source] = { before, after };
      }
      const synthetic = new Menu();
      synthetic.addItem((it) => it.setTitle('폴더에서 보기'));
      synthetic.addItem((it) => it.setTitle('파일 탐색기에서 파일 보기'));
      synthetic.addSeparator();
      synthetic.addItem((it) => {
        it.setTitle('작업');
        const sub = typeof it.setSubmenu === 'function' ? it.setSubmenu() : null;
        if (sub) {
          sub.addItem((si) => si.setTitle('경로 복사'));
          sub.addSeparator();
          sub.addItem((si) => si.setTitle('파일 탐색기에서 보기'));
          sub.addItem((si) => si.setTitle('Show in file explorer'));
        }
      });
      const synthBefore = this.collectMenuTitles(synthetic);
      this.pruneFileExplorerMenuItems(synthetic);
      const synthAfter = this.collectMenuTitles(synthetic);
      const allCmds = (this.app.commands && this.app.commands.commands) || {};
      const feCmds = Object.keys(allCmds).filter((k) => k.startsWith('file-explorer:'));
      return {
        ok: true,
        sampleFile: sampleFile ? sampleFile.path : null,
        coreFileExplorerEnabled: Boolean(
          this.app.internalPlugins &&
          this.app.internalPlugins.plugins &&
          this.app.internalPlugins.plugins['file-explorer'] &&
          this.app.internalPlugins.plugins['file-explorer'].enabled
        ),
        fileExplorerCommands: feCmds,
        sources: results,
        synthetic: { before: synthBefore, after: synthAfter },
      };
    }
    if (action === 'inspect-folders') {
      const prefix = String(cmd.prefix || '');
      const domPaths = Array.from(document.querySelectorAll('.oz-folder-element[data-path]'))
        .map((el) => el.getAttribute('data-path') || '')
        .filter(Boolean);
      const filtered = prefix ? domPaths.filter((p) => p === prefix || p.startsWith(prefix + '/')) : domPaths;
      const checkTargets = Array.isArray(cmd.targets) ? cmd.targets : [
        resolveFolderById('wgw68p7akm', '900.maintenance/910.codey/911.test', this.app),
        resolveFolderById('8rhnifpzxq', '900.maintenance/910.codey/914.data', this.app),
        resolveFolderById('fncb0becba', '900.maintenance/910.codey/919.logs', this.app),
        resolveFolderById('5tewnjdbnu', '900.maintenance/930.agent/939.logs', this.app),
        resolveFolderById('llmwikilog', '900.maintenance/940.llm-wiki/949.logs', this.app),
      ];
      const domSet = new Set(domPaths);
      const targetPresence = {};
      for (const t of checkTargets) {
        targetPresence[t] = domSet.has(t);
      }
      return {
        ok: true,
        totalDomFolders: domPaths.length,
        filteredCount: filtered.length,
        filteredSample: filtered.slice(0, 80),
        targetPresence,
      };
    }
    if (action === 'open-file') {
      const relPath = (cmd.path || '').replace(/\\/g, '/').replace(/^\/+/, '');
      let f = this.app.vault.getAbstractFileByPath(relPath);
      if (!f && this.app.vault.adapter && typeof this.app.vault.adapter.reconcileInternalFile === 'function') {
        const allowSet = new Set();
        try {
          const parts = relPath.split('/');
          let cur = '';
          for (const part of parts) {
            cur = cur ? `${cur}/${part}` : part;
            allowSet.add(this.normalizeVaultPath(cur));
          }
          this._immediateAllowPaths = allowSet;
          cur = '';
          for (const part of parts) {
            cur = cur ? `${cur}/${part}` : part;
            if (typeof this.app.vault.adapter.reconcileFile === 'function') {
              await this.app.vault.adapter.reconcileFile(cur, cur);
            }
            await this.app.vault.adapter.reconcileInternalFile(cur);
          }
          f = this.app.vault.getAbstractFileByPath(relPath);
          if (!f && typeof this.app.vault.onLoadFile === 'function') {
            await this.app.vault.onLoadFile(relPath);
            f = this.app.vault.getAbstractFileByPath(relPath);
          }
        } catch (e) {} finally {
          this._immediateAllowPaths = null;
        }
      }
      if (!f) return { ok: false, error: `File not found in vault: ${relPath}` };
      let leaf = null;
      if (cmd.newLeaf === 'tab' || cmd.newLeaf === true) {
        leaf = this.app.workspace.getLeaf('tab');
      } else {
        const mdLeaves = this.app.workspace.getLeavesOfType('markdown');
        leaf = mdLeaves.find((l) => l.getRoot && l.getRoot() === this.app.workspace.rootSplit) || mdLeaves[0] || this.app.workspace.getLeaf('tab');
      }
      await leaf.openFile(f, { active: true, state: cmd.mode ? { mode: cmd.mode } : undefined });
      this.app.workspace.setActiveLeaf(leaf, { focus: true });
      if (cmd.folderPath) {
        await this.ensureFolderAndAncestorsExpanded(cmd.folderPath, true);
        const targetFolderEl = document.querySelector(`.oz-folder-element[data-path="${CSS.escape(cmd.folderPath)}"]`);
        if (targetFolderEl) targetFolderEl.scrollIntoView({ block: 'center', behavior: 'instant' });
      }
      await new Promise((r) => process.nextTick(r));
      return this.collectGhostUiTelemetry();
    }
    if (action === 'refresh-tree') {
      window.dispatchEvent(new CustomEvent('fta-refresh-view', { detail: { clearDiskCache: true } }));
      window.dispatchEvent(new CustomEvent('file-tree-alternative-refresh-view'));
      await new Promise((r) => process.nextTick(r));
      return this.collectGhostUiTelemetry();
    }
    if (action === 'dom-audit') {
      const modals = Array.from(document.querySelectorAll('.modal-container, .modal')).map((el) => (el.innerText || '').trim()).filter(Boolean);
      const notices = Array.from(document.querySelectorAll('.notice')).map((el) => (el.innerText || '').trim()).filter(Boolean);
      const enabled = Array.from((this.app.plugins && this.app.plugins.enabledPlugins) || []);
      const loadedMap = (this.app.plugins && this.app.plugins.plugins) || {};
      const missingPlugins = enabled.filter((id) => !loadedMap[id]);
      const viewEl = document.querySelector('.workspace-leaf.mod-active .view-content');
      const viewLines = ((viewEl && viewEl.innerText) || '').split(/\r?\n/).map((s) => s.trim()).filter(Boolean).slice(0, 35);
      let capturedPngSaved = false;
      if (cmd.pngPath) {
        try {
          const safePng = this._resolveSafePngOutputPath(cmd.pngPath);
          const fs = require('fs');
          const electron = require('electron');
          const remote = electron.remote || (() => { try { return require('@electron/remote'); } catch (_) { return null; } })();
          const win = (remote && remote.getCurrentWindow && remote.getCurrentWindow()) || null;
          if (safePng && win && win.webContents && typeof win.webContents.capturePage === 'function') {
            const img = await win.webContents.capturePage();
            const pngBuf = img.toPNG();
            if (pngBuf && pngBuf.length > 0) {
              fs.writeFileSync(safePng, pngBuf);
              capturedPngSaved = true;
            }
          }
        } catch (e) {}
      }
      return {
        ok: true,
        modals,
        notices,
        floatingTocLoaded: Boolean(loadedMap['floating-toc']),
        tasknotesLoaded: Boolean(loadedMap['tasknotes']),
        enabledPluginCount: enabled.length,
        loadedPluginCount: Object.keys(loadedMap).length,
        missingPlugins,
        activeFile: this.app.workspace.getActiveFile()?.path || null,
        activeViewType: this.getActiveViewType(),
        viewLinesSample: viewLines,
        capturedPngSaved,
      };
    }
    if (action === 'wiki-chat-graph-test') {
      const chatPlugin = this.app.plugins && this.app.plugins.plugins && this.app.plugins.plugins['llm-wiki-chat'];
      const _ps = this.app.plugins && this.app.plugins.plugins;
      const mfPlugin = _ps && (_ps['space-engine'] || _ps['vault-ui-core'] || _ps['graph-tag-selector'] || _ps['maintenance-filter']);
      if (!chatPlugin) return { ok: false, error: 'llm-wiki-chat plugin not loaded' };
      await chatPlugin.activateView(true);
      const chatLeaf = (this.app.workspace.getLeavesOfType('llm-wiki-readonly-chat') || [])[0];
      const chatView = chatLeaf && chatLeaf.view;
      if (!chatView) return { ok: false, error: 'llm-wiki-readonly-chat view not mounted' };
      if (cmd.resetScope && mfPlugin && typeof mfPlugin.resetGraphAiScope === 'function') {
        mfPlugin.resetGraphAiScope();
      }
      if (typeof cmd.prompt === 'string' && cmd.prompt.trim()) {
        if (chatView.inputArea) chatView.inputArea.value = cmd.prompt;
        await chatView.sendCurrentMessage();
      }
      const gLeaves = this.app.workspace.getLeavesOfType('graph') || [];
      const gView = gLeaves[0] && gLeaves[0].view;
      const gEngine = gView && (gView.dataEngine || gView.engine);
      const gRenderer = gView && gView.renderer;
      if (gEngine && gEngine.queue) {
        const tWait0 = performance.now();
        while (((gEngine.queue.runnable && gEngine.queue.runnable.isRunning && gEngine.queue.runnable.isRunning()) || (gEngine.queue.items && gEngine.queue.items.length > 0)) && (performance.now() - tWait0) < 12000) {
          await new Promise((r) => setTimeout(r, 30));
        }
      }
      const settleTotal = Number(cmd.settleMs || 4500);
      const tSettle0 = performance.now();
      while ((performance.now() - tSettle0) < settleTotal) {
        try {
          if (gRenderer && typeof gRenderer.renderCallback === 'function') {
            gRenderer.renderCallback(performance.now());
          }
        } catch (e) {}
        await new Promise((r) => setTimeout(r, 32));
      }
      let windowPngSaved = false;
      if (cmd.windowPngPath) {
        try {
          const safeWinPng = this._resolveSafePngOutputPath(cmd.windowPngPath);
          const fs = require('fs');
          const electron = require('electron');
          const win = (electron.remote && electron.remote.getCurrentWindow && electron.remote.getCurrentWindow()) || null;
          if (safeWinPng && win && win.webContents && typeof win.webContents.capturePage === 'function') {
            const img = await win.webContents.capturePage();
            const pngBuf = img.toPNG();
            if (pngBuf && pngBuf.length > 0) {
              fs.writeFileSync(safeWinPng, pngBuf);
              windowPngSaved = true;
            }
          }
        } catch (e) {}
      }
      const gNodes = (gRenderer && gRenderer.nodes) || [];
      const gLinks = (gRenderer && gRenderer.links) || [];
      const gTagIds = gNodes.filter((n) => n && n.type === 'tag').map((n) => n.id);
      const lastMsg = (chatPlugin.chatHistory && chatPlugin.chatHistory.length > 0)
        ? chatPlugin.chatHistory[chatPlugin.chatHistory.length - 1]
        : null;
      return {
        ok: true,
        windowPngSaved,
        graphNodesCount: gNodes.length,
        graphTagNodesCount: gTagIds.length,
        sampleTagIds: gTagIds.slice(0, 20),
        graphLinksCount: gLinks.length,
        lastChatMessage: lastMsg,
        mfTelemetry: (mfPlugin && typeof mfPlugin.getGraphTagSelectorTelemetry === 'function') ? mfPlugin.getGraphTagSelectorTelemetry() : null,
      };
    }
    if (action === 'graph-audit') {
      const electron = (() => { try { return require('electron'); } catch (e) { return null; } })();
      const win = (electron && electron.remote && electron.remote.getCurrentWindow && electron.remote.getCurrentWindow()) || null;
      let bgThrottleDisabled = false;
      if (win && win.webContents && typeof win.webContents.setBackgroundThrottling === 'function') {
        try { win.webContents.setBackgroundThrottling(false); bgThrottleDisabled = true; } catch (e) {}
      }
      try {
      if (cmd.syncRawNotesMetadata) {
        try {
          const fs = require('fs');
          const pathMod = require('path');
          const basePath = (this.app.vault.adapter && this.app.vault.adapter.basePath) || '';
          const mdFiles = (this.app.vault.getMarkdownFiles() || []).filter(
            (f) => f && f.path && /\/941\.raw\//i.test(f.path) && f.path.endsWith('.note.md')
          );
          const batchSize = 250;
          for (let b = 0; b < mdFiles.length; b += batchSize) {
            const slice = mdFiles.slice(b, b + batchSize);
            await Promise.all(slice.map(async (f) => {
              try {
                const st = fs.statSync(pathMod.join(basePath, f.path));
                if (f.stat) {
                  f.stat.mtime = Math.floor(st.mtimeMs);
                  f.stat.size = st.size;
                }
                if (typeof this.app.metadataCache.computeFileMetadataAsync === 'function') {
                  await this.app.metadataCache.computeFileMetadataAsync(f);
                }
              } catch (e) {}
            }));
          }
          const lrq = this.app.metadataCache && this.app.metadataCache.linkResolverQueue;
          const tLink0 = performance.now();
          while (lrq && ((lrq.runnable && lrq.runnable.isRunning && lrq.runnable.isRunning()) || (lrq.items && lrq.items.length > 0)) && (performance.now() - tLink0) < 12000) {
            await new Promise((r) => setTimeout(r, 40));
          }
        } catch (e) {}
      }
      if (cmd.hydrateRawNoteLinks) {
        try {
          const fs = require('fs');
          const pathMod = require('path');
          const basePath = (this.app.vault.adapter && this.app.vault.adapter.basePath) || '';
          const mc0 = this.app.metadataCache || {};
          const rl0 = mc0.resolvedLinks || {};
          const lookup = mc0.fileIdLookup;
          if (lookup && typeof lookup.get === 'function') {
            const mdFiles = (this.app.vault.getMarkdownFiles() || []).filter(
              (f) => f && f.path && /\/941\.raw\//i.test(f.path) && f.path.endsWith('.note.md')
            );
            const itemRe = /^\s*-\s*["']?([A-Za-z0-9_-]{6,32})["']?/;
            for (let i = 0; i < mdFiles.length; i++) {
              const f = mdFiles[i];
              try {
                const fd = fs.openSync(pathMod.join(basePath, f.path), 'r');
                const buf = Buffer.alloc(6144);
                const bytesRead = fs.readSync(fd, buf, 0, 6144, 0);
                fs.closeSync(fd);
                const head = buf.subarray(0, bytesRead).toString('utf8');
                if (!head.startsWith('---\n') && !head.startsWith('---\r\n')) continue;
                const endIdx = head.indexOf('\n---', 3);
                if (endIdx < 0) continue;
                const fmLines = head.slice(4, endIdx).split(/\r?\n/);
                let inOut = false;
                const srcMap = {};
                rl0[f.path] = srcMap;
                for (let k = 0; k < fmLines.length; k++) {
                  const ln = fmLines[k];
                  if (ln.startsWith('ids_outlink:')) {
                    inOut = true;
                    continue;
                  }
                  if (inOut) {
                    const m = itemRe.exec(ln);
                    if (m) {
                      const tf = lookup.get(m[1].toLowerCase());
                      if (tf && tf.path && tf.path !== f.path) {
                        srcMap[tf.path] = (srcMap[tf.path] || 0) + 1;
                      }
                      continue;
                    }
                    if (ln.trim() !== '') inOut = false;
                  }
                }
              } catch (e) {}
            }
          }
        } catch (e) {}
      }
      const mc = this.app.metadataCache || {};
      const rl = mc.resolvedLinks || {};
      const ul = mc.unresolvedLinks || {};
      let resolvedEdgesTotal = 0;
      let unresolvedEdgesTotal = 0;
      const unresolvedSample = [];
      for (const src of Object.keys(rl)) {
        resolvedEdgesTotal += Object.keys(rl[src] || {}).length;
      }
      for (const src of Object.keys(ul)) {
        const targets = Object.keys(ul[src] || {});
        unresolvedEdgesTotal += targets.length;
        for (const t of targets) {
          if (unresolvedSample.length < 12 && !unresolvedSample.includes(t)) {
            unresolvedSample.push(t);
          }
        }
      }
      let bench = null;
      if (cmd.benchmark) {
        let diskOpts = null;
        try {
          const fs = require('fs');
          const pathMod = require('path');
          const basePath = (this.app.vault.adapter && this.app.vault.adapter.basePath) || '';
          const rawGj = fs.readFileSync(pathMod.join(basePath, '.obsidian', 'graph.json'), 'utf8');
          diskOpts = JSON.parse(rawGj);
          if (typeof cmd.searchOverride === 'string') {
            diskOpts.search = cmd.searchOverride;
          }
          if (typeof cmd.showTagsOverride === 'boolean') {
            diskOpts.showTags = cmd.showTagsOverride;
          }
          const gPlugin = this.app.internalPlugins && this.app.internalPlugins.getPluginById && this.app.internalPlugins.getPluginById('graph');
          if (gPlugin && gPlugin.instance) {
            if (gPlugin.instance.options && typeof gPlugin.instance.options === 'object') {
              Object.assign(gPlugin.instance.options, diskOpts);
            } else if (typeof gPlugin.instance.loadOptions === 'function') {
              await gPlugin.instance.loadOptions();
            }
          }
        } catch (e) {}
        const prevLeaf = this.getActiveLeafSafe();
        const t0 = performance.now();
        const leaf = this.app.workspace.getLeaf('tab');
        await leaf.setViewState({ type: 'graph', active: true, state: diskOpts ? { options: diskOpts } : {} });
        const openViewMs = Math.round((performance.now() - t0) * 10) / 10;
        const view = leaf.view;
        const engine = view && (view.dataEngine || view.engine);
        if (engine && diskOpts && typeof engine.setOptions === 'function') {
          try { engine.setOptions(diskOpts); } catch (e) {}
        }
        if (engine && typeof cmd.searchOverride === 'string' && engine.filterOptions && engine.filterOptions.search) {
          engine.filterOptions.search.setValue(cmd.searchOverride);
          if (typeof engine.render === 'function') engine.render();
        }
        const maxWaitMs = Number(cmd.maxWaitMs || 8000);
        const startWait = performance.now();
        const isQueueActive = () => Boolean(
          engine && engine.queue && (
            (engine.queue.runnable && typeof engine.queue.runnable.isRunning === 'function' && engine.queue.runnable.isRunning())
            || (engine.queue.items && engine.queue.items.length > 0)
          )
        );
        while (isQueueActive() && (performance.now() - startWait) < maxWaitMs) {
          await new Promise((r) => setTimeout(r, 25));
        }
        const searchQueueMs = Math.round((performance.now() - t0) * 10) / 10;
        const renderer = view && view.renderer;
        const settleTotal = Number(cmd.settleMs || 600);
        const settleStart = performance.now();
        while ((performance.now() - settleStart) < settleTotal) {
          try {
            if (renderer && typeof renderer.renderCallback === 'function') {
              renderer.renderCallback(performance.now());
            }
          } catch (e) {}
          await new Promise((r) => setTimeout(r, 32));
        }
        const totalReadyMs = Math.round((performance.now() - t0) * 10) / 10;
        const nodes = (renderer && renderer.nodes) || [];
        const links = (renderer && renderer.links) || [];
        let renderedNodes = 0;
        let textObjectsAllocated = 0;
        let arrowObjectsAllocated = 0;
        for (let i = 0; i < nodes.length; i++) {
          if (nodes[i].rendered) renderedNodes++;
          if (nodes[i].text) textObjectsAllocated++;
        }
        for (let i = 0; i < links.length; i++) {
          if (links[i].arrow) arrowObjectsAllocated++;
        }
        let canvasPngSaved = false;
        let nonZeroCoordsCount = 0;
        let tagNodesCount = 0;
        const sampleTagIds = [];
        const distinctColorSet = new Set();
        for (let i = 0; i < nodes.length; i++) {
          if (nodes[i].type === 'tag') {
            tagNodesCount++;
            if (sampleTagIds.length < 25) sampleTagIds.push(nodes[i].id);
          }
          if (Number.isFinite(nodes[i].x) && Number.isFinite(nodes[i].y) && (Math.abs(nodes[i].x) > 0.01 || Math.abs(nodes[i].y) > 0.01)) {
            nonZeroCoordsCount++;
          }
          try {
            const fc = typeof nodes[i].getFillColor === 'function' ? nodes[i].getFillColor() : null;
            if (fc && typeof fc.rgb === 'number') distinctColorSet.add(fc.rgb);
          } catch (e) {}
        }
        if (cmd.canvasPngPath && nodes.length > 0) {
          try {
            const fs = require('fs');
            const W = 1920, H = 1200, PAD = 72;
            const cvs = document.createElement('canvas');
            cvs.width = W;
            cvs.height = H;
            const ctx = cvs.getContext('2d');
            ctx.fillStyle = '#1e1e1e';
            ctx.fillRect(0, 0, W, H);
            const xs = [], ys = [];
            for (let i = 0; i < nodes.length; i++) {
              if (Number.isFinite(nodes[i].x) && Number.isFinite(nodes[i].y)) {
                xs.push(nodes[i].x);
                ys.push(nodes[i].y);
              }
            }
            xs.sort((a, b) => a - b);
            ys.sort((a, b) => a - b);
            const pLo = Math.floor(xs.length * 0.005);
            const pHi = Math.min(xs.length - 1, Math.ceil(xs.length * 0.995));
            const minX = xs[pLo] ?? -100, maxX = xs[pHi] ?? 100;
            const minY = ys[pLo] ?? -100, maxY = ys[pHi] ?? 100;
            const spanX = Math.max(1, maxX - minX);
            const spanY = Math.max(1, maxY - minY);
            const scale = Math.min((W - PAD * 2) / spanX, (H - PAD * 2) / spanY);
            const cx = (minX + maxX) / 2, cy = (minY + maxY) / 2;
            const toX = (x) => W / 2 + (x - cx) * scale;
            const toY = (y) => H / 2 + (y - cy) * scale;
            ctx.strokeStyle = 'rgba(175, 185, 205, 0.20)';
            ctx.lineWidth = 0.85;
            ctx.beginPath();
            for (let i = 0; i < links.length; i++) {
              const s = links[i].source, t = links[i].target;
              if (s && t && Number.isFinite(s.x) && Number.isFinite(t.x)) {
                ctx.moveTo(toX(s.x), toY(s.y));
                ctx.lineTo(toX(t.x), toY(t.y));
              }
            }
            ctx.stroke();
            const tagDraws = [];
            for (let i = 0; i < nodes.length; i++) {
              const nd = nodes[i];
              if (!Number.isFinite(nd.x) || !Number.isFinite(nd.y)) continue;
              let rgbInt = 0x8899aa;
              try {
                if (typeof nd.getFillColor === 'function') {
                  const fc = nd.getFillColor();
                  if (fc && typeof fc.rgb === 'number') rgbInt = fc.rgb;
                  else if (typeof fc === 'number') rgbInt = fc;
                } else if (nd.color && typeof nd.color.rgb === 'number') {
                  rgbInt = nd.color.rgb;
                }
              } catch (e) {}
              const hex = '#' + (rgbInt & 0xffffff).toString(16).padStart(6, '0');
              const deg = (nd.forward ? Object.keys(nd.forward).length : 0) + (nd.reverse ? Object.keys(nd.reverse).length : 0);
              if (nd.type === 'tag') {
                tagDraws.push({ nd, hex, deg });
                continue;
              }
              const rad = Math.min(6.2, 2.5 + Math.sqrt(deg) * 0.65);
              ctx.fillStyle = hex;
              ctx.beginPath();
              ctx.arc(toX(nd.x), toY(nd.y), rad, 0, Math.PI * 2);
              ctx.fill();
            }
            for (let i = 0; i < tagDraws.length; i++) {
              const { nd, hex, deg } = tagDraws[i];
              const tx = toX(nd.x), ty = toY(nd.y);
              const sizeRatio = (typeof nd.getSize === 'function') ? (nd.getSize() / 8.0) : 3.2;
              const rad = Math.min(20.0, Math.max(8.5, 2.8 * sizeRatio));
              ctx.save();
              ctx.fillStyle = hex;
              ctx.globalAlpha = 0.24;
              ctx.beginPath();
              ctx.arc(tx, ty, rad * 1.38, 0, Math.PI * 2);
              ctx.fill();
              ctx.globalAlpha = 1.0;
              ctx.strokeStyle = 'rgba(255, 255, 255, 0.94)';
              ctx.lineWidth = Math.max(1.8, rad * 0.18);
              ctx.fillStyle = hex;
              ctx.beginPath();
              ctx.arc(tx, ty, rad, 0, Math.PI * 2);
              ctx.fill();
              ctx.stroke();
              if ((tagDraws.length <= 35 || (renderer && renderer.__agyAlwaysShowTagLabels)) && nd.id) {
                ctx.font = 'bold 13px "Malgun Gothic", sans-serif';
                const lbl = String(nd.id);
                const tw = ctx.measureText(lbl).width;
                ctx.fillStyle = 'rgba(20, 22, 28, 0.86)';
                ctx.fillRect(tx + rad + 4, ty - 9, tw + 8, 18);
                ctx.fillStyle = hex;
                ctx.fillText(lbl, tx + rad + 8, ty + 4);
              }
              ctx.restore();
            }
            const dataUrl = cvs.toDataURL('image/png');
            const b64 = dataUrl.replace(/^data:image\/png;base64,/, '');
            const safeCanvasPng = this._resolveSafePngOutputPath(cmd.canvasPngPath);
            if (safeCanvasPng) {
              fs.writeFileSync(safeCanvasPng, Buffer.from(b64, 'base64'));
              canvasPngSaved = true;
            }
          } catch (e) {}
        }
        const colorGroupsDomCount = view && view.containerEl
          ? view.containerEl.querySelectorAll('.graph-color-group').length
          : 0;
        const tagSelectorDomPresent = Boolean(view && view.containerEl && view.containerEl.querySelector('.agy-graph-tag-selector'));
        const _ps = this.app.plugins && this.app.plugins.plugins;
      const mfPlugin = _ps && (_ps['space-engine'] || _ps['vault-ui-core'] || _ps['graph-tag-selector'] || _ps['maintenance-filter']);
        const tagSelectorTelemetry = (mfPlugin && typeof mfPlugin.getGraphTagSelectorTelemetry === 'function')
          ? mfPlugin.getGraphTagSelectorTelemetry()
          : null;
        bench = {
          openViewMs,
          searchQueueMs,
          totalReadyMs,
          queueTimedOut: isQueueActive(),
          searchQueriesCount: engine && engine.searchQueries ? engine.searchQueries.length : 0,
          nodesCount: nodes.length,
          tagNodesCount,
          sampleTagIds,
          tagSelectorDomPresent,
          tagSelectorTelemetry,
          linksCount: links.length,
          nonZeroCoordsCount,
          distinctColorsCount: distinctColorSet.size,
          renderedNodes,
          textObjectsAllocated,
          arrowObjectsAllocated,
          hangerChildrenCount: renderer && renderer.hanger && renderer.hanger.children ? renderer.hanger.children.length : 0,
          colorGroupsDomCount,
          canvasPngSaved,
          searchFilter: engine && engine.filterOptions && engine.filterOptions.search ? engine.filterOptions.search.getValue() : '',
          options: engine ? engine.options : null,
        };
        if (!cmd.keepOpen) {
          try { await leaf.detach(); } catch (e) {}
          if (prevLeaf) {
            try { this.app.workspace.setActiveLeaf(prevLeaf, { focus: false }); } catch (e) {}
          }
        }
      } else if (cmd.inspectActive) {
        const gLeaves = this.app.workspace.getLeavesOfType('graph');
        const leaf = gLeaves[0] || null;
        if (leaf && leaf.view) {
          const view = leaf.view;
          const engine = view.dataEngine || view.engine;
          const renderer = view.renderer;
          const nodes = (renderer && renderer.nodes) || [];
          const links = (renderer && renderer.links) || [];
          let renderedNodes = 0;
          let textObjectsAllocated = 0;
          let arrowObjectsAllocated = 0;
          for (let i = 0; i < nodes.length; i++) {
            if (nodes[i].rendered) renderedNodes++;
            if (nodes[i].text) textObjectsAllocated++;
          }
          for (let i = 0; i < links.length; i++) {
            if (links[i].arrow) arrowObjectsAllocated++;
          }
          const _ps = this.app.plugins && this.app.plugins.plugins;
      const mfPlugin = _ps && (_ps['space-engine'] || _ps['vault-ui-core'] || _ps['graph-tag-selector'] || _ps['maintenance-filter']);
          const tagSelectorTelemetry = (mfPlugin && typeof mfPlugin.getGraphTagSelectorTelemetry === 'function')
            ? mfPlugin.getGraphTagSelectorTelemetry()
            : null;
          bench = {
            nodesCount: nodes.length,
            linksCount: links.length,
            renderedNodes,
            textObjectsAllocated,
            arrowObjectsAllocated,
            hangerChildrenCount: renderer && renderer.hanger && renderer.hanger.children ? renderer.hanger.children.length : 0,
            colorGroupsDomCount: view.containerEl ? view.containerEl.querySelectorAll('.graph-color-group').length : 0,
            searchFilter: engine && engine.filterOptions && engine.filterOptions.search ? engine.filterOptions.search.getValue() : '',
            options: engine ? engine.options : null,
            tagSelectorTelemetry,
          };
        }
      }
      if (cmd.closeGraphLeaves) {
        for (const gl of this.app.workspace.getLeavesOfType('graph')) {
          try { await gl.detach(); } catch (e) {}
        }
      }
      return {
        ok: true,
        fileIdLookupSize: mc.fileIdLookup ? mc.fileIdLookup.size : 0,
        resolvedSourceFiles: Object.keys(rl).length,
        resolvedEdgesTotal,
        unresolvedEdgesTotal,
        unresolvedSample,
        bench,
      };
      } finally {
        if (bgThrottleDisabled && win && win.webContents && typeof win.webContents.setBackgroundThrottling === 'function') {
          try { win.webContents.setBackgroundThrottling(true); } catch (_) {}
        }
      }
    }
    if (action === 'heal-live-indexing-and-pdf') {
      return await this.healLiveIndexingAndPdf(cmd);
    }
    return { ok: false, error: `Unknown ghost action: ${action}` };
  }

  applyLiveMetadataCacheFastPath() {
    try {
      const mc = this.app && this.app.metadataCache;
      if (!mc) return false;
      const lrq = mc.linkResolverQueue;
      if (lrq && typeof lrq === 'object') {
        if (!this._origLrqConfig) {
          this._origLrqConfig = {
            batchSize: lrq.batchSize,
            duration: lrq.duration,
            maxDelay: lrq.maxDelay,
            options: lrq.options && typeof lrq.options === 'object'
              ? {
                batchSize: lrq.options.batchSize,
                duration: lrq.options.duration,
                maxDelay: lrq.options.maxDelay,
              }
              : null,
          };
        }
        lrq.batchSize = 250;
        lrq.duration = 12;
        lrq.maxDelay = 16;
        if (lrq.options && typeof lrq.options === 'object') {
          lrq.options.batchSize = 250;
          lrq.options.duration = 12;
          lrq.options.maxDelay = 16;
        }
      }
      if (typeof mc._syncFileId === 'function' && mc.fileIdLookup && mc.pathFileId) {
        if (!this._origSyncFileIdState) {
          this._origSyncFileIdState = {
            hadOwn: Object.prototype.hasOwnProperty.call(mc, '_syncFileId'),
            origFn: mc._syncFileId,
          };
        }
        if (!mc._dirtyFileIds) mc._dirtyFileIds = new Set();
        mc._syncFileId = function(e, i) {
          if (!e || e.deleted) return;
          const r = i && i.frontmatter && i.frontmatter.file_id;
          const n = (typeof r === 'string' || typeof r === 'number') ? String(r).trim().toLowerCase() : '';
          const a = this.pathFileId.get(e.path);
          if (a && a !== n) {
            if (this.fileIdLookup.get(a) === e) this.fileIdLookup.delete(a);
            this.pathFileId.delete(e.path);
          }
          if (!n) return;
          this.pathFileId.set(e.path, n);
          const s = this.fileIdLookup.get(n);
          const rankFn = typeof this._fidRank === 'function' ? this._fidRank.bind(this) : (() => 1);
          if (!s || s.deleted || s === e || rankFn(e.path) < rankFn(s.path)) {
            this.fileIdLookup.set(n, e);
            if (s !== e && this.initialized && this._dirtyFileIds) {
              this._dirtyFileIds.add(n);
            }
          }
        };
      }
      return true;
    } catch (e) {
      return false;
    }
  }

  restoreLiveMetadataCacheFastPath() {
    try {
      const mc = this.app && this.app.metadataCache;
      if (mc) {
        const lrq = mc.linkResolverQueue;
        if (lrq && typeof lrq === 'object' && this._origLrqConfig) {
          lrq.batchSize = this._origLrqConfig.batchSize;
          lrq.duration = this._origLrqConfig.duration;
          lrq.maxDelay = this._origLrqConfig.maxDelay;
          if (lrq.options && typeof lrq.options === 'object' && this._origLrqConfig.options) {
            lrq.options.batchSize = this._origLrqConfig.options.batchSize;
            lrq.options.duration = this._origLrqConfig.options.duration;
            lrq.options.maxDelay = this._origLrqConfig.options.maxDelay;
          }
        }
        if (this._origSyncFileIdState) {
          if (this._origSyncFileIdState.hadOwn) {
            mc._syncFileId = this._origSyncFileIdState.origFn;
          } else {
            delete mc._syncFileId;
          }
        }
      }
    } catch (_) {}
    this._origLrqConfig = null;
    this._origSyncFileIdState = null;
  }

  async healLiveIndexingAndPdf(cmd = {}) {
    this.applyLiveMetadataCacheFastPath();
    const mc = this.app && this.app.metadataCache;
    const reloaded = [];
    const pluginIds = Array.isArray(cmd.pluginIds)
      ? cmd.pluginIds
      : ['various-complements', 'rpg-manager', 'vault-freedraw-pdf', 'freedraw-pdf'];
    for (const pid of pluginIds) {
      try {
        if (this.app.plugins && this.app.plugins.enabledPlugins && this.app.plugins.enabledPlugins.has(pid)) {
          await this.app.plugins.disablePlugin(pid);
          await new Promise((r) => setTimeout(r, 40));
          await this.app.plugins.enablePlugin(pid);
          reloaded.push(pid);
        }
      } catch (e) {}
    }
    const lrq = mc && mc.linkResolverQueue;
    if (lrq && lrq.items && lrq.items.length > 0 && typeof mc.resolveLinks === 'function') {
      const items = lrq.items.splice(0, lrq.items.length);
      for (let i = 0; i < items.length; i++) {
        try {
          mc.resolveLinks(items[i]);
        } catch (e) {}
      }
    }
    if (mc && mc._dirtyFileIds && mc._dirtyFileIds.size > 0 && typeof mc.updateRelatedLinks === 'function') {
      try {
        const batch = Array.from(mc._dirtyFileIds);
        mc._dirtyFileIds.clear();
        mc.updateRelatedLinks(batch);
      } catch (e) {}
    }
    if (mc && mc.inProgressTaskCount > 0 && (!lrq || !lrq.items || lrq.items.length === 0)) {
      mc.inProgressTaskCount = 0;
      try { mc.trigger('finished'); } catch (e) {}
      try { mc.trigger('resolved'); } catch (e) {}
    }
    let dismissedNotices = 0;
    for (const el of Array.from(document.querySelectorAll('.notice'))) {
      const txt = (el.innerText || '').trim();
      if (txt.includes('인덱싱') || txt.toLowerCase().includes('indexing') || txt.includes('could not attach safely')) {
        try {
          el.remove();
          dismissedNotices++;
        } catch (e) {}
      }
    }
    if (cmd.activatePdfPath) {
      for (const leaf of this.app.workspace.getLeavesOfType('pdf')) {
        const fp = leaf && leaf.view && leaf.view.file && leaf.view.file.path;
        if (fp === cmd.activatePdfPath) {
          try {
            await this.app.workspace.revealLeaf(leaf);
            this.app.workspace.setActiveLeaf(leaf, { focus: true });
          } catch (e) {}
        } else if (cmd.closeExtraPdfPath && fp === cmd.closeExtraPdfPath) {
          try {
            await leaf.detach();
          } catch (e) {}
        }
      }
      await new Promise((r) => setTimeout(r, 150));
    }
    const fd =
      this.app.plugins &&
      this.app.plugins.plugins &&
      (this.app.plugins.plugins['vault-freedraw-pdf'] || this.app.plugins.plugins['freedraw-pdf']);
    let freedrawSessionsCount = 0;
    const toolbarRects = [];
    if (fd && typeof fd.syncSessions === 'function') {
      try {
        await fd.syncSessions();
        if (fd.sessions && typeof fd.sessions.values === 'function') {
          for (const s of fd.sessions.values()) {
            freedrawSessionsCount++;
            try {
              s.ensureUi();
              s.mountUi();
              s.syncPages();
              if (typeof s.forceRedrawAllAnnotations === 'function') s.forceRedrawAllAnnotations();
              s.refreshToolbar();
              if (s.toolbarEl) {
                const r = s.toolbarEl.getBoundingClientRect();
                const surfacesInfo = [];
                if (s.pageSurfaces && typeof s.pageSurfaces.entries === 'function') {
                  for (const [pg, surf] of s.pageSurfaces.entries()) {
                    const cr = surf.overlayEl ? surf.overlayEl.getBoundingClientRect() : { width: 0, height: 0 };
                    surfacesInfo.push({ pg, w: Math.round(cr.width), h: Math.round(cr.height), vis: surf.overlayEl ? surf.overlayEl.style.visibility : null });
                  }
                }
                toolbarRects.push({
                  file: s.file ? s.file.path : null,
                  strokesCount: (s.annotationDocument && Array.isArray(s.annotationDocument.strokes)) ? s.annotationDocument.strokes.length : 0,
                  pageSurfacesCount: s.pageSurfaces ? s.pageSurfaces.size : 0,
                  surfacesInfo,
                  w: Math.round(r.width),
                  h: Math.round(r.height),
                  text: (s.toolbarEl.innerText || '').replace(/\s+/g, ' ').trim(),
                });
              }
            } catch (e) {}
          }
        }
      } catch (e) {}
    }
    return {
      ok: true,
      reloaded,
      dismissedNotices,
      inProgressTaskCount: mc ? mc.inProgressTaskCount : null,
      resolvedSourceFiles: mc && mc.resolvedLinks ? Object.keys(mc.resolvedLinks).length : 0,
      freedrawSessionsCount,
      toolbarRects,
    };
  }

  normalizeVaultPath(rawPath) {
    if (!rawPath || typeof rawPath !== 'string') return '';
    let p = rawPath.replace(/\\/g, '/');
    try {
      const basePath = (this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath || '').replace(/\\/g, '/');
      if (basePath && p.startsWith(basePath)) {
        p = p.substring(basePath.length);
      }
    } catch (e) {}
    return p.replace(/^\/+/, '');
  }

  isPathOpenInWorkspace(normPath) {
    if (!normPath) return false;
    try {
      const active = this.app && this.app.workspace && this.app.workspace.getActiveFile && this.app.workspace.getActiveFile();
      if (active && active.path && this.normalizeVaultPath(active.path) === normPath) return true;
      const leaves = (this.app && this.app.workspace && this.app.workspace.getLeavesOfType && this.app.workspace.getLeavesOfType('markdown')) || [];
      for (let i = 0; i < leaves.length; i++) {
        const f = leaves[i] && leaves[i].view && leaves[i].view.file;
        if (f && f.path && this.normalizeVaultPath(f.path) === normPath) return true;
      }
    } catch (e) {}
    return false;
  }

  shouldFirewallDropEvent(rawPath, eventType = '') {
    return this.isFirewallIgnoredPath(rawPath, eventType);
  }

  isFirewallIgnoredPath(rawPath, eventType = '') {
    if (!rawPath || typeof rawPath !== 'string') return false;
    const p = this.normalizeVaultPath(rawPath);
    if (!p) return false;
    const lower = p.toLowerCase();
    const isFolderEvt = Boolean(eventType && String(eventType).toLowerCase().startsWith('folder'));

    // 1. Fast O(1) FIREWALL_PREFIXES checks BEFORE folder or .md/.base passthrough
    let matchedRule = false;
    for (let i = 0; i < FIREWALL_PREFIXES.length; i++) {
      const prefix = FIREWALL_PREFIXES[i];
      const prefixBare = prefix.endsWith('/') ? prefix.slice(0, -1) : prefix;
      if (lower.startsWith(prefix) || lower === prefixBare) {
        matchedRule = true;
        break;
      }
    }

    // 2. Embedded machine directory checks
    if (
      !matchedRule &&
      (
        p === '.git' ||
        p === '.smart-env' ||
        p === 'node_modules' ||
        p === '.node_modules' ||
        p.includes('/.git/') ||
        p.endsWith('/.git') ||
        p.includes('/node_modules/') ||
        p.endsWith('/node_modules') ||
        p.includes('/.smart-env/') ||
        p.endsWith('/.smart-env') ||
        p.includes('/.rss-dashboard-data/') ||
        p.includes('__pycache__')
      )
    ) {
      matchedRule = true;
    }

    if (matchedRule) {
      if (isFolderEvt) return true;
      // Active workspace leaf guard: only check workspace leaves if a markdown file inside an ignored prefix is open
      if (lower.endsWith('.md') && this.isPathOpenInWorkspace(p)) return false;
      return true;
    }

    // Never block folder creation/removal/rename or markdown/base files for legitimate vault folders
    // (941.raw/, 920.prompt/ skills, 932.tasks/, 000..500 stay 100% live)
    if (isFolderEvt) {
      return false;
    }
    if (lower.endsWith('.md') || lower.endsWith('.base')) {
      return false;
    }

    // 3. High-churn binary/log/SQLite-WAL/JSONL file extension checks (only on actual file leaf, never folder segment)
    const slashIdx = lower.lastIndexOf('/');
    const baseName = slashIdx >= 0 ? lower.substring(slashIdx + 1) : lower;
    if (!/^\d{3}-\d{3}\./.test(baseName)) {
      if (/\.tmp\.\d+$/.test(baseName)) return true;
      for (let i = 0; i < FIREWALL_EXTENSIONS.length; i++) {
        const ext = FIREWALL_EXTENSIONS[i];
        if (baseName.endsWith(ext)) {
          return true;
        }
      }
    }

    return false;
  }

  getIsolationStats() {
    const s = this._isolationStats || {
      droppedFirewallCount: 0,
      coalescedDuplicatesCount: 0,
      governorDrainedCount: 0,
      immediatePassthroughCount: 0,
    };
    const pendingQueueSize =
      (this._adapterGov && this._adapterGov.queue ? this._adapterGov.queue.size : 0) +
      (this._vaultGov && this._vaultGov.queue ? this._vaultGov.queue.size : 0);
    return {
      droppedFirewallCount: s.droppedFirewallCount,
      coalescedDuplicatesCount: s.coalescedDuplicatesCount,
      governorDrainedCount: s.governorDrainedCount,
      immediatePassthroughCount: s.immediatePassthroughCount,
      pendingQueueSize,
      frameBudgetMs: 4.0,
      maxEventsPerFrame: 8,
      burstWindowMs: 120,
      burstThreshold: 3,
    };
  }

  _markAdapterReleased(normPath) {
    if (!normPath) return;
    if (!this._adapterReleasedPaths) this._adapterReleasedPaths = new Map();
    const now = Date.now();
    this._adapterReleasedPaths.set(normPath, now);
    if (this._adapterReleasedPaths.size > 256) {
      const cutoff = now - 600;
      for (const [k, t] of this._adapterReleasedPaths) {
        if (t < cutoff) this._adapterReleasedPaths.delete(k);
      }
    }
  }

  _consumeAdapterReleased(normPath) {
    if (!normPath || !this._adapterReleasedPaths) return false;
    const ts = this._adapterReleasedPaths.get(normPath);
    if (ts !== undefined && (Date.now() - ts) < 600) {
      this._adapterReleasedPaths.delete(normPath);
      return true;
    }
    return false;
  }

  installVaultIoFirewallAndGovernor() {
    if (this._firewallInstalled) return;
    this._firewallInstalled = true;
    this._adapterReleasedPaths = new Map();
    if (!this._isolationStats) {
      this._isolationStats = {
        droppedFirewallCount: 0,
        coalescedDuplicatesCount: 0,
        governorDrainedCount: 0,
        immediatePassthroughCount: 0,
      };
    }

    const nowMsFn = (typeof performance !== 'undefined' && typeof performance.now === 'function')
      ? () => performance.now()
      : () => Date.now();

    const self = this;
    const createGovernorTarget = (target, propName, isAdapterTarget) => {
      if (!target) return null;
      const orig = target[propName];
      if (typeof orig !== 'function') return null;

      const gov = {
        propName,
        orig,
        isAdapterTarget,
        queue: new Map(),
        recentTimestamps: [],
        drainScheduled: false,
        rafId: null,
        timerId: null,
        safetyTimerId: null,
      };

      const wrapped = function(...args) {
        // Fault-Isolation Bulkhead (try/catch): malformed notification never crashes Obsidian
        try {
          const type = args.length >= 2 && typeof args[0] === 'string' ? args[0] : 'modify';
          const pathArg = args.length >= 2 && typeof args[1] === 'string'
            ? args[1]
            : (typeof args[0] === 'string' ? args[0] : '');
          const kind = normalizeVaultChangeKind(type);
          const oldPathArg = (kind === 'rename' && typeof args[2] === 'string') ? args[2] : '';

          // 1. Adapter/Vault Watcher Firewall in O(1)
          if (self.settings && self.settings.enableVaultIoFirewall !== false) {
            const pathIgnored = self.shouldFirewallDropEvent(pathArg, type);
            const oldIgnored = oldPathArg ? self.shouldFirewallDropEvent(oldPathArg, type) : true;
            if ((pathIgnored && oldIgnored) || (pathIgnored && !oldPathArg)) {
              self._isolationStats.droppedFirewallCount += 1;
              return;
            }
          }

          const normPath = self.normalizeVaultPath(pathArg);
          const layoutNotReady = Boolean(self.app && self.app.workspace && self.app.workspace.layoutReady === false);
          const metaNotInit = Boolean(self.app && self.app.metadataCache && self.app.metadataCache.initialized === false);
          // CRITICAL: Structural events (file-created/folder-created/removed/renamed/raw) and
          // startup boot events MUST ALWAYS pass through immediately at 0ms so adapter.files
          // and vault.fileMap can NEVER split-brain or lose vault files during reload.
          const mustPassthroughNow = (
            !normPath ||
            kind !== 'modify' ||
            layoutNotReady ||
            metaNotInit ||
            (self.settings && self.settings.enableVaultIoGovernor === false) ||
            (self._immediateAllowPaths && self._immediateAllowPaths.has(normPath))
          );
          if (mustPassthroughNow) {
            if (isAdapterTarget && normPath) self._markAdapterReleased(normPath);
            self._isolationStats.immediatePassthroughCount += 1;
            return orig.apply(this, args);
          }

          // Avoid double-governing vault.onChange when adapter.onChange already governed this exact path
          if (!isAdapterTarget && self._origAdapterOnChange && self._consumeAdapterReleased(normPath)) {
            return orig.apply(this, args);
          }

          // 2. Burst Detector (120ms rolling window; <= 2 events with empty queue => 0ms immediate passthrough)
          const now = nowMsFn();
          const burstCutoff = now - 120;
          while (gov.recentTimestamps.length > 0 && gov.recentTimestamps[0] < burstCutoff) {
            gov.recentTimestamps.shift();
          }
          gov.recentTimestamps.push(now);
          if (gov.recentTimestamps.length > 4) {
            gov.recentTimestamps.shift();
          }

          if (gov.queue.size === 0 && gov.recentTimestamps.length <= 2) {
            if (isAdapterTarget) self._markAdapterReleased(normPath);
            self._isolationStats.immediatePassthroughCount += 1;
            return orig.apply(this, args);
          }

          // 3. Burst Coalescing Queue (ordered Map<key, entry>)
          const isFolderEvt = Boolean(type && String(type).toLowerCase().startsWith('folder'));
          const keyPrefix = isFolderEvt ? 'folder:' : 'file:';
          if (kind === 'rename' && oldPathArg) {
            const oldNorm = self.normalizeVaultPath(oldPathArg);
            if (oldNorm && oldNorm !== normPath) {
              const oldKey = keyPrefix + oldNorm;
              const prevOld = gov.queue.get(oldKey);
              if (prevOld && normalizeVaultChangeKind(prevOld.args[0]) === 'modify') {
                gov.queue.delete(oldKey);
                self._isolationStats.coalescedDuplicatesCount += 1;
              }
            }
          }

          const key = keyPrefix + normPath;
          if (gov.queue.has(key)) {
            const prev = gov.queue.get(key);
            const mergedArgs = coalesceEvent(prev.args, args);
            gov.queue.set(key, { args: mergedArgs, ctx: this, normPath });
            self._isolationStats.coalescedDuplicatesCount += 1;
          } else {
            gov.queue.set(key, { args, ctx: this, normPath });
          }

          self.scheduleGovernorDrain(gov);
        } catch (err) {
          console.warn('[safe-startup-mediator] Fault-Isolation Bulkhead caught error in ' + propName + ':', err);
        }
      };

      target[propName] = wrapped;
      return gov;
    };

    const adapter = this.app && this.app.vault && this.app.vault.adapter;
    if (adapter && typeof adapter.onChange === 'function') {
      this._adapterGov = createGovernorTarget(adapter, 'onChange', true);
      this._origAdapterOnChange = this._adapterGov ? this._adapterGov.orig : null;
    }
    const vault = this.app && this.app.vault;
    if (vault && typeof vault.onChange === 'function') {
      this._vaultGov = createGovernorTarget(vault, 'onChange', false);
      this._origVaultOnChange = this._vaultGov ? this._vaultGov.orig : null;
    }
  }

  scheduleGovernorDrain(gov) {
    const targetGov = gov || this._adapterGov || this._vaultGov;
    if (!targetGov || targetGov.drainScheduled || targetGov.queue.size === 0) return;
    targetGov.drainScheduled = true;

    const clearSchedulers = () => {
      if (targetGov.rafId !== null) {
        try {
          const cancelRaf = (typeof window !== 'undefined' && typeof window.cancelAnimationFrame === 'function')
            ? window.cancelAnimationFrame.bind(window)
            : (typeof cancelAnimationFrame === 'function' ? cancelAnimationFrame : null);
          if (cancelRaf) cancelRaf(targetGov.rafId);
        } catch (_) {}
        targetGov.rafId = null;
      }
      if (targetGov.timerId !== null) {
        clearTimeout(targetGov.timerId);
        targetGov.timerId = null;
      }
      if (targetGov.safetyTimerId !== null) {
        clearTimeout(targetGov.safetyTimerId);
        targetGov.safetyTimerId = null;
      }
    };

    const runDrain = () => {
      clearSchedulers();
      targetGov.drainScheduled = false;
      this.drainGovernorFrame(targetGov);
    };

    const isHidden = (typeof document !== 'undefined' && Boolean(document.hidden));
    const raf = (!isHidden && typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function')
      ? window.requestAnimationFrame.bind(window)
      : ((!isHidden && typeof requestAnimationFrame === 'function') ? requestAnimationFrame : null);

    if (raf) {
      targetGov.rafId = raf(runDrain);
      targetGov.safetyTimerId = setTimeout(runDrain, 48);
    } else {
      targetGov.timerId = setTimeout(runDrain, 16);
    }
  }

  drainGovernorFrame(gov) {
    if (!gov || gov.queue.size === 0) return;
    const nowFn = (typeof performance !== 'undefined' && typeof performance.now === 'function')
      ? () => performance.now()
      : () => Date.now();
    const frameStart = nowFn();
    const budgetMs = 4.0;
    const maxPerFrame = 8;
    let drainedThisFrame = 0;

    while (gov.queue.size > 0 && drainedThisFrame < maxPerFrame) {
      if (drainedThisFrame > 0 && (nowFn() - frameStart) >= budgetMs) {
        break;
      }
      const nextIter = gov.queue.entries().next();
      if (nextIter.done) break;
      const [key, item] = nextIter.value;
      gov.queue.delete(key);
      drainedThisFrame += 1;
      this._isolationStats.governorDrainedCount += 1;
      if (gov.isAdapterTarget && item.normPath) {
        this._markAdapterReleased(item.normPath);
      }
      try {
        gov.orig.apply(item.ctx, item.args);
      } catch (err) {
        console.warn('[safe-startup-mediator] Fault-Isolation Bulkhead caught error in governed ' + gov.propName + ':', err);
      }
    }

    if (gov.queue.size > 0) {
      this.scheduleGovernorDrain(gov);
    }
  }

  uninstallVaultIoFirewallAndGovernor() {
    const cancelGov = (gov) => {
      if (!gov) return;
      if (gov.rafId !== null) {
        try {
          const cancelRaf = (typeof window !== 'undefined' && typeof window.cancelAnimationFrame === 'function')
            ? window.cancelAnimationFrame.bind(window)
            : (typeof cancelAnimationFrame === 'function' ? cancelAnimationFrame : null);
          if (cancelRaf) cancelRaf(gov.rafId);
        } catch (_) {}
        gov.rafId = null;
      }
      if (gov.timerId !== null) {
        clearTimeout(gov.timerId);
        gov.timerId = null;
      }
      if (gov.safetyTimerId !== null) {
        clearTimeout(gov.safetyTimerId);
        gov.safetyTimerId = null;
      }
      gov.drainScheduled = false;
      // Lossless flush: drain 100% of pending real vault events before detaching (NEVER cap & drop!)
      while (gov.queue.size > 0) {
        const nextIter = gov.queue.entries().next();
        if (nextIter.done) break;
        const [k, item] = nextIter.value;
        gov.queue.delete(k);
        try { gov.orig.apply(item.ctx, item.args); } catch (_) {}
      }
      gov.queue.clear();
    };

    cancelGov(this._adapterGov);
    cancelGov(this._vaultGov);
    this._adapterGov = null;
    this._vaultGov = null;
    if (this._adapterReleasedPaths) {
      this._adapterReleasedPaths.clear();
    }
    const adapter = this.app && this.app.vault && this.app.vault.adapter;
    if (adapter && this._origAdapterOnChange) {
      adapter.onChange = this._origAdapterOnChange;
      this._origAdapterOnChange = null;
    }
    const vault = this.app && this.app.vault;
    if (vault && this._origVaultOnChange) {
      vault.onChange = this._origVaultOnChange;
      this._origVaultOnChange = null;
    }
    this._firewallInstalled = false;
  }

  async autoHealSplitBrainIfNeeded() {
    try {
      const vault = this.app && this.app.vault;
      const adapterFiles = vault && vault.adapter && vault.adapter.files;
      const fileMap = vault && vault.fileMap;
      if (!adapterFiles || !fileMap || typeof adapterFiles !== 'object' || typeof fileMap !== 'object') {
        return { ok: true, skipped: true, reason: 'no-adapter-or-filemap' };
      }
      const adapterCount = Object.keys(adapterFiles).length;
      const loadedCount = Object.keys(fileMap).length;
      if (adapterCount - loadedCount <= 50) {
        return { ok: true, skipped: true, adapterCount, loadedCount };
      }
      console.warn(`[safe-startup-mediator] Split-brain detected (adapter.files=${adapterCount}, vault.fileMap=${loadedCount}); auto-healing missing vault entries...`);
      return await this.resyncMissingAdapterFiles({ auto: true });
    } catch (err) {
      console.warn('[safe-startup-mediator] autoHealSplitBrainIfNeeded failed:', err);
      return { ok: false, error: String(err && err.stack || err) };
    }
  }

  async resyncMissingAdapterFiles(cmd = {}) {
    if (this._resyncInProgress) {
      return { ok: true, action: 'resync-missing-vault-files', skipped: true, reason: 'already-running' };
    }
    const vault = this.app && this.app.vault;
    const adapter = vault && vault.adapter;
    const adapterFiles = adapter && adapter.files;
    const fileMap = vault && vault.fileMap;
    const rawOnChange = this._origVaultOnChange || (vault && vault.onChange);
    if (!vault || !adapterFiles || !fileMap || typeof rawOnChange !== 'function') {
      return { ok: false, action: 'resync-missing-vault-files', error: 'vault/adapter.files/fileMap/onChange unavailable' };
    }

    this._resyncInProgress = true;
    this._resyncCancelled = false;
    const prevSuppress = Boolean(this._suppressBulkShield);
    this._suppressBulkShield = true;

    const beforeLoaded = typeof vault.getAllLoadedFiles === 'function' ? vault.getAllLoadedFiles().length : Object.keys(fileMap).length;
    const beforeMd = typeof vault.getMarkdownFiles === 'function' ? vault.getMarkdownFiles().length : 0;
    let restoredFolders = 0;
    let restoredFiles = 0;
    let errors = 0;

    try {
      const missingFolders = new Set();
      const missingFiles = [];

      const keys = Object.keys(adapterFiles);
      for (let i = 0; i < keys.length; i++) {
        const p = keys[i];
        if (!p || p === '/') continue;
        if (Object.hasOwn(fileMap, p)) continue;
        const entry = adapterFiles[p];
        if (!entry || typeof entry !== 'object') continue;
        if (entry.type === 'folder') {
          if (this.isFirewallIgnoredPath(p, 'folder-created')) continue;
          missingFolders.add(p);
        } else if (entry.type === 'file') {
          if (this.isFirewallIgnoredPath(p, 'file-created')) continue;
          // Ensure every ancestor folder will exist before creating file
          let slash = p.lastIndexOf('/');
          while (slash > 0) {
            const parent = p.slice(0, slash);
            if (!Object.hasOwn(fileMap, parent)) {
              missingFolders.add(parent);
            }
            slash = parent.lastIndexOf('/');
          }
          missingFiles.push([p, entry]);
        }
      }

      const sortedFolders = Array.from(missingFolders).sort((a, b) => {
        const da = a.split('/').length;
        const db = b.split('/').length;
        return da !== db ? da - db : a.localeCompare(b);
      });

      // Prioritize active workspace/docket/timeline/routine folders first so Chronology & TaskNotes recover instantly
      const priorityRank = (p) => {
        const lp = String(p || '').toLowerCase();
        if (lp.includes('/200.docket/') || lp.startsWith('200.docket/')) return 0;
        if (lp.startsWith('500.hub/') || lp.startsWith('000.inbox/')) return 1;
        if (/\/941\.raw\//i.test(lp)) return 2;
        return 3;
      };
      missingFiles.sort((a, b) => {
        const ra = priorityRank(a[0]);
        const rb = priorityRank(b[0]);
        return ra !== rb ? ra - rb : a[0].localeCompare(b[0]);
      });

      const batchSize = Math.max(20, Number(cmd.batchSize) || 60);
      for (let i = 0; i < sortedFolders.length; i++) {
        if (this._resyncCancelled) break;
        const fp = sortedFolders[i];
        if (!Object.hasOwn(fileMap, fp)) {
          try {
            rawOnChange.call(vault, 'folder-created', fp);
            restoredFolders += 1;
          } catch (_) {
            errors += 1;
          }
        }
        if ((i + 1) % batchSize === 0) {
          await new Promise((r) => setTimeout(r, 16));
        }
      }

      for (let i = 0; i < missingFiles.length; i++) {
        if (this._resyncCancelled) break;
        const [fp, entry] = missingFiles[i];
        if (!Object.hasOwn(fileMap, fp)) {
          const stat = {
            type: 'file',
            ctime: Number(entry.ctime) || 0,
            mtime: Number(entry.mtime) || 0,
            size: Number(entry.size) || 0,
          };
          try {
            rawOnChange.call(vault, 'file-created', fp, entry.realpath || fp, stat);
            restoredFiles += 1;
          } catch (_) {
            errors += 1;
          }
        }
        if ((i + 1) % batchSize === 0) {
          await new Promise((r) => setTimeout(r, 16));
        }
      }

      if (cmd.restoreAlwaysUpdateLinks !== false && typeof vault.getConfig === 'function' && typeof vault.setConfig === 'function') {
        if (vault.getConfig('alwaysUpdateLinks') === false) {
          vault.setConfig('alwaysUpdateLinks', true);
        }
      }

      try {
        window.dispatchEvent(new CustomEvent('fta-refresh-view', { detail: { clearDiskCache: true } }));
        window.dispatchEvent(new CustomEvent('file-tree-alternative-refresh-view'));
      } catch (_) {}

      const afterLoaded = typeof vault.getAllLoadedFiles === 'function' ? vault.getAllLoadedFiles().length : Object.keys(fileMap).length;
      const afterMd = typeof vault.getMarkdownFiles === 'function' ? vault.getMarkdownFiles().length : 0;

      console.log(`[safe-startup-mediator] resyncMissingAdapterFiles complete: folders=${restoredFolders}, files=${restoredFiles}, md ${beforeMd}->${afterMd}, loaded ${beforeLoaded}->${afterLoaded}, errors=${errors}`);
      return {
        ok: true,
        action: 'resync-missing-vault-files',
        beforeLoaded,
        beforeMd,
        afterLoaded,
        afterMd,
        adapterFilesCount: Object.keys(adapterFiles).length,
        restoredFolders,
        restoredFiles,
        errors,
      };
    } finally {
      this._suppressBulkShield = prevSuppress;
      this._resyncInProgress = false;
    }
  }

  installBulkVaultEventShield() {
    this._burst = { count: 0, windowStart: 0, active: false, savedAlwaysUpdate: null, timer: null };
    const mark = () => this.noteVaultBurst();
    this.registerEvent(this.app.vault.on('create', mark));
    this.registerEvent(this.app.vault.on('delete', mark));
    this.registerEvent(this.app.vault.on('rename', mark));
  }

  noteVaultBurst() {
    if (this._suppressBulkShield) return;
    const now = Date.now();
    const windowMs = Math.max(200, Number(this.settings.bulkEventBurstWindowMs) || 750);
    if (now - this._burst.windowStart > windowMs) {
      this._burst.windowStart = now;
      this._burst.count = 0;
    }
    this._burst.count += 1;
    const threshold = Math.max(8, Number(this.settings.bulkEventBurstCount) || 32);
    if (this._burst.count >= threshold) this.enterBulkShield();
    this.scheduleBulkShieldRelease();
  }

  enterBulkShield() {
    if (!this._burst || this._burst.active) return;
    this._burst.active = true;
    try {
      this._burst.savedAlwaysUpdate = this.app.vault.getConfig('alwaysUpdateLinks');
      this.app.vault.setConfig('alwaysUpdateLinks', false);
    } catch (e) {
      console.warn('[safe-startup-mediator] bulk-shield alwaysUpdateLinks failed', e);
    }
    this.statusEl?.setText('SSM bulk-shield');
  }

  scheduleBulkShieldRelease() {
    if (!this._burst) return;
    const quiet = Math.max(400, Number(this.settings.bulkEventQuietMs) || 2000);
    if (this._burst.timer) window.clearTimeout(this._burst.timer);
    this._burst.timer = window.setTimeout(() => this.releaseBulkShield(), quiet);
  }

  releaseBulkShield() {
    if (!this._burst) return;
    if (this._burst.timer) {
      window.clearTimeout(this._burst.timer);
      this._burst.timer = null;
    }
    if (!this._burst.active) {
      this._burst.count = 0;
      return;
    }
    this._burst.active = false;
    this._burst.count = 0;
    try {
      if (this._burst.savedAlwaysUpdate != null) {
        this.app.vault.setConfig('alwaysUpdateLinks', this._burst.savedAlwaysUpdate);
      }
    } catch (e) {
      console.warn('[safe-startup-mediator] bulk-shield restore failed', e);
    }
    this._burst.savedAlwaysUpdate = null;
    this.statusEl?.setText('SSM idle');
  }

  createStatusBarItem() {
    const fallback = { setText: () => {}, remove: () => {} };
    if (typeof this.addStatusBarItem !== 'function') return fallback;
    try {
      const el = this.addStatusBarItem();
      if (!el || typeof el.setText !== 'function') return fallback;
      return el;
    } catch (e) {
      console.warn('[safe-startup-mediator] status bar unavailable; continuing without status item', e);
      return fallback;
    }
  }

  async loadSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
    this.settings.managedIgnoreFilters = uniq(this.settings.managedIgnoreFilters);
    this.settings.smartEnvFolderExclusions = uniq(this.settings.smartEnvFolderExclusions).map(normalizeFolder).filter(Boolean);
    this.settings.smartEnvFileExclusions = uniq(this.settings.smartEnvFileExclusions);
    this.settings.highCostViewTypes = uniq(this.settings.highCostViewTypes);
    this.settings.renderContainmentViewTypes = uniq(this.settings.renderContainmentViewTypes);
    this.settings.mobileCompanionPluginIds = uniq(this.settings.mobileCompanionPluginIds || DEFAULT_SETTINGS.mobileCompanionPluginIds)
      .filter((id) => id !== this.manifest.id);
    const desktopSourceIds = new Set(MOBILE_DESKTOP_SOURCE_PLUGIN_IDS);
    this.settings.mobileEnabledPluginIds = uniq(this.settings.mobileEnabledPluginIds || DEFAULT_SETTINGS.mobileEnabledPluginIds)
      .filter((id) => id !== this.manifest.id && !desktopSourceIds.has(id));
    for (const id of this.settings.mobileCompanionPluginIds) {
      if (!this.settings.mobileEnabledPluginIds.includes(id)) this.settings.mobileEnabledPluginIds.push(id);
    }
    const mobileEnabled = new Set(this.settings.mobileEnabledPluginIds);
    this.settings.mobileDisabledPluginIds = uniq([...(this.settings.mobileDisabledPluginIds || []), ...MOBILE_DESKTOP_SOURCE_PLUGIN_IDS])
      .filter((id) => id !== this.manifest.id && !mobileEnabled.has(id));
    this.settings.deferredPluginIds = uniq(this.settings.deferredPluginIds)
      .filter((id) => id !== this.manifest.id && id !== 'obsidian42-brat');
    this.settings.longTaskThresholdMs = Math.max(50, Number(this.settings.longTaskThresholdMs) || DEFAULT_SETTINGS.longTaskThresholdMs);
    this.settings.longTaskReportLimit = Math.max(5, Number(this.settings.longTaskReportLimit) || DEFAULT_SETTINGS.longTaskReportLimit);
    this.settings.pluginLogLevels = uniq(this.settings.pluginLogLevels || DEFAULT_SETTINGS.pluginLogLevels)
      .map((level) => level.toLowerCase())
      .filter((level) => ['error', 'warn', 'info', 'log', 'debug'].includes(level));
    if (!this.settings.pluginLogLevels.length) this.settings.pluginLogLevels = DEFAULT_SETTINGS.pluginLogLevels.slice();
    this.settings.pluginLogLimit = Math.max(50, Number(this.settings.pluginLogLimit) || DEFAULT_SETTINGS.pluginLogLimit);
    this.settings.pluginLogArgLimit = Math.max(80, Number(this.settings.pluginLogArgLimit) || DEFAULT_SETTINGS.pluginLogArgLimit);
    this.settings.pluginLogFlushDelayMs = Math.max(500, Number(this.settings.pluginLogFlushDelayMs) || DEFAULT_SETTINGS.pluginLogFlushDelayMs);
    this.settings.largeTableRowThreshold = Math.max(20, Number(this.settings.largeTableRowThreshold) || DEFAULT_SETTINGS.largeTableRowThreshold);
    this.settings.startupMediationIdleDelayMs = Math.max(1000, Number(this.settings.startupMediationIdleDelayMs) || DEFAULT_SETTINGS.startupMediationIdleDelayMs);
    this.settings.metadataCacheQuietMs = Math.max(0, Number(this.settings.metadataCacheQuietMs) || DEFAULT_SETTINGS.metadataCacheQuietMs);
    this.settings.startupIndexingShieldMaxMs = Math.max(5000, Number(this.settings.startupIndexingShieldMaxMs) || DEFAULT_SETTINGS.startupIndexingShieldMaxMs);
    this.settings.deferredPluginDelayMs = Math.max(1000, Number(this.settings.deferredPluginDelayMs) || DEFAULT_SETTINGS.deferredPluginDelayMs);
    this.settings.deferredPluginBatchSize = Math.max(1, Number(this.settings.deferredPluginBatchSize) || DEFAULT_SETTINGS.deferredPluginBatchSize);
    this.settings.deferredPluginBatchIntervalMs = Math.max(500, Number(this.settings.deferredPluginBatchIntervalMs) || DEFAULT_SETTINGS.deferredPluginBatchIntervalMs);
    this.settings.closeHighCostViewRepeatCount = Math.max(1, Number(this.settings.closeHighCostViewRepeatCount) || DEFAULT_SETTINGS.closeHighCostViewRepeatCount);
    this.settings.closeHighCostViewRepeatIntervalMs = Math.max(250, Number(this.settings.closeHighCostViewRepeatIntervalMs) || DEFAULT_SETTINGS.closeHighCostViewRepeatIntervalMs);
    this.settings.highCostViewCloseDebounceMs = Math.max(100, Number(this.settings.highCostViewCloseDebounceMs) || DEFAULT_SETTINGS.highCostViewCloseDebounceMs);
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  isMobileRuntime() {
    return !!(Platform && (Platform.isMobile || Platform.isMobileApp));
  }

  cleanPluginId(id) {
    return String(id || '').trim().replace(/[\\/]/g, '');
  }

  installMobilePluginGuard() {
    if (!this.settings.mobilePluginGuard || !this.isMobileRuntime() || this.mobilePluginGuardInstalled) return;
    const manager = this.app.plugins;
    if (!manager) return;

    this.mobilePluginGuardInstalled = true;
    this.mobileGuardBlockedIds = new Set();
    this.mobileDesktopOnlyManifestCache = new Map();
    this.mobileConfiguredBlockedPluginIds = new Set(uniq(this.settings.mobileDisabledPluginIds));
    this.mobilePreferredPluginIds = new Set(uniq(this.settings.mobileEnabledPluginIds));

    const originalLoadPlugin = typeof manager.loadPlugin === 'function' ? manager.loadPlugin : null;
    const originalEnablePlugin = typeof manager.enablePlugin === 'function' ? manager.enablePlugin : null;

    if (originalLoadPlugin) {
      const plugin = this;
      const wrappedLoadPlugin = async function(id, ...args) {
        if (await plugin.shouldBlockPluginOnMobile(id)) {
          plugin.recordMobileBlockedPlugin(id, 'load');
          return null;
        }
        return originalLoadPlugin.call(this, id, ...args);
      };
      manager.loadPlugin = wrappedLoadPlugin;
      this.register(() => {
        if (manager.loadPlugin === wrappedLoadPlugin) manager.loadPlugin = originalLoadPlugin;
      });
    }

    if (originalEnablePlugin) {
      const plugin = this;
      const wrappedEnablePlugin = async function(id, ...args) {
        if (await plugin.shouldBlockPluginOnMobile(id)) {
          plugin.recordMobileBlockedPlugin(id, 'enable');
          return null;
        }
        return originalEnablePlugin.call(this, id, ...args);
      };
      manager.enablePlugin = wrappedEnablePlugin;
      this.register(() => {
        if (manager.enablePlugin === wrappedEnablePlugin) manager.enablePlugin = originalEnablePlugin;
      });
    }

    this.installMobileCompanionPluginsSoon();
    this.unloadMobileBlockedPluginsSoon();
    this.loadMobilePreferredPluginsSoon();
  }

  async shouldBlockPluginOnMobile(id) {
    const clean = this.cleanPluginId(id);
    if (!clean || clean === this.manifest.id) return false;
    if (!this.settings.mobilePluginGuard || !this.isMobileRuntime()) return false;
    if (this.mobilePreferredPluginIds?.has(clean)) return false;
    if (this.mobileConfiguredBlockedPluginIds?.has(clean)) return true;
    return await this.isManifestDesktopOnly(clean);
  }

  installMobileCompanionPluginsSoon() {
    if (!this.isMobileRuntime()) return;
    for (const delay of [0, 1500, 5000]) {
      const handle = window.setTimeout(() => {
        void this.installMobileCompanionPlugins(`mobile-companion+${delay}ms`);
      }, delay);
      this.register(() => window.clearTimeout(handle));
    }
  }

  async ensureAdapterFolder(path) {
    const adapter = this.app.vault.adapter;
    const parts = String(path || '').split('/').filter(Boolean);
    let current = '';
    for (const part of parts) {
      current = current ? `${current}/${part}` : part;
      try {
        if (!(await adapter.exists(current))) await adapter.mkdir(current);
      } catch (e) {
        // Another sync/plugin pass may have created it first.
      }
    }
  }

  async installMobileCompanionPlugin(id) {
    const clean = this.cleanPluginId(id);
    if (!clean) return false;
    const adapter = this.app.vault.adapter;
    const sourceBase = `${this.app.vault.configDir}/plugins/${this.manifest.id}/mobile-payloads/${clean}`;
    const targetBase = `${this.app.vault.configDir}/plugins/${clean}`;
    const files = ['manifest.json', 'main.js', 'styles.css'];
    await this.ensureAdapterFolder(targetBase);
    let copied = false;
    let manifest = null;
    for (const file of files) {
      const source = `${sourceBase}/${file}`;
      const target = `${targetBase}/${file}`;
      let next = '';
      try {
        next = await adapter.read(source);
      } catch (e) {
        if (file === 'manifest.json' || file === 'main.js') throw e;
        continue;
      }
      let current = null;
      try {
        current = await adapter.read(target);
      } catch (e) {
        current = null;
      }
      if (current !== next) {
        await adapter.write(target, next);
        copied = true;
      }
      if (file === 'manifest.json') {
        try {
          manifest = JSON.parse(next);
        } catch (e) {
          manifest = null;
        }
      }
    }
    const manager = this.app.plugins;
    if (manifest && manager && manager.manifests) {
      manager.manifests[clean] = manifest;
    }
    return copied || !!manifest;
  }

  async installMobileCompanionPlugins(reason) {
    if (!this.settings.mobilePluginGuard || !this.isMobileRuntime()) return;
    const manager = this.app.plugins;
    for (const id of uniq(this.settings.mobileCompanionPluginIds)) {
      const clean = this.cleanPluginId(id);
      if (!clean) continue;
      try {
        await this.installMobileCompanionPlugin(clean);
        if (manager && !manager.plugins?.[clean]) {
          if (typeof manager.loadPlugin === 'function') {
            await manager.loadPlugin(clean);
          } else if (typeof manager.enablePlugin === 'function') {
            await manager.enablePlugin(clean);
          }
        }
        this.capturePluginLog('info', [`Mobile companion ready: ${clean} (${reason})`], `plugin:${clean}`);
      } catch (e) {
        this.capturePluginLog('error', [`Mobile companion failed: ${clean}`, e], `plugin:${clean}`);
      }
    }
  }

  loadMobilePreferredPluginsSoon() {
    if (!this.isMobileRuntime()) return;
    for (const delay of [1000, 3000, 7000]) {
      const handle = window.setTimeout(() => {
        void this.loadMobilePreferredPlugins(`mobile-preferred+${delay}ms`);
      }, delay);
      this.register(() => window.clearTimeout(handle));
    }
  }

  async loadMobilePreferredPlugins(reason) {
    if (!this.settings.mobilePluginGuard || !this.isMobileRuntime()) return;
    const manager = this.app.plugins;
    if (!manager) return;
    for (const id of uniq(this.settings.mobileEnabledPluginIds)) {
      const clean = this.cleanPluginId(id);
      if (!clean || manager.plugins?.[clean]) continue;
      if (await this.shouldBlockPluginOnMobile(clean)) {
        this.recordMobileBlockedPlugin(clean, `preferred ${reason}`);
        continue;
      }
      try {
        if (typeof manager.loadPlugin === 'function') {
          await manager.loadPlugin(clean);
        } else if (typeof manager.enablePlugin === 'function') {
          await manager.enablePlugin(clean);
        } else {
          continue;
        }
        this.capturePluginLog('info', [`Mobile preferred plugin loaded: ${clean}`], `plugin:${clean}`);
      } catch (e) {
        this.capturePluginLog('error', [`Mobile preferred plugin failed: ${clean}`, e], `plugin:${clean}`);
      }
    }
  }

  async isManifestDesktopOnly(id) {
    const clean = this.cleanPluginId(id);
    if (!clean) return false;
    if (this.mobileDesktopOnlyManifestCache?.has(clean)) {
      return this.mobileDesktopOnlyManifestCache.get(clean);
    }
    let desktopOnly = false;
    try {
      const path = `${this.app.vault.configDir}/plugins/${clean}/manifest.json`;
      const raw = await this.app.vault.adapter.read(path);
      try {
        desktopOnly = !!JSON.parse(raw).isDesktopOnly;
      } catch (e) {
        desktopOnly = /"isDesktopOnly"\s*:\s*true/.test(raw);
      }
    } catch (e) {
      desktopOnly = false;
    }
    if (!this.mobileDesktopOnlyManifestCache) this.mobileDesktopOnlyManifestCache = new Map();
    this.mobileDesktopOnlyManifestCache.set(clean, desktopOnly);
    return desktopOnly;
  }

  recordMobileBlockedPlugin(id, action) {
    const clean = this.cleanPluginId(id);
    if (!clean || this.mobileGuardBlockedIds?.has(clean)) return;
    this.mobileGuardBlockedIds?.add(clean);
    const message = `Mobile plugin guard blocked ${clean} during ${action}.`;
    console.info(`[safe-startup-mediator] ${message}`);
    this.capturePluginLog('info', [message], `plugin:${clean}`);
    if (this.settings.mobileGuardNotice) {
      new Notice(`Mobile guard blocked ${clean}`);
    }
  }

  unloadMobileBlockedPluginsSoon() {
    const handle = window.setTimeout(() => {
      void this.unloadMobileBlockedPlugins();
    }, 1500);
    this.register(() => window.clearTimeout(handle));
  }

  async unloadMobileBlockedPlugins() {
    if (!this.settings.mobilePluginGuard || !this.isMobileRuntime()) return;
    const manager = this.app.plugins;
    const loaded = manager && manager.plugins ? Object.keys(manager.plugins) : [];
    for (const id of loaded) {
      if (!(await this.shouldBlockPluginOnMobile(id))) continue;
      try {
        if (typeof manager.unloadPlugin === 'function') {
          await manager.unloadPlugin(id);
        } else if (manager.plugins?.[id] && typeof manager.plugins[id].onunload === 'function') {
          manager.plugins[id].onunload();
        }
        this.recordMobileBlockedPlugin(id, 'post-load unload');
      } catch (e) {
        this.capturePluginLog('error', [`Mobile plugin guard failed to unload ${id}`, e], `plugin:${id}`);
      }
    }
  }

  installStartupIndexingShield() {
    if (this.startupShieldEl || typeof document === 'undefined') return;
    const el = document.createElement('div');
    el.id = 'safe-startup-mediator-indexing-shield';
    el.textContent = 'Obsidian is indexing the vault...';
    el.setAttribute('aria-live', 'polite');
    el.style.cssText = [
      'position:fixed',
      'inset:0',
      'z-index:999999',
      'display:flex',
      'align-items:center',
      'justify-content:center',
      'background:rgba(10,10,12,0.72)',
      'color:var(--text-normal,#f4f4f4)',
      'font:600 16px var(--font-interface,system-ui,sans-serif)',
      'letter-spacing:0',
      'pointer-events:auto',
      'user-select:none',
      'backdrop-filter:none',
      '-webkit-backdrop-filter:none',
    ].join(';');
    document.body.appendChild(el);
    this.startupShieldEl = el;
    const maxHandle = window.setTimeout(() => this.removeStartupIndexingShield(), this.settings.startupIndexingShieldMaxMs);
    this.register(() => {
      window.clearTimeout(maxHandle);
      this.removeStartupIndexingShield();
    });
  }

  removeStartupIndexingShield() {
    if (!this.startupShieldEl) return;
    this.startupShieldEl.remove();
    this.startupShieldEl = null;
  }

  waitForMetadataCacheResolved() {
    if (!this.settings.waitForMetadataCacheResolved) {
      this.removeStartupIndexingShield();
      return Promise.resolve();
    }
    if (this.metadataResolvedPromise) return this.metadataResolvedPromise;
    this.metadataResolvedPromise = new Promise((resolve) => {
      let done = false;
      let quietHandle = null;
      const finish = () => {
        if (done) return;
        done = true;
        if (quietHandle) window.clearTimeout(quietHandle);
        this.removeStartupIndexingShield();
        resolve();
      };
      const scheduleFinish = () => {
        if (quietHandle) window.clearTimeout(quietHandle);
        quietHandle = window.setTimeout(finish, this.settings.metadataCacheQuietMs);
      };
      const maxHandle = window.setTimeout(finish, this.settings.startupIndexingShieldMaxMs);
      try {
        const ref = this.app.metadataCache?.on?.('resolved', scheduleFinish);
        if (ref) this.registerEvent(ref);
        if (this.app.metadataCache?.initialized) scheduleFinish();
      } catch (e) {
        scheduleFinish();
      }
      this.register(() => {
        window.clearTimeout(maxHandle);
        if (quietHandle) window.clearTimeout(quietHandle);
      });
    });
    return this.metadataResolvedPromise;
  }

  scheduleStartupWork() {
    if (!this.settings.runStartupWorkOnStartup) {
      this.removeStartupIndexingShield();
      this.statusEl?.setText('SSM idle');
      return;
    }
    if (this.startupWorkScheduled) return;
    this.startupWorkScheduled = true;
    const delay = this.settings.deferStartupMediationUntilReady ? this.settings.startupMediationIdleDelayMs : 1000;
    this.statusEl?.setText('SSM wait index');
    void this.waitForMetadataCacheResolved().then(() => {
      if (this._unloaded) return;
      this.statusEl?.setText(`SSM wait ${Math.round(delay / 1000)}s`);
      this.runAfterDelayWhenIdle(() => {
        if (this._unloaded) return;
        return this.runStartupWork();
      }, delay, 5000);
    }).catch((e) => {
      console.warn('[safe-startup-mediator] waitForMetadataCacheResolved failed:', e);
    });
  }

  async runStartupWork() {
    if (this.startupWorkDone) return;
    this.startupWorkDone = true;
    this.statusEl?.setText('SSM optimizing');

    if (this.settings.capturePluginLogs && !this.settings.deferPluginLogCaptureUntilReady) {
      this.startPluginLogCapture();
    }
    if (this.settings.applyRenderContainment) this.applyRenderContainmentStyles();
    if (this.settings.optimizeLargeMarkdownTables) {
      this.registerLargeTableOptimizer();
      this.optimizeVisibleLargeTablesSoon(400);
    }
    if (this.settings.observeRendererLongTasks) this.startLongTaskObserver();
    if (this.settings.capturePluginLogs && this.settings.deferPluginLogCaptureUntilReady) {
      this.startPluginLogCapture();
    }

    await this.runMediation('startup');

    if (this.settings.deferCachePruneUntilIdle && (this.settings.pruneSmartEnvCacheOnStartup || this.settings.pruneVectorSearchCacheOnStartup)) {
      this.runAfterDelayWhenIdle(async () => {
        const count = this.settings.pruneSmartEnvCacheOnStartup ? await this.pruneSmartEnvCache() : 0;
        const vectorCount = this.settings.pruneVectorSearchCacheOnStartup ? await this.pruneVectorSearchCache() : 0;
        if (this.lastReport) {
          this.lastReport.prunedSmartEnvFiles += count;
          this.lastReport.prunedVectorSearchVectors += vectorCount;
          this.updateStatus();
        }
        if ((count || vectorCount) && this.settings.startupNotice) {
          new Notice(`Safe Startup Mediator: pruned ${count} Smart Env cache files and ${vectorCount} Vector Search vectors during idle time.`);
        }
      }, 5000, 10000);
    }
    if (this.settings.deferPluginLoading && this.settings.autoEnableDeferredPlugins) {
      this.scheduleDeferredPluginLoading();
    }
    if (this.settings.closeHighCostViewsOnStartup) {
      this.scheduleHighCostViewClosures();
      if (this.settings.autoCloseHighCostViewsDuringSession) {
        this.registerHighCostViewAutoClose();
      }
    }
  }

  runWhenIdle(callback, timeout) {
    const run = () => {
      Promise.resolve()
        .then(callback)
        .catch((e) => console.warn('[safe-startup-mediator] Idle task failed:', e));
    };
    if (typeof window.requestIdleCallback === 'function') {
      const handle = window.requestIdleCallback(run, { timeout });
      this.register(() => window.cancelIdleCallback && window.cancelIdleCallback(handle));
    } else {
      const handle = window.setTimeout(run, timeout || 1000);
      this.register(() => window.clearTimeout(handle));
    }
  }

  runAfterDelayWhenIdle(callback, delay, idleTimeout) {
    const handle = window.setTimeout(() => {
      this.runWhenIdle(callback, idleTimeout || 2000);
    }, Math.max(0, Number(delay) || 0));
    this.register(() => window.clearTimeout(handle));
  }

  startPluginLogCapture() {
    if (this.originalConsoleMethods) return;
    const levels = new Set(this.settings.pluginLogLevels || DEFAULT_SETTINGS.pluginLogLevels);
    this.originalConsoleMethods = {};
    for (const level of ['error', 'warn', 'info', 'log', 'debug']) {
      if (!levels.has(level) || typeof console[level] !== 'function') continue;
      const original = console[level];
      this.originalConsoleMethods[level] = original;
      console[level] = (...args) => {
        let stack = '';
        try {
          stack = new Error().stack || '';
          this.capturePluginLog(level, args, stack);
        } catch (e) {
          // Logging must never break the original console call.
        }
        return original.apply(console, args);
      };
    }

    const onError = (event) => {
      this.capturePluginLog('error', [event.message || 'window error', event.filename || ''], event.error?.stack || '');
    };
    const onRejection = (event) => {
      const reason = event.reason;
      this.capturePluginLog('error', ['unhandledrejection', reason], reason?.stack || '');
    };
    window.addEventListener('error', onError);
    window.addEventListener('unhandledrejection', onRejection);
    this.register(() => {
      window.removeEventListener('error', onError);
      window.removeEventListener('unhandledrejection', onRejection);
      for (const [level, original] of Object.entries(this.originalConsoleMethods || {})) {
        console[level] = original;
      }
      this.originalConsoleMethods = null;
    });
  }

  capturePluginLog(level, args, stack) {
    if (!this.settings.capturePluginLogs) return;
    const message = (args || [])
      .map((arg) => compactLogArg(arg, this.settings.pluginLogArgLimit))
      .filter(Boolean)
      .join(' ');
    const entry = {
      time: new Date().toISOString(),
      level,
      pluginId: inferPluginId(stack, message),
      message,
      activeViewType: this.getActiveViewType(),
      activeFile: this.getActiveFilePath(),
    };
    this.pluginLogs.push(entry);
    if (this.pluginLogs.length > this.settings.pluginLogLimit) {
      this.pluginLogs.splice(0, this.pluginLogs.length - this.settings.pluginLogLimit);
    }
    this.schedulePluginLogFlush();
    this.updateStatus();
  }

  schedulePluginLogFlush() {
    if (this._unloaded || !this.settings.persistPluginLogs || this.pluginLogFlushHandle) return;
    this.pluginLogFlushHandle = window.setTimeout(() => {
      this.pluginLogFlushHandle = null;
      if (this._unloaded) return;
      void this.flushPluginLogs();
    }, this.settings.pluginLogFlushDelayMs);
  }

  async flushPluginLogs() {
    if (!this.settings.persistPluginLogs) return;
    try {
      await this.app.vault.adapter.write(
        `${this.app.vault.configDir}/plugins/safe-startup-mediator/plugin-logs.json`,
        JSON.stringify({
          updatedAt: new Date().toISOString(),
          limit: this.settings.pluginLogLimit,
          logs: this.pluginLogs || [],
        }, null, 2)
      );
    } catch (e) {
      const originalWarn = this.originalConsoleMethods?.warn || console.warn;
      originalWarn.call(console, '[safe-startup-mediator] Failed to flush plugin logs:', e);
    }
  }

  scheduleDeferredPluginLoading() {
    if (!this.settings.deferredPluginIds.length || this.deferredPluginLoadHandle) return;
    this.deferredPluginLoadHandle = window.setTimeout(() => {
      this.deferredPluginLoadHandle = null;
      void this.loadDeferredPlugins();
    }, this.settings.deferredPluginDelayMs);
    this.register(() => {
      if (this.deferredPluginLoadHandle) window.clearTimeout(this.deferredPluginLoadHandle);
    });
    this.capturePluginLog('info', [`Deferred plugin loading scheduled: ${this.settings.deferredPluginIds.length} plugins after ${this.settings.deferredPluginDelayMs}ms`], 'plugin:safe-startup-mediator');
  }

  scheduleHighCostViewClosures() {
    if (this.highCostCloseHandle) return;
    let runs = 0;
    const repeat = this.settings.closeHighCostViewRepeatCount;
    const interval = this.settings.closeHighCostViewRepeatIntervalMs;
    const run = async () => {
      this.highCostCloseHandle = null;
      if (this._unloaded) return;
      runs++;
      await this.closeHighCostViews('startup');
      if (runs < repeat && !this._unloaded) {
        this.highCostCloseHandle = window.setTimeout(run, interval);
      }
    };
    this.highCostCloseHandle = window.setTimeout(run, 0);
    this.register(() => {
      if (this.highCostCloseHandle) window.clearTimeout(this.highCostCloseHandle);
    });
  }

  registerHighCostViewAutoClose() {
    if (this.highCostAutoCloseRegistered) return;
    this.highCostAutoCloseRegistered = true;
    const schedule = () => this.scheduleHighCostViewClosePass('session');
    this.registerEvent(this.app.workspace.on('layout-change', schedule));
    this.registerEvent(this.app.workspace.on('active-leaf-change', schedule));
    this.registerEvent(this.app.workspace.on('file-open', schedule));
    schedule();
  }

  scheduleHighCostViewClosePass(reason) {
    if (this._unloaded) return;
    if (this.highCostViewCloseDebounceHandle) {
      window.clearTimeout(this.highCostViewCloseDebounceHandle);
    }
    this.highCostViewCloseDebounceHandle = window.setTimeout(() => {
      this.highCostViewCloseDebounceHandle = null;
      if (this._unloaded) return;
      void this.closeHighCostViews(reason);
    }, this.settings.highCostViewCloseDebounceMs);
  }

  async loadDeferredPlugins() {
    if (!this.settings.autoEnableDeferredPlugins) {
      this.capturePluginLog('info', ['Deferred plugin auto-enable skipped: autoEnableDeferredPlugins=false'], 'plugin:safe-startup-mediator');
      return;
    }
    const ids = this.settings.deferredPluginIds.filter((id) => !this.isPluginEnabled(id));
    if (!ids.length) return;
    this.capturePluginLog('info', [`Deferred plugin loading started: ${ids.join(', ')}`], 'plugin:safe-startup-mediator');
    for (let index = 0; index < ids.length; index += this.settings.deferredPluginBatchSize) {
      const batch = ids.slice(index, index + this.settings.deferredPluginBatchSize);
      for (const id of batch) {
        await this.enablePluginSafely(id);
      }
      if (this.settings.keepDeferredPluginsDisabledForNextStartup) {
        await this.keepDeferredPluginsOutOfCommunityList();
      }
      if (index + this.settings.deferredPluginBatchSize < ids.length) {
        await new Promise((resolve) => window.setTimeout(resolve, this.settings.deferredPluginBatchIntervalMs));
      }
    }
    if (this.settings.keepDeferredPluginsDisabledForNextStartup) {
      await this.keepDeferredPluginsOutOfCommunityList();
    }
    this.capturePluginLog('info', ['Deferred plugin loading finished'], 'plugin:safe-startup-mediator');
    this.updateStatus();
  }

  isPluginEnabled(id) {
    try {
      return !!this.app.plugins?.enabledPlugins?.has?.(id) || !!this.app.plugins?.plugins?.[id];
    } catch (e) {
      return false;
    }
  }

  async enablePluginSafely(id) {
    const manager = this.app.plugins;
    if (!manager || this.isPluginEnabled(id)) return;
    if (await this.shouldBlockPluginOnMobile(id)) {
      this.recordMobileBlockedPlugin(id, 'deferred enable');
      return;
    }
    try {
      if (typeof manager.enablePlugin === 'function') {
        await manager.enablePlugin(id);
      } else if (typeof manager.loadPlugin === 'function') {
        await manager.loadPlugin(id);
      } else {
        throw new Error('No compatible Obsidian plugin enable API found.');
      }
      this.capturePluginLog('info', [`Deferred plugin enabled: ${id}`], `plugin:${id}`);
    } catch (e) {
      this.capturePluginLog('error', [`Deferred plugin enable failed: ${id}`, e], `plugin:${id}`);
    }
  }

  async keepDeferredPluginsOutOfCommunityList() {
    const path = `${this.app.vault.configDir}/community-plugins.json`;
    const staged = new Set(this.settings.deferredPluginIds || []);
    if (!staged.size) return;
    try {
      const raw = await this.app.vault.adapter.read(path);
      const enabled = JSON.parse(raw);
      if (!Array.isArray(enabled)) return;
      const next = enabled.filter((id) => id === this.manifest.id || !staged.has(id));
      if (next.length === enabled.length) return;
      await this.app.vault.adapter.write(path, JSON.stringify(next, null, 2) + '\n');
      this.capturePluginLog('info', [`Kept ${enabled.length - next.length} deferred plugins out of next-startup enabled list.`], 'plugin:safe-startup-mediator');
    } catch (e) {
      this.capturePluginLog('error', ['Failed to keep deferred plugins out of community-plugins.json', e], 'plugin:safe-startup-mediator');
    }
  }

  applyRenderContainmentStyles() {
    if (document.getElementById('safe-startup-mediator-render-containment')) return;
    const style = document.createElement('style');
    style.id = 'safe-startup-mediator-render-containment';
    const viewRules = uniq(this.settings.renderContainmentViewTypes || [])
      .map((type) => `.workspace-leaf-content[data-type="${cssAttrValue(type)}"] { contain: layout paint style; }`)
      .join('\n');
    style.textContent = `
${viewRules}
.workspace-leaf.mod-hidden .workspace-leaf-content {
  content-visibility: auto;
  contain-intrinsic-size: 720px 480px;
}
.workspace-leaf-content:is([data-type="outgoing-link"], [data-type="backlink"]) :where(.tree-item, .search-result, .search-result-file-match, .search-result-file-title) {
  content-visibility: auto;
  contain: layout paint style;
  contain-intrinsic-size: 32px 1px;
}
.markdown-rendered table.ssm-large-table {
  contain: layout paint style;
  table-layout: fixed;
  width: 100%;
}
.markdown-rendered table.ssm-large-table :where(td, th) {
  min-width: 0;
  overflow-wrap: anywhere;
  word-break: normal;
}
.markdown-rendered table.ssm-large-table :where(.internal-link, .external-link, a.tag) {
  transition: none !important;
  text-shadow: none !important;
  filter: none !important;
  will-change: auto !important;
}
.markdown-rendered table.ssm-registry-table :is(th, td):nth-child(1) {
  width: 8.5rem;
}
.markdown-rendered table.ssm-registry-table :is(th, td):nth-child(2) {
  width: 28%;
}
`;
    document.head.appendChild(style);
    this.register(() => style.remove());
  }

  registerLargeTableOptimizer() {
    if (this.largeTableOptimizerRegistered) return;
    if (typeof this.registerMarkdownPostProcessor !== 'function') return;
    this.largeTableOptimizerRegistered = true;
    this.optimizedLargeTableCount = 0;
    this.registerMarkdownPostProcessor((el) => {
      this.optimizeLargeTablesInElement(el);
    });
  }

  optimizeVisibleLargeTablesSoon(delay) {
    const handle = window.setTimeout(() => {
      try {
        this.optimizeLargeTablesInElement(document.body);
      } catch (e) {
        console.warn('[safe-startup-mediator] Visible large-table optimization failed:', e);
      }
    }, delay || 250);
    this.register(() => window.clearTimeout(handle));
  }

  optimizeLargeTablesInElement(el) {
    if (!this.settings.optimizeLargeMarkdownTables || !el) return;
    const tables = [];
    if (el.matches && el.matches('table')) tables.push(el);
    if (el.querySelectorAll) tables.push(...Array.from(el.querySelectorAll('table')));
    if (!tables.length) return;

    const threshold = this.settings.largeTableRowThreshold;
    for (const table of tables) {
      if (!table || table.classList.contains('ssm-large-table')) continue;
      if (table.classList.contains('dataview') || table.closest('.dataview')) continue;
      const rows = table.rows ? table.rows.length : table.querySelectorAll('tr').length;
      if (rows < threshold) continue;
      table.classList.add('ssm-large-table');

      const headers = Array.from(table.querySelectorAll('thead th, tr:first-child th'))
        .map((cell) => String(cell.textContent || '').trim().toLowerCase());
      if (headers.includes('file_id') && headers.includes('outlink') && headers.includes('alias_outlink')) {
        table.classList.add('ssm-registry-table');
      }

      this.optimizedLargeTableCount = (this.optimizedLargeTableCount || 0) + 1;
      if (this.lastReport) {
        this.lastReport.optimizedLargeTables = this.optimizedLargeTableCount;
        this.updateStatus();
      }
    }
  }

  startLongTaskObserver() {
    if (typeof window.PerformanceObserver !== 'function') return;
    try {
      const observer = new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          if (entry.duration < this.settings.longTaskThresholdMs) continue;
          const task = {
            time: new Date().toISOString(),
            duration: entry.duration,
            activeViewType: this.getActiveViewType(),
            activeFile: this.getActiveFilePath(),
          };
          this.longTasks.push(task);
          if (this.longTasks.length > this.settings.longTaskReportLimit) {
            this.longTasks.splice(0, this.longTasks.length - this.settings.longTaskReportLimit);
          }
          if (this.lastReport) this.lastReport.longTasks = this.longTasks;
        }
        this.updateStatus();
      });
      observer.observe({ entryTypes: ['longtask'] });
      this.register(() => observer.disconnect());
    } catch (e) {
      console.warn('[safe-startup-mediator] PerformanceObserver longtask is unavailable:', e);
    }
  }

  getActiveLeafSafe() {
    const ws = this.app && this.app.workspace;
    if (!ws) return null;
    try {
      if (typeof ws.getMostRecentLeaf === 'function') {
        const mrl = ws.getMostRecentLeaf();
        if (mrl) return mrl;
      }
    } catch (_e) {}
    return ws.activeLeaf || null;
  }

  getActiveViewType() {
    try {
      const leaf = this.getActiveLeafSafe();
      if (!leaf || leaf.isDeferred) return '';
      return leaf.view?.getViewType?.() || '';
    } catch (e) {
      return '';
    }
  }

  getActiveFilePath() {
    try {
      const leaf = this.getActiveLeafSafe();
      if (!leaf || leaf.isDeferred) return '';
      return leaf.view?.file?.path || '';
    } catch (e) {
      return '';
    }
  }

  async runMediation(reason) {
    const report = {
      reason,
      coreFiltersAdded: 0,
      smartEnvChanged: false,
      prunedSmartEnvFiles: 0,
      prunedVectorSearchVectors: 0,
      closedHighCostViews: [],
      optimizedLargeTables: this.optimizedLargeTableCount || 0,
      longTasks: this.longTasks || [],
      warnings: [],
      ignoreFilters: [],
    };

    if (this.settings.applyCoreIgnoreFilters) {
      report.coreFiltersAdded = this.applyCoreIgnoreFilters();
      report.ignoreFilters = this.app.vault.getConfig('userIgnoreFilters') || [];
    }

    if (this.settings.disableCoreOutgoingLinkPane) {
      report.coreOutgoingLinkPaneDisabled = await this.disableCoreOutgoingLinkPane();
    }

    if (this.settings.applySmartEnvExclusions) {
      report.smartEnvChanged = await this.applySmartEnvExclusions();
    }

    const shouldPruneSmartEnvNow = reason === 'manual' ||
      (this.settings.pruneSmartEnvCacheOnStartup && !(reason === 'startup' && this.settings.deferCachePruneUntilIdle));
    const shouldPruneVectorSearchNow = reason === 'manual' ||
      (this.settings.pruneVectorSearchCacheOnStartup && !(reason === 'startup' && this.settings.deferCachePruneUntilIdle));
    if (shouldPruneSmartEnvNow) {
      report.prunedSmartEnvFiles = await this.pruneSmartEnvCache();
    }
    if (shouldPruneVectorSearchNow) {
      report.prunedVectorSearchVectors = await this.pruneVectorSearchCache();
    }

    if (this.settings.warnOnRiskyCombinations) {
      report.warnings = await this.detectRiskyCombinations();
    }

    this.lastReport = report;
    this.updateStatus();

    if (reason === 'startup' && this.settings.startupNotice) {
      const parts = [];
      if (report.coreFiltersAdded) parts.push(`${report.coreFiltersAdded} filters`);
      if (report.coreOutgoingLinkPaneDisabled) parts.push('outgoing-link pane disabled');
      if (report.smartEnvChanged) parts.push('Smart Env exclusions');
      if (report.prunedSmartEnvFiles) parts.push(`${report.prunedSmartEnvFiles} Smart Env cache files`);
      if (report.prunedVectorSearchVectors) parts.push(`${report.prunedVectorSearchVectors} Vector Search vectors`);
      if (report.warnings.length) parts.push(`${report.warnings.length} warnings`);
      if (parts.length) new Notice(`Safe Startup Mediator: ${parts.join(', ')}`);
    }

    return report;
  }

  async closeHighCostViews(reason) {
    const closed = [];
    for (const viewType of this.settings.highCostViewTypes || []) {
      const leaves = this.app.workspace.getLeavesOfType(viewType) || [];
      for (const leaf of leaves) {
        try {
          closed.push({ viewType, id: leaf.id || '' });
          await leaf.detach();
        } catch (e) {
          console.warn('[safe-startup-mediator] Failed to close high-cost view:', viewType, e);
        }
      }
    }
    if (closed.length) {
      if (!this.lastReport) {
        this.lastReport = {
          reason,
          coreFiltersAdded: 0,
          smartEnvChanged: false,
          prunedSmartEnvFiles: 0,
          prunedVectorSearchVectors: 0,
          closedHighCostViews: [],
          optimizedLargeTables: this.optimizedLargeTableCount || 0,
          warnings: [],
          ignoreFilters: [],
        };
      }
      this.lastReport.closedHighCostViews = (this.lastReport.closedHighCostViews || []).concat(closed);
      this.updateStatus();
      if (reason === 'startup' && this.settings.startupNotice) {
        new Notice(`Safe Startup Mediator: closed ${closed.length} high-cost transient views.`);
      }
      if (this.settings.saveLayoutAfterClosingViews) this.saveWorkspaceLayoutSoon();
    }
    return closed;
  }

  saveWorkspaceLayoutSoon() {
    if (this._unloaded) return;
    if (this._saveWorkspaceLayoutTimer) {
      window.clearTimeout(this._saveWorkspaceLayoutTimer);
    }
    this._saveWorkspaceLayoutTimer = window.setTimeout(() => {
      this._saveWorkspaceLayoutTimer = null;
      if (this._unloaded) return;
      try {
        if (typeof this.app.workspace.requestSaveLayout === 'function') {
          this.app.workspace.requestSaveLayout();
        } else if (typeof this.app.workspace.saveLayout === 'function') {
          void this.app.workspace.saveLayout();
        }
      } catch (e) {
        console.warn('[safe-startup-mediator] Failed to request workspace layout save:', e);
      }
    }, 500);
  }

  applyCoreIgnoreFilters() {
    const allowedMaintPrefixes = [
      resolveFolderById('wgw68p7akm', '900.maintenance/910.codey/911.test', this.app) + '/audit-wt',
      resolveFolderById('epnk3p2mt8', '900.maintenance/910.codey/912.vein/912-011.npz', this.app),
      resolveFolderById('8rhnifpzxq', '900.maintenance/910.codey/914.data', this.app),
      resolveFolderById('fncb0becba', '900.maintenance/910.codey/919.logs', this.app),
      resolveFolderById('5tewnjdbnu', '900.maintenance/930.agent/939.logs', this.app),
      resolveFolderById('llmwikilog', '900.maintenance/940.llm-wiki/949.logs', this.app),
    ];
    const allowedMaintPrefixesLow = allowedMaintPrefixes.map((p) => String(p || '').toLowerCase());
    const maintRootPrefixLow = resolveFolderById('q0xak1fez2', '900.Maintenance', this.app).toLowerCase() + '/';
    const resRootPrefixLow = resolveFolderById('ibfhlxj8se', '400.Archive', this.app).toLowerCase() + '/';
    const legacyResPrefixLow = '400.resource/';
    const isAllowedFilter = (f) => {
      if (typeof f !== 'string') return false;
      const fLow = f.toLowerCase();
      return ((!fLow.startsWith(maintRootPrefixLow) && !fLow.startsWith(resRootPrefixLow) && !fLow.startsWith(legacyResPrefixLow)) ||
        allowedMaintPrefixesLow.some((p) => fLow.startsWith(p)));
    };
    const current = (this.app.vault.getConfig('userIgnoreFilters') || []).filter(isAllowedFilter);
    const cleanedManaged = (this.settings.managedIgnoreFilters || []).filter(isAllowedFilter);
    const seenLow = new Set();
    const merged = [];
    for (const raw of [...cleanedManaged, ...current]) {
      const val = String(raw || '').trim();
      const k = val.toLowerCase();
      if (!val || seenLow.has(k)) continue;
      seenLow.add(k);
      merged.push(val);
    }
    const orig = this.app.vault.getConfig('userIgnoreFilters') || [];
    if (JSON.stringify(orig) !== JSON.stringify(merged)) {
      this.app.vault.setConfig('userIgnoreFilters', merged);
      return Math.max(0, merged.length - orig.length);
    }
    return 0;
  }

  async disableCoreOutgoingLinkPane() {
    const path = `${this.app.vault.configDir}/core-plugins.json`;
    const adapter = this.app.vault.adapter;
    if (!(await adapter.exists(path))) return false;

    let data;
    try {
      data = JSON.parse(await adapter.read(path));
    } catch (e) {
      console.warn('[safe-startup-mediator] Cannot parse core-plugins.json:', e);
      return false;
    }

    if (!data || typeof data !== 'object' || data['outgoing-link'] === false) return false;
    data['outgoing-link'] = false;
    await adapter.write(path, JSON.stringify(data, null, 2) + '\n');
    return true;
  }

  installCoreFileExplorerGuard() {
    if (!this.settings.disableCoreFileExplorer) return;
    this.installCoreFileExplorerMenuFilter();
    void this.enforceDisabledCoreFileExplorer('startup');
    this.registerEvent(
      this.app.workspace.on('layout-change', () => {
        if (!this.settings.disableCoreFileExplorer) return;
        const leaves = this.app.workspace.getLeavesOfType('file-explorer') || [];
        if (leaves.length > 0) {
          void this.enforceDisabledCoreFileExplorer('layout-change');
        }
      })
    );
  }

  collectMenuTitles(menu) {
    const out = [];
    if (!menu || !Array.isArray(menu.items)) return out;
    for (const item of menu.items) {
      if (!item) continue;
      if (this.isMenuSeparatorItem(item)) {
        out.push('---');
        continue;
      }
      const title = this.getMenuItemTitle(item);
      out.push(title);
      if (item.submenu) {
        for (const subTitle of this.collectMenuTitles(item.submenu)) {
          out.push(`  > ${subTitle}`);
        }
      }
    }
    return out;
  }

  isMenuSeparatorItem(item) {
    if (!item || typeof item !== 'object') return false;
    if (item.isSeparator === true) return true;
    if (item.dom && item.dom.classList && item.dom.classList.contains('menu-separator')) return true;
    if (!item.title && !item.titleEl && !item.submenu && typeof item.setTitle !== 'function') return true;
    return false;
  }

  getMenuItemTitle(item) {
    if (!item || typeof item !== 'object') return '';
    if (typeof item.title === 'string' && item.title.trim()) return item.title.trim();
    if (item.title && typeof item.title.textContent === 'string' && item.title.textContent.trim()) {
      return item.title.textContent.trim();
    }
    if (item.titleEl && typeof item.titleEl.textContent === 'string' && item.titleEl.textContent.trim()) {
      return item.titleEl.textContent.trim();
    }
    if (item.dom && typeof item.dom.textContent === 'string' && item.dom.textContent.trim()) {
      return item.dom.textContent.trim();
    }
    return '';
  }

  pruneFileExplorerMenuItems(menu) {
    if (!this.settings.disableCoreFileExplorer || !menu || !Array.isArray(menu.items)) return 0;
    let removed = 0;
    const kept = [];
    for (const item of menu.items) {
      if (!item) continue;
      if (item.submenu) {
        removed += this.pruneFileExplorerMenuItems(item.submenu);
      }
      if (!this.isMenuSeparatorItem(item)) {
        const title = this.getMenuItemTitle(item);
        if (title && BLOCKED_FILE_EXPLORER_MENU_RE.test(title)) {
          if (item.dom && item.dom.parentNode) {
            try { item.dom.parentNode.removeChild(item.dom); } catch (e) {}
          }
          removed += 1;
          continue;
        }
      }
      kept.push(item);
    }
    // Clean leading, trailing, or consecutive separators after removals
    const normalized = [];
    for (const item of kept) {
      const isSep = this.isMenuSeparatorItem(item);
      const prevSep = normalized.length > 0 && this.isMenuSeparatorItem(normalized[normalized.length - 1]);
      if (isSep && (normalized.length === 0 || prevSep)) {
        if (item.dom && item.dom.parentNode) {
          try { item.dom.parentNode.removeChild(item.dom); } catch (e) {}
        }
        continue;
      }
      normalized.push(item);
    }
    while (normalized.length > 0 && this.isMenuSeparatorItem(normalized[normalized.length - 1])) {
      const tail = normalized.pop();
      if (tail && tail.dom && tail.dom.parentNode) {
        try { tail.dom.parentNode.removeChild(tail.dom); } catch (e) {}
      }
    }
    if (normalized.length !== menu.items.length) {
      menu.items.length = 0;
      menu.items.push(...normalized);
    }
    return removed;
  }

  installCoreFileExplorerMenuFilter() {
    if (this._fileExplorerMenuFilterInstalled) return;
    this._fileExplorerMenuFilterInstalled = true;
    const plugin = this;
    for (const evtName of ['file-menu', 'files-menu', 'editor-menu']) {
      this.registerEvent(
        this.app.workspace.on(evtName, (menu) => {
          try { plugin.pruneFileExplorerMenuItems(menu); } catch (e) {}
        })
      );
    }
    if (Menu && Menu.prototype) {
      if (typeof Menu.prototype.showAtPosition === 'function' && !this._origMenuShowAtPosition) {
        const origPos = Menu.prototype.showAtPosition;
        this._origMenuShowAtPosition = origPos;
        Menu.prototype.showAtPosition = function (...args) {
          try { plugin.pruneFileExplorerMenuItems(this); } catch (e) {}
          return origPos.apply(this, args);
        };
      }
      if (typeof Menu.prototype.showAtMouseEvent === 'function' && !this._origMenuShowAtMouseEvent) {
        const origMouse = Menu.prototype.showAtMouseEvent;
        this._origMenuShowAtMouseEvent = origMouse;
        Menu.prototype.showAtMouseEvent = function (...args) {
          try { plugin.pruneFileExplorerMenuItems(this); } catch (e) {}
          return origMouse.apply(this, args);
        };
      }
    }
  }

  uninstallCoreFileExplorerMenuFilter() {
    if (Menu && Menu.prototype) {
      if (this._origMenuShowAtPosition) {
        Menu.prototype.showAtPosition = this._origMenuShowAtPosition;
        this._origMenuShowAtPosition = null;
      }
      if (this._origMenuShowAtMouseEvent) {
        Menu.prototype.showAtMouseEvent = this._origMenuShowAtMouseEvent;
        this._origMenuShowAtMouseEvent = null;
      }
    }
    this._fileExplorerMenuFilterInstalled = false;
  }

  async enforceDisabledCoreFileExplorer(reason) {
    if (!this.settings.disableCoreFileExplorer) return false;
    let changed = false;
    try {
      const ip = this.app.internalPlugins;
      const fe = ip && (
        (typeof ip.getPluginById === 'function' && ip.getPluginById('file-explorer'))
        || (ip.plugins && ip.plugins['file-explorer'])
      );
      if (fe && fe.enabled) {
        if (typeof fe.disable === 'function') {
          await fe.disable();
        } else if (typeof ip.setPluginEnabled === 'function') {
          await ip.setPluginEnabled('file-explorer', false);
        }
        changed = true;
      }
    } catch (e) {
      console.warn('[safe-startup-mediator] Failed to disable runtime file-explorer:', reason, e);
    }
    try {
      const leaves = this.app.workspace.getLeavesOfType('file-explorer') || [];
      if (leaves.length > 0) {
        this.app.workspace.detachLeavesOfType('file-explorer');
        changed = true;
      }
    } catch (e) {
      console.warn('[safe-startup-mediator] Failed to detach file-explorer leaves:', reason, e);
    }
    try {
      const cmds = this.app.commands;
      if (cmds && typeof cmds.removeCommand === 'function') {
        for (const cid of ['file-explorer:reveal-active-file', 'file-explorer:open']) {
          try { cmds.removeCommand(cid); } catch (e) {}
        }
      }
    } catch (e) {}
    try {
      const path = `${this.app.vault.configDir}/core-plugins.json`;
      const adapter = this.app.vault.adapter;
      if (await adapter.exists(path)) {
        const data = JSON.parse(await adapter.read(path));
        if (data && typeof data === 'object' && data['file-explorer'] !== false) {
          data['file-explorer'] = false;
          await adapter.write(path, JSON.stringify(data, null, 2) + '\n');
          changed = true;
        }
      }
    } catch (e) {
      console.warn('[safe-startup-mediator] Failed to persist file-explorer=false:', reason, e);
    }
    if (changed) {
      this.saveWorkspaceLayoutSoon();
    }
    return changed;
  }

  async applySmartEnvExclusions() {
    const path = '.smart-env/smart_env.json';
    const adapter = this.app.vault.adapter;
    if (!(await adapter.exists(path))) return false;

    let data;
    try {
      data = JSON.parse(await adapter.read(path));
    } catch (e) {
      console.warn('[safe-startup-mediator] Cannot parse smart_env.json:', e);
      return false;
    }

    if (!data.smart_sources || typeof data.smart_sources !== 'object') data.smart_sources = {};
    const before = JSON.stringify(data.smart_sources);

    data.smart_sources.folder_exclusions = toCsv([
      ...parseCsv(data.smart_sources.folder_exclusions),
      ...this.settings.smartEnvFolderExclusions.map(normalizeFolder),
    ]);
    data.smart_sources.file_exclusions = toCsv([
      ...parseCsv(data.smart_sources.file_exclusions),
      ...this.settings.smartEnvFileExclusions,
    ]);

    const changed = before !== JSON.stringify(data.smart_sources);
    if (changed) {
      await adapter.write(path, JSON.stringify(data, null, 2));
    }
    return changed;
  }

  async pruneSmartEnvCache() {
    const adapter = this.app.vault.adapter;
    const dir = '.smart-env/multi';
    if (!(await adapter.exists(dir))) return 0;

    let listing;
    try {
      listing = await adapter.list(dir);
    } catch (e) {
      console.warn('[safe-startup-mediator] Cannot list Smart Env cache:', e);
      return 0;
    }

    const prefixes = uniq(this.settings.smartEnvFolderExclusions.map(cachePrefixForFolder).filter(Boolean));
    if (!prefixes.length) return 0;

    let removed = 0;
    for (const filePath of listing.files || []) {
      const name = filePath.split('/').pop() || '';
      if (!name.endsWith('.ajson')) continue;
      if (!prefixes.some((prefix) => name.startsWith(prefix))) continue;
      try {
        await adapter.remove(filePath);
        removed++;
      } catch (e) {
        console.warn('[safe-startup-mediator] Failed to remove cache file:', filePath, e);
      }
    }
    return removed;
  }

  async pruneVectorSearchCache() {
    const adapter = this.app.vault.adapter;
    const vectorsPath = '.obsidian/plugins/vector-search/vectors.json';
    if (!(await adapter.exists(vectorsPath))) return 0;

    let vectors;
    try {
      vectors = JSON.parse(await adapter.read(vectorsPath));
    } catch (e) {
      console.warn('[safe-startup-mediator] Cannot parse Vector Search vectors:', e);
      return 0;
    }
    if (!Array.isArray(vectors)) return 0;

    const kept = vectors.filter((entry) => !shouldPruneVectorPath(entry && entry.path));
    const removed = vectors.length - kept.length;
    if (!removed) return 0;

    try {
      await adapter.write(vectorsPath, JSON.stringify(kept));
    } catch (e) {
      console.warn('[safe-startup-mediator] Failed to write Vector Search vectors:', e);
      return 0;
    }

    const dataPath = '.obsidian/plugins/vector-search/data.json';
    try {
      if (await adapter.exists(dataPath)) {
        const data = JSON.parse(await adapter.read(dataPath));
        const fileCount = new Set(kept.map((entry) => normalizePath(entry && entry.path)).filter(Boolean)).size;
        data.lastIndexCount = kept.length;
        data.lastIndexFileCount = fileCount;
        data.maxIndexFileCount = Math.max(Number(data.maxIndexFileCount) || 0, fileCount);
        await adapter.write(dataPath, JSON.stringify(data, null, 2) + '\n');
      }
    } catch (e) {
      console.warn('[safe-startup-mediator] Failed to update Vector Search metadata:', e);
    }

    return removed;
  }

  async readEnabledPluginIds() {
    const path = `${this.app.vault.configDir}/community-plugins.json`;
    try {
      const data = JSON.parse(await this.app.vault.adapter.read(path));
      return Array.isArray(data) ? data : [];
    } catch (e) {
      const enabled = this.app.plugins && this.app.plugins.enabledPlugins;
      if (enabled && typeof enabled.values === 'function') return Array.from(enabled.values());
      return [];
    }
  }

  async detectRiskyCombinations() {
    const enabled = new Set(await this.readEnabledPluginIds());
    const warnings = [];
    for (const group of RISK_GROUPS) {
      const active = group.plugins.filter((id) => enabled.has(id));
      if (active.length > group.limit) {
        warnings.push(`${group.name}: ${active.join(', ')}. ${group.note}`);
      }
    }
    return warnings;
  }

  updateStatus() {
    if (!this.statusEl || !this.lastReport) return;
    const warn = this.lastReport.warnings.length;
    const pruned = this.lastReport.prunedSmartEnvFiles;
    const vectorPruned = this.lastReport.prunedVectorSearchVectors || 0;
    const closed = (this.lastReport.closedHighCostViews || []).length;
    const tables = this.lastReport.optimizedLargeTables || this.optimizedLargeTableCount || 0;
    const long = (this.longTasks || []).length;
    const logs = (this.pluginLogs || []).length;
    this.statusEl.setText(warn ? `SSM ${warn} warnings${tables ? ` T${tables}` : ''}${long ? ` L${long}` : ''}${logs ? ` P${logs}` : ''}` : `SSM ok${pruned ? ` -${pruned}` : ''}${vectorPruned ? ` v${vectorPruned}` : ''}${closed ? ` c${closed}` : ''}${tables ? ` T${tables}` : ''}${long ? ` L${long}` : ''}${logs ? ` P${logs}` : ''}`);
    this.statusEl.title = 'Safe Startup Mediator';
  }
}

class SafeStartupMediatorSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl('h2', { text: 'Safe Startup Mediator' });

    this.addToggle('Run startup work automatically', 'When off, SSM keeps commands available but does not add startup UI, log capture, pruning, or render hooks during Obsidian launch.', 'runStartupWorkOnStartup');
    this.addToggle('Apply core ignore filters', 'Merge managed patterns into Files and links excluded files.', 'applyCoreIgnoreFilters');
    this.addToggle('Apply Smart Env exclusions', 'Merge safe exclusions into .smart-env/smart_env.json.', 'applySmartEnvExclusions');
    this.addToggle('Prune Smart Env cache on startup', 'Remove generated .ajson cache files for excluded folders only.', 'pruneSmartEnvCacheOnStartup');
    this.addToggle('Prune Vector Search cache on startup', 'Remove generated vectors for excluded/generated folders before Vector Search loads.', 'pruneVectorSearchCacheOnStartup');
    this.addToggle('Defer cache pruning until idle', 'Run startup cache cleanup after layout is ready and the renderer has idle time.', 'deferCachePruneUntilIdle');
    this.addToggle('Wait for Obsidian ready before startup work', 'Keep SSM onload minimal; run mediation after layout-ready plus idle delay.', 'deferStartupMediationUntilReady');
    this.addToggle('Wait for metadata cache resolved', 'Treat Obsidian metadata indexing as part of startup before SSM work begins.', 'waitForMetadataCacheResolved');
    this.addToggle('Show startup indexing shield', 'Block early clicks into Settings or plugin views until metadata indexing is quiet or timeout is reached.', 'startupIndexingShield');
    this.addToggle('Disable core outgoing-link pane', 'Emergency bypass only. Leave off for real optimization so the pane remains usable.', 'disableCoreOutgoingLinkPane');
    this.addToggle('Disable core file-explorer permanently', 'Keep Obsidian built-in File Explorer disabled and detach any file-explorer leaf automatically (File Tree Alternative stays active).', 'disableCoreFileExplorer');
    this.addToggle('Apply render containment', 'Apply quality-preserving CSS containment to known heavy workspace views.', 'applyRenderContainment');
    this.addToggle('Optimize large markdown tables', 'Add render-only classes to large rendered tables so CSS can reduce layout and paint cost without changing notes.', 'optimizeLargeMarkdownTables');
    this.addToggle('Observe renderer long tasks', 'Record long renderer stalls with the active view type for diagnosis.', 'observeRendererLongTasks');
    this.addToggle('Capture plugin console logs', 'Copy console log/warn/error/info/debug messages into an in-memory plugin log report.', 'capturePluginLogs');
    this.addToggle('Wait before plugin log capture', 'Avoid wrapping console during Obsidian community-plugin startup; capture logs after SSM startup work begins.', 'deferPluginLogCaptureUntilReady');
    this.addToggle('Persist plugin logs', 'Debounced write of captured logs to .obsidian/plugins/safe-startup-mediator/plugin-logs.json.', 'persistPluginLogs');
    this.addToggle('Mobile plugin guard', 'On Obsidian mobile, block known desktop-only or mobile-unsafe plugins without changing the shared enabled-plugin list.', 'mobilePluginGuard');
    this.addToggle('Mobile guard notices', 'Show a notice when the mobile guard blocks a plugin.', 'mobileGuardNotice');
    this.addToggle('Defer plugin loading', 'Schedule optional staged plugin loading. Other lag protections still run when this is off.', 'deferPluginLoading');
    this.addToggle('Auto-enable deferred plugin IDs', 'When off, SSM never turns disabled plugins back on. Enable only for plugins intentionally disabled for staged startup.', 'autoEnableDeferredPlugins');
    this.addToggle('Keep deferred plugins staged next startup', 'After staged plugins are enabled for this session, keep them out of community-plugins.json so the next restart stages them again.', 'keepDeferredPluginsDisabledForNextStartup');
    this.addToggle('Close high-cost views on startup', 'Emergency bypass only. Leave off for real optimization so user-opened views stay open.', 'closeHighCostViewsOnStartup');
    this.addToggle('Auto-close high-cost views during session', 'Emergency bypass only. Leave off for real optimization so link views stay usable.', 'autoCloseHighCostViewsDuringSession');
    this.addToggle('Save layout after closing views', 'Persist the lean startup layout only when emergency view closing is intentionally enabled.', 'saveLayoutAfterClosingViews');
    this.addToggle('Warn on risky combinations', 'Report likely plugin scanner conflicts without disabling anything.', 'warnOnRiskyCombinations');
    this.addToggle('Startup notice', 'Show a short notice when startup mediation changes anything.', 'startupNotice');
    this.addToggle('Shield bulk vault events', 'During a create/delete/rename burst, pause alwaysUpdateLinks so mass moves do not freeze the renderer.', 'shieldBulkVaultEvents');

    this.addTextarea('Managed core ignore filters', 'One pattern per line.', 'managedIgnoreFilters');
    this.addTextarea('Smart Env folder exclusions', 'One folder per line.', 'smartEnvFolderExclusions');
    this.addTextarea('Smart Env file exclusions', 'One file prefix/pattern per line.', 'smartEnvFileExclusions');
    this.addTextarea('High-cost view types', 'One Obsidian view type per line. These views are closed, not disabled.', 'highCostViewTypes');
    this.addTextarea('Render containment view types', 'One Obsidian view type per line. These views keep full detail but get CSS containment.', 'renderContainmentViewTypes');
    this.addTextarea('Plugin log levels', 'One console level per line: error, warn, info, log, debug.', 'pluginLogLevels');
    this.addTextarea('Mobile-disabled plugin IDs', 'One plugin ID per line. These are blocked only on Obsidian mobile; desktop loading is untouched.', 'mobileDisabledPluginIds');
    this.addTextarea('Deferred plugin IDs', 'One plugin ID per line. Candidate list only unless auto-enable is explicitly on.', 'deferredPluginIds');

    new Setting(containerEl)
      .setName('Long task threshold')
      .setDesc('Renderer stalls longer than this many milliseconds are recorded.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.longTaskThresholdMs)).onChange(async (value) => {
          this.plugin.settings.longTaskThresholdMs = Math.max(50, Number(value) || DEFAULT_SETTINGS.longTaskThresholdMs);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Startup mediation idle delay')
      .setDesc('Milliseconds after Obsidian layout-ready before SSM runs startup work.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.startupMediationIdleDelayMs)).onChange(async (value) => {
          this.plugin.settings.startupMediationIdleDelayMs = Math.max(1000, Number(value) || DEFAULT_SETTINGS.startupMediationIdleDelayMs);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Metadata cache quiet time')
      .setDesc('Milliseconds to wait after metadata-cache resolved before removing the startup indexing shield.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.metadataCacheQuietMs)).onChange(async (value) => {
          this.plugin.settings.metadataCacheQuietMs = Math.max(0, Number(value) || DEFAULT_SETTINGS.metadataCacheQuietMs);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Startup indexing shield max time')
      .setDesc('Maximum milliseconds to keep the startup indexing shield visible if metadata-cache resolved is delayed.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.startupIndexingShieldMaxMs)).onChange(async (value) => {
          this.plugin.settings.startupIndexingShieldMaxMs = Math.max(5000, Number(value) || DEFAULT_SETTINGS.startupIndexingShieldMaxMs);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Plugin log limit')
      .setDesc('Maximum captured plugin log entries kept in memory.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.pluginLogLimit)).onChange(async (value) => {
          this.plugin.settings.pluginLogLimit = Math.max(50, Number(value) || DEFAULT_SETTINGS.pluginLogLimit);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Large table row threshold')
      .setDesc('Rendered markdown tables with at least this many rows get layout/paint optimization classes.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.largeTableRowThreshold)).onChange(async (value) => {
          this.plugin.settings.largeTableRowThreshold = Math.max(20, Number(value) || DEFAULT_SETTINGS.largeTableRowThreshold);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Deferred plugin delay')
      .setDesc('Milliseconds to wait after layout is ready before deferred plugin loading starts.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.deferredPluginDelayMs)).onChange(async (value) => {
          this.plugin.settings.deferredPluginDelayMs = Math.max(1000, Number(value) || DEFAULT_SETTINGS.deferredPluginDelayMs);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Deferred plugin batch size')
      .setDesc('How many deferred plugins to load at once.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.deferredPluginBatchSize)).onChange(async (value) => {
          this.plugin.settings.deferredPluginBatchSize = Math.max(1, Number(value) || DEFAULT_SETTINGS.deferredPluginBatchSize);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('High-cost view close repeats')
      .setDesc('How many times startup view cleanup is retried while plugins finish registering views.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.closeHighCostViewRepeatCount)).onChange(async (value) => {
          this.plugin.settings.closeHighCostViewRepeatCount = Math.max(1, Number(value) || DEFAULT_SETTINGS.closeHighCostViewRepeatCount);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('High-cost view close interval')
      .setDesc('Milliseconds between startup view cleanup retries.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.closeHighCostViewRepeatIntervalMs)).onChange(async (value) => {
          this.plugin.settings.closeHighCostViewRepeatIntervalMs = Math.max(250, Number(value) || DEFAULT_SETTINGS.closeHighCostViewRepeatIntervalMs);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('High-cost view close debounce')
      .setDesc('Milliseconds to wait before closing newly opened high-cost views during the session.')
      .addText((text) => {
        text.setValue(String(this.plugin.settings.highCostViewCloseDebounceMs)).onChange(async (value) => {
          this.plugin.settings.highCostViewCloseDebounceMs = Math.max(100, Number(value) || DEFAULT_SETTINGS.highCostViewCloseDebounceMs);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName('Run now')
      .setDesc('Apply filters, update Smart Env exclusions, prune excluded cache, and show a report.')
      .addButton((button) => {
        button.setButtonText('Run').onClick(async () => {
          await this.plugin.runMediation('settings');
          new ReportModal(this.app, this.plugin.lastReport).open();
        });
      });
  }

  addToggle(name, desc, key) {
    new Setting(this.containerEl)
      .setName(name)
      .setDesc(desc)
      .addToggle((toggle) => {
        toggle.setValue(!!this.plugin.settings[key]).onChange(async (value) => {
          this.plugin.settings[key] = value;
          await this.plugin.saveSettings();
        });
      });
  }

  addTextarea(name, desc, key) {
    new Setting(this.containerEl)
      .setName(name)
      .setDesc(desc)
      .addTextArea((area) => {
        area.inputEl.rows = 8;
        area.inputEl.cols = 48;
        area.setValue((this.plugin.settings[key] || []).join('\n'));
        area.onChange(async (value) => {
          const list = uniq(value.split(/\r?\n/));
          this.plugin.settings[key] = key === 'smartEnvFolderExclusions'
            ? list.map(normalizeFolder).filter(Boolean)
            : list;
          await this.plugin.saveSettings();
        });
      });
  }
}

SafeStartupMediatorPlugin.__ssmTestHelpers = {
  FIREWALL_PREFIXES,
  FIREWALL_EXTENSIONS,
  normalizeVaultChangeKind,
  coalesceEvent,
};

module.exports = SafeStartupMediatorPlugin;
