'use strict';

const obsidian = require('obsidian');
const path = require('path');
const fs = require('fs');
const { execFile } = require('child_process');

// ============================================================================
// 0. EARLY MODULE-LOAD PATCH (resize-observer-silencer)
// Runs at require() time before Plugin.onload so early ResizeObserver loops
// are prevented cleanly. Guarded by window.__roSilencerPatched.
// ============================================================================

const RO_RX = /ResizeObserver loop (completed with undelivered notifications|limit exceeded)/i;

function patchResizeObserver() {
  if (typeof window === 'undefined' || !window.ResizeObserver) return false;
  if (window.__roSilencerPatched) return false;
  const Native = window.ResizeObserver;

  class WrappedResizeObserver {
    constructor(callback) {
      const wrapped = (entries, observer) => {
        const raf =
          typeof window.requestAnimationFrame === 'function'
            ? window.requestAnimationFrame.bind(window)
            : (fn) => window.setTimeout(fn, 0);
        raf(() => {
          try {
            callback(entries, observer);
          } catch (e) {
            const msg = (e && e.message) || '';
            if (!RO_RX.test(msg)) throw e;
          }
        });
      };
      this._native = new Native(wrapped);
    }
    observe() {
      return this._native.observe.apply(this._native, arguments);
    }
    unobserve() {
      return this._native.unobserve.apply(this._native, arguments);
    }
    disconnect() {
      return this._native.disconnect.apply(this._native, arguments);
    }
  }

  try {
    window.ResizeObserver = WrappedResizeObserver;
    window.__roSilencerPatched = true;
    return true;
  } catch (e) {
    console.warn('[vault-ui-core:resize-observer-silencer] ResizeObserver patch skipped:', e);
    return false;
  }
}

patchResizeObserver();

// ============================================================================
// 1. COMMON CONSTANTS, HELPERS & SETTINGS NORMALIZATION
// ============================================================================

const MODULE_IDS = [
  'resize-observer-silencer',
  'status-bar-collapse',
  'folder-note-opener',
  'native-os-file-drag',
];

const DEFAULT_TASK_ALARM_SETTINGS = {
  noticeOnLayoutReady: true,
  noticeMs: 12000,
  lookAheadDays: 0,
};

const DEFAULT_NOFD_SETTINGS = {
  nativeDragByDefault: true,
  allowAltTabDrag: true,
  showStatusBadge: true,
};

const DEFAULT_SETTINGS = {
  modules: {
    'resize-observer-silencer': true,
    'status-bar-collapse': true,
    'folder-note-opener': true,
    'native-os-file-drag': true,
  },
  nativeDragByDefault: DEFAULT_NOFD_SETTINGS.nativeDragByDefault,
  allowAltTabDrag: DEFAULT_NOFD_SETTINGS.allowAltTabDrag,
  showStatusBadge: DEFAULT_NOFD_SETTINGS.showStatusBadge,
};

function normalizeSettings(raw) {
  const src = raw && typeof raw === 'object' ? raw : {};
  const rawMods = src.modules && typeof src.modules === 'object' ? src.modules : {};
  const modules = {};
  for (const id of MODULE_IDS) {
    modules[id] = rawMods[id] !== false;
  }
  const nofdNested = src.nativeOsFileDrag && typeof src.nativeOsFileDrag === 'object' ? src.nativeOsFileDrag : {};
  return {
    modules,
    nativeDragByDefault:
      src.nativeDragByDefault !== undefined
        ? Boolean(src.nativeDragByDefault)
        : nofdNested.nativeDragByDefault !== undefined
          ? Boolean(nofdNested.nativeDragByDefault)
          : DEFAULT_SETTINGS.nativeDragByDefault,
    allowAltTabDrag:
      src.allowAltTabDrag !== undefined
        ? Boolean(src.allowAltTabDrag)
        : nofdNested.allowAltTabDrag !== undefined
          ? Boolean(nofdNested.allowAltTabDrag)
          : DEFAULT_SETTINGS.allowAltTabDrag,
    showStatusBadge:
      src.showStatusBadge !== undefined
        ? Boolean(src.showStatusBadge)
        : nofdNested.showStatusBadge !== undefined
          ? Boolean(nofdNested.showStatusBadge)
          : DEFAULT_SETTINGS.showStatusBadge,
  };
}

function nowMs() {
  if (typeof performance !== 'undefined' && typeof performance.now === 'function') {
    return performance.now();
  }
  return Date.now();
}

function elAddClass(el, cls) {
  if (!el) return;
  if (typeof el.addClass === 'function') el.addClass(cls);
  else if (el.classList && typeof el.classList.add === 'function') el.classList.add(cls);
}

function elSetText(el, text) {
  if (!el) return;
  if (typeof el.setText === 'function') el.setText(text);
  else el.textContent = text;
}

function elSetAttr(el, key, val) {
  if (!el) return;
  if (typeof el.setAttr === 'function') el.setAttr(key, val);
  else if (typeof el.setAttribute === 'function') el.setAttribute(key, val);
}

// ============================================================================
// 2. SHARED COMMON UI EVENT BUS (VaultUiBus)
// Registers ONE workspace.on('layout-change'), ONE workspace.on('active-leaf-change'),
// and ONE workspace.onLayoutReady(), coalescing bursts via requestAnimationFrame.
// ============================================================================

class VaultUiBus {
  constructor(plugin, app, onError) {
    this.plugin = plugin;
    this.app = app;
    this._onError = typeof onError === 'function' ? onError : (modId, evt, err) => {
      console.error(`[vault-ui-core:bus:${modId}] ${evt} error:`, err);
    };
    this._installed = false;
    this._destroyed = false;
    this._layoutReadyFired = false;
    this._nextId = 1;
    this._layoutChangeListeners = new Map();
    this._activeLeafChangeListeners = new Map();
    this._layoutReadyListeners = new Map();
    this._layoutFrame = null;
    this._leafFrame = null;
    this._pendingLeaf = null;
    this._eventRefs = [];
  }

  _scheduleFrame(cb) {
    if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
      return { kind: 'raf', id: window.requestAnimationFrame(cb) };
    }
    if (typeof requestAnimationFrame === 'function') {
      return { kind: 'raf', id: requestAnimationFrame(cb) };
    }
    return { kind: 'timeout', id: setTimeout(cb, 0) };
  }

  _cancelFrame(handle) {
    if (!handle) return;
    if (handle.kind === 'raf') {
      if (typeof window !== 'undefined' && typeof window.cancelAnimationFrame === 'function') {
        window.cancelAnimationFrame(handle.id);
      } else if (typeof cancelAnimationFrame === 'function') {
        cancelAnimationFrame(handle.id);
      }
    } else {
      clearTimeout(handle.id);
    }
  }

  install() {
    if (this._installed || this._destroyed) return;
    this._installed = true;
    const ws = this.app && this.app.workspace;
    if (!ws) return;

    if (typeof ws.on === 'function') {
      const layoutRef = ws.on('layout-change', () => {
        if (this._destroyed || this._layoutFrame !== null) return;
        this._layoutFrame = this._scheduleFrame(() => {
          this._layoutFrame = null;
          if (this._destroyed) return;
          const snapshot = Array.from(this._layoutChangeListeners.values());
          for (const entry of snapshot) {
            if (this._destroyed) break;
            try {
              entry.fn();
            } catch (err) {
              this._onError(entry.moduleId, 'layout-change', err);
            }
          }
        });
      });
      this._eventRefs.push({ emitter: ws, ref: layoutRef, name: 'layout-change' });
      if (this.plugin && typeof this.plugin.registerEvent === 'function' && layoutRef) {
        this.plugin.registerEvent(layoutRef);
      }

      const leafRef = ws.on('active-leaf-change', (leaf) => {
        if (this._destroyed) return;
        this._pendingLeaf = leaf;
        if (this._leafFrame !== null) return;
        this._leafFrame = this._scheduleFrame(() => {
          this._leafFrame = null;
          const latestLeaf = this._pendingLeaf;
          this._pendingLeaf = null;
          if (this._destroyed) return;
          const snapshot = Array.from(this._activeLeafChangeListeners.values());
          for (const entry of snapshot) {
            if (this._destroyed) break;
            try {
              entry.fn(latestLeaf);
            } catch (err) {
              this._onError(entry.moduleId, 'active-leaf-change', err);
            }
          }
        });
      });
      this._eventRefs.push({ emitter: ws, ref: leafRef, name: 'active-leaf-change' });
      if (this.plugin && typeof this.plugin.registerEvent === 'function' && leafRef) {
        this.plugin.registerEvent(leafRef);
      }
    }

    if (typeof ws.onLayoutReady === 'function') {
      ws.onLayoutReady(() => {
        if (this._destroyed) return;
        this._layoutReadyFired = true;
        const snapshot = Array.from(this._layoutReadyListeners.entries());
        this._layoutReadyListeners.clear();
        for (const [, entry] of snapshot) {
          if (this._destroyed) break;
          try {
            entry.fn();
          } catch (err) {
            this._onError(entry.moduleId, 'layout-ready', err);
          }
        }
      });
    }
  }

  onLayoutChange(fn, moduleId = 'core') {
    if (typeof fn !== 'function' || this._destroyed) return () => {};
    const id = this._nextId++;
    this._layoutChangeListeners.set(id, { moduleId, fn });
    return () => {
      this._layoutChangeListeners.delete(id);
    };
  }

  onActiveLeafChange(fn, moduleId = 'core') {
    if (typeof fn !== 'function' || this._destroyed) return () => {};
    const id = this._nextId++;
    this._activeLeafChangeListeners.set(id, { moduleId, fn });
    return () => {
      this._activeLeafChangeListeners.delete(id);
    };
  }

  onLayoutReady(fn, moduleId = 'core') {
    if (typeof fn !== 'function' || this._destroyed) return () => {};
    if (this._layoutReadyFired) {
      try {
        fn();
      } catch (err) {
        this._onError(moduleId, 'layout-ready', err);
      }
      return () => {};
    }
    const id = this._nextId++;
    this._layoutReadyListeners.set(id, { moduleId, fn });
    return () => {
      this._layoutReadyListeners.delete(id);
    };
  }

  destroy() {
    if (this._destroyed) return;
    this._destroyed = true;
    this._cancelFrame(this._layoutFrame);
    this._layoutFrame = null;
    this._cancelFrame(this._leafFrame);
    this._leafFrame = null;
    this._pendingLeaf = null;
    for (const item of this._eventRefs) {
      try {
        if (item.emitter && item.ref && typeof item.emitter.offref === 'function') {
          item.emitter.offref(item.ref);
        }
      } catch (_err) {
        // ignore
      }
    }
    this._eventRefs = [];
    this._layoutChangeListeners.clear();
    this._activeLeafChangeListeners.clear();
    this._layoutReadyListeners.clear();
  }
}

