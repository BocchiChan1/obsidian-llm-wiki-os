'use strict';

const obsidian = require('obsidian');

const SCHEMA_VERSION = 1;
const SAVE_DEBOUNCE_MS = 15000;
const STARTUP_GRACE_MS = 4000;
const LEAF_COOLDOWN_MS = 3000;
const UI_CLICK_COOLDOWN_MS = 8000;
const FILE_SCAN_COOLDOWN_MS = 60000;
const MAX_COOLDOWN_ENTRIES = 2000;
const MAX_SCAN_FILE_BYTES = 524288;
const MAX_DAILY_HISTORY_DAYS = 90;
const MAX_FLUSH_ATTEMPTS = 5;

const DEFAULT_PASSIVE_PLUGIN_IDS = [
  'bases-thumbnail-action',
  'custom-font-loader',
  'emoji-shortcodes',
  'empty-save-guard',
  'folder-note-opener',
  'maintenance-filter',
  'media-speed-controller',
  'obsidian-hider',
  'obsidian-list-callouts',
  'obsidian-minimal-settings',
  'obsidian-outliner',
  'obsidian-sidebar-expand-on-hover',
  'obsidian-style-settings',
  'plugin-usage-tracker',
  'resize-observer-silencer',
  'safe-startup-mediator',
  'smart-link-alias',
  'status-bar-collapse',
  'tag-wrangler',
  'task-alarm',
  'various-complements',
  'vault-site-hub',
  'vault-upstream-patches',
  'vertical-tabs-local-guard',
];

const VIEW_TYPE_TO_PLUGIN = {
  '3d-embed': '3d_embeds',
  'alarm-timer-view': 'alarm-timer',
  'calendar-bases': 'calendar-bases',
  'chronology': 'vault-chronology',
  'chronology-calendar-view': 'vault-chronology',
  'diagram-view': 'drawio-obsidian',
  'drawio': 'drawio-obsidian',
  'excalidraw': 'obsidian-excalidraw-plugin',
  'file-tree-view': 'vault-file-tree',
  'freedraw-pdf': 'vault-freedraw-pdf',
  'vault-freedraw-pdf': 'vault-freedraw-pdf',
  'initiative-tracker-view': 'initiative-tracker',
  'kanban': 'obsidian-kanban',
  'llm-wiki-chat-view': 'llm-wiki-chat',
  'maps': 'maps',
  'markdown-mindmap': 'markdown-mindmap',
  'markmind': 'obsidian-markmind',
  'markwhen': 'markwhen',
  'media-studio-player-view': 'media-studio',
  'memory-palace-3d-view': 'memory-palace-3d',
  'quiet-outline': 'obsidian-quiet-outline',
  'recent-files': 'recent-files-obsidian',
  'rpg-manager': 'rpg-manager',
  'rss-dashboard-view': 'rss-dashboard',
  'solo-rpg-toolkit': 'solo-rpg-toolkit',
  'tasknotes-agenda-view': 'tasknotes',
  'tasknotes-calendar-view': 'tasknotes',
  'tasknotes-kanban-view': 'tasknotes',
  'tasknotes-list-view': 'tasknotes',
  'tasks_timeline_view': 'tasks-calendar-wrapper',
  'tasks-timeline-view': 'tasks-calendar-wrapper',
  'timeline': 'obsidian-timeline',
  'rpg-spaced-repetition': 'rpg-spaced-repetition',
  'rpg-sr-hub': 'rpg-spaced-repetition',
  'vsr-stats-dashboard': 'rpg-spaced-repetition',
  'vscode-editor': 'vscode-editor',
  'zoom-map': 'zoom-map',
};

const DOM_SELECTOR_TO_PLUGIN = [
  ['.ms-view, .ms-note-banner', 'media-studio'],
  ['.ppe-floating-bar, .ppe-injected-action, .ppe-modal', 'pdf-power-enhancer'],
  ['.nofd-status-badge', 'native-os-file-drag'],
  ['[class*="advanced-canvas"], .canvas-menu .clickable-icon[aria-label*="Shape"], .canvas-menu .clickable-icon[aria-label*="Portal"]', 'advanced-canvas'],
  ['.qsp-modal, .qsp-result', 'darlal-switcher-plus'],
];

const CODEBLOCK_TO_PLUGIN = {
  '3d': '3d_embeds',
  '3d-embed': '3d_embeds',
  'activity-graph': 'activity-graph',
  'chronos': 'space-engine',
  'dot': 'obsidian-graphviz',
  'echarts-js': 'grafika',
  'embed3d': '3d_embeds',
  'encounter': 'initiative-tracker',
  'flowchart': 'flowcharts',
  'flowcharts': 'flowcharts',
  'grafika': 'grafika',
  'graphviz': 'obsidian-graphviz',
  'leaflet': 'zoom-map',
  'maps-timeline': 'maps-timeline',
  'markwhen': 'markwhen',
  'plotly': 'space-engine',
  'routine-timeline': 'routine-timeline',
  'rpg-manager': 'rpg-manager',
  'solo-rpg': 'solo-rpg-toolkit',
  'statblock': 'initiative-tracker',
  'stock': 'stock-blocks',
  'stock-block': 'stock-blocks',
  'tasks': 'obsidian-tasks-plugin',
  'timeline': 'space-engine',
  'timeline-labeled': 'space-engine',
  'tradingview': 'tradingview-widget',
  'vocal-growth': 'space-engine',
  'zoommap': 'zoom-map',
};

const FRONTMATTER_TO_PLUGIN = {
  'banner': 'space-engine',
  'excalidraw-plugin': 'obsidian-excalidraw-plugin',
  'kanban-plugin': 'obsidian-kanban',
  'mindmap-plugin': 'obsidian-markmind',
};

const DEFAULT_SETTINGS = {
  lowUseThreshold: 2,
  staleDays: 14,
  trackCodeblocks: true,
  trackSettingsOpens: true,
  passivePluginIds: DEFAULT_PASSIVE_PLUGIN_IDS.slice(),
};

function isoNow(dateObj) {
  const d = dateObj || new Date();
  const pad = (n) => String(n).padStart(2, '0');
  const tzMin = -d.getTimezoneOffset();
  const sign = tzMin >= 0 ? '+' : '-';
  const absTz = Math.abs(tzMin);
  const tzh = pad(Math.floor(absTz / 60));
  const tzm = pad(absTz % 60);
  return (
    d.getFullYear() +
    '-' +
    pad(d.getMonth() + 1) +
    '-' +
    pad(d.getDate()) +
    'T' +
    pad(d.getHours()) +
    ':' +
    pad(d.getMinutes()) +
    ':' +
    pad(d.getSeconds()) +
    sign +
    tzh +
    ':' +
    tzm
  );
}

function dayKey(dateObj) {
  const d = dateObj || new Date();
  const pad = (n) => String(n).padStart(2, '0');
  return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
}

function createEmptyRecord(nowIso) {
  return {
    used: false,
    views: 0,
    commands: 0,
    leafViews: 0,
    codeblockViews: 0,
    uiClicks: 0,
    settingsOpens: 0,
    sessionsSeen: 0,
    firstSeenAt: nowIso,
    lastUsedAt: null,
    lastEvent: null,
    daily: {},
  };
}

function createEmptyStore(nowIso) {
  return {
    schemaVersion: SCHEMA_VERSION,
    trackingStartedAt: nowIso,
    lastSavedAt: nowIso,
    sessionCount: 0,
    settings: {
      lowUseThreshold: DEFAULT_SETTINGS.lowUseThreshold,
      staleDays: DEFAULT_SETTINGS.staleDays,
      trackCodeblocks: DEFAULT_SETTINGS.trackCodeblocks,
      trackSettingsOpens: DEFAULT_SETTINGS.trackSettingsOpens,
      passivePluginIds: DEFAULT_PASSIVE_PLUGIN_IDS.slice(),
    },
    plugins: {},
  };
}

