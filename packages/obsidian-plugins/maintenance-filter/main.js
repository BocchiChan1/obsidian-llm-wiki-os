'use strict';

const { Plugin, PluginSettingTab, Setting } = require('obsidian');
const fs = require('fs');
const nodePath = require('path');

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

const KNOWLEDGE_SURFACE_ROLE_SUFFIXES = new Set(['raw', 'wiki', 'ui', 'map', 'homepage']);
const NON_KNOWLEDGE_ROLE_SUFFIXES = new Set(['logs', 'log', 'mistake', 'test', 'codey', 'prompt', 'agent', 'session', 'tasks']);
const PRIMARY_DOMAIN_PREFIXES = ['000.', '100.', '200.', '300.', '400.', '800.'];

const DEFAULT_SETTINGS = {
  patterns: [resolveFolderById('q0xak1fez2', '900.maintenance') + '/'],
  excludeQuickSwitcher: true,
  excludeLinkSuggest:   true,
  excludeSearch:        true,
  excludeBacklinks:     false,
  excludeGraph:         true,
  excludeOutgoing:      false,
  blockLinkResolution:  false,
};

// userIgnoreFilters 대신 CSS/DOM hide 방식 — 각 영역 독립 제어 가능.

class MaintenanceFilterPlugin extends Plugin {
  async onload() {
    this._unloaded = false;
    this._layoutReadyTimer = null;
    this._observerDebounceTimer = null;
    _bindVaultFolderFidApp(this.app);
    this._cachedEffectivePatterns = null;
    this._effectivePatternsCachedAt = 0;
    await this.loadSettings();
    this.addSettingTab(new FilterSettingTab(this.app, this));
    this._clearUserIgnoreFilters();
    this._applyCssSnippet();
    this._applyLinkResolutionBlock();
    this.app.workspace.onLayoutReady(() => {
      if (this._unloaded) return;
      if (this._layoutReadyTimer) {
        clearTimeout(this._layoutReadyTimer);
      }
      this._layoutReadyTimer = setTimeout(() => {
        this._layoutReadyTimer = null;
        if (this._unloaded) return;
        this._applyGraphSearch().catch((e) => console.warn('[maintenance-filter] _applyGraphSearch failed:', e));
        this._runtimeHide();
      }, 450);
    });
    // DOM 변경 감지 — suggestion-container, prompt 변경 시만 runtime hide (디바운스 120ms, nav-files-container 불필요 트리거 제거)
    const trigger = () => {
      if (this._unloaded || this._observerDebounceTimer) return;
      this._observerDebounceTimer = setTimeout(() => {
        this._observerDebounceTimer = null;
        if (!this._unloaded) this._runtimeHide();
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
          if (n.nodeType === 1 && (
            (n.matches && n.matches(SUGG_SEL)) ||
            (n.querySelector && n.querySelector(SUGG_CHILD_SEL))
          )) {
            trigger();
            return;
          }
        }
      }
    });
    this._observer.observe(document.body, { childList: true, subtree: true });

    // Graph Tag Hub separated into standalone plugin `graph-tag-selector`.