// ============================================================================
// 3. MODULE 1 — resize-observer-silencer
// ============================================================================

function createResizeObserverSilencerModule() {
  return {
    id: 'resize-observer-silencer',
    _origConsoleError: null,
    _wrappedConsoleError: null,
    _origConsoleWarn: null,
    _wrappedConsoleWarn: null,

    load(ctx) {
      patchResizeObserver();
      if (typeof window === 'undefined' || typeof window.addEventListener !== 'function') return;

      // 1) window 'error' — capture 단계 차단
      ctx.registerDomEvent(
        window,
        'error',
        (e) => {
          const msg = (e && (e.message || (e.error && e.error.message))) || '';
          if (RO_RX.test(msg)) {
            if (typeof e.stopImmediatePropagation === 'function') e.stopImmediatePropagation();
            if (typeof e.preventDefault === 'function') e.preventDefault();
            return false;
          }
        },
        true
      );

      // 2) console.error 래퍼
      const origErr = console.error;
      this._origConsoleError = origErr;
      this._wrappedConsoleError = function () {
        const a0 = arguments[0];
        const s = typeof a0 === 'string' ? a0 : (a0 && a0.message) || '';
        if (RO_RX.test(s)) return;
        return origErr.apply(console, arguments);
      };
      console.error = this._wrappedConsoleError;

      // 3) console.warn 래퍼 (일부 Chromium 버전은 warn으로 출력)
      const origWarn = console.warn;
      this._origConsoleWarn = origWarn;
      this._wrappedConsoleWarn = function () {
        const a0 = arguments[0];
        const s = typeof a0 === 'string' ? a0 : (a0 && a0.message) || '';
        if (RO_RX.test(s)) return;
        return origWarn.apply(console, arguments);
      };
      console.warn = this._wrappedConsoleWarn;

      // 4) unhandledrejection
      ctx.registerDomEvent(
        window,
        'unhandledrejection',
        (e) => {
          const msg = (e && e.reason && (e.reason.message || String(e.reason))) || '';
          if (RO_RX.test(msg)) {
            if (typeof e.preventDefault === 'function') e.preventDefault();
            return false;
          }
        },
        true
      );
    },

    unload() {
      if (this._origConsoleError) {
        if (console.error === this._wrappedConsoleError) {
          console.error = this._origConsoleError;
        }
        this._origConsoleError = null;
        this._wrappedConsoleError = null;
      }
      if (this._origConsoleWarn) {
        if (console.warn === this._wrappedConsoleWarn) {
          console.warn = this._origConsoleWarn;
        }
        this._origConsoleWarn = null;
        this._wrappedConsoleWarn = null;
      }
      // ResizeObserver 패치는 되돌리지 않음 (다른 플러그인이 의존할 수 있음)
    },
  };
}

// ============================================================================
// 4. MODULE 2 — status-bar-collapse
// ============================================================================

const SBC_COLLAPSE_KEY = 'status-bar-collapse:collapsed';

function createStatusBarCollapseModule() {
  return {
    id: 'status-bar-collapse',
    _ctx: null,
    _unloaded: false,
    _statusBar: null,
    _toggleEl: null,
    _retries: 0,

    load(ctx) {
      this._ctx = ctx;
      this._unloaded = false;
      this._statusBar = null;
      this._toggleEl = null;
      this._retries = 0;
      ctx.onLayoutReady(() => this._setup());
    },

    _setup() {
      if (this._unloaded || this._toggleEl) return;
      if (typeof document === 'undefined' || !document.body || typeof document.body.querySelector !== 'function') {
        return;
      }
      const statusBar = document.body.querySelector('.status-bar');
      if (!statusBar) {
        if (this._retries < 25) {
          this._retries += 1;
          this._ctx.setTimeout(() => this._setup(), 400);
        }
        return;
      }
      this._statusBar = statusBar;

      // 토글 핸들을 상태표시줄 내부 항목으로 추가 (CSS order 로 좌측 끝에 고정)
      const item = this._ctx.addStatusBarItem();
      elAddClass(item, 'sbc-toggle');
      elSetAttr(item, 'aria-label', '상태표시줄 접기/펴기');
      elSetAttr(item, 'role', 'button');
      this._toggleEl = item;
      this._ctx.registerDomEvent(item, 'click', () => this._toggle());

      // 마지막 상태 복원
      let collapsed = false;
      try {
        if (typeof window !== 'undefined' && window.localStorage) {
          collapsed = window.localStorage.getItem(SBC_COLLAPSE_KEY) === '1';
        }
      } catch (_err) {
        collapsed = false;
      }
      this._apply(collapsed);
    },

    _toggle() {
      if (!this._statusBar) return;
      const collapsed = !this._statusBar.classList.contains('sbc-collapsed');
      this._apply(collapsed);
      try {
        if (typeof window !== 'undefined' && window.localStorage) {
          window.localStorage.setItem(SBC_COLLAPSE_KEY, collapsed ? '1' : '0');
        }
      } catch (_err) {
        // ignore storage error
      }
    },

    _apply(collapsed) {
      if (!this._statusBar) return;
      this._statusBar.classList.toggle('sbc-collapsed', collapsed);
      if (this._toggleEl) {
        // 펼침 상태: '‹' (접기 유도) / 접힘 상태: '›' (펴기 유도)
        elSetText(this._toggleEl, collapsed ? '›' : '‹');
        elSetAttr(
          this._toggleEl,
          'aria-label',
          collapsed ? '상태표시줄 펴기' : '상태표시줄 접기'
        );
      }
    },

    unload() {
      this._unloaded = true;
      if (this._statusBar && this._statusBar.classList) {
        this._statusBar.classList.remove('sbc-collapsed');
      }
      this._statusBar = null;
      this._toggleEl = null;
      this._ctx = null;
    },
  };
}

// ============================================================================
// 5. MODULE 3 — folder-note-opener
// ============================================================================

