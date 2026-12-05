'use strict';

const { Plugin, PluginSettingTab, Setting, Platform } = require('obsidian');

const DEFAULT_SETTINGS = {
  patterns: [
    '900.maintenance',
    '900.maintenance/940.llm-wiki/941.raw',
  ],
  excludeQuickSwitcher: true,
  excludeLinkSuggest: true,
  excludeSearch: true,
  excludeBacklinks: false,
  excludeGraph: true,
  excludeOutgoing: false,
  blockLinkResolution: false,
};

function normalizePattern(raw) {
  return String(raw || '')
    .trim()
    .replace(/\\/g, '/')
    .replace(/^\/+|\/+$/g, '');
}

// Per-surface CSS/DOM/Graph hide instead of Obsidian's global userIgnoreFilters.
class MaintenanceFilterPlugin extends Plugin {
  async onload() {
    this._cachedEffectivePatterns = null;
    this._effectivePatternsCachedAt = 0;
    await this.loadSettings();
    this.addSettingTab(new FilterSettingTab(this.app, this));
    this._clearUserIgnoreFilters();
    this._applyCssSnippet();
    this._applyLinkResolutionBlock();

    this.app.workspace.onLayoutReady(() => {
      setTimeout(() => {
        this._applyGraphSearch();
        this._runtimeHide();
      }, 450);
    });

    // Observe only suggestion / prompt containers (120ms debounce)
    let pending = null;
    const trigger = () => {
      if (pending) return;
      pending = setTimeout(() => {
        pending = null;
        this._runtimeHide();
      }, 120);
    };
    const SUGG_SEL = '.suggestion-container, .suggestion, .prompt';
    const SUGG_CHILD_SEL = '.suggestion-item, .suggestion-container, .prompt';
    this._observer = new MutationObserver((mutations) => {
      for (const m of mutations) {
        const target = m.target;
        if (target && target.closest && target.closest(SUGG_SEL)) {
          trigger();
          return;
        }
        for (const n of m.addedNodes) {
          if (
            n.nodeType === 1 &&
            ((n.matches && n.matches(SUGG_SEL)) || (n.querySelector && n.querySelector(SUGG_CHILD_SEL)))
          ) {
            trigger();
            return;
          }
        }
      }
    });
    this._observer.observe(document.body, { childList: true, subtree: true });

    // Optional extension module (desktop-only; lazily requires Node fs/path so Mobile never crashes)
    const isDesktop = !Platform || (Platform.isDesktopApp !== false && !Platform.isMobile);
    if (isDesktop && typeof require === 'function') {
      try {
        const fs = require('fs');
        const nodePath = require('path');
        const basePath = (this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath) || '';
        const configDir = (this.app && this.app.vault && this.app.vault.configDir) || '.obsidian';
        const pluginDir = basePath ? nodePath.join(basePath, configDir, 'plugins', 'maintenance-filter') : '';
        const selectorJsPath = pluginDir ? nodePath.join(pluginDir, 'graph-tag-selector.js') : '';
        if (selectorJsPath && fs.existsSync(selectorJsPath)) {
          const selectorSrc = fs.readFileSync(selectorJsPath, 'utf8');
          const mod = { exports: {} };
          const loaderFn = new Function('require', 'module', 'exports', '__filename', '__dirname', selectorSrc);
          loaderFn(require, mod, mod.exports, selectorJsPath, pluginDir);
          if (mod.exports && typeof mod.exports.GraphTagSelectorController === 'function') {
            this._graphTagSelectorController = new mod.exports.GraphTagSelectorController(this.app, this);
            this._graphTagSelectorController.init();
          }
        }
      } catch (e) {
        this._graphTagSelectorInitError = String((e && e.message) || e);
      }
    }

    console.log('[maintenance-filter] loaded');
  }