function normalizeStore(raw, nowIso) {
  const base = createEmptyStore(nowIso);
  if (!raw || typeof raw !== 'object') {
    return base;
  }
  base.trackingStartedAt =
    typeof raw.trackingStartedAt === 'string' && raw.trackingStartedAt
      ? raw.trackingStartedAt
      : nowIso;
  base.lastSavedAt = typeof raw.lastSavedAt === 'string' ? raw.lastSavedAt : nowIso;
  base.sessionCount = Number.isFinite(raw.sessionCount) ? Math.max(0, Math.floor(raw.sessionCount)) : 0;

  if (raw.settings && typeof raw.settings === 'object') {
    if (Number.isFinite(raw.settings.lowUseThreshold)) {
      base.settings.lowUseThreshold = Math.max(0, Math.floor(raw.settings.lowUseThreshold));
    }
    if (Number.isFinite(raw.settings.staleDays)) {
      base.settings.staleDays = Math.max(1, Math.floor(raw.settings.staleDays));
    }
    if (typeof raw.settings.trackCodeblocks === 'boolean') {
      base.settings.trackCodeblocks = raw.settings.trackCodeblocks;
    }
    if (typeof raw.settings.trackSettingsOpens === 'boolean') {
      base.settings.trackSettingsOpens = raw.settings.trackSettingsOpens;
    }
    if (Array.isArray(raw.settings.passivePluginIds)) {
      base.settings.passivePluginIds = Array.from(
        new Set(raw.settings.passivePluginIds.filter((x) => typeof x === 'string' && x.trim()))
      ).sort();
    }
  }

  if (raw.plugins && typeof raw.plugins === 'object') {
    for (const [pid, rec] of Object.entries(raw.plugins)) {
      if (!pid || !rec || typeof rec !== 'object') continue;
      const clean = createEmptyRecord(
        typeof rec.firstSeenAt === 'string' ? rec.firstSeenAt : nowIso
      );
      clean.views = Math.max(0, Number(rec.views) || 0);
      clean.used = clean.views > 0;
      clean.commands = Math.max(0, Number(rec.commands) || 0);
      clean.leafViews = Math.max(0, Number(rec.leafViews) || 0);
      clean.codeblockViews = Math.max(0, Number(rec.codeblockViews) || 0);
      clean.uiClicks = Math.max(0, Number(rec.uiClicks) || 0);
      clean.settingsOpens = Math.max(0, Number(rec.settingsOpens) || 0);
      clean.sessionsSeen = Math.max(0, Number(rec.sessionsSeen) || 0);
      clean.lastUsedAt = typeof rec.lastUsedAt === 'string' ? rec.lastUsedAt : null;
      clean.lastEvent = typeof rec.lastEvent === 'string' ? rec.lastEvent : null;
      if (rec.daily && typeof rec.daily === 'object') {
        for (const [dk, cnt] of Object.entries(rec.daily)) {
          if (/^\d{4}-\d{2}-\d{2}$/.test(dk) && Number(cnt) > 0) {
            clean.daily[dk] = Math.floor(Number(cnt));
          }
        }
      }
      base.plugins[pid] = clean;
    }
  }
  return base;
}

function pruneDailyHistory(daily, nowDate) {
  if (!daily || typeof daily !== 'object') return;
  const cutoffMs = (nowDate || new Date()).getTime() - MAX_DAILY_HISTORY_DAYS * 86400000;
  for (const key of Object.keys(daily)) {
    const parsed = Date.parse(key + 'T00:00:00Z');
    if (Number.isNaN(parsed) || parsed < cutoffMs) {
      delete daily[key];
    }
  }
}

function resolvePluginIdFromCommand(commandId, installedIds) {
  if (!commandId || typeof commandId !== 'string' || !installedIds) return null;
  const idx = commandId.indexOf(':');
  if (idx <= 0) return null;
  const prefix = commandId.slice(0, idx);
  if (installedIds.has(prefix)) return prefix;
  for (const pid of installedIds) {
    if (commandId.startsWith(pid + ':') || commandId.startsWith(pid + '-')) {
      return pid;
    }
  }
  return null;
}

function resolvePluginIdFromViewType(vtype, installedIds) {
  if (!vtype || !installedIds) return null;
  const low = String(vtype).toLowerCase();
  if (!low || low === 'markdown' || low === 'empty' || low === 'backlink' || low === 'outgoing-link' || low === 'file-explorer' || low === 'search' || low === 'outline' || low === 'tag' || low === 'bookmarks') {
    return null;
  }
  if (installedIds.has(vtype)) return vtype;
  if (installedIds.has(low)) return low;
  if (VIEW_TYPE_TO_PLUGIN[low] && installedIds.has(VIEW_TYPE_TO_PLUGIN[low])) {
    return VIEW_TYPE_TO_PLUGIN[low];
  }
  const sortedEntries = Object.entries(VIEW_TYPE_TO_PLUGIN).sort((a, b) => b[0].length - a[0].length);
  for (const [k, pid] of sortedEntries) {
    if (low.includes(k) && installedIds.has(pid)) {
      return pid;
    }
  }
  for (const pid of installedIds) {
    const pidLow = pid.toLowerCase();
    if (low === pidLow || low.startsWith(pidLow + '-') || low.startsWith(pidLow + '_')) {
      return pid;
    }
  }
  return null;
}

function resolvePluginIdFromView(view, installedIds) {
  if (!view || !installedIds) return null;
  try {
    const directId = view.plugin && view.plugin.manifest && view.plugin.manifest.id;
    if (directId && installedIds.has(directId)) return directId;
  } catch (_err) {
    // Ignore restricted getters
  }
  let vtype = '';
  try {
    vtype = typeof view.getViewType === 'function' ? String(view.getViewType() || '') : '';
  } catch (_err) {
    vtype = '';
  }
  return resolvePluginIdFromViewType(vtype, installedIds);
}