function createFolderNoteOpenerModule() {
  return {
    id: 'folder-note-opener',
    _ctx: null,
    _app: null,
    _fnoLeaf: null,

    load(ctx) {
      this._ctx = ctx;
      this._app = ctx.app;
      this._fnoLeaf = null;

      // Pre-register existing rootSplit markdown leaf so first click reuses it
      ctx.onLayoutReady(() => {
        try {
          const ws = this._app.workspace;
          const md = (ws.getLeavesOfType('markdown') || []).find((l) => {
            try {
              return l.getRoot && l.getRoot() === ws.rootSplit;
            } catch (_e) {
              return false;
            }
          });
          if (md) {
            this._fnoLeaf = md;
          }
        } catch (e) {
          console.warn('[vault-ui-core:fno] pre-register failed:', e && e.message);
        }
      });

      ctx.registerWorkspaceEvent('file-menu', (menu, file) => {
        if (!(file instanceof obsidian.TFolder)) return;
        const candidate = `${file.path}/${file.name}.md`;
        const fn = this._app.vault.getAbstractFileByPath(candidate);
        const exists = fn instanceof obsidian.TFile;

        // HIJACK: replace folder-notes' "Open folder note" callback so any click
        // (regardless of which menu item user picks) lands in main editor.
        try {
          const items = menu.items || [];
          for (const it of items) {
            const title = (it.titleEl && it.titleEl.textContent) || '';
            if (/open folder note/i.test(title) && !/MAIN/.test(title)) {
              const wrap = async () => {
                try {
                  if (fn instanceof obsidian.TFile) {
                    await this.openInMainEditor(fn, { newTab: true });
                  }
                } catch (e) {
                  console.error('[vault-ui-core:fno] hijack error:', e);
                }
              };
              if (typeof it.callback === 'function') it.callback = wrap;
              if (it.dom && typeof it.dom.addEventListener === 'function') {
                it.dom.addEventListener(
                  'click',
                  (ev) => {
                    ev.stopImmediatePropagation();
                    ev.preventDefault();
                    wrap();
                    if (menu && typeof menu.hide === 'function') menu.hide();
                  },
                  true
                );
              }
            }
          }
        } catch (e) {
          console.warn('[vault-ui-core:fno] hijack failed:', e && e.message);
        }

        menu.addItem((item) => {
          item.setTitle(exists ? '▶ Open folder note in MAIN editor' : '＋ Create folder note + open in MAIN');
          item.setIcon('arrow-right-circle');
          item.onClick(async () => {
            try {
              let target = fn;
              if (!exists) {
                target = await this._app.vault.create(candidate, this.defaultBody(file));
                new obsidian.Notice(`Folder note created: ${candidate}`);
              }
              await this.openInMainEditor(target, { newTab: true });
            } catch (e) {
              console.error('[vault-ui-core:fno] error:', e);
              new obsidian.Notice(`FNO error: ${e.message}`);
            }
          });
        });
      });

      ctx.registerCommand({
        id: 'open-folder-note-of-active-folder',
        name: "Open folder note of current file's parent folder",
        checkCallback: (checking) => {
          const af = this._app.workspace.getActiveFile();
          if (!af || !af.parent) return false;
          const candidate = `${af.parent.path}/${af.parent.name}.md`;
          const fn = this._app.vault.getAbstractFileByPath(candidate);
          if (!(fn instanceof obsidian.TFile)) return false;
          if (!checking) this.openInMainEditor(fn);
          return true;
        },
      });
    },

    defaultBody(folder) {
      const today = new Date().toISOString().slice(0, 10);
      return [
        '---',
        `title: "${folder.name}"`,
        `description: "@${folder.name} folder note (auto-created by FNO)."`,
        'type: "folder"',
        `created: "${today}"`,
        `modified_date: "${today}"`,
        '---',
        '',
        '### 1. 개요',
        '',
        `\`${folder.path}\` folder note.`,
        '',
      ].join('\n');
    },

    async openInMainEditor(file, opts) {
      const ws = this._app.workspace;
      if (!(file instanceof obsidian.TFile)) {
        console.warn('[vault-ui-core:fno] openInMainEditor called with non-TFile:', file);
        return;
      }
      const newTab = !!(opts && opts.newTab);

      const isInRoot = (l) => {
        try {
          return l.getRoot && l.getRoot() === ws.rootSplit;
        } catch (_e) {
          return false;
        }
      };
      const isAlive = (l) => {
        if (!l) return false;
        try {
          return l.parent && (typeof l.detached === 'undefined' || !l.detached);
        } catch (_e) {
          return false;
        }
      };

      // NEW TAB MODE: always create a fresh tab in rootSplit, never overwrite existing
      if (newTab) {
        const anyRoot =
          (ws.getLeavesOfType('markdown') || []).find(isInRoot) ||
          (this._fnoLeaf && isInRoot(this._fnoLeaf) ? this._fnoLeaf : null);
        if (anyRoot) ws.setActiveLeaf(anyRoot, { focus: false });
        let lf = null;
        try {
          lf = ws.getLeaf('tab');
        } catch (_e) {
          lf = null;
        }
        if (!lf) {
          const child = ws.rootSplit && ws.rootSplit.children && ws.rootSplit.children[0];
          if (child && ws.createLeafBySplit) {
            lf = ws.createLeafBySplit(child, 'vertical', false);
          }
        }
        if (lf) {
          await lf.openFile(file, { active: true });
          ws.setActiveLeaf(lf, { focus: true });
          ws.revealLeaf(lf);
          return;
        }
        await ws.openLinkText(file.path, '', 'tab', { active: true });
        return;
      }

      // REUSE MODE (default): reuse remembered or any rootSplit markdown leaf
      if (isAlive(this._fnoLeaf) && isInRoot(this._fnoLeaf)) {
        try {
          ws.setActiveLeaf(this._fnoLeaf, { focus: true });
          await this._fnoLeaf.openFile(file, { active: true });
          ws.revealLeaf(this._fnoLeaf);
          return;
        } catch (e) {
          console.warn('[vault-ui-core:fno] remembered leaf failed:', e && e.message);
          this._fnoLeaf = null;
        }
      }

      const allMd = ws.getLeavesOfType ? ws.getLeavesOfType('markdown') : [];
      const reuseLeaf = allMd.find(isInRoot);
      if (reuseLeaf) {
        this._fnoLeaf = reuseLeaf;
        ws.setActiveLeaf(reuseLeaf, { focus: true });
        await reuseLeaf.openFile(file, { active: true });
        ws.revealLeaf(reuseLeaf);
        return;
      }

      const child = ws.rootSplit && ws.rootSplit.children && ws.rootSplit.children[0];
      if (child && ws.createLeafBySplit) {
        try {
          const lf = ws.createLeafBySplit(child, 'vertical', false);
          await lf.openFile(file, { active: true });
          ws.setActiveLeaf(lf, { focus: true });
          ws.revealLeaf(lf);
          this._fnoLeaf = lf;
          return;
        } catch (e) {
          console.warn('[vault-ui-core:fno] split failed:', e && e.message);
        }
      }

      await ws.openLinkText(file.path, '', 'tab', { active: true });
    },

    unload() {
      this._fnoLeaf = null;
      this._ctx = null;
      this._app = null;
    },
  };
}

// ============================================================================
// 8. MODULE 6 — native-os-file-drag
// ============================================================================

// Exact 32x32 PNG drag icon embedded in-memory (works even without external drag-icon.png)
const FALLBACK_DRAG_ICON_BASE64 =
  'iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAaElEQVR42mNgGAWDEUzftO8/JZgqDlDRMvhAKkbWN+AOoMgR1HIA2Y6gpgPIcgS1HUCyI2jhA' + 'JJyByUOoEr2JNcBhBw36gCyHQDk3yEHj0bBaBoYjYLRNDAaBaMOGNoOoAUe7fINSgAACxjm8ti9kYUAAAAASUVORK5CYII=';
const FALLBACK_DRAG_ICON_DATA_URL = `data:image/png;base64,${FALLBACK_DRAG_ICON_BASE64}`;

function getElectronRuntime() {
  try {
    const electron = require('electron');
    let remote = electron && electron.remote;
    if (!remote) {
      try {
        remote = require('@electron/remote');
      } catch (_err) {
        remote = null;
      }
    }
    return { electron, remote };
  } catch (_err) {
    return { electron: null, remote: null };
  }
}

function resolveVaultAbsPath(app, vaultRelPath) {
  if (!app || !vaultRelPath) return null;
  try {
    const adapter = app.vault && app.vault.adapter;
    if (!adapter) return null;
    let absPath = null;
    if (typeof adapter.getFullPath === 'function') {
      absPath = adapter.getFullPath(vaultRelPath);
    } else if (typeof adapter.getBasePath === 'function') {
      absPath = path.join(adapter.getBasePath(), vaultRelPath);
    }
    if (!absPath) return null;
    return path.normalize(absPath);
  } catch (_err) {
    return null;
  }
}

function buildStartDragPayload(absPaths, iconPath) {
  const valid = (Array.isArray(absPaths) ? absPaths : []).filter((p) => typeof p === 'string' && p.length > 0);
  if (valid.length === 0) return null;
  const payload = { icon: iconPath };
  if (valid.length === 1) {
    payload.file = valid[0];
  } else {
    payload.files = valid;
  }
  return payload;
}

function encodePowershellUtf16LeBase64(psScript) {
  return Buffer.from(String(psScript || ''), 'utf16le').toString('base64');
}