  onunload() {
    if (this._graphTagSelectorController) {
      try {
        this._graphTagSelectorController.destroy();
      } catch (_e) {
        // ignore
      }
      this._graphTagSelectorController = null;
    }
    this._removeCssSnippet();
    this._removeGraphFilter();
    this._clearUserIgnoreFilters();
    this._restoreLinkResolution();
    if (this._observer) this._observer.disconnect();
  }

  async loadSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
    if (!Array.isArray(this.settings.patterns)) {
      this.settings.patterns = DEFAULT_SETTINGS.patterns.slice();
    }
  }

  async saveSettings() {
    await this.saveData(this.settings);
    this.applyAll();
  }

  invalidatePatternsCache() {
    this._cachedEffectivePatterns = null;
    this._effectivePatternsCachedAt = 0;
  }

  applyAll() {
    this.invalidatePatternsCache();
    this._clearUserIgnoreFilters();
    this._applyCssSnippet();
    this._applyGraphSearch();
    this._runtimeHide();
    this._applyLinkResolutionBlock();
  }

  // Optional link resolution shield: links from outside hidden folders into hidden folders resolve to null.
  _applyLinkResolutionBlock() {
    const mc = this.app.metadataCache;
    if (!mc || !mc.getFirstLinkpathDest) return;
    if (!this._origGetFirst) {
      this._origGetFirst = mc.getFirstLinkpathDest.bind(mc);
    }
    if (this.settings.blockLinkResolution) {
      const self = this;
      mc.getFirstLinkpathDest = function (linkpath, sourcePath) {
        const result = self._origGetFirst(linkpath, sourcePath);
        if (result && self._matchesPath(result.path)) {
          if (sourcePath && self._matchesPath(sourcePath)) return result;
          return null;
        }
        return result;
      };
    } else {
      mc.getFirstLinkpathDest = this._origGetFirst;
    }
  }

  _restoreLinkResolution() {
    if (this._origGetFirst && this.app && this.app.metadataCache) {
      this.app.metadataCache.getFirstLinkpathDest = this._origGetFirst;
      this._origGetFirst = null;
    }
  }

  _clearUserIgnoreFilters() {
    const current = this.app.vault.getConfig('userIgnoreFilters') || [];
    const managedSet = new Set();
    for (const p of this.settings.patterns || []) {
      const clean = normalizePattern(p);
      if (clean) {
        managedSet.add(clean);
        managedSet.add(clean + '/');
      }
    }
    const next = current.filter((p) => !managedSet.has(p));
    if (JSON.stringify(current) !== JSON.stringify(next)) {
      this.app.vault.setConfig('userIgnoreFilters', next);
    }
  }

  _getEffectivePatterns() {
    const now = Date.now();
    if (this._cachedEffectivePatterns && now - (this._effectivePatternsCachedAt || 0) < 60000) {
      return this._cachedEffectivePatterns;
    }
    const cleaned = [];
    const seen = new Set();
    for (const raw of this.settings.patterns || []) {
      const clean = normalizePattern(raw);
      if (!clean || seen.has(clean)) continue;
      seen.add(clean);
      cleaned.push(clean);
    }
    this._cachedEffectivePatterns = cleaned;
    this._effectivePatternsCachedAt = now;
    return cleaned;
  }

  _matchesPath(filePath) {
    if (!filePath) return false;
    const norm = String(filePath).replace(/^\/+/, '').replace(/\\/g, '/');
    const patterns = this._getEffectivePatterns();
    return patterns.some((clean) => {
      if (norm === clean) return true;
      if (norm.startsWith(clean + '/')) return true;
      if (norm.includes('/' + clean + '/')) return true;
      return false;
    });
  }

  _applyCssSnippet() {
    this._removeCssSnippet();
    const css = [];
    const patterns = this._getEffectivePatterns();
    for (const clean of patterns) {
      const escaped = clean.replace(/\\/g, '\\\\').replace(/"/g, '\\"');
      const pfx = `[data-path^="${escaped}/"]`;
      const exact = `[data-path="${escaped}"]`;
      if (this.settings.excludeBacklinks) {
        css.push(`.backlink-pane .tree-item${pfx}, .backlink-pane .tree-item${exact} { display: none !important; }`);
      }
      if (this.settings.excludeOutgoing) {
        css.push(`.outgoing-link-pane .tree-item${pfx}, .outgoing-link-pane .tree-item${exact} { display: none !important; }`);
      }
      if (this.settings.excludeSearch) {
        css.push(`.workspace-leaf-content[data-type="search"] .tree-item${pfx}, .workspace-leaf-content[data-type="search"] .tree-item${exact} { display: none !important; }`);
        css.push(`.workspace-leaf-content[data-type="search"] .search-result-file-title${pfx} { display: none !important; }`);
      }
    }
    if (css.length === 0) return;
    const styleEl = document.createElement('style');
    styleEl.id = 'maintenance-filter-css';
    styleEl.textContent = css.join('\n');
    document.head.appendChild(styleEl);
  }

  _removeCssSnippet() {
    const el = document.getElementById('maintenance-filter-css');
    if (el) el.remove();
  }

  _runtimeHide() {
    const selectors = [];
    if (this.settings.excludeQuickSwitcher) {
      selectors.push('.prompt .suggestion-item');
    }
    if (this.settings.excludeLinkSuggest) {
      selectors.push('.suggestion-container .suggestion-item');
      selectors.push('.suggestion .suggestion-item');
    }
    if (selectors.length === 0) return;

    const sel = [...new Set(selectors)].join(', ');
    const items = document.querySelectorAll(sel);
    if (items.length === 0) return;

    items.forEach((el) => {
      let path = el.getAttribute('data-path') || '';
      if (!path) {
        const child = el.querySelector('[data-path]');
        if (child) path = child.getAttribute('data-path') || '';
      }
      if (!path) {
        const noteEl = el.querySelector('.suggestion-note') || el.querySelector('.suggestion-aux');
        if (noteEl) path = (noteEl.textContent || '').trim();
      }
      if (!path) {
        const titleEl = el.querySelector('.suggestion-title') || el.querySelector('.suggestion-content');
        const text = titleEl ? (titleEl.textContent || '').trim() : '';
        if (text) {
          try {
            const tfile = this.app.metadataCache.getFirstLinkpathDest(text, '');
            if (tfile) path = tfile.path;
          } catch (_e) {
            // ignore
          }
        }
      }
      if (path && this._matchesPath(path)) {
        el.style.display = 'none';
      }
    });
  }

  _buildGraphMinusTokens() {
    return this._getEffectivePatterns().map((clean) => `-path:"${clean}"`);
  }

  async _applyGraphSearch() {
    const graphPath = `${this.app.vault.configDir}/graph.json`;
    let data;
    try {
      const raw = await this.app.vault.adapter.read(graphPath);
      data = JSON.parse(raw);
    } catch (_e) {
      return;
    }

    const managedTokens = this._buildGraphMinusTokens();
    const managedSet = new Set(managedTokens);
    let rest = (data.search || '').trim();
    for (const clean of this._getEffectivePatterns()) {
      const escaped = clean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const reg = new RegExp(`-path:"?${escaped}/?"?`, 'g');
      rest = rest.replace(reg, '').replace(/\s+/g, ' ').trim();
    }
    const existingTokens = rest ? rest.split(/\s+/).filter(Boolean) : [];
    const userExtraTokens = existingTokens.filter((tok) => !managedSet.has(tok));
    const newSearch = this.settings.excludeGraph
      ? [...managedTokens, ...userExtraTokens].join(' ').trim()
      : userExtraTokens.join(' ').trim();

    if (newSearch !== (data.search || '')) {
      data.search = newSearch;
      await this.app.vault.adapter.write(graphPath, JSON.stringify(data, null, 2));
    }

    try {
      const gPlugin =
        this.app.internalPlugins &&
        this.app.internalPlugins.getPluginById &&
        this.app.internalPlugins.getPluginById('graph');
      if (gPlugin && gPlugin.instance && typeof gPlugin.instance.loadOptions === 'function') {
        await gPlugin.instance.loadOptions();
      }
      const gLeaves =
        (this.app.workspace && this.app.workspace.getLeavesOfType && this.app.workspace.getLeavesOfType('graph')) || [];
      for (const leaf of gLeaves) {
        const view = leaf && leaf.view;
        const engine = view && (view.dataEngine || view.engine);
        if (engine && typeof engine.setOptions === 'function') {
          engine.setOptions(Object.assign({}, data));
          if (typeof engine.render === 'function') engine.render();
        }
      }
    } catch (_e) {
      // ignore
    }
  }

  async _removeGraphFilter() {
    const graphPath = `${this.app.vault.configDir}/graph.json`;
    try {
      const raw = await this.app.vault.adapter.read(graphPath);
      const data = JSON.parse(raw);
      let rest = (data.search || '').trim();
      for (const clean of this._getEffectivePatterns()) {
        const escaped = clean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const reg = new RegExp(`-path:"?${escaped}/?"?`, 'g');
        rest = rest.replace(reg, '').replace(/\s+/g, ' ').trim();
      }
      if (rest !== (data.search || '')) {
        data.search = rest;
        await this.app.vault.adapter.write(graphPath, JSON.stringify(data, null, 2));
      }
    } catch (_e) {
      // ignore
    }
  }
}

class FilterSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();

    containerEl.createEl('h2', { text: 'Maintenance Filter' });
    containerEl.createEl('p', {
      text: '지정한 폴더를 영역별(검색·Quick Switcher·링크 제안·Graph·Backlinks)로 독립 토글해 숨깁니다. 내장 userIgnoreFilters를 덮어쓰지 않고 각 UI 표면을 개별 제어합니다.',
    });

    new Setting(containerEl)
      .setName('숨길 폴더 목록')
      .setDesc('줄 당 하나씩 입력하세요. 예: 900.maintenance')
      .addTextArea((text) => {
        text.setValue((this.plugin.settings.patterns || []).join('\n')).onChange(async (value) => {
          this.plugin.settings.patterns = value
            .split('\n')
            .map((s) => normalizePattern(s))
            .filter((s) => s.length > 0);
          await this.plugin.saveSettings();
        });
        text.inputEl.rows = 4;
        text.inputEl.cols = 36;
      });

    containerEl.createEl('h3', { text: '영역별 토글' });

    const makeToggle = (name, desc, key) => {
      new Setting(containerEl)
        .setName(name)
        .setDesc(desc)
        .addToggle((t) =>
          t.setValue(Boolean(this.plugin.settings[key])).onChange(async (v) => {
            this.plugin.settings[key] = v;
            await this.plugin.saveSettings();
          })
        );
    };

    makeToggle('링크 resolution 차단', '숨김 폴더 외부 노트에서 [[X]]가 숨김 폴더 파일을 가리키지 않도록 격리합니다 (숨김 폴더 내부 링크는 정상 동작).', 'blockLinkResolution');
    makeToggle('Quick Switcher (Ctrl+O)', '빠른 전환기 결과에서 숨김 (DOM hide)', 'excludeQuickSwitcher');
    makeToggle('링크 제안 ([[)', 'wiki-link 자동완성 제안에서 숨김 (DOM hide)', 'excludeLinkSuggest');
    makeToggle('검색 (Ctrl+Shift+F)', '전체 검색 결과에서 숨김 (CSS hide)', 'excludeSearch');
    makeToggle('Graph view', 'Graph view 필터에 -path 자동 주입', 'excludeGraph');
    makeToggle('Backlinks panel', '역링크 패널에서 숨김 (CSS hide)', 'excludeBacklinks');
    makeToggle('Outgoing links panel', '보내는 링크 패널에서 숨김 (CSS hide)', 'excludeOutgoing');
  }
}

module.exports = MaintenanceFilterPlugin;