function extractCodeblockLanguages(markdownText) {
  const langs = new Set();
  if (!markdownText || typeof markdownText !== 'string') return langs;
  const re = /^[ \t]*`{3,}([a-zA-Z0-9_-]+)/gm;
  let match = re.exec(markdownText);
  while (match !== null) {
    langs.add(match[1].toLowerCase());
    match = re.exec(markdownText);
  }
  return langs;
}

function resolvePluginsFromNoteSignals(langs, frontmatter, fileExt, installedIds, rawText) {
  const hits = new Set();
  if (!installedIds) return hits;

  if (langs) {
    for (const lang of langs) {
      const mapped = CODEBLOCK_TO_PLUGIN[lang];
      if (mapped && installedIds.has(mapped)) {
        hits.add(mapped);
      } else if (installedIds.has(lang)) {
        hits.add(lang);
      }
    }
  }

  if (frontmatter && typeof frontmatter === 'object') {
    for (const [fmKey, pid] of Object.entries(FRONTMATTER_TO_PLUGIN)) {
      if (Object.prototype.hasOwnProperty.call(frontmatter, fmKey) && installedIds.has(pid)) {
        hits.add(pid);
      }
    }
  }

  const extLow = String(fileExt || '').toLowerCase();
  if (extLow === 'base') {
    for (const basePid of ['calendar-bases', 'maps', 'bases-thumbnail-action']) {
      if (installedIds.has(basePid)) {
        hits.add(basePid);
      }
    }
  }

  if (extLow === 'canvas' && installedIds.has('advanced-canvas') && typeof rawText === 'string') {
    if (
      rawText.includes('"styleAttributes"') ||
      rawText.includes('"portalToFile"') ||
      rawText.includes('"isStartNode"') ||
      rawText.includes('"shape"')
    ) {
      hits.add('advanced-canvas');
    }
  }

  return hits;
}

function daysSinceIso(isoStr, nowDate) {
  if (!isoStr) return null;
  const parsed = Date.parse(isoStr);
  if (Number.isNaN(parsed)) return null;
  const diff = ((nowDate || new Date()).getTime() - parsed) / 86400000;
  return Math.max(0, Math.floor(diff));
}

function classifyPluginUsage(info, record, settings, nowDate) {
  if (!info.enabled) {
    return { status: 'disabled', label: '비활성', used: Boolean(record.views > 0), daysUnused: daysSinceIso(record.lastUsedAt, nowDate) };
  }
  const passiveSet = new Set(settings.passivePluginIds || []);
  const daysUnused = daysSinceIso(record.lastUsedAt, nowDate);
  const total = Number(record.views) || 0;
  if (passiveSet.has(info.id)) {
    return { status: 'passive', label: '패시브(상시)', used: total > 0, daysUnused };
  }
  if (total === 0) {
    return { status: 'unused', label: '미사용 (기능 미실행)', used: false, daysUnused: null };
  }
  const lowThresh = Number.isFinite(settings.lowUseThreshold) ? settings.lowUseThreshold : 2;
  const staleDays = Number.isFinite(settings.staleDays) ? settings.staleDays : 14;
  if (total <= lowThresh || (daysUnused !== null && daysUnused >= staleDays)) {
    return { status: 'low', label: '저사용', used: true, daysUnused };
  }
  return { status: 'active', label: '기능 사용중', used: true, daysUnused };
}

function buildUsageRows(manifests, enabledSet, store, nowDate) {
  const rows = [];
  const allIds = new Set(Object.keys(manifests || {}));
  for (const id of allIds) {
    const mf = manifests[id] || {};
    const enabled = Boolean(enabledSet && enabledSet.has(id));
    const rec = (store.plugins && store.plugins[id]) || createEmptyRecord(store.trackingStartedAt);
    const info = {
      id,
      name: mf.name || id,
      author: mf.author || '',
      version: mf.version || '',
      enabled,
    };
    const cls = classifyPluginUsage(info, rec, store.settings || DEFAULT_SETTINGS, nowDate);
    rows.push({
      ...info,
      used: cls.used,
      status: cls.status,
      statusLabel: cls.label,
      daysUnused: cls.daysUnused,
      views: rec.views || 0,
      commands: rec.commands || 0,
      leafViews: rec.leafViews || 0,
      codeblockViews: rec.codeblockViews || 0,
      uiClicks: rec.uiClicks || 0,
      settingsOpens: rec.settingsOpens || 0,
      sessionsSeen: rec.sessionsSeen || 0,
      firstSeenAt: rec.firstSeenAt || store.trackingStartedAt,
      lastUsedAt: rec.lastUsedAt || null,
      lastEvent: rec.lastEvent || null,
    });
  }
  return rows;
}

function formatRelativeTime(isoStr, nowDate) {
  if (!isoStr) return '기록 없음';
  const parsed = Date.parse(isoStr);
  if (Number.isNaN(parsed)) return '기록 없음';
  const diffSec = Math.max(0, Math.floor(((nowDate || new Date()).getTime() - parsed) / 1000));
  if (diffSec < 60) return '방금 전';
  if (diffSec < 3600) return Math.floor(diffSec / 60) + '분 전';
  if (diffSec < 86400) return Math.floor(diffSec / 3600) + '시간 전';
  return Math.floor(diffSec / 86400) + '일 전';
}

function renderMarkdownReport(rows, store, nowDate) {
  const nowStr = isoNow(nowDate);
  const summary = {
    total: rows.length,
    enabled: rows.filter((r) => r.enabled).length,
    unused: rows.filter((r) => r.status === 'unused').length,
    low: rows.filter((r) => r.status === 'low').length,
    active: rows.filter((r) => r.status === 'active').length,
    passive: rows.filter((r) => r.status === 'passive').length,
    disabled: rows.filter((r) => r.status === 'disabled').length,
    totalViews: rows.reduce((acc, r) => acc + r.views, 0),
  };

  const lines = [
    '### 1. 옵시디언 플러그인 기능 사용 여부 · 미사용 분석 리포트',
    '',
    `- **생성 시각**: \`${nowStr}\``,
    `- **추적 시작**: \`${store.trackingStartedAt}\` (누적 세션 \`${store.sessionCount}\`회 · 시작 시 자동 복원 탭 제외, 실제 기능 사용만 집계)`,
    `- **전체 플러그인**: \`${summary.total}\`개 (활성 \`${summary.enabled}\` · 비활성 \`${summary.disabled}\`)`,
    `- **기능 사용 분류**: 미사용(0회) \`${summary.unused}\`개 · 저사용 \`${summary.low}\`개 · 활발 사용 \`${summary.active}\`개 · 패시브(상시) \`${summary.passive}\`개`,
    `- **누적 기능 사용 횟수**: \`${summary.totalViews}\`회`,
    '',
    '### 2. 정리 후보 (기능 미사용 0회 · 저사용 플러그인)',
    '',
    '| 기능 사용 여부 | 플러그인 | ID | 제작자 | 사용 횟수 | 세부(명령/뷰/블록/UI) | 마지막 사용 |',
    '|:---|:---|:---|:---|---:|:---|:---|',
  ];

  const candidates = rows
    .filter((r) => r.status === 'unused' || r.status === 'low')
    .sort((a, b) => a.views - b.views || a.name.localeCompare(b.name));

  if (candidates.length === 0) {
    lines.push('| - | 정리 후보 없음 | - | - | 0 | - | - |');
  } else {
    for (const r of candidates) {
      const detail = `${r.commands}/${r.leafViews}/${r.codeblockViews}/${r.uiClicks}`;
      const usedMark = r.used ? `사용함 (${r.statusLabel})` : '미사용';
      lines.push(
        `| ${usedMark} | ${r.name} | \`${r.id}\` | ${r.author || '-'} | ${r.views} | ${detail} | ${r.lastUsedAt || '기록 없음'} |`
      );
    }
  }

  lines.push('', '### 3. 전체 플러그인 기능 사용 현황 (사용 적은순)', '');
  lines.push('| 상태 | 기능 사용 | 플러그인 | ID | 제작자 | 사용 횟수 | 세부(명령/뷰/블록/UI) | 설정열람 | 마지막 사용 |');
  lines.push('|:---|:---|:---|:---|:---|---:|:---|---:|:---|');

  const allSorted = rows.slice().sort((a, b) => a.views - b.views || a.name.localeCompare(b.name));
  for (const r of allSorted) {
    const detail = `${r.commands}/${r.leafViews}/${r.codeblockViews}/${r.uiClicks}`;
    lines.push(
      `| ${r.statusLabel} | ${r.used ? '사용함' : '미사용'} | ${r.name} | \`${r.id}\` | ${r.author || '-'} | ${r.views} | ${detail} | ${r.settingsOpens} | ${r.lastUsedAt || '기록 없음'} |`
    );
  }

  return lines.join('\n') + '\n';
}

class PluginUsageReportModal extends obsidian.Modal {
  constructor(app, plugin) {
    super(app);
    this.plugin = plugin;
    this.filterStatus = 'all';
    this.sortBy = 'views-asc';
    this.searchQuery = '';
    this.resetArmed = false;
    this._closed = false;
    this._openGen = 0;
    this._resetting = false;
    this._saving = false;
    this._exporting = false;
    this._togglingPassive = new Set();
    this._resetConfirmTimer = null;
  }

  _clearResetConfirmTimer() {
    if (this._resetConfirmTimer !== null && this._resetConfirmTimer !== undefined) {
      if (typeof window !== 'undefined' && typeof window.clearTimeout === 'function') {
        window.clearTimeout(this._resetConfirmTimer);
      } else {
        clearTimeout(this._resetConfirmTimer);
      }
      this._resetConfirmTimer = null;
    }
  }