function escapePowershellSingleQuoted(str) {
  return "'" + String(str).replace(/['\u2018\u2019\u201A\u201B]/g, '$&$&') + "'";
}

function buildClipboardFileDropScript(absPaths) {
  const valid = (Array.isArray(absPaths) ? absPaths : []).filter((p) => typeof p === 'string' && p.length > 0);
  const escaped = valid.map((p) => escapePowershellSingleQuoted(p)).join(', ');
  return [
    'Add-Type -AssemblyName System.Windows.Forms',
    '$col = New-Object System.Collections.Specialized.StringCollection',
    `foreach ($p in @(${escaped})) { if (Test-Path -LiteralPath $p) { [void]$col.Add($p) } }`,
    'if ($col.Count -gt 0) { [System.Windows.Forms.Clipboard]::SetFileDropList($col) } else { exit 1 }',
  ].join('; ');
}

function buildClipboardFileDropStdinScript() {
  return [
    'Add-Type -AssemblyName System.Windows.Forms',
    '$sr = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), [System.Text.Encoding]::UTF8)',
    '$raw = $sr.ReadToEnd()',
    '$sr.Dispose()',
    '$col = New-Object System.Collections.Specialized.StringCollection',
    'foreach ($p in $raw.Split([char]0)) { if ($p.Length -gt 0 -and (Test-Path -LiteralPath $p)) { [void]$col.Add($p) } }',
    'if ($col.Count -gt 0) { [System.Windows.Forms.Clipboard]::SetFileDropList($col) } else { exit 1 }',
  ].join('; ');
}

function shouldTriggerNativeDrag(evt, settings) {
  const cfg = settings || DEFAULT_NOFD_SETTINGS;
  if (!evt) return Boolean(cfg.nativeDragByDefault);
  if (cfg.nativeDragByDefault) {
    // Default ON: normal drag triggers Windows native CF_HDROP; holding Ctrl falls back to internal HTML5 drag
    return !evt.ctrlKey;
  }
  // Opt-in mode: Alt+Drag triggers Windows native CF_HDROP
  return Boolean(evt.altKey);
}

function isDraggableVaultEntry(item) {
  if (!item || typeof item.path !== 'string') return false;
  if (item instanceof obsidian.TFile) return true;
  if ((obsidian.TFolder && item instanceof obsidian.TFolder) || Array.isArray(item.children)) {
    const cleaned = item.path.replace(/^\/+|\/+$/g, '');
    return cleaned.length > 0;
  }
  return false;
}

function isVaultFolderEntry(item) {
  if (!item || typeof item.path !== 'string') return false;
  if (obsidian.TFolder && item instanceof obsidian.TFolder) return true;
  return !(item instanceof obsidian.TFile) && Array.isArray(item.children);
}

function isFolderMoveIntoSelfOrDescendant(folderPath, targetFolderPath) {
  const src = String(folderPath || '').replace(/^\/+|\/+$/g, '');
  const dst = String(targetFolderPath || '').replace(/^\/+|\/+$/g, '');
  if (!src || !dst) return false;
  return dst === src || dst.startsWith(`${src}/`);
}

function extractVaultPathFromDragTarget(target, app) {
  if (!target || typeof target.closest !== 'function' || !app) return null;

  // 1. Core File Explorer & File Tree Alternative elements with data-path (files & non-root folders)
  const pathEl = target.closest('[data-path]');
  if (pathEl) {
    const p = pathEl.getAttribute('data-path');
    if (p) {
      const af = app.vault.getAbstractFileByPath(p);
      if (isDraggableVaultEntry(af)) return af;
    }
  }

  // 2. File Tree Alternative file & folder items
  const ozItem = target.closest('.oz-file-item, .oz-nav-file, .oz-nav-file-title, .oz-folder-element, .nav-folder-title');
  if (ozItem) {
    const dp =
      ozItem.getAttribute('data-path') ||
      (ozItem.querySelector && ozItem.querySelector('[data-path]') && ozItem.querySelector('[data-path]').getAttribute('data-path'));
    if (dp) {
      const af = app.vault.getAbstractFileByPath(dp);
      if (isDraggableVaultEntry(af)) return af;
    }
  }

  // 3. Internal link / embedded image
  const linkEl = target.closest('a.internal-link');
  if (linkEl) {
    const href = linkEl.getAttribute('data-href') || linkEl.getAttribute('href') || '';
    if (href) {
      const cleanHref = href.split('#')[0];
      const active = app.workspace && app.workspace.getActiveFile ? app.workspace.getActiveFile() : null;
      const dest = app.metadataCache && app.metadataCache.getFirstLinkpathDest(cleanHref, active ? active.path : '');
      if (isDraggableVaultEntry(dest)) return dest;
    }
  }

  return null;
}

function createNativeOsFileDragModule() {
  return {
    id: 'native-os-file-drag',
    _ctx: null,
    _app: null,
    _unloaded: false,
    _origDragFile: null,
    _wrappedDragFile: null,
    _origDragFolder: null,
    _wrappedDragFolder: null,
    _origDragFiles: null,
    _wrappedDragFiles: null,
    _activeNativeDrag: null,
    _dragEndTimer: null,
    _clipboardProcs: null,
    _attachedWindows: null,
    _statusEl: null,

    load(ctx) {
      this._ctx = ctx;
      this._app = ctx.app;
      this._unloaded = false;
      this._origDragFile = null;
      this._wrappedDragFile = null;
      this._origDragFolder = null;
      this._wrappedDragFolder = null;
      this._origDragFiles = null;
      this._wrappedDragFiles = null;
      this._activeNativeDrag = null;
      this._dragEndTimer = null;
      this._clipboardProcs = new Set();
      this._attachedWindows = new WeakSet();
      this._statusEl = null;

      ctx.registerCommand({
        id: 'copy-active-file-to-windows-clipboard',
        name: '현재 파일 Windows 파일 복사 (브라우저 Ctrl+V 업로드)',
        callback: () => {
          const f = this._app.workspace.getActiveFile();
          if (!f) {
            new obsidian.Notice('활성 파일이 없습니다.');
            return;
          }
          this.copyFilesToWindowsClipboard([f]);
        },
      });

      ctx.registerCommand({
        id: 'toggle-native-drag-mode',
        name: 'Windows 네이티브 파일 드래그 기본 모드 전환',
        callback: async () => {
          try {
            const s = ctx.getSettings();
            s.nativeDragByDefault = !s.nativeDragByDefault;
            await ctx.saveSettings();
            this.updateStatusBadge();
            new obsidian.Notice(
              s.nativeDragByDefault
                ? 'Windows 네이티브 파일 드래그: 기본 ON (Ctrl+드래그=내부전용)'
                : 'Windows 네이티브 파일 드래그: Alt+드래그 모드'
            );
          } catch (_err) {
            // ignore
          }
        },
      });

      // File & folder right-click context menu -> Copy as Windows file/folder (CF_HDROP clipboard)
      ctx.registerWorkspaceEvent('file-menu', (menu, file) => {
        if (isDraggableVaultEntry(file)) {
          const isFolder = isVaultFolderEntry(file);
          menu.addItem((item) => {
            item
              .setTitle(
                isFolder
                  ? 'Windows 폴더로 복사 (탐색기·터미널 Ctrl+V)'
                  : 'Windows 파일로 복사 (브라우저 Ctrl+V 업로드)'
              )
              .setIcon('copy')
              .onClick(() => this.copyFilesToWindowsClipboard([file]));
          });
        }
      });

      ctx.registerWorkspaceEvent('files-menu', (menu, files) => {
        const entries = (files || []).filter((f) => isDraggableVaultEntry(f));
        if (entries.length > 0) {
          menu.addItem((item) => {
            item
              .setTitle(`Windows 항목 ${entries.length}개 복사 (브라우저·터미널 Ctrl+V)`)
              .setIcon('copy')
              .onClick(() => this.copyFilesToWindowsClipboard(entries));
          });
        }
      });

      this._installDragManagerHooks();
      this._installDomDragAndSelfDropHooks();

      ctx.onLayoutReady(() => {
        if (this._unloaded) return;
        this._statusEl = ctx.addStatusBarItem();
        elAddClass(this._statusEl, 'nofd-status-badge');
        ctx.registerDomEvent(this._statusEl, 'click', async () => {
          try {
            const s = ctx.getSettings();
            s.nativeDragByDefault = !s.nativeDragByDefault;
            await ctx.saveSettings();
            this.updateStatusBadge();
          } catch (_err) {
            // ignore
          }
        });
        this.updateStatusBadge();
      });
    },

    unload() {
      this._unloaded = true;
      this._clearDragEndTimer();
      this._restoreDragManagerHooks();
      this._activeNativeDrag = null;
      this._statusEl = null;
      if (this._clipboardProcs) {
        for (const proc of this._clipboardProcs) {
          try {
            proc.kill();
          } catch (_err) {
            // ignore
          }
        }
        this._clipboardProcs.clear();
      }
      this._attachedWindows = null;
      this._ctx = null;
      this._app = null;
    },

    _clearDragEndTimer() {
      if (this._dragEndTimer !== null && this._dragEndTimer !== undefined) {
        if (typeof window !== 'undefined' && typeof window.clearTimeout === 'function') {
          window.clearTimeout(this._dragEndTimer);
        } else {
          clearTimeout(this._dragEndTimer);
        }
        this._dragEndTimer = null;
      }
    },

    updateStatusBadge() {
      if (!this._statusEl || !this._ctx) return;
      const s = this._ctx.getSettings();
      if (!s.showStatusBadge) {
        if (this._statusEl.style) this._statusEl.style.display = 'none';
        return;
      }
      if (this._statusEl.style) this._statusEl.style.display = '';
      elSetText(this._statusEl, s.nativeDragByDefault ? 'WinDrag: ON' : 'WinDrag: Alt');
      elSetAttr(
        this._statusEl,
        'aria-label',
        s.nativeDragByDefault
          ? 'Windows 탐색기 네이티브 파일 드래그 활성 (클릭하여 Alt 모드로 전환)'
          : 'Alt+드래그 시 Windows 네이티브 파일 드래그 (클릭하여 기본 ON 전환)'
      );
    },

    _getDragIconPath() {
      const configDir = (this._app && this._app.vault && this._app.vault.configDir) || '.obsidian';
      const candidates = [
        path.join(configDir, 'plugins', 'vault-ui-core', 'drag-icon.png'),
        path.join(configDir, 'plugins', 'native-os-file-drag', 'drag-icon.png'),
      ];
      for (const iconRel of candidates) {
        const abs = resolveVaultAbsPath(this._app, iconRel);
        if (!abs) continue;
        try {
          fs.accessSync(abs, fs.constants.R_OK);
          const st = fs.statSync(abs);
          if (st.isFile() && st.size > 0) {
            return abs;
          }
        } catch (_err) {
          // try next candidate
        }
      }
      return null;
    },

    _createFallbackDragIcon(electron, remote) {
      const sources = [electron && electron.nativeImage, remote && remote.nativeImage];
      for (const ni of sources) {
        if (!ni) continue;
        if (typeof ni.createFromDataURL === 'function') {
          try {
            const img = ni.createFromDataURL(FALLBACK_DRAG_ICON_DATA_URL);
            if (img && (typeof img.isEmpty !== 'function' || !img.isEmpty())) {
              return img;
            }
          } catch (_err) {
            // try next
          }
        }
        if (typeof ni.createFromBuffer === 'function') {
          try {
            const img = ni.createFromBuffer(Buffer.from(FALLBACK_DRAG_ICON_BASE64, 'base64'));
            if (img && (typeof img.isEmpty !== 'function' || !img.isEmpty())) {
              return img;
            }
          } catch (_err) {
            // try next
          }
        }
      }
      return null;
    },

    _startNativeOsDrag(evt, entries) {
      if (this._unloaded) return false;
      this._clearDragEndTimer();
      const validEntries = (entries || []).filter((f) => isDraggableVaultEntry(f));
      if (validEntries.length === 0) return false;

      const absPaths = [];
      for (const entry of validEntries) {
        const abs = resolveVaultAbsPath(this._app, entry.path);
        if (abs && fs.existsSync(abs)) {
          absPaths.push(abs);
        }
      }
      if (absPaths.length === 0) return false;

      const { electron, remote } = getElectronRuntime();
      const wc =
        (remote && typeof remote.getCurrentWebContents === 'function' && remote.getCurrentWebContents()) ||
        (remote &&
          typeof remote.getCurrentWindow === 'function' &&
          remote.getCurrentWindow() &&
          remote.getCurrentWindow().webContents);
      if (!wc || typeof wc.startDrag !== 'function') {
        return false;
      }

      const iconPath = this._getDragIconPath();
      const iconArg = iconPath || this._createFallbackDragIcon(electron, remote);
      if (!iconArg) return false;

      const payload = buildStartDragPayload(absPaths, iconArg);
      if (!payload) return false;

      this._activeNativeDrag = {
        tfiles: validEntries,
        entries: validEntries,
        absPaths,
        startedAt: Date.now(),
      };

      let started = false;
      try {
        wc.startDrag(payload);
        started = true;
      } catch (_err) {
        if (iconPath && remote && remote.nativeImage && typeof remote.nativeImage.createFromPath === 'function') {
          try {
            const imgFromPath = remote.nativeImage.createFromPath(iconPath);
            if (imgFromPath && (typeof imgFromPath.isEmpty !== 'function' || !imgFromPath.isEmpty())) {
              const retryPayload = buildStartDragPayload(absPaths, imgFromPath);
              if (retryPayload) {
                wc.startDrag(retryPayload);
                started = true;
              }
            }
          } catch (_err2) {
            started = false;
          }
        }
        if (!started && iconPath) {
          try {
            const fallbackImg = this._createFallbackDragIcon(electron, remote);
            const fallbackPayload = fallbackImg ? buildStartDragPayload(absPaths, fallbackImg) : null;
            if (fallbackPayload) {
              wc.startDrag(fallbackPayload);
              started = true;
            }
          } catch (_err3) {
            started = false;
          }
        }
      }

      if (!started) {
        this._activeNativeDrag = null;
        return false;
      }

      if (evt && typeof evt.preventDefault === 'function') evt.preventDefault();
      if (evt && typeof evt.stopPropagation === 'function') evt.stopPropagation();
      return true;
    },

    _installDragManagerHooks() {
      const dm = this._app && this._app.dragManager;
      if (!dm) return;

      if (typeof dm.dragFile === 'function' && !this._origDragFile) {
        this._origDragFile = dm.dragFile;
        const orig = this._origDragFile;
        this._wrappedDragFile = (evt, file, source) => {
          const s = this._ctx ? this._ctx.getSettings() : DEFAULT_SETTINGS;
          if (!this._unloaded && isDraggableVaultEntry(file) && shouldTriggerNativeDrag(evt, s)) {
            if (this._startNativeOsDrag(evt, [file])) {
              return null;
            }
          }
          return orig.call(dm, evt, file, source);
        };
        dm.dragFile = this._wrappedDragFile;
      }

      if (typeof dm.dragFolder === 'function' && !this._origDragFolder) {
        this._origDragFolder = dm.dragFolder;
        const orig = this._origDragFolder;
        this._wrappedDragFolder = (evt, folder, source) => {
          const s = this._ctx ? this._ctx.getSettings() : DEFAULT_SETTINGS;
          if (!this._unloaded && isDraggableVaultEntry(folder) && shouldTriggerNativeDrag(evt, s)) {
            if (this._startNativeOsDrag(evt, [folder])) {
              return null;
            }
          }
          return orig.call(dm, evt, folder, source);
        };
        dm.dragFolder = this._wrappedDragFolder;
      }

      if (typeof dm.dragFiles === 'function' && !this._origDragFiles) {
        this._origDragFiles = dm.dragFiles;
        const orig = this._origDragFiles;
        this._wrappedDragFiles = (evt, files, source) => {
          const s = this._ctx ? this._ctx.getSettings() : DEFAULT_SETTINGS;
          const valid = (Array.isArray(files) ? files : []).filter((f) => isDraggableVaultEntry(f));
          if (!this._unloaded && valid.length > 0 && shouldTriggerNativeDrag(evt, s)) {
            if (this._startNativeOsDrag(evt, valid)) {
              return null;
            }
          }
          return orig.call(dm, evt, files, source);
        };
        dm.dragFiles = this._wrappedDragFiles;
      }
    },

    _restoreDragManagerHooks() {
      const dm = this._app && this._app.dragManager;
      if (!dm) return;
      if (this._origDragFile) {
        if (dm.dragFile === this._wrappedDragFile) {
          dm.dragFile = this._origDragFile;
        }
        this._origDragFile = null;
        this._wrappedDragFile = null;
      }
      if (this._origDragFolder) {
        if (dm.dragFolder === this._wrappedDragFolder) {
          dm.dragFolder = this._origDragFolder;
        }
        this._origDragFolder = null;
        this._wrappedDragFolder = null;
      }
      if (this._origDragFiles) {
        if (dm.dragFiles === this._wrappedDragFiles) {
          dm.dragFiles = this._origDragFiles;
        }
        this._origDragFiles = null;
        this._wrappedDragFiles = null;
      }
    },

    _resolveMarkdownViewForEditor(editorEl) {
      const editorDoc = editorEl && editorEl.ownerDocument ? editorEl.ownerDocument : null;
      if (editorEl && this._app && this._app.workspace && typeof this._app.workspace.getLeavesOfType === 'function') {
        const mdLeaves = this._app.workspace.getLeavesOfType('markdown') || [];
        for (const leaf of mdLeaves) {
          const view = leaf && leaf.view;
          const container = view && view.containerEl;
          if (!container || typeof container.contains !== 'function') continue;
          if (editorDoc && container.ownerDocument && container.ownerDocument !== editorDoc) continue;
          try {
            if (container.contains(editorEl)) {
              return view;
            }
          } catch (_err) {
            // ignore cross-document DOM exceptions
          }
        }
      }
      if (this._app && this._app.workspace && typeof this._app.workspace.getActiveViewOfType === 'function') {
        const activeView = this._app.workspace.getActiveViewOfType(obsidian.MarkdownView);
        if (activeView) {
          const activeDoc = activeView.containerEl && activeView.containerEl.ownerDocument;
          if (!editorDoc || !activeDoc || activeDoc === editorDoc) {
            return activeView;
          }
        }
      }
      return null;
    },

    _installDomDragAndSelfDropHooks() {
      if (this._ctx && this._app && this._app.workspace && typeof this._app.workspace.on === 'function') {
        this._ctx.registerWorkspaceEvent('window-open', (_wsWin, popoutWin) => {
          if (!this._unloaded && popoutWin) {
            this._attachWindowDragHooks(popoutWin);
          }
        });
      }
      if (typeof window === 'undefined') return;
      this._attachWindowDragHooks(window);
    },

    _attachWindowDragHooks(targetWin) {
      if (!targetWin || !this._ctx) return;
      if (!this._attachedWindows) this._attachedWindows = new WeakSet();
      if (this._attachedWindows.has(targetWin)) return;
      this._attachedWindows.add(targetWin);

      // Capture-phase dragstart for tab headers (Alt+Drag) and internal links (Alt+Drag)
      this._ctx.registerDomEvent(
        targetWin,
        'dragstart',
        (evt) => {
          if (this._unloaded) return;
          const target = evt && evt.target;
          if (!target || typeof target.closest !== 'function') return;
          const s = this._ctx.getSettings();

          if (s.allowAltTabDrag && evt.altKey) {
            const tabHeader = target.closest('.workspace-tab-header');
            if (tabHeader) {
              const activeFile =
                this._app.workspace && this._app.workspace.getActiveFile ? this._app.workspace.getActiveFile() : null;
              if (activeFile instanceof obsidian.TFile) {
                this._startNativeOsDrag(evt, [activeFile]);
                return;
              }
            }
            const linkFile = extractVaultPathFromDragTarget(target, this._app);
            if (linkFile) {
              this._startNativeOsDrag(evt, [linkFile]);
            }
          }
        },
        { capture: true }
      );

      // Self-drop shield: prevent duplicate import on drop back into Obsidian
      this._ctx.registerDomEvent(
        targetWin,
        'drop',
        async (evt) => {
          if (this._unloaded) return;
          try {
            const active = this._activeNativeDrag;
            if (!active || Date.now() - active.startedAt > 120000) {
              this._activeNativeDrag = null;
              return;
            }
            const droppedFiles =
              evt && evt.dataTransfer && evt.dataTransfer.files ? Array.from(evt.dataTransfer.files) : [];
            const activeSet = new Set(active.absPaths.map((p) => p.toLowerCase()));
            const getDroppedPath = (f) => {
              if (f && typeof f.path === 'string' && f.path) return f.path;
              try {
                const { electron } = getElectronRuntime();
                if (electron && electron.webUtils && typeof electron.webUtils.getPathForFile === 'function') {
                  return electron.webUtils.getPathForFile(f) || '';
                }
              } catch (_e) {
                // ignore
              }
              return '';
            };
            const isSelfDrop =
              droppedFiles.length > 0 &&
              droppedFiles.every((f) => {
                const raw = getDroppedPath(f);
                const fp = raw ? path.normalize(raw).toLowerCase() : '';
                return fp && activeSet.has(fp);
              });

            if (!isSelfDrop) {
              this._activeNativeDrag = null;
              return;
            }

            evt.preventDefault();
            evt.stopPropagation();
            this._activeNativeDrag = null;

            const target = evt.target;
            if (!target || typeof target.closest !== 'function') return;

            const fileManager = this._app && this._app.fileManager;

            // Case 1: Dropped onto a folder -> move file(s) or folder(s) cleanly inside vault
            const folderEl = target.closest('.oz-folder-element[data-path], .nav-folder-title[data-path]');
            if (folderEl) {
              if (!fileManager || typeof fileManager.renameFile !== 'function') return;
              const folderPath = (folderEl.getAttribute('data-path') || '').replace(/^\/+|\/+$/g, '');
              let moved = 0;
              for (const entry of active.tfiles) {
                if (this._unloaded) return;
                if (!entry || !entry.path || !entry.name) continue;
                if (isVaultFolderEntry(entry) && isFolderMoveIntoSelfOrDescendant(entry.path, folderPath)) {
                  new obsidian.Notice('폴더를 자기 자신이나 하위 폴더로 이동할 수 없습니다.');
                  continue;
                }
                const destPath = folderPath ? `${folderPath}/${entry.name}` : entry.name;
                if (destPath !== entry.path) {
                  try {
                    await fileManager.renameFile(entry, destPath);
                    moved += 1;
                  } catch (_err) {
                    // ignore collision
                  }
                }
              }
              if (moved > 0 && !this._unloaded) {
                new obsidian.Notice(`${moved}개 항목 이동 완료 → ${folderPath || '/'}`);
              }
              return;
            }

            // Case 2: Dropped onto Markdown editor -> insert clean wikilinks
            const editorEl = target.closest('.cm-editor, .markdown-source-view');
            if (editorEl) {
              const view = this._resolveMarkdownViewForEditor(editorEl);
              if (view && view.editor && view.file) {
                const links = active.tfiles
                  .filter((entry) => Boolean(entry && entry.path))
                  .map((entry) => {
                    if (entry instanceof obsidian.TFile) {
                      return fileManager && typeof fileManager.generateMarkdownLink === 'function'
                        ? fileManager.generateMarkdownLink(entry, view.file.path)
                        : `[[${entry.path}]]`;
                    }
                    const folderNotePath = `${entry.path}/${entry.name}.md`;
                    const folderNote = this._app.vault && this._app.vault.getAbstractFileByPath(folderNotePath);
                    if (folderNote instanceof obsidian.TFile) {
                      return fileManager && typeof fileManager.generateMarkdownLink === 'function'
                        ? fileManager.generateMarkdownLink(folderNote, view.file.path)
                        : `[[${folderNote.path}]]`;
                    }
                    return entry.path;
                  });
                if (links.length > 0) {
                  const ed = view.editor;
                  ed.replaceRange(links.join('\n'), ed.getCursor());
                }
                return;
              }
            }
          } catch (_err) {
            this._activeNativeDrag = null;
          }
        },
        { capture: true }
      );

      this._ctx.registerDomEvent(targetWin, 'dragend', () => {
        if (this._unloaded) return;
        this._clearDragEndTimer();
        const sched =
          typeof window !== 'undefined' && typeof window.setTimeout === 'function'
            ? window.setTimeout.bind(window)
            : setTimeout;
        this._dragEndTimer = sched(() => {
          this._dragEndTimer = null;
          this._activeNativeDrag = null;
        }, 250);
      });
    },

    copyFilesToWindowsClipboard(tfiles) {
      if (this._unloaded) return;
      if (process.platform !== 'win32') {
        new obsidian.Notice('Windows 파일 클립보드 복사는 Windows에서만 지원됩니다.');
        return;
      }
      const absPaths = [];
      for (const tf of tfiles || []) {
        if (!tf || !tf.path) continue;
        const abs = resolveVaultAbsPath(this._app, tf.path);
        if (abs && fs.existsSync(abs)) {
          absPaths.push(abs);
        }
      }
      if (absPaths.length === 0) {
        new obsidian.Notice('복사할 실제 디스크 파일을 찾을 수 없습니다.');
        return;
      }
      const ps = buildClipboardFileDropStdinScript();
      const encoded = encodePowershellUtf16LeBase64(ps);
      let finished = false;
      let child = null;
      try {
        child = execFile(
          'powershell.exe',
          ['-NoProfile', '-NonInteractive', '-STA', '-WindowStyle', 'Hidden', '-EncodedCommand', encoded],
          { windowsHide: true, timeout: 8000, maxBuffer: 1024 * 1024 },
          (err) => {
            finished = true;
            if (this._clipboardProcs && child) {
              this._clipboardProcs.delete(child);
            }
            if (this._unloaded) return;
            if (err) {
              new obsidian.Notice('Windows 파일 클립보드 복사에 실패했습니다.');
            } else {
              new obsidian.Notice(`Windows 파일 ${absPaths.length}개 복사 완료 — 브라우저/앱에서 Ctrl+V로 업로드하세요.`);
            }
          }
        );
      } catch (_err) {
        if (!this._unloaded) {
          new obsidian.Notice('Windows 파일 클립보드 복사에 실패했습니다.');
        }
        return;
      }
      if (child) {
        if (typeof child.on === 'function') {
          child.on('error', () => {});
        }
        if (!finished) {
          if (!this._clipboardProcs) this._clipboardProcs = new Set();
          this._clipboardProcs.add(child);
        }
        if (child.stdin) {
          if (typeof child.stdin.on === 'function') {
            child.stdin.on('error', () => {});
          }
          try {
            child.stdin.end(absPaths.join('\0'), 'utf8');
          } catch (_err) {
            // ignore synchronous EPIPE / destroyed-stream errors
          }
        }
      }
    },
  };
}

// ============================================================================
// 10. MODULE REGISTRY
// ============================================================================

function buildDefaultModuleRegistry() {
  return [
    {
      id: 'resize-observer-silencer',
      name: 'ResizeObserver Silencer',
      desc: 'rAF 래퍼 및 window/console 가드로 무해한 ResizeObserver loop 에러를 차단합니다.',
      create: createResizeObserverSilencerModule,
    },
    {
      id: 'status-bar-collapse',
      name: 'Status Bar Collapse',
      desc: '상태표시줄 가로 스크롤 가둠 및 좌측 ‹/› 접기·펴기 토글을 제공합니다.',
      create: createStatusBarCollapseModule,
    },
    {
      id: 'folder-note-opener',
      name: 'Folder Note Opener',
      desc: '폴더 우클릭 및 커맨드로 폴더 노트(X/X.md)를 메인 에디터에 엽니다.',
      create: createFolderNoteOpenerModule,
    },
    {
      id: 'native-os-file-drag',
      name: 'Native OS File Drag',
      desc: 'Windows 네이티브 CF_HDROP 파일 드래그, 내부 셀프드롭 보호 및 Windows 파일 클립보드 복사를 제공합니다.',
      create: createNativeOsFileDragModule,
    },
  ];
}

// ============================================================================
// 11. SETTINGS TAB (Vault UI Core)
// ============================================================================

class VaultUiCoreSettingTab extends obsidian.PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl('h2', { text: 'UI Shield' });

    const telemetry = this.plugin.getTelemetry();
    const totalCount = this.plugin._registry.length;
    let activeCount = 0;
    let errorCount = 0;
    let totalMs = 0;
    for (const desc of this.plugin._registry) {
      const t = telemetry[desc.id];
      if (!t) continue;
      if (t.status === 'loaded') {
        activeCount += 1;
        totalMs += t.loadMs || 0;
      } else if (t.status === 'error') {
        errorCount += 1;
        totalMs += t.loadMs || 0;
      }
    }

    const summaryText =
      `활성 모듈 ${activeCount}/${totalCount} · 총 로드 시간 ${totalMs.toFixed(2)} ms` +
      (errorCount > 0 ? ` · 오류 ${errorCount}건 (격리됨)` : ' · 정상');
    containerEl.createEl('div', { text: summaryText, cls: 'vuc-telemetry-summary' });

    // --- Section 1: 7 Modules Toggle + Load-Time Telemetry ---
    containerEl.createEl('h3', { text: 'Modules & Telemetry', cls: 'vuc-section-heading' });

    for (const desc of this.plugin._registry) {
      const t = telemetry[desc.id] || { status: 'disabled', loadMs: 0, error: null, runtimeErrors: 0 };
      const statusLabel =
        t.status === 'loaded'
          ? `ON · ${(t.loadMs || 0).toFixed(2)} ms` + (t.runtimeErrors > 0 ? ` · runtimeErr:${t.runtimeErrors}` : '')
          : t.status === 'error'
            ? `ERR · ${(t.loadMs || 0).toFixed(2)} ms (${t.error || 'failed'})`
            : 'OFF';

      const setting = new obsidian.Setting(containerEl)
        .setName(desc.name)
        .setDesc(`${desc.desc} [${statusLabel}]`)
        .addToggle((toggle) =>
          toggle.setValue(Boolean(this.plugin.settings.modules[desc.id])).onChange(async (val) => {
            await this.plugin.setModuleEnabled(desc.id, val);
            this.display();
          })
        );

      if (setting.nameEl && typeof setting.nameEl.createSpan === 'function') {
        const badgeCls =
          t.status === 'loaded' ? 'vuc-badge vuc-badge-ok' : t.status === 'error' ? 'vuc-badge vuc-badge-err' : 'vuc-badge vuc-badge-off';
        setting.nameEl.createSpan({ text: statusLabel, cls: badgeCls });
      }
    }


    // --- Section 3: Native OS File Drag Settings ---
    containerEl.createEl('h3', { text: 'Native OS File Drag', cls: 'vuc-section-heading' });

    new obsidian.Setting(containerEl)
      .setName('기본 드래그 시 Windows 네이티브 파일 드래그 사용')
      .setDesc(
        '켜짐: 일반 드래그만으로 Chrome·Brave·Edge·Discord·Slack·Web apps에 파일 업로드 가능 (내부 전용 드래그는 Ctrl+드래그). 꺼짐: Alt+드래그 시 네이티브 파일 드래그.'
      )
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.nativeDragByDefault)).onChange(async (val) => {
          this.plugin.settings.nativeDragByDefault = val;
          await this.plugin.saveSettings();
          const nofd = this.plugin.getModule('native-os-file-drag');
          if (nofd && typeof nofd.updateStatusBadge === 'function') {
            nofd.updateStatusBadge();
          }
        })
      );

    new obsidian.Setting(containerEl)
      .setName('열린 탭 헤더 Alt+드래그로 파일 외부 업로드')
      .setDesc('상단 탭 제목을 Alt+드래그하면 현재 열려있는 PDF·노트·파일을 브라우저로 바로 드래그 업로드합니다.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.allowAltTabDrag)).onChange(async (val) => {
          this.plugin.settings.allowAltTabDrag = val;
          await this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('상태표시줄 드래그 모드 배지 표시')
      .setDesc('하단 상태표시줄에서 클릭 한 번으로 드래그 모드를 전환할 수 있습니다.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.showStatusBadge)).onChange(async (val) => {
          this.plugin.settings.showStatusBadge = val;
          await this.plugin.saveSettings();
          const nofd = this.plugin.getModule('native-os-file-drag');
          if (nofd && typeof nofd.updateStatusBadge === 'function') {
            nofd.updateStatusBadge();
          }
        })
      );
  }
}