    console.log('[maintenance-filter] loaded');
  }

  onunload() {
    this._unloaded = true;
    if (this._layoutReadyTimer) {
      clearTimeout(this._layoutReadyTimer);
      this._layoutReadyTimer = null;
    }
    if (this._observerDebounceTimer) {
      clearTimeout(this._observerDebounceTimer);
      this._observerDebounceTimer = null;
    }
    this._removeCssSnippet();
    this._removeGraphFilter().catch(() => {});
    this._clearUserIgnoreFilters();
    this._restoreLinkResolution();
    if (this._observer) {
      this._observer.disconnect();
      this._observer = null;
    }
  }

  _getGraphTagHubPlugin() {
    const plugins = this.app && this.app.plugins && this.app.plugins.plugins;
    return (plugins && plugins['graph-tag-selector']) || null;
  }

  getGraphTagSelectorTelemetry() {
    const hub = this._getGraphTagHubPlugin();
    if (hub && typeof hub.getGraphTagSelectorTelemetry === 'function') {
      return hub.getGraphTagSelectorTelemetry();
    }
    return { ok: false, error: 'Graph Tag Hub (graph-tag-selector) plugin not loaded' };
  }

  async applyGraphAiAction(action) {
    const hub = this._getGraphTagHubPlugin();
    if (hub && typeof hub.applyGraphAiAction === 'function') {
      return await hub.applyGraphAiAction(action);
    }
    return { ok: false, error: 'Graph Tag Hub (graph-tag-selector) plugin not loaded' };
  }

  resetGraphAiScope() {
    const hub = this._getGraphTagHubPlugin();
    if (hub && typeof hub.resetGraphAiScope === 'function') {
      return hub.resetGraphAiScope();
    }
    return { ok: false, error: 'Graph Tag Hub (graph-tag-selector) plugin not loaded' };
  }

  async loadSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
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
    // 내장 userIgnoreFilters 는 항상 비움 (플러그인이 모든 영역 직접 제어)
    this._clearUserIgnoreFilters();
    this._applyCssSnippet();
    this._applyGraphSearch().catch((e) => console.warn('[maintenance-filter] _applyGraphSearch failed:', e));
    this._runtimeHide();
    this._applyLinkResolutionBlock();
    if (typeof window !== 'undefined' && typeof CustomEvent !== 'undefined') {
      window.dispatchEvent(new CustomEvent('fta-refresh-view'));
    }
  }

  // ── 링크 resolution 차단: getFirstLinkpathDest monkey-patch ──
  // vault 노트가 [[,.rule.X]] 입력 → null 반환 → Obsidian 이 "존재 안 함" 처리 → 새 파일 생성 흐름
  // backlinks·graph 도 자동 분리됨
  _applyLinkResolutionBlock() {
    const mc = this.app && this.app.metadataCache;
    if (!mc || !mc.getFirstLinkpathDest) return;
    if (!this.settings.blockLinkResolution) {
      this._restoreLinkResolution();
      return;
    }
    if (!this._origGetFirstState) {
      const hadOwn = Object.prototype.hasOwnProperty.call(mc, 'getFirstLinkpathDest');
      const origFn = mc.getFirstLinkpathDest;
      this._origGetFirstState = { hadOwn, origFn };
      this._origGetFirst = origFn.bind(mc);
    }
    const self = this;
    const origBound = this._origGetFirst;
    mc.getFirstLinkpathDest = function (linkpath, sourcePath) {
      const result = origBound(linkpath, sourcePath);
      if (self._unloaded || !self._origGetFirstState) return result;
      if (result && self._matchesPath(result.path)) {
        // sourcePath 가 maintenance 안이면 통과 (maintenance 내부 link 는 정상 동작)
        if (sourcePath && self._matchesPath(sourcePath)) return result;
        return null;  // vault 노트→maintenance 참조는 차단
      }
      return result;
    };
  }

  _restoreLinkResolution() {
    const mc = this.app && this.app.metadataCache;
    if (this._origGetFirstState && mc) {
      if (this._origGetFirstState.hadOwn) {
        mc.getFirstLinkpathDest = this._origGetFirstState.origFn;
      } else {
        delete mc.getFirstLinkpathDest;
      }
    }
    this._origGetFirstState = null;
    this._origGetFirst = null;
  }

  // 플러그인 관리 패턴을 내장 필터에서 완전 제거
  _clearUserIgnoreFilters() {
    const current = this.app.vault.getConfig('userIgnoreFilters') || [];
    const managed = this.settings.patterns;
    const next = current.filter((p) => !managed.includes(p));
    if (JSON.stringify(current) !== JSON.stringify(next)) {
      this.app.vault.setConfig('userIgnoreFilters', next);
    }
  }

  _getVaultBasePath() {
    if (this.app && this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath) {
      return this.app.vault.adapter.basePath;
    }
    return null;
  }

  _isDirKnowledgeSurface(absDir, dirName) {
    const dotIdx = dirName.indexOf('.');
    const role = dotIdx >= 0 ? dirName.slice(dotIdx + 1).toLowerCase() : dirName.toLowerCase();
    if (NON_KNOWLEDGE_ROLE_SUFFIXES.has(role)) return false;
    if (KNOWLEDGE_SURFACE_ROLE_SUFFIXES.has(role)) return true;
    try {
      const entries = fs.readdirSync(absDir, { withFileTypes: true });
      let domainMirrorCount = 0;
      for (const ent of entries) {
        if (ent.isDirectory()) {
          if (PRIMARY_DOMAIN_PREFIXES.some((pfx) => ent.name.startsWith(pfx))) {
            domainMirrorCount += 1;
          }
        } else if (ent.isFile() && (ent.name.startsWith(',.map.') || ent.name.startsWith(',.wiki.') || ent.name.startsWith(',.ui.'))) {
          return true;
        }
      }
      if (domainMirrorCount >= 2) return true;
    } catch (e) { /* ignore */ }
    return false;
  }

  _containsKnowledgeSurface(absDir, dirName, depth = 0, memo = null) {
    if (depth > 4) return false;
    if (memo && memo.has(absDir)) return memo.get(absDir);
    if (this._isDirKnowledgeSurface(absDir, dirName)) {
      if (memo) memo.set(absDir, true);
      return true;
    }
    try {
      const entries = fs.readdirSync(absDir, { withFileTypes: true });
      for (const ent of entries) {
        if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
        const childAbs = nodePath.join(absDir, ent.name);
        if (this._containsKnowledgeSurface(childAbs, ent.name, depth + 1, memo)) {
          if (memo) memo.set(absDir, true);
          return true;
        }
      }
    } catch (e) { /* ignore */ }
    if (memo) memo.set(absDir, false);
    return false;
  }

  _partitionContainerDirectory(absDir, relPrefix, outPatterns, depth = 0, memo = null) {
    if (depth > 4) return;
    const cache = memo || new Map();
    try {
      const entries = fs.readdirSync(absDir, { withFileTypes: true });
      for (const ent of entries) {
        if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
        const childAbs = nodePath.join(absDir, ent.name);
        const childRel = `${relPrefix}/${ent.name}`;
        if (this._isDirKnowledgeSurface(childAbs, ent.name)) {
          cache.set(childAbs, true);
          continue;
        }
        if (this._containsKnowledgeSurface(childAbs, ent.name, depth + 1, cache)) {
          this._partitionContainerDirectory(childAbs, childRel, outPatterns, depth + 1, cache);
        } else {
          outPatterns.push(`${childRel}/`);
        }
      }
    } catch (e) { /* ignore */ }
  }

  _getDynamicEffectivePatterns() {
    const now = Date.now();
    if (this._cachedEffectivePatterns && (now - (this._effectivePatternsCachedAt || 0) < 600000)) {
      return this._cachedEffectivePatterns;
    }
    const basePath = this._getVaultBasePath();
    const rawPatterns = this.settings.patterns || [];
    if (!basePath) {
      this._cachedEffectivePatterns = rawPatterns;
      this._effectivePatternsCachedAt = now;
      return rawPatterns;
    }
    const effective = [];
    for (const rawPat of rawPatterns) {
      const clean = rawPat.replace(/^\/+|\/+$/g, '').replace(/\\/g, '/');
      if (!clean) continue;
      const absTarget = nodePath.join(basePath, clean);
      const baseName = nodePath.basename(clean);
      try {
        if (fs.existsSync(absTarget) && fs.statSync(absTarget).isDirectory()) {
          if (this._isDirKnowledgeSurface(absTarget, baseName)) {
            continue;
          }
          if (this._containsKnowledgeSurface(absTarget, baseName, 0)) {
            this._partitionContainerDirectory(absTarget, clean, effective, 0);
            continue;
          }
        }
      } catch (e) { /* fallback to rawPat */ }
      effective.push(`${clean}/`);
    }
    const result = [...new Set(effective)];
    this._cachedEffectivePatterns = result;
    this._effectivePatternsCachedAt = now;
    return result;
  }

  _matchesPath(path) {
    if (!path) return false;
    const norm = path.replace(/^\/+/, '').replace(/\\/g, '/');
    const segs = norm.split('/');
    const baseName = segs[segs.length - 1] || '';
    // Non-transit raw manifests (,.raw.list.*.md, ,.raw.folders-overview.md) and 941.raw/941.raw.md MUST ALWAYS be filtered out
    if (baseName.startsWith(',.raw.')) return true;
    if (segs.length >= 2) {
      const parentSeg = segs[segs.length - 2];
      const pDot = parentSeg.indexOf('.');
      const pRole = pDot >= 0 ? parentSeg.slice(pDot + 1).toLowerCase() : parentSeg.toLowerCase();
      if (pRole === 'raw' && baseName.toLowerCase() === `${parentSeg.toLowerCase()}.md`) {
        return true;
      }
    }
    // Only check directory segments (not the filename!) so a file named *.ui or *.map inside 910.codey cannot bypass filtering
    const dirSegs = segs.length > 1 ? segs.slice(0, -1) : segs;
    for (const seg of dirSegs) {
      const dotIdx = seg.indexOf('.');
      const role = dotIdx >= 0 ? seg.slice(dotIdx + 1).toLowerCase() : seg.toLowerCase();
      if (KNOWLEDGE_SURFACE_ROLE_SUFFIXES.has(role)) {
        return false;
      }
    }
    const normLow = norm.toLowerCase();
    const effectivePatterns = this._getDynamicEffectivePatterns();
    return effectivePatterns.some((p) => {
      const clean = p.replace(/\/$/, '').toLowerCase();
      if (normLow === clean) return true;
      if (normLow.startsWith(clean + '/')) return true;
      if (normLow.includes('/' + clean + '/')) return true;
      return false;
    });
  }

  // CSS 영역별 hide
  _applyCssSnippet() {
    this._removeCssSnippet();
    const css = [];
    const effectivePatterns = this._getDynamicEffectivePatterns();
    for (const p of effectivePatterns) {
      const escP = String(p || '').replace(/\\/g, '\\\\').replace(/"/g, '\\"');
      const pfx = `[data-path^="${escP}" i]`;
      // Quick Switcher / Link Suggest — 동일 DOM (suggestion popup)
      // 구분 필요 시 modal 종류별 class 로 매칭 (아래 runtimeHide 에서 처리)
      if (this.settings.excludeBacklinks) {
        css.push(`.backlink-pane .tree-item${pfx} { display: none !important; }`);
      }
      if (this.settings.excludeOutgoing) {
        css.push(`.outgoing-link-pane .tree-item${pfx} { display: none !important; }`);
      }
      if (this.settings.excludeSearch) {
        css.push(`.workspace-leaf-content[data-type="search"] .tree-item${pfx} { display: none !important; }`);
        css.push(`.workspace-leaf-content[data-type="search"] .tree-item-self${pfx} { display: none !important; }`);
        css.push(`.workspace-leaf-content[data-type="search"] .search-result-file-title${pfx} { display: none !important; }`);
      }
    }
    const rawManPfx = '[data-path*=",.raw."]';
    if (this.settings.excludeBacklinks) {
      css.push(`.backlink-pane .tree-item${rawManPfx} { display: none !important; }`);
    }
    if (this.settings.excludeOutgoing) {
      css.push(`.outgoing-link-pane .tree-item${rawManPfx} { display: none !important; }`);
    }
    if (this.settings.excludeSearch) {
      css.push(`.workspace-leaf-content[data-type="search"] .tree-item${rawManPfx} { display: none !important; }`);
      css.push(`.workspace-leaf-content[data-type="search"] .search-result-file-title${rawManPfx} { display: none !important; }`);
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

  // Quick Switcher / Link Suggest — 각 suggestion-item 의 텍스트를 metadataCache 로 해석해 경로 매칭
  _runtimeHide() {
    const selectors = [];
    if (this.settings.excludeQuickSwitcher) {
      selectors.push('.prompt .suggestion-item');
    }
    if (this.settings.excludeLinkSuggest) {
      // 링크 제안 popup — .suggestion-container 가 editor 안에 뜨는 경우
      selectors.push('.suggestion-container .suggestion-item');
      selectors.push('.suggestion .suggestion-item');
    }
    if (selectors.length === 0) return;

    const sel = [...new Set(selectors)].join(', ');
    const items = document.querySelectorAll(sel);
    if (items.length === 0) return;

    items.forEach((el) => {
      // 1순위: data-path attribute
      let path = el.getAttribute('data-path') || '';
      if (!path) {
        const child = el.querySelector('[data-path]');
        if (child) path = child.getAttribute('data-path') || '';
      }
      // 2순위: .suggestion-note 자식의 텍스트 (Obsidian link-suggest 에서 경로 표시)
      if (!path) {
        const noteEl =
          el.querySelector('.suggestion-note') ||
          el.querySelector('.suggestion-aux');
        if (noteEl) {
          path = (noteEl.textContent || '').trim();
        }
      }
      // 3순위: title 텍스트 → metadataCache 해석
      if (!path) {
        const titleEl =
          el.querySelector('.suggestion-title') ||
          el.querySelector('.suggestion-content');
        const text = titleEl ? (titleEl.textContent || '').trim() : '';
        if (text) {
          try {
            const origGetFirst = this._origGetFirst || (this.app.metadataCache && this.app.metadataCache.getFirstLinkpathDest && this.app.metadataCache.getFirstLinkpathDest.bind(this.app.metadataCache));
            const tfile = origGetFirst ? origGetFirst(text, '') : null;
            if (tfile) path = tfile.path;
          } catch (e) { /* ignore */ }
        }
      }
      if (path && this._matchesPath(path)) {
        el.style.display = 'none';
        el.setAttribute('data-mf-hidden', '1');
      } else if (el.getAttribute('data-mf-hidden') === '1') {
        el.style.display = '';
        el.removeAttribute('data-mf-hidden');
      }
    });
  }

  _resolveFolderFileId(relDir) {
    const basePath = this._getVaultBasePath();
    if (!basePath) return null;
    const norm = (relDir || '').replace(/^\/+|\/+$/g, '').replace(/\\/g, '/');
    const vaultName = nodePath.basename(basePath);
    const folderName = norm ? nodePath.basename(norm) : vaultName;
    const noteRel = norm ? `${norm}/${folderName}.md` : `${folderName}.md`;
    const mc = this.app && this.app.metadataCache;
    if (mc && mc.pathToFileId && typeof mc.pathToFileId.get === 'function') {
      const cachedFid = mc.pathToFileId.get(noteRel);
      if (cachedFid) return cachedFid;
    }
    try {
      const noteAbs = nodePath.join(basePath, ...noteRel.split('/'));
      if (fs.existsSync(noteAbs) && fs.statSync(noteAbs).isFile()) {
        const head = fs.readFileSync(noteAbs, 'utf8').slice(0, 2500);
        const m = head.match(/^file_id:\s*["']?([A-Za-z0-9_-]+)["']?\s*$/m);
        if (m) return m[1];
      }
    } catch (e) { /* ignore */ }
    return null;
  }

  _findRawDirRelPath() {
    const basePath = this._getVaultBasePath();
    if (!basePath) return null;
    const walk = (absCur, relCur, depth) => {
      if (depth > 4) return null;
      try {
        const entries = fs.readdirSync(absCur, { withFileTypes: true });
        for (const ent of entries) {
          if (!ent.isDirectory() || ent.name.startsWith('.')) continue;
          const dotIdx = ent.name.indexOf('.');
          const role = dotIdx >= 0 ? ent.name.slice(dotIdx + 1).toLowerCase() : ent.name.toLowerCase();
          const nextRel = relCur ? `${relCur}/${ent.name}` : ent.name;
          const nextAbs = nodePath.join(absCur, ent.name);
          if (role === 'raw') return nextRel;
          if (ent.name.startsWith('9')) {
            const found = walk(nextAbs, nextRel, depth + 1);
            if (found) return found;
          }
        }
      } catch (e) { /* ignore */ }
      return null;
    };
    return walk(basePath, '', 0);
  }

  _getNonRawGraphMinusTokens() {
    const basePath = this._getVaultBasePath();
    const rawRel = this._findRawDirRelPath();
    if (!basePath || !rawRel) {
      const fb = this._getDynamicEffectivePatterns().map((p) => {
        const clean = p.replace(/\/$/, '');
        const fid = this._resolveFolderFileId(clean);
        return fid ? `-path:${fid}` : `-path:"${clean}"`;
      });
      fb.push('file:.note.md');
      return fb;
    }
    const spineSegs = rawRel.split('/').filter(Boolean);
    const tokens = [];
    let curRel = '';
    for (let i = 0; i < spineSegs.length; i++) {
      const nextSeg = spineSegs[i];
      const curAbs = curRel ? nodePath.join(basePath, ...curRel.split('/')) : basePath;
      try {
        const entries = fs.readdirSync(curAbs, { withFileTypes: true })
          .filter((e) => e.isDirectory() && !e.name.startsWith('.'))
          .sort((a, b) => a.name.localeCompare(b.name));
        for (const ent of entries) {
          if (ent.name === nextSeg) continue;
          const sibRel = curRel ? `${curRel}/${ent.name}` : ent.name;
          const sibFid = this._resolveFolderFileId(sibRel);
          if (sibFid) tokens.push(`-path:${sibFid}`);
        }
      } catch (e) { /* ignore */ }
      const ancFid = this._resolveFolderFileId(curRel);
      if (ancFid) tokens.push(`-path:${ancFid}/.`);
      curRel = curRel ? `${curRel}/${nextSeg}` : nextSeg;
    }
    // Exclude shallow direct children of 941.raw/. (,.raw.list.*.md, ,.raw.folders-overview.md, 941.raw.md)
    const rawFid = this._resolveFolderFileId(rawRel);
    if (rawFid) tokens.push(`-path:${rawFid}/.`);
    const result = [...new Set(tokens)];
    result.push('file:.note.md');
    return result;
  }

  // Graph view filter (100% folder file_id minus-filtering of all non-raw folders)
  async _applyGraphSearch() {
    const path = `${this.app.vault.configDir}/graph.json`;
    let data;
    try {
      const raw = await this.app.vault.adapter.read(path);
      data = JSON.parse(raw);
    } catch (e) {
      return;
    }
    const rawPats = this.settings.patterns || [];
    const effectivePats = this._getDynamicEffectivePatterns();
    const managedTokens = this._getNonRawGraphMinusTokens();
    const managedSet = new Set(managedTokens);
    managedSet.add('file:.note.md');
    let rest = (data.search || '').trim();
    rest = rest.replace(/file:\/\\[.]note\(\\\[.]md\)\?\$\//g, '')
      .replace(/file:\/[^\/\s]*note[^\/\s]*\//g, '')
      .replace(/file:\.note\.md/g, '')
      .replace(/\s+/g, ' ').trim();
    const allToStrip = [...new Set([...rawPats, ...effectivePats, '900.maintenance/', '900.maintenance/940.llm-wiki/'])];
    for (const p of allToStrip) {
      const pclean = p.replace(/\/$/, '');
      const escaped = pclean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const reg = new RegExp(`-path:"?${escaped}(?:/[^"\\s]*)?"?`, 'g');
      rest = rest.replace(reg, '').replace(/\s+/g, ' ').trim();
    }
    const existingTokens = rest ? rest.split(/\s+/).filter(Boolean) : [];
    const userExtraTokens = existingTokens.filter((tok) => !managedSet.has(tok) && tok !== 'file:.note.md' && !tok.startsWith('file:/\\.note'));
    const newSearch = this.settings.excludeGraph
      ? [...managedTokens, ...userExtraTokens].join(' ').trim()
      : userExtraTokens.join(' ').trim();
    let changed = false;
    if (newSearch !== (data.search || '')) {
      data.search = newSearch;
      changed = true;
    }
    if (changed) {
      await this.app.vault.adapter.write(path, JSON.stringify(data, null, 2));
    }
    try {
      const gPlugin = this.app.internalPlugins && this.app.internalPlugins.getPluginById && this.app.internalPlugins.getPluginById('graph');
      if (gPlugin && gPlugin.instance && typeof gPlugin.instance.loadOptions === 'function') {
        await gPlugin.instance.loadOptions();
      }
      const gLeaves = (this.app.workspace && this.app.workspace.getLeavesOfType && this.app.workspace.getLeavesOfType('graph')) || [];
      for (const leaf of gLeaves) {
        const view = leaf && leaf.view;
        const engine = view && (view.dataEngine || view.engine);
        if (engine && typeof engine.setOptions === 'function') {
          engine.setOptions(Object.assign({}, data));
          if (typeof engine.render === 'function') engine.render();
        }
      }
    } catch (e) { /* ignore */ }
    this._reconcileDeletedEntityGhosts();
  }

  async _reconcileDeletedEntityGhosts() {
    try {
      const basePath = this._getVaultBasePath();
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      const fileMap = (this.app && this.app.vault && this.app.vault.fileMap) || {};
      if (!basePath || !adapter) return;
      const wikiDirRel = resolveFolderById('llmwikikb1', '900.Maintenance/940.Llm-wiki/942.Wiki', this.app);
      const entRelPrefix = wikiDirRel + '/942-200.Entities/';
      const entRelPrefixLow = entRelPrefix.toLowerCase();
      const entAbsDir = nodePath.join(basePath, ...wikiDirRel.split('/'), '942-200.Entities');
      let liveNames = null;
      let liveNamesLow = null;
      try {
        const names = await fs.promises.readdir(entAbsDir);
        liveNames = new Set(names);
        liveNamesLow = new Set(names.map((n) => n.toLowerCase()));
      } catch (_e) {
        liveNames = new Set();
        liveNamesLow = new Set();
      }
      let removed = 0;
      for (const relPath of Object.keys(fileMap)) {
        if (!relPath.toLowerCase().startsWith(entRelPrefixLow)) continue;
        const subRel = relPath.slice(entRelPrefix.length);
        const exists = subRel.includes('/')
          ? fs.existsSync(nodePath.join(entAbsDir, ...subRel.split('/')))
          : (liveNames.has(subRel) || liveNamesLow.has(subRel.toLowerCase()));
        if (!exists) {
          const tf = this.app.vault.getAbstractFileByPath && this.app.vault.getAbstractFileByPath(relPath);
          if (tf) {
            if (tf.parent && Array.isArray(tf.parent.children)) {
              tf.parent.children = tf.parent.children.filter((c) => c !== tf);
            }
            delete fileMap[relPath];
            if (typeof this.app.vault.trigger === 'function') {
              this.app.vault.trigger('delete', tf);
            }
            removed++;
          }
        }
      }
      if (removed > 0 && typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('fta-refresh-view'));
      }
    } catch (e) { /* ignore */ }
  }

  async _removeGraphFilter() {
    const path = `${this.app.vault.configDir}/graph.json`;
    try {
      const raw = await this.app.vault.adapter.read(path);
      const data = JSON.parse(raw);
      const managedSet = new Set(this._getNonRawGraphMinusTokens());
      managedSet.add('file:.note.md');
      let rest = (data.search || '').trim();
      rest = rest.replace(/file:\/\\[.]note\(\\\[.]md\)\?\$\//g, '')
        .replace(/file:\/[^\/\s]*note[^\/\s]*\//g, '')
        .replace(/file:\.note\.md/g, '')
        .replace(/\s+/g, ' ').trim();
      const allToStrip = [...new Set([...(this.settings.patterns || []), ...this._getDynamicEffectivePatterns(), '900.maintenance/'])];
      for (const p of allToStrip) {
        const pclean = p.replace(/\/$/, '');
        const escaped = pclean.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const reg = new RegExp(`-path:"?${escaped}(?:/[^"\\s]*)?"?`, 'g');
        rest = rest.replace(reg, '').replace(/\s+/g, ' ').trim();
      }
      const remaining = (rest ? rest.split(/\s+/).filter(Boolean) : []).filter((tok) => !managedSet.has(tok) && tok !== 'file:.note.md' && !tok.startsWith('file:/\\.note')).join(' ');
      if (remaining !== (data.search || '')) {
        data.search = remaining;
        await this.app.vault.adapter.write(path, JSON.stringify(data, null, 2));
      }
    } catch (e) { /* skip */ }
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
      text:
        '지정한 폴더를 영역별로 독립 토글해 숨깁니다. 내장 "제외하는 파일"(userIgnoreFilters)을 쓰지 않고 CSS/DOM hide + Graph filter로 각 영역을 개별 제어합니다.',
    });

    new Setting(containerEl)
      .setName('패턴 목록')
      .setDesc('줄 당 하나씩. 예: 900.maintenance/')
      .addTextArea((text) => {
        text
          .setValue(this.plugin.settings.patterns.join('\n'))
          .onChange(async (value) => {
            const list = value
              .split('\n')
              .map((s) => s.trim())
              .filter((s) => s.length > 0);
            this.plugin.settings.patterns = list;
            await this.plugin.saveSettings();
          });
        text.inputEl.rows = 3;
        text.inputEl.cols = 30;
      });

    containerEl.createEl('h3', { text: '영역별 토글' });

    const makeToggle = (name, desc, key) => {
      new Setting(containerEl)
        .setName(name)
        .setDesc(desc)
        .addToggle((t) =>
          t.setValue(this.plugin.settings[key]).onChange(async (v) => {
            this.plugin.settings[key] = v;
            await this.plugin.saveSettings();
          })
        );
    };

    makeToggle('링크 resolution 차단 (핵심)', 'vault 노트의 [[X]] 가 maintenance 파일을 가리켜도 "존재 안 함" 처리 → 새 파일 생성 흐름. backlinks·graph 도 자동 분리. (maintenance 내부 link 는 정상 동작)', 'blockLinkResolution');
    makeToggle('Quick Switcher (Ctrl+O)', '빠른 전환기 결과에서 숨김 (DOM hide)', 'excludeQuickSwitcher');
    makeToggle('링크 제안 ([[)', 'wiki-link 자동완성 제안에서 숨김 (DOM hide)', 'excludeLinkSuggest');
    makeToggle('검색 (Ctrl+Shift+F)', '전체 검색 결과에서 숨김 (CSS hide)', 'excludeSearch');
    makeToggle('Graph view', 'Graph view 필터에 -path 자동 주입', 'excludeGraph');
    makeToggle('Backlinks panel', '역링크 패널에서 숨김 (CSS hide)', 'excludeBacklinks');
    makeToggle('Outgoing links panel', '보내는 링크 패널에서 숨김 (CSS hide)', 'excludeOutgoing');

    containerEl.createEl('h3', { text: '메모' });
    const note = containerEl.createEl('ul');
    note.createEl('li', {
      text: '내장 userIgnoreFilters 는 사용 안 함 (영역별 분리 위해). 플러그인 비활성화 시 자동 복원.',
    });
    note.createEl('li', {
      text: 'Quick Switcher / 링크 제안은 DOM MutationObserver 로 runtime hide.',
    });
    note.createEl('li', {
      text: '검색 / Backlinks / Outgoing 은 CSS 선택자 hide.',
    });
    note.createEl('li', {
      text: 'Graph view 는 graph.json 의 search 필드에 -path 주입.',
    });
  }
}

module.exports = MaintenanceFilterPlugin;