  onOpen() {
    this._closed = false;
    this._openGen += 1;
    this._clearResetConfirmTimer();
    this.resetArmed = false;
    this._resetting = false;
    this._saving = false;
    this._exporting = false;
    this._togglingPassive.clear();
    this.modalEl.addClass('put-modal');
    this.render();
  }

  onClose() {
    this._closed = true;
    this._openGen += 1;
    this._clearResetConfirmTimer();
    this.resetArmed = false;
    this._resetting = false;
    this._saving = false;
    this._exporting = false;
    this._togglingPassive.clear();
    if (this.plugin && this.plugin._activeModal === this) {
      this.plugin._activeModal = null;
    }
    this.contentEl.empty();
  }

  render() {
    if (this._closed) return;
    const gen = this._openGen;
    const { contentEl } = this;
    contentEl.empty();

    const nowDate = new Date();
    const rows = this.plugin.getUsageRows(nowDate);
    const counts = {
      all: rows.length,
      enabled: rows.filter((r) => r.enabled).length,
      unused: rows.filter((r) => r.status === 'unused').length,
      low: rows.filter((r) => r.status === 'low').length,
      active: rows.filter((r) => r.status === 'active').length,
      passive: rows.filter((r) => r.status === 'passive').length,
      disabled: rows.filter((r) => r.status === 'disabled').length,
      totalViews: rows.reduce((acc, r) => acc + r.views, 0),
    };

    const header = contentEl.createDiv({ cls: 'put-header' });
    const titleWrap = header.createDiv({ cls: 'put-title-wrap' });
    titleWrap.createEl('h2', { text: '플러그인 기능 사용 여부 · 미사용 분석기' });
    const startedDate = (this.plugin.store.trackingStartedAt || '').slice(0, 10);
    titleWrap.createDiv({
      cls: 'put-subtitle',
      text: `추적 시작 ${startedDate} · 세션 ${this.plugin.store.sessionCount}회 · 누적 기능 실행 ${counts.totalViews}회 (시작 시 열린 탭 자동복원은 미집계)`,
    });

    const actions = header.createDiv({ cls: 'put-header-actions' });
    const saveBtn = actions.createEl('button', { text: '지금 저장' });
    saveBtn.addEventListener('click', async () => {
      if (this._closed || this._saving) return;
      this._saving = true;
      saveBtn.disabled = true;
      try {
        await this.plugin.flushNow();
        new obsidian.Notice('플러그인 기능 사용 기록을 저장했습니다.');
        if (!this._closed && this._openGen === gen) this.render();
      } catch (_err) {
        new obsidian.Notice('플러그인 기능 사용 기록 저장에 실패했습니다.');
      } finally {
        this._saving = false;
        saveBtn.disabled = false;
      }
    });

    const copyBtn = actions.createEl('button', { text: '마크다운 복사' });
    copyBtn.addEventListener('click', async () => {
      const md = renderMarkdownReport(rows, this.plugin.store, new Date());
      try {
        await navigator.clipboard.writeText(md);
        new obsidian.Notice('플러그인 기능 사용 리포트를 클립보드에 복사했습니다.');
      } catch (_err) {
        new obsidian.Notice('클립보드 복사에 실패했습니다.');
      }
    });

    const exportBtn = actions.createEl('button', { text: '볼트 리포트 저장', cls: 'mod-cta' });
    exportBtn.addEventListener('click', async () => {
      if (this._closed || this._exporting) return;
      this._exporting = true;
      exportBtn.disabled = true;
      try {
        await this.plugin.exportMarkdownReport();
      } catch (_err) {
        new obsidian.Notice('볼트 리포트 저장에 실패했습니다.');
      } finally {
        this._exporting = false;
        exportBtn.disabled = false;
      }
    });

    const resetBtn = actions.createEl('button', {
      text: this.resetArmed ? '정말 초기화 (클릭)' : '기록 초기화',
      cls: this.resetArmed ? 'mod-warning' : '',
    });
    resetBtn.addEventListener('click', async () => {
      if (this._closed || this._resetting) return;
      try {
        if (!this.resetArmed) {
          this.resetArmed = true;
          this._clearResetConfirmTimer();
          this.render();
          this._resetConfirmTimer = window.setTimeout(() => {
            this._resetConfirmTimer = null;
            if (!this._closed && this._openGen === gen && this.resetArmed && !this._resetting) {
              this.resetArmed = false;
              this.render();
            }
          }, 5000);
          return;
        }
        this._resetting = true;
        resetBtn.disabled = true;
        this._clearResetConfirmTimer();
        this.resetArmed = false;
        await this.plugin.resetUsageData();
        new obsidian.Notice('플러그인 기능 사용 기록을 초기화했습니다.');
        if (!this._closed && this._openGen === gen) this.render();
      } catch (_err) {
        new obsidian.Notice('플러그인 기능 사용 기록 초기화에 실패했습니다.');
      } finally {
        this._resetting = false;
        resetBtn.disabled = false;
      }
    });

    const kpiGrid = contentEl.createDiv({ cls: 'put-kpi-grid' });
    const kpiSpecs = [
      { key: 'all', label: '전체 설치 (활성)', value: `${counts.all} (${counts.enabled})`, tone: '' },
      { key: 'unused', label: '기능 미사용 (0회)', value: String(counts.unused), tone: 'put-tone-unused' },
      { key: 'low', label: '저사용 후보', value: String(counts.low), tone: 'put-tone-low' },
      { key: 'active', label: '기능 사용중', value: String(counts.active), tone: 'put-tone-active' },
      { key: 'passive', label: '패시브(상시형)', value: String(counts.passive), tone: '' },
      { key: 'disabled', label: '비활성', value: String(counts.disabled), tone: '' },
    ];
    for (const spec of kpiSpecs) {
      const card = kpiGrid.createDiv({
        cls: `put-kpi-card ${spec.tone} ${this.filterStatus === spec.key ? 'is-selected' : ''}`,
      });
      card.createDiv({ cls: 'put-kpi-label', text: spec.label });
      card.createDiv({ cls: 'put-kpi-value', text: spec.value });
      card.addEventListener('click', () => {
        this.filterStatus = spec.key;
        this.render();
      });
    }

    const controls = contentEl.createDiv({ cls: 'put-controls' });
    const searchInput = controls.createEl('input', {
      type: 'search',
      cls: 'put-search-input',
      placeholder: '플러그인명 · ID · 제작자 검색...',
    });
    searchInput.value = this.searchQuery;
    searchInput.addEventListener('input', () => {
      this.searchQuery = searchInput.value;
      this.renderTableOnly(tableWrap, rows, nowDate);
    });

    const sortSelect = controls.createEl('select', { cls: 'dropdown' });
    const sortOptions = [
      ['views-asc', '사용 적은순 (안 쓰는 것 우선)'],
      ['views-desc', '사용 많은순'],
      ['recent-desc', '최근 사용순'],
      ['name-asc', '이름순'],
      ['author-asc', '제작자순'],
    ];
    for (const [val, label] of sortOptions) {
      const opt = sortSelect.createEl('option', { value: val, text: label });
      if (val === this.sortBy) opt.selected = true;
    }
    sortSelect.addEventListener('change', () => {
      this.sortBy = sortSelect.value;
      this.renderTableOnly(tableWrap, rows, nowDate);
    });

    const filterBar = contentEl.createDiv({ cls: 'put-filter-bar' });
    const chips = [
      ['all', `전체 (${counts.all})`],
      ['unused', `미사용 0회 (${counts.unused})`],
      ['low', `저사용 (${counts.low})`],
      ['active', `사용중 (${counts.active})`],
      ['passive', `패시브 (${counts.passive})`],
      ['disabled', `비활성 (${counts.disabled})`],
    ];
    for (const [key, label] of chips) {
      const chip = filterBar.createEl('button', {
        cls: `put-chip ${this.filterStatus === key ? 'is-active' : ''}`,
        text: label,
      });
      chip.addEventListener('click', () => {
        this.filterStatus = key;
        this.render();
      });
    }

    const tableWrap = contentEl.createDiv({ cls: 'put-table-wrap' });
    this.renderTableOnly(tableWrap, rows, nowDate);

    contentEl.createDiv({
      cls: 'put-footer-note',
      text: '집계 기준 = 플러그인 명령 실행 + 사용자가 직접 연/조작한 전용 뷰 + 플러그인 UI/툴바 클릭 + 노트 내 전용 블록/캔버스 기능 사용 (단순 설치·시작 시 자동복원 탭·설정 탭 열람 제외)',
    });
  }