// ============================================================================
// 12. MAIN PLUGIN — VaultUiCorePlugin
// ============================================================================

class VaultUiCorePlugin extends obsidian.Plugin {
  constructor(app, manifest) {
    super(app, manifest);
    this._registry = buildDefaultModuleRegistry();
    this._activeModules = new Map();
    this._telemetry = new Map();
    this._commandHandlers = new Map(); // cmdId -> { moduleId, def }
    this._registeredCommands = new Set();
    this._unloaded = false;
    this.settings = normalizeSettings(null);
    this.bus = null;
  }

  async onload() {
    this._unloaded = false;
    let rawData = null;
    try {
      rawData = await this.loadData();
    } catch (err) {
      console.warn('[vault-ui-core] loadData failed, using defaults:', err);
    }
    if (this._unloaded) return;
    this.settings = normalizeSettings(rawData);

    // Initialize shared rAF-coalesced event bus (1 layout-change + 1 active-leaf-change + 1 onLayoutReady)
    this.bus = new VaultUiBus(this, this.app, (modId, evtName, err) => {
      this._recordRuntimeError(modId, evtName, err);
    });
    this.bus.install();

    this.addSettingTab(new VaultUiCoreSettingTab(this.app, this));

    // Load all enabled modules with per-module fault isolation
    for (const desc of this._registry) {
      if (this._unloaded) break;
      if (this.settings.modules[desc.id] !== false) {
        await this.loadModule(desc.id);
      } else {
        this._telemetry.set(desc.id, {
          id: desc.id,
          status: 'disabled',
          loadMs: 0,
          error: null,
          runtimeErrors: 0,
        });
      }
    }

    if (!this._unloaded) {
      const loadedIds = Array.from(this._activeModules.keys());
      console.log(`[vault-ui-core] loaded ${loadedIds.length}/${this._registry.length} modules: ${loadedIds.join(', ')}`);
    }
  }

  onunload() {
    this._unloaded = true;
    const activeIds = Array.from(this._activeModules.keys()).reverse();
    for (const id of activeIds) {
      this.unloadModule(id);
    }
    this._commandHandlers.clear();
    if (this.bus) {
      try {
        this.bus.destroy();
      } catch (err) {
        console.error('[vault-ui-core] bus destroy error:', err);
      }
      this.bus = null;
    }
    console.log('[vault-ui-core] unloaded');
  }

  async saveSettings() {
    try {
      await this.saveData(this.settings);
      return true;
    } catch (err) {
      console.warn('[vault-ui-core] saveData failed:', err);
      return false;
    }
  }

  getModule(moduleId) {
    const rec = this._activeModules.get(moduleId);
    return rec ? rec.ctrl : null;
  }

  isModuleLoaded(moduleId) {
    return this._activeModules.has(moduleId);
  }

  getTelemetry() {
    const out = {};
    for (const desc of this._registry) {
      const t = this._telemetry.get(desc.id);
      out[desc.id] = t
        ? Object.assign({}, t)
        : { id: desc.id, status: 'disabled', loadMs: 0, error: null, runtimeErrors: 0 };
    }
    return out;
  }

  async setModuleEnabled(moduleId, enabled) {
    const flag = Boolean(enabled);
    this.settings.modules[moduleId] = flag;
    await this.saveSettings();
    if (flag) {
      return await this.loadModule(moduleId);
    }
    this.unloadModule(moduleId);
    return { ok: true, loadMs: 0 };
  }