  renderTableOnly(tableWrap, rows, nowDate) {
    tableWrap.empty();
    const q = this.searchQuery.trim().toLowerCase();
    let filtered = rows.filter((r) => {
      if (this.filterStatus !== 'all' && r.status !== this.filterStatus) return false;
      if (!q) return true;
      return (
        r.name.toLowerCase().includes(q) ||
        r.id.toLowerCase().includes(q) ||
        (r.author || '').toLowerCase().includes(q)
      );
    });

    filtered = filtered.slice().sort((a, b) => {
      if (this.sortBy === 'views-asc') return a.views - b.views || a.name.localeCompare(b.name);
      if (this.sortBy === 'views-desc') return b.views - a.views || a.name.localeCompare(b.name);
      if (this.sortBy === 'recent-desc') {
        const ta = a.lastUsedAt ? Date.parse(a.lastUsedAt) : 0;
        const tb = b.lastUsedAt ? Date.parse(b.lastUsedAt) : 0;
        return tb - ta || b.views - a.views;
      }
      if (this.sortBy === 'author-asc') {
        return (a.author || 'zzz').localeCompare(b.author || 'zzz') || a.name.localeCompare(b.name);
      }
      return a.name.localeCompare(b.name);
    });

    if (filtered.length === 0) {
      tableWrap.createDiv({ cls: 'put-empty', text: '조건에 맞는 플러그인이 없습니다.' });
      return;
    }

    const table = tableWrap.createEl('table', { cls: 'put-table' });
    const thead = table.createEl('thead');
    const headRow = thead.createEl('tr');
    for (const h of ['플러그인 / ID / 제작자', '기능 사용 여부', '사용 횟수', '세부 내역', '마지막 사용', '동작']) {
      headRow.createEl('th', { text: h });
    }

    const tbody = table.createEl('tbody');
    const passiveSet = new Set(this.plugin.store.settings.passivePluginIds || []);

    for (const row of filtered) {
      const tr = tbody.createEl('tr');

      const nameTd = tr.createEl('td');
      nameTd.createDiv({ cls: 'put-plugin-name', text: row.name });
      nameTd.createDiv({
        cls: 'put-plugin-meta',
        text: `${row.id} · author: ${row.author || '-'}`,
      });

      const statusTd = tr.createEl('td');
      statusTd.createSpan({
        cls: `put-badge put-badge-${row.status}`,
        text: row.statusLabel,
      });

      tr.createEl('td', { cls: 'put-count-cell', text: `${row.views}회` });

      const detailTd = tr.createEl('td');
      detailTd.createDiv({
        cls: 'put-breakdown',
        text: `명령 ${row.commands} · 뷰 ${row.leafViews} · 블록 ${row.codeblockViews} · UI ${row.uiClicks}`,
      });
      if (row.settingsOpens > 0) {
        detailTd.createDiv({
          cls: 'put-breakdown',
          text: `설정 열람 ${row.settingsOpens}회`,
        });
      }

      const lastTd = tr.createEl('td');
      lastTd.createDiv({ cls: 'put-last-used', text: formatRelativeTime(row.lastUsedAt, nowDate) });
      if (row.lastEvent) {
        const evEl = lastTd.createDiv({ cls: 'put-last-event', text: row.lastEvent });
        evEl.setAttribute('title', row.lastEvent);
      }

      const actTd = tr.createEl('td');
      const actWrap = actTd.createDiv({ cls: 'put-row-actions' });

      const openSettingBtn = actWrap.createEl('button', { cls: 'put-mini-btn', text: '설정' });
      openSettingBtn.addEventListener('click', () => {
        this.plugin.openPluginSettings(row.id);
      });

      if (row.enabled) {
        const isPassive = passiveSet.has(row.id);
        const togglePassiveBtn = actWrap.createEl('button', {
          cls: 'put-mini-btn',
          text: isPassive ? '상시 해제' : '상시 지정',
        });
        const gen = this._openGen;
        togglePassiveBtn.addEventListener('click', async () => {
          if (this._closed || this._togglingPassive.has(row.id)) return;
          this._togglingPassive.add(row.id);
          togglePassiveBtn.disabled = true;
          try {
            await this.plugin.togglePassivePlugin(row.id);
            if (!this._closed && this._openGen === gen) this.render();
          } catch (_err) {
            new obsidian.Notice('패시브 설정 변경에 실패했습니다.');
          } finally {
            this._togglingPassive.delete(row.id);
            togglePassiveBtn.disabled = false;
          }
        });
      }
    }
  }
}

class PluginUsageSettingTab extends obsidian.PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();

    containerEl.createEl('h2', { text: 'Plugin Usage Tracker (플러그인 기능 사용 기록)' });

    new obsidian.Setting(containerEl)
      .setName('플러그인 기능 사용 · 미사용 리포트 열기')
      .setDesc('실제로 기능을 실행·조작한 플러그인과 한 번도 안 쓴(0회) 플러그인을 한눈에 확인합니다.')
      .addButton((btn) =>
        btn
          .setButtonText('리포트 열기')
          .setCta()
          .onClick(() => {
            this.plugin.openReportModal();
          })
      );

    new obsidian.Setting(containerEl)
      .setName('저사용 판정 횟수 기준')
      .setDesc('누적 기능 사용 횟수가 이 횟수 이하인 활성 플러그인을 저사용으로 분류합니다 (기본: 2회).')
      .addText((text) =>
        text
          .setValue(String(this.plugin.store.settings.lowUseThreshold))
          .onChange((val) => {
            const parsed = parseInt(val, 10);
            if (!Number.isNaN(parsed) && parsed >= 0) {
              this.plugin.store.settings.lowUseThreshold = parsed;
              this.plugin.scheduleSave();
            }
          })
      );

    new obsidian.Setting(containerEl)
      .setName('장기 미사용 경고 일수')
      .setDesc('마지막 기능 사용 이후 이 일수 이상 경과하면 저사용/방치 후보로 표시합니다 (기본: 14일).')
      .addText((text) =>
        text
          .setValue(String(this.plugin.store.settings.staleDays))
          .onChange((val) => {
            const parsed = parseInt(val, 10);
            if (!Number.isNaN(parsed) && parsed >= 1) {
              this.plugin.store.settings.staleDays = parsed;
              this.plugin.scheduleSave();
            }
          })
      );

    new obsidian.Setting(containerEl)
      .setName('노트 전용 블록 · 캔버스 기능 추적')
      .setDesc('직접 연 노트·캔버스 안의 플러그인 전용 기능(tasks, plotly, advanced-canvas 등) 사용 여부를 집계합니다.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.store.settings.trackCodeblocks)).onChange((val) => {
          this.plugin.store.settings.trackCodeblocks = val;
          this.plugin.scheduleSave();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('설정 탭 열람 횟수 별도 기록')
      .setDesc('플러그인 설정 화면 열람은 실제 기능 사용 여부와 분리하여 별도 지표로 집계합니다.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.store.settings.trackSettingsOpens)).onChange((val) => {
          this.plugin.store.settings.trackSettingsOpens = val;
          this.plugin.scheduleSave();
        })
      );
  }
}