  _recordRuntimeError(moduleId, contextLabel, err) {
    console.error(`[vault-ui-core:${moduleId}] ${contextLabel} error:`, err);
    const t = this._telemetry.get(moduleId);
    if (t) {
      t.runtimeErrors = (t.runtimeErrors || 0) + 1;
    }
  }

  _registerModuleCommand(moduleId, cmdDef) {
    if (!cmdDef || !cmdDef.id) return () => {};
    const cmdId = cmdDef.id;
    this._commandHandlers.set(cmdId, { moduleId, def: cmdDef });

    if (!this._registeredCommands.has(cmdId)) {
      this._registeredCommands.add(cmdId);
      const plugin = this;
      this.addCommand({
        id: cmdId,
        name: cmdDef.name || cmdId,
        checkCallback(checking) {
          const active = plugin._commandHandlers.get(cmdId);
          if (!active || !plugin._activeModules.has(active.moduleId)) {
            return false;
          }
          try {
            if (typeof active.def.checkCallback === 'function') {
              return active.def.checkCallback(checking);
            }
            if (!checking && typeof active.def.callback === 'function') {
              const r = active.def.callback();
              if (r && typeof r.then === 'function') {
                r.catch((err) => plugin._recordRuntimeError(active.moduleId, `command:${cmdId}`, err));
              }
            }
            return true;
          } catch (err) {
            plugin._recordRuntimeError(active.moduleId, `command:${cmdId}`, err);
            return false;
          }
        },
      });
    }

    return () => {
      const cur = this._commandHandlers.get(cmdId);
      if (cur && cur.moduleId === moduleId && cur.def === cmdDef) {
        this._commandHandlers.delete(cmdId);
      }
    };
  }