class PluginUsageTrackerPlugin extends obsidian.Plugin {
  async onload() {
    this._unloaded = false;
    const nowIso = isoNow();
    const loaded = await this.loadData();
    if (this._unloaded) return;
    this.store = normalizeStore(loaded, nowIso);
    this.store.sessionCount += 1;

    this._dirty = true;
    this._saveTimer = null;
    this._flushing = false;
    this._flushPromise = null;
    this._inCommandHook = false;
    this._readyAtMs = Date.now() + STARTUP_GRACE_MS;
    this._lastActiveLeaf = null;
    this._leafCooldown = new Map();
    this._uiClickCooldown = new Map();
    this._fileScanCooldown = new Map();
    this._ribbonLabelMap = new Map();
    this._origExecById = null;
    this._wrappedExecById = null;
    this._origExecCmd = null;
    this._wrappedExecCmd = null;
    this._origOpenTabById = null;
    this._wrappedOpenTabById = null;
    this._boundBeforeUnload = null;
    this._boundVisibility = null;
    this._activeModal = null;

    this.addRibbonIcon('bar-chart-2', '플러그인 기능 사용 · 미사용 분석기', () => {
      this.openReportModal();
    });

    this.addCommand({
      id: 'open-usage-report',
      name: '플러그인 기능 사용 · 미사용 리포트 열기',
      callback: () => this.openReportModal(),
    });

    this.addCommand({
      id: 'quick-unused-notice',
      name: '미사용 플러그인 요약 알림 보기',
      callback: () => this.showQuickUnusedNotice(),
    });

    this.addCommand({
      id: 'flush-usage-now',
      name: '플러그인 기능 사용 기록 지금 저장',
      callback: async () => {
        try {
          await this.flushNow();
          new obsidian.Notice('플러그인 기능 사용 기록을 저장했습니다.');
        } catch (_err) {
          new obsidian.Notice('플러그인 기능 사용 기록 저장에 실패했습니다.');
        }
      },
    });

    this.addCommand({
      id: 'export-usage-markdown',
      name: '플러그인 기능 사용 리포트 마크다운 내보내기',
      callback: async () => {
        try {
          await this.exportMarkdownReport();
        } catch (_err) {
          new obsidian.Notice('볼트 리포트 저장에 실패했습니다.');
        }
      },
    });

    this.addSettingTab(new PluginUsageSettingTab(this.app, this));

    this._installCommandHooks();
    this._installSettingsHook();
    this._installDomClickHook();

    this.registerEvent(
      this.app.workspace.on('active-leaf-change', (leaf) => {
        this._handleActiveLeaf(leaf);
      })
    );

    this._boundBeforeUnload = () => {
      if (this._dirty) {
        this.flushNow().catch(() => {});
      }
    };
    this._boundVisibility = () => {
      if (document.visibilityState === 'hidden' && this._dirty) {
        this.flushNow().catch(() => {});
      }
    };
    window.addEventListener('beforeunload', this._boundBeforeUnload);
    document.addEventListener('visibilitychange', this._boundVisibility);

    this.app.workspace.onLayoutReady(() => {
      if (this._unloaded) return;
      this._readyAtMs = Date.now() + STARTUP_GRACE_MS;
      this._syncInstalledPluginsOnSessionStart();
      this._rebuildRibbonLabelMap();
      this.scheduleSave();
    });
  }

  onunload() {
    this._unloaded = true;
    if (this._activeModal) {
      const m = this._activeModal;
      this._activeModal = null;
      try {
        m.close();
      } catch (_err) {
        // ignore
      }
    }
    this._restoreHooks();
    if (this._boundBeforeUnload) {
      window.removeEventListener('beforeunload', this._boundBeforeUnload);
      this._boundBeforeUnload = null;
    }
    if (this._boundVisibility) {
      document.removeEventListener('visibilitychange', this._boundVisibility);
      this._boundVisibility = null;
    }
    if (this._saveTimer !== null && this._saveTimer !== undefined) {
      window.clearTimeout(this._saveTimer);
      this._saveTimer = null;
    }
    this._lastActiveLeaf = null;
    if (this._leafCooldown) this._leafCooldown.clear();
    if (this._uiClickCooldown) this._uiClickCooldown.clear();
    if (this._fileScanCooldown) this._fileScanCooldown.clear();
    if (this._ribbonLabelMap) this._ribbonLabelMap.clear();
    if (this._dirty) {
      this.flushNow().catch(() => {});
    }
  }

  _setBoundedCooldown(map, key, value) {
    if (!map) return;
    if (map.has(key)) {
      map.delete(key);
    } else if (map.size >= MAX_COOLDOWN_ENTRIES) {
      const excess = map.size - MAX_COOLDOWN_ENTRIES + 1;
      let removed = 0;
      for (const oldKey of map.keys()) {
        map.delete(oldKey);
        removed += 1;
        if (removed >= excess) break;
      }
    }
    map.set(key, value);
  }

  _getManifests() {
    try {
      return (this.app.plugins && this.app.plugins.manifests) || {};
    } catch (_err) {
      return {};
    }
  }

  _getEnabledSet() {
    try {
      const enabled = this.app.plugins && this.app.plugins.enabledPlugins;
      if (enabled instanceof Set) return enabled;
      if (Array.isArray(enabled)) return new Set(enabled);
    } catch (_err) {
      // ignore
    }
    return new Set();
  }

  _getInstalledIdSet() {
    return new Set(Object.keys(this._getManifests()));
  }

  _ensureRecord(pluginId, nowIso) {
    if (!this.store.plugins[pluginId]) {
      this.store.plugins[pluginId] = createEmptyRecord(nowIso || isoNow());
    }
    return this.store.plugins[pluginId];
  }

  _syncInstalledPluginsOnSessionStart() {
    const nowIso = isoNow();
    const manifests = this._getManifests();
    const enabledSet = this._getEnabledSet();
    for (const pid of Object.keys(manifests)) {
      const rec = this._ensureRecord(pid, nowIso);
      if (enabledSet.has(pid)) {
        rec.sessionsSeen = (rec.sessionsSeen || 0) + 1;
      }
      pruneDailyHistory(rec.daily);
    }
    this._dirty = true;
  }

  _rebuildRibbonLabelMap() {
    this._ribbonLabelMap.clear();
    const manifests = this._getManifests();
    for (const [pid, mf] of Object.entries(manifests)) {
      if (mf && mf.name) {
        this._ribbonLabelMap.set(mf.name.trim().toLowerCase(), pid);
      }
    }
    try {
      const commands = (this.app.commands && this.app.commands.commands) || {};
      const installedIds = this._getInstalledIdSet();
      for (const [cmdId, cmdObj] of Object.entries(commands)) {
        const pid = resolvePluginIdFromCommand(cmdId, installedIds);
        if (pid && cmdObj && cmdObj.name) {
          this._ribbonLabelMap.set(String(cmdObj.name).trim().toLowerCase(), pid);
        }
      }
    } catch (_err) {
      // ignore
    }
  }

  recordEvent(pluginId, channel, detail) {
    if (this._unloaded || !pluginId || pluginId === this.manifest.id) return;
    const installed = this._getInstalledIdSet();
    if (installed.size > 0 && !installed.has(pluginId)) return;

    const nowDate = new Date();
    const nowIso = isoNow(nowDate);
    const today = dayKey(nowDate);
    const rec = this._ensureRecord(pluginId, nowIso);

    if (channel === 'settingsOpens') {
      if (!this.store.settings.trackSettingsOpens) return;
      rec.settingsOpens = (rec.settingsOpens || 0) + 1;
    } else {
      rec.views = (rec.views || 0) + 1;
      rec.used = true;
      if (channel === 'commands') rec.commands = (rec.commands || 0) + 1;
      else if (channel === 'leafViews') rec.leafViews = (rec.leafViews || 0) + 1;
      else if (channel === 'codeblockViews') rec.codeblockViews = (rec.codeblockViews || 0) + 1;
      else if (channel === 'uiClicks') rec.uiClicks = (rec.uiClicks || 0) + 1;
      rec.lastUsedAt = nowIso;
      rec.lastEvent = detail ? String(detail).slice(0, 120) : channel;
      if (!rec.daily || typeof rec.daily !== 'object') rec.daily = {};
      rec.daily[today] = (rec.daily[today] || 0) + 1;
      pruneDailyHistory(rec.daily, nowDate);
    }

    this._dirty = true;
    this.scheduleSave();
  }

  _recordUiFeatureClick(pluginId, detail) {
    const nowMs = Date.now();
    const prevMs = this._uiClickCooldown.get(pluginId) || 0;
    if (nowMs - prevMs < UI_CLICK_COOLDOWN_MS) return;
    this._setBoundedCooldown(this._uiClickCooldown, pluginId, nowMs);
    this.recordEvent(pluginId, 'uiClicks', detail);
  }

  _installCommandHooks() {
    const cmds = this.app && this.app.commands;
    if (!cmds) return;

    if (typeof cmds.executeCommandById === 'function' && !this._origExecById) {
      this._origExecById = cmds.executeCommandById;
      const orig = this._origExecById;
      this._wrappedExecById = (id, ...args) => {
        if (!this._unloaded && !this._inCommandHook) {
          this._inCommandHook = true;
          try {
            const pid = resolvePluginIdFromCommand(id, this._getInstalledIdSet());
            if (pid) this.recordEvent(pid, 'commands', `cmd:${id}`);
            return orig.call(cmds, id, ...args);
          } finally {
            this._inCommandHook = false;
          }
        }
        return orig.call(cmds, id, ...args);
      };
      cmds.executeCommandById = this._wrappedExecById;
    }

    if (typeof cmds.executeCommand === 'function' && !this._origExecCmd) {
      this._origExecCmd = cmds.executeCommand;
      const orig = this._origExecCmd;
      this._wrappedExecCmd = (cmd, ...args) => {
        if (!this._unloaded && !this._inCommandHook) {
          this._inCommandHook = true;
          try {
            const cid = cmd && cmd.id;
            const pid = resolvePluginIdFromCommand(cid, this._getInstalledIdSet());
            if (pid) this.recordEvent(pid, 'commands', `cmd:${cid}`);
            return orig.call(cmds, cmd, ...args);
          } finally {
            this._inCommandHook = false;
          }
        }
        return orig.call(cmds, cmd, ...args);
      };
      cmds.executeCommand = this._wrappedExecCmd;
    }
  }

  _installSettingsHook() {
    const setting = this.app && this.app.setting;
    if (!setting || typeof setting.openTabById !== 'function' || this._origOpenTabById) return;
    this._origOpenTabById = setting.openTabById;
    const orig = this._origOpenTabById;
    this._wrappedOpenTabById = (tabId, ...args) => {
      try {
        if (!this._unloaded && tabId && this._getInstalledIdSet().has(tabId)) {
          this.recordEvent(tabId, 'settingsOpens', `setting:${tabId}`);
        }
      } catch (_err) {
        // ignore
      }
      return orig.call(setting, tabId, ...args);
    };
    setting.openTabById = this._wrappedOpenTabById;
  }

  _installDomClickHook() {
    this.registerDomEvent(
      document,
      'click',
      (evt) => {
        const target = evt && evt.target;
        if (!target || typeof target.closest !== 'function') return;
        const installedIds = this._getInstalledIdSet();

        // 1. Plugin-owned feature toolbars/popovers/widgets
        for (const [selector, pid] of DOM_SELECTOR_TO_PLUGIN) {
          if (installedIds.has(pid) && target.closest(selector)) {
            this._recordUiFeatureClick(pid, `ui:${pid}`);
            return;
          }
        }

        // 2. Status bar plugin item clicks
        const statusEl = target.closest('.status-bar-item');
        if (statusEl && statusEl.classList) {
          for (const cls of statusEl.classList) {
            if (cls.startsWith('plugin-')) {
              const pid = cls.slice('plugin-'.length);
              if (installedIds.has(pid)) {
                this._recordUiFeatureClick(pid, `status-bar:${pid}`);
                return;
              }
            }
          }
        }

        // 3. Ribbon icon clicks
        const ribbonEl = target.closest('.side-dock-ribbon-action');
        if (ribbonEl) {
          const label = String(ribbonEl.getAttribute('aria-label') || '').trim().toLowerCase();
          if (!label) return;
          if (this._ribbonLabelMap.size === 0) this._rebuildRibbonLabelMap();
          const exact = this._ribbonLabelMap.get(label);
          if (exact) {
            this._recordUiFeatureClick(exact, `ribbon:${label}`);
            return;
          }
          const manifests = this._getManifests();
          for (const [pid, mf] of Object.entries(manifests)) {
            const nameLow = String((mf && mf.name) || '').trim().toLowerCase();
            if (nameLow && nameLow.length >= 4 && label.includes(nameLow)) {
              this._recordUiFeatureClick(pid, `ribbon:${label}`);
              return;
            }
          }
        }

        // 4. Direct user clicks inside a custom plugin leaf/sidebar panel
        const leafContent = target.closest('.workspace-leaf-content[data-type]');
        if (leafContent) {
          const vtype = leafContent.getAttribute('data-type') || '';
          const pid = resolvePluginIdFromViewType(vtype, installedIds);
          if (pid) {
            this._recordUiFeatureClick(pid, `interact:${vtype}`);
          }
        }
      },
      { passive: true, capture: true }
    );
  }

  _restoreHooks() {
    const cmds = this.app && this.app.commands;
    if (this._origExecById) {
      if (cmds && cmds.executeCommandById === this._wrappedExecById) {
        cmds.executeCommandById = this._origExecById;
      }
      this._origExecById = null;
      this._wrappedExecById = null;
    }
    if (this._origExecCmd) {
      if (cmds && cmds.executeCommand === this._wrappedExecCmd) {
        cmds.executeCommand = this._origExecCmd;
      }
      this._origExecCmd = null;
      this._wrappedExecCmd = null;
    }
    const setting = this.app && this.app.setting;
    if (this._origOpenTabById) {
      if (setting && setting.openTabById === this._wrappedOpenTabById) {
        setting.openTabById = this._origOpenTabById;
      }
      this._origOpenTabById = null;
      this._wrappedOpenTabById = null;
    }
  }

  _handleActiveLeaf(leaf) {
    if (this._unloaded || !leaf || leaf.isDeferred || !leaf.view) return;
    // Ignore automatic workspace restoration events immediately after Obsidian startup
    if (Date.now() < this._readyAtMs) {
      this._lastActiveLeaf = leaf;
      return;
    }
    if (leaf === this._lastActiveLeaf) return;
    this._lastActiveLeaf = leaf;

    const installedIds = this._getInstalledIdSet();
    const viewPid = resolvePluginIdFromView(leaf.view, installedIds);
    if (viewPid) {
      let vtype = 'view';
      try {
        vtype = leaf.view.getViewType() || 'view';
      } catch (_err) {
        vtype = 'view';
      }
      const key = `${viewPid}::${vtype}`;
      const nowMs = Date.now();
      const prevMs = this._leafCooldown.get(key) || 0;
      if (nowMs - prevMs >= LEAF_COOLDOWN_MS) {
        this._setBoundedCooldown(this._leafCooldown, key, nowMs);
        this.recordEvent(viewPid, 'leafViews', `view:${vtype}`);
      }
    }

    if (this.store.settings.trackCodeblocks) {
      const file = leaf && !leaf.isDeferred && leaf.view ? leaf.view.file : null;
      if (file && file.path) {
        this._scanNoteForPluginBlocks(file, installedIds).catch(() => {});
      }
    }
  }