  _createModuleContext(moduleId) {
    const plugin = this;
    const app = this.app;
    const disposers = [];
    const activeTimers = new Set();
    let disposed = false;

    const wrapFn = (label, fn) => {
      return function (...args) {
        if (disposed || plugin._unloaded) return;
        try {
          const r = fn.apply(this, args);
          if (r && typeof r.then === 'function') {
            r.catch((err) => plugin._recordRuntimeError(moduleId, label, err));
          }
          return r;
        } catch (err) {
          plugin._recordRuntimeError(moduleId, label, err);
        }
      };
    };

    return {
      moduleId,
      app,
      plugin,
      bus: this.bus,

      getSettings() {
        return plugin.settings;
      },

      saveSettings() {
        return plugin.saveSettings();
      },

      onLayoutChange(fn) {
        if (!plugin.bus) return () => {};
        const off = plugin.bus.onLayoutChange(wrapFn('layout-change', fn), moduleId);
        disposers.push(off);
        return off;
      },

      onActiveLeafChange(fn) {
        if (!plugin.bus) return () => {};
        const off = plugin.bus.onActiveLeafChange(wrapFn('active-leaf-change', fn), moduleId);
        disposers.push(off);
        return off;
      },

      onLayoutReady(fn) {
        if (!plugin.bus) return () => {};
        const off = plugin.bus.onLayoutReady(wrapFn('layout-ready', fn), moduleId);
        disposers.push(off);
        return off;
      },

      registerWorkspaceEvent(name, handler) {
        if (!app || !app.workspace || typeof app.workspace.on !== 'function') return null;
        const wrapped = wrapFn(`workspace:${name}`, handler);
        const ref = app.workspace.on(name, wrapped);
        disposers.push(() => {
          try {
            if (ref && typeof app.workspace.offref === 'function') {
              app.workspace.offref(ref);
            } else if (typeof app.workspace.off === 'function') {
              app.workspace.off(name, wrapped);
            }
          } catch (_err) {
            // ignore
          }
        });
        return ref;
      },

      registerVaultEvent(name, handler) {
        if (!app || !app.vault || typeof app.vault.on !== 'function') return null;
        const wrapped = wrapFn(`vault:${name}`, handler);
        const ref = app.vault.on(name, wrapped);
        disposers.push(() => {
          try {
            if (ref && typeof app.vault.offref === 'function') {
              app.vault.offref(ref);
            } else if (typeof app.vault.off === 'function') {
              app.vault.off(name, wrapped);
            }
          } catch (_err) {
            // ignore
          }
        });
        return ref;
      },

      registerDomEvent(target, type, handler, options) {
        if (!target || typeof target.addEventListener !== 'function') return () => {};
        const wrapped = wrapFn(`dom:${type}`, handler);
        target.addEventListener(type, wrapped, options);
        let removed = false;
        const off = () => {
          if (removed) return;
          removed = true;
          try {
            if (typeof target.removeEventListener === 'function') {
              target.removeEventListener(type, wrapped, options);
            }
          } catch (_err) {
            // ignore
          }
        };
        disposers.push(off);
        return off;
      },

      addStatusBarItem() {
        const el = plugin.addStatusBarItem();
        disposers.push(() => {
          try {
            if (el && typeof el.remove === 'function') {
              el.remove();
            } else if (el && el.parentNode && typeof el.parentNode.removeChild === 'function') {
              el.parentNode.removeChild(el);
            }
          } catch (_err) {
            // ignore
          }
        });
        return el;
      },

      registerCommand(cmdDef) {
        const off = plugin._registerModuleCommand(moduleId, cmdDef);
        disposers.push(off);
        return off;
      },

      setTimeout(fn, delayMs) {
        const sched =
          typeof window !== 'undefined' && typeof window.setTimeout === 'function'
            ? window.setTimeout.bind(window)
            : setTimeout;
        const clear =
          typeof window !== 'undefined' && typeof window.clearTimeout === 'function'
            ? window.clearTimeout.bind(window)
            : clearTimeout;
        const id = sched(() => {
          activeTimers.delete(id);
          if (!disposed && !plugin._unloaded) {
            wrapFn('timeout', fn)();
          }
        }, delayMs);
        activeTimers.add(id);
        return {
          id,
          cancel() {
            if (activeTimers.delete(id)) clear(id);
          },
        };
      },

      addDisposer(fn) {
        if (typeof fn === 'function') disposers.push(fn);
      },

      _dispose() {
        if (disposed) return;
        disposed = true;
        const clear =
          typeof window !== 'undefined' && typeof window.clearTimeout === 'function'
            ? window.clearTimeout.bind(window)
            : clearTimeout;
        for (const tid of activeTimers) {
          try {
            clear(tid);
          } catch (_err) {
            // ignore
          }
        }
        activeTimers.clear();
        for (let i = disposers.length - 1; i >= 0; i--) {
          try {
            disposers[i]();
          } catch (_err) {
            // ignore
          }
        }
        disposers.length = 0;
      },
    };
  }

  async loadModule(moduleId) {
    const desc = this._registry.find((d) => d.id === moduleId);
    if (!desc) {
      return { ok: false, loadMs: 0, error: new Error(`Unknown module: ${moduleId}`) };
    }
    if (this._activeModules.has(moduleId)) {
      this.unloadModule(moduleId);
    }

    const ctx = this._createModuleContext(moduleId);
    let ctrl = null;
    const t0 = nowMs();

    try {
      ctrl = desc.create();
      const res = ctrl.load(ctx);
      if (res && typeof res.then === 'function') {
        await res;
      }
      const elapsedMs = Math.max(0, Number((nowMs() - t0).toFixed(2)));
      if (this._unloaded || this.settings.modules[moduleId] === false) {
        try {
          if (ctrl && typeof ctrl.unload === 'function') ctrl.unload();
        } catch (_uErr) {
          // ignore
        }
        ctx._dispose();
        return { ok: false, loadMs: elapsedMs, aborted: true };
      }
      this._activeModules.set(moduleId, { id: moduleId, desc, ctrl, ctx });
      this._telemetry.set(moduleId, {
        id: moduleId,
        status: 'loaded',
        loadMs: elapsedMs,
        error: null,
        runtimeErrors: 0,
      });
      return { ok: true, loadMs: elapsedMs };
    } catch (err) {
      const elapsedMs = Math.max(0, Number((nowMs() - t0).toFixed(2)));
      console.error(`[vault-ui-core] module "${moduleId}" failed to load:`, err);
      try {
        if (ctrl && typeof ctrl.unload === 'function') ctrl.unload();
      } catch (_uErr) {
        // ignore
      }
      try {
        ctx._dispose();
      } catch (_dErr) {
        // ignore
      }
      this._activeModules.delete(moduleId);
      this._telemetry.set(moduleId, {
        id: moduleId,
        status: 'error',
        loadMs: elapsedMs,
        error: err && err.message ? String(err.message) : String(err),
        runtimeErrors: 0,
      });
      return { ok: false, loadMs: elapsedMs, error: err };
    }
  }

  unloadModule(moduleId) {
    const rec = this._activeModules.get(moduleId);
    if (!rec) {
      const existing = this._telemetry.get(moduleId);
      if (!existing || existing.status !== 'error') {
        this._telemetry.set(moduleId, {
          id: moduleId,
          status: 'disabled',
          loadMs: 0,
          error: null,
          runtimeErrors: 0,
        });
      }
      return;
    }
    this._activeModules.delete(moduleId);
    try {
      if (rec.ctrl && typeof rec.ctrl.unload === 'function') {
        rec.ctrl.unload();
      }
    } catch (err) {
      console.error(`[vault-ui-core] module "${moduleId}" unload error:`, err);
    }
    try {
      if (rec.ctx && typeof rec.ctx._dispose === 'function') {
        rec.ctx._dispose();
      }
    } catch (err) {
      console.error(`[vault-ui-core] module "${moduleId}" context dispose error:`, err);
    }
    this._telemetry.set(moduleId, {
      id: moduleId,
      status: 'disabled',
      loadMs: 0,
      error: null,
      runtimeErrors: 0,
    });
  }
}

// Named exports for unit tests & backwards-compatible helpers
VaultUiCorePlugin.VaultUiBus = VaultUiBus;
VaultUiCorePlugin.MODULE_IDS = MODULE_IDS;
VaultUiCorePlugin.DEFAULT_SETTINGS = DEFAULT_SETTINGS;
VaultUiCorePlugin.normalizeSettings = normalizeSettings;
// task-alarm moved to vault-chronology; bases-thumbnail-action moved to media-studio.
VaultUiCorePlugin._nofdInternals = {
  DEFAULT_SETTINGS: DEFAULT_NOFD_SETTINGS,
  resolveVaultAbsPath,
  buildStartDragPayload,
  encodePowershellUtf16LeBase64,
  escapePowershellSingleQuoted,
  buildClipboardFileDropScript,
  buildClipboardFileDropStdinScript,
  shouldTriggerNativeDrag,
  isDraggableVaultEntry,
  isVaultFolderEntry,
  isFolderMoveIntoSelfOrDescendant,
  extractVaultPathFromDragTarget,
};
// vertical-tabs-local-guard retired (vertical-tabs removed 2026-07-11).
VaultUiCorePlugin._roInternals = {
  RO_RX,
  patchResizeObserver,
};

module.exports = VaultUiCorePlugin;