  async _scanNoteForPluginBlocks(file, installedIds) {
    const nowMs = Date.now();
    const prevMs = this._fileScanCooldown.get(file.path) || 0;
    if (nowMs - prevMs < FILE_SCAN_COOLDOWN_MS) return;
    this._setBoundedCooldown(this._fileScanCooldown, file.path, nowMs);

    try {
      const cache = this.app.metadataCache && this.app.metadataCache.getFileCache(file);
      const fm = cache && cache.frontmatter ? cache.frontmatter : null;
      let langs = null;
      let rawText = null;
      const ext = String(file.extension || '').toLowerCase();
      const fileSize = file.stat && Number.isFinite(file.stat.size) ? file.stat.size : 0;

      if (ext === 'md' && fileSize <= MAX_SCAN_FILE_BYTES) {
        const hasCodeSection =
          !cache ||
          !Array.isArray(cache.sections) ||
          cache.sections.some((sec) => sec && sec.type === 'code');
        if (hasCodeSection && typeof this.app.vault.cachedRead === 'function') {
          rawText = await this.app.vault.cachedRead(file);
          langs = extractCodeblockLanguages(rawText);
        }
      } else if (ext === 'canvas' && fileSize <= MAX_SCAN_FILE_BYTES) {
        if (typeof this.app.vault.cachedRead === 'function') {
          rawText = await this.app.vault.cachedRead(file);
        }
      }

      const hits = resolvePluginsFromNoteSignals(langs, fm, ext, installedIds, rawText);
      for (const pid of hits) {
        this.recordEvent(pid, 'codeblockViews', `note:${file.basename || file.path}`);
      }
    } catch (_err) {
      // Never impact note opening
    }
  }

  scheduleSave() {
    if (this._unloaded || this._saveTimer !== null) return;
    this._saveTimer = window.setTimeout(() => {
      this._saveTimer = null;
      if (!this._unloaded && this._dirty) {
        this.flushNow().catch(() => {});
      }
    }, SAVE_DEBOUNCE_MS);
  }

  async flushNow() {
    if (!this.store) return;
    if (this._saveTimer !== null && this._saveTimer !== undefined) {
      window.clearTimeout(this._saveTimer);
      this._saveTimer = null;
    }
    if (this._flushPromise) {
      this._dirty = true;
      return this._flushPromise;
    }
    const runFlush = async () => {
      this._flushing = true;
      let attempts = 0;
      let lastErr = null;
      try {
        do {
          attempts += 1;
          if (this._saveTimer !== null && this._saveTimer !== undefined) {
            window.clearTimeout(this._saveTimer);
            this._saveTimer = null;
          }
          this._dirty = false;
          this.store.lastSavedAt = isoNow();
          try {
            await this.saveData(this.store);
          } catch (err) {
            this._dirty = true;
            lastErr = err;
            break;
          }
        } while (this._dirty && attempts < MAX_FLUSH_ATTEMPTS);
      } finally {
        this._flushing = false;
        this._flushPromise = null;
      }
      if (this._dirty && !this._unloaded) {
        this.scheduleSave();
      }
      if (lastErr) {
        throw lastErr;
      }
    };
    this._flushPromise = runFlush();
    return this._flushPromise;
  }

  getUsageRows(nowDate) {
    return buildUsageRows(this._getManifests(), this._getEnabledSet(), this.store, nowDate || new Date());
  }

  openReportModal() {
    if (this._unloaded) return;
    if (this._activeModal) {
      try {
        this._activeModal.close();
      } catch (_err) {
        // ignore
      }
    }
    const modal = new PluginUsageReportModal(this.app, this);
    this._activeModal = modal;
    modal.open();
  }

  showQuickUnusedNotice() {
    const rows = this.getUsageRows(new Date());
    const unused = rows.filter((r) => r.status === 'unused');
    const low = rows.filter((r) => r.status === 'low');
    const preview = unused
      .slice(0, 5)
      .map((r) => r.name)
      .join(', ');
    new obsidian.Notice(
      `기능 미사용(0회) ${unused.length}개 · 저사용 ${low.length}개` +
        (preview ? `\n예: ${preview}${unused.length > 5 ? ' 외' : ''}` : ''),
      7000
    );
  }

  async togglePassivePlugin(pluginId) {
    const list = new Set(this.store.settings.passivePluginIds || []);
    if (list.has(pluginId)) list.delete(pluginId);
    else list.add(pluginId);
    this.store.settings.passivePluginIds = Array.from(list).sort();
    this._dirty = true;
    await this.flushNow();
  }

  async resetUsageData() {
    const nowIso = isoNow();
    const keepSettings = {
      ...this.store.settings,
      passivePluginIds: (this.store.settings.passivePluginIds || []).slice(),
    };
    this.store = createEmptyStore(nowIso);
    this.store.settings = keepSettings;
    this.store.sessionCount = 1;
    this._syncInstalledPluginsOnSessionStart();
    await this.flushNow();
  }

  openPluginSettings(pluginId) {
    try {
      const setting = this.app && this.app.setting;
      if (!setting) return;
      setting.open();
      const hasTab =
        Array.isArray(setting.pluginTabs) && setting.pluginTabs.some((t) => t && t.id === pluginId);
      if (hasTab) {
        setting.openTabById(pluginId);
      } else {
        setting.openTabById('community-plugins');
      }
    } catch (_err) {
      new obsidian.Notice('플러그인 설정 화면을 열 수 없습니다.');
    }
  }

  async _ensureParentDirs(folderPath) {
    if (!folderPath) return;
    const segments = folderPath.split('/').filter(Boolean);
    let current = '';
    for (const seg of segments) {
      current = current ? `${current}/${seg}` : seg;
      if (!(await this.app.vault.adapter.exists(current))) {
        await this.app.vault.adapter.mkdir(current);
      }
    }
  }

  async exportMarkdownReport() {
    const nowDate = new Date();
    const rows = this.getUsageRows(nowDate);
    const body = renderMarkdownReport(rows, this.store, nowDate);
    const outPath = '900.maintenance/940.llm-wiki/941.raw/900.maintenance/,.report.obsidian-plugin-usage.md';
    const frontmatter = [
      '---',
      'title: ",.report.obsidian-plugin-usage"',
      'type:',
      '  - "report"',
      `calender: ${dayKey(nowDate)}`,
      `created_date: ${isoNow(nowDate)}`,
      `modified_date: ${isoNow(nowDate)}`,
      'tags:',
      '  - maintenance/obsidian-plugin-usage',
      '---',
      '',
    ].join('\n');
    const content = frontmatter + body;

    try {
      const folder = outPath.slice(0, outPath.lastIndexOf('/'));
      await this._ensureParentDirs(folder);
      await this.app.vault.adapter.write(outPath, content);
      new obsidian.Notice(`리포트 저장 완료: ${outPath}`, 6000);
    } catch (_err) {
      new obsidian.Notice('볼트 리포트 저장에 실패했습니다.');
    }
  }
}

PluginUsageTrackerPlugin._internals = {
  SCHEMA_VERSION,
  STARTUP_GRACE_MS,
  MAX_COOLDOWN_ENTRIES,
  MAX_FLUSH_ATTEMPTS,
  DEFAULT_PASSIVE_PLUGIN_IDS,
  VIEW_TYPE_TO_PLUGIN,
  DOM_SELECTOR_TO_PLUGIN,
  CODEBLOCK_TO_PLUGIN,
  FRONTMATTER_TO_PLUGIN,
  PluginUsageReportModal,
  isoNow,
  dayKey,
  createEmptyRecord,
  createEmptyStore,
  normalizeStore,
  pruneDailyHistory,
  resolvePluginIdFromCommand,
  resolvePluginIdFromViewType,
  resolvePluginIdFromView,
  extractCodeblockLanguages,
  resolvePluginsFromNoteSignals,
  daysSinceIso,
  classifyPluginUsage,
  buildUsageRows,
  formatRelativeTime,
  renderMarkdownReport,
};

module.exports = PluginUsageTrackerPlugin;
