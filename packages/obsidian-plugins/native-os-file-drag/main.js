'use strict';

const obsidian = require('obsidian');
const path = require('path');
const fs = require('fs');
const { execFile } = require('child_process');

const DEFAULT_SETTINGS = {
  nativeDragByDefault: true,
  allowAltTabDrag: true,
  showStatusBadge: true,
};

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
    const normalized = path.normalize(absPath);
    return normalized;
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

function buildClipboardFileDropScript(absPaths) {
  const escaped = absPaths.map((p) => "'" + String(p).replace(/'/g, "''") + "'").join(', ');
  return [
    'Add-Type -AssemblyName System.Windows.Forms',
    '$col = New-Object System.Collections.Specialized.StringCollection',
    `foreach ($p in @(${escaped})) { if (Test-Path -LiteralPath $p) { [void]$col.Add($p) } }`,
    'if ($col.Count -gt 0) { [System.Windows.Forms.Clipboard]::SetFileDropList($col) }',
  ].join('; ');
}

function shouldTriggerNativeDrag(evt, settings) {
  const cfg = settings || DEFAULT_SETTINGS;
  if (!evt) return Boolean(cfg.nativeDragByDefault);
  if (cfg.nativeDragByDefault) {
    // Default ON: normal drag triggers Windows native CF_HDROP; holding Ctrl falls back to internal HTML5 drag
    return !evt.ctrlKey;
  }
  // Opt-in mode: Alt+Drag triggers Windows native CF_HDROP
  return Boolean(evt.altKey);
}

function extractVaultPathFromDragTarget(target, app) {
  if (!target || typeof target.closest !== 'function' || !app) return null;

  // 1. Core File Explorer & File Tree Alternative elements with data-path
  const pathEl = target.closest('[data-path]');
  if (pathEl) {
    const p = pathEl.getAttribute('data-path');
    if (p) {
      const af = app.vault.getAbstractFileByPath(p);
      if (af instanceof obsidian.TFile) return af;
    }
  }

  // 2. File Tree Alternative file items (React DOM may store path on parent or title)
  const ozItem = target.closest('.oz-file-item, .oz-nav-file, .oz-nav-file-title');
  if (ozItem) {
    const dp =
      ozItem.getAttribute('data-path') ||
      (ozItem.querySelector && ozItem.querySelector('[data-path]') && ozItem.querySelector('[data-path]').getAttribute('data-path'));
    if (dp) {
      const af = app.vault.getAbstractFileByPath(dp);
      if (af instanceof obsidian.TFile) return af;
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
      if (dest instanceof obsidian.TFile) return dest;
    }
  }

  return null;
}

class NativeOsFileDragSettingTab extends obsidian.PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl('h2', { text: 'Native OS File Drag (Windows 탐색기 수준 파일 드래그)' });

    new obsidian.Setting(containerEl)
      .setName('기본 드래그 시 Windows 네이티브 파일 드래그 사용')
      .setDesc('켜짐: 일반 드래그만으로 Chrome·Edge·Brave·Discord·Slack 등 외부 앱에 파일 업로드 가능 (내부 전용 드래그는 Ctrl+드래그). 꺼짐: Alt+드래그 시 네이티브 파일 드래그.')
      .addToggle((toggle) =>
        toggle.setValue(Boolean(this.plugin.settings.nativeDragByDefault)).onChange(async (val) => {
          this.plugin.settings.nativeDragByDefault = val;
          await this.plugin.saveSettings();
          this.plugin.updateStatusBadge();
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
          this.plugin.updateStatusBadge();
        })
      );
  }
}

class NativeOsFileDragPlugin extends obsidian.Plugin {
  async onload() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, (await this.loadData()) || {});
    this._origDragFile = null;
    this._origDragFiles = null;
    this._activeNativeDrag = null;
    this._statusEl = null;

    this.addSettingTab(new NativeOsFileDragSettingTab(this.app, this));

    this.addCommand({
      id: 'copy-active-file-to-windows-clipboard',
      name: '현재 파일 Windows 파일 복사 (브라우저 Ctrl+V 업로드)',
      callback: () => {
        const f = this.app.workspace.getActiveFile();
        if (!f) {
          new obsidian.Notice('활성 파일이 없습니다.');
          return;
        }
        this.copyFilesToWindowsClipboard([f]);
      },
    });

    this.addCommand({
      id: 'toggle-native-drag-mode',
      name: 'Windows 네이티브 파일 드래그 기본 모드 전환',
      callback: async () => {
        this.settings.nativeDragByDefault = !this.settings.nativeDragByDefault;
        await this.saveSettings();
        this.updateStatusBadge();
        new obsidian.Notice(
          this.settings.nativeDragByDefault
            ? 'Windows 네이티브 파일 드래그: 기본 ON (Ctrl+드래그=내부전용)'
            : 'Windows 네이티브 파일 드래그: Alt+드래그 모드'
        );
      },
    });

    // File right-click context menu -> Copy as Windows file (CF_HDROP clipboard)
    this.registerEvent(
      this.app.workspace.on('file-menu', (menu, file) => {
        if (file instanceof obsidian.TFile) {
          menu.addItem((item) => {
            item
              .setTitle('Windows 파일로 복사 (브라우저 Ctrl+V 업로드)')
              .setIcon('copy')
              .onClick(() => this.copyFilesToWindowsClipboard([file]));
          });
        }
      })
    );

    this.registerEvent(
      this.app.workspace.on('files-menu', (menu, files) => {
        const tfiles = (files || []).filter((f) => f instanceof obsidian.TFile);
        if (tfiles.length > 0) {
          menu.addItem((item) => {
            item
              .setTitle(`Windows 파일 ${tfiles.length}개 복사 (브라우저 Ctrl+V 업로드)`)
              .setIcon('copy')
              .onClick(() => this.copyFilesToWindowsClipboard(tfiles));
          });
        }
      })
    );

    this._installDragManagerHooks();
    this._installDomDragAndSelfDropHooks();

    this.app.workspace.onLayoutReady(() => {
      this._statusEl = this.addStatusBarItem();
      this._statusEl.addClass('nofd-status-badge');
      this.registerDomEvent(this._statusEl, 'click', async () => {
        this.settings.nativeDragByDefault = !this.settings.nativeDragByDefault;
        await this.saveSettings();
        this.updateStatusBadge();
      });
      this.updateStatusBadge();
    });
  }

  onunload() {
    this._restoreDragManagerHooks();
    this._activeNativeDrag = null;
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  updateStatusBadge() {
    if (!this._statusEl) return;
    if (!this.settings.showStatusBadge) {
      this._statusEl.style.display = 'none';
      return;
    }
    this._statusEl.style.display = '';
    this._statusEl.setText(this.settings.nativeDragByDefault ? 'WinDrag: ON' : 'WinDrag: Alt');
    this._statusEl.setAttribute(
      'aria-label',
      this.settings.nativeDragByDefault
        ? 'Windows 탐색기 네이티브 파일 드래그 활성 (클릭하여 Alt 모드로 전환)'
        : 'Alt+드래그 시 Windows 네이티브 파일 드래그 (클릭하여 기본 ON 전환)'
    );
  }

  _getDragIconPath() {
    const iconRel = path.join(this.app.vault.configDir || '.obsidian', 'plugins', 'native-os-file-drag', 'drag-icon.png');
    const abs = resolveVaultAbsPath(this.app, iconRel);
    if (abs && fs.existsSync(abs)) {
      return abs;
    }
    return null;
  }

  _startNativeOsDrag(evt, tfiles) {
    const validTFiles = (tfiles || []).filter((f) => f instanceof obsidian.TFile);
    if (validTFiles.length === 0) return false;

    const absPaths = [];
    for (const tf of validTFiles) {
      const abs = resolveVaultAbsPath(this.app, tf.path);
      if (abs && fs.existsSync(abs)) {
        absPaths.push(abs);
      }
    }
    if (absPaths.length === 0) return false;

    const { electron, remote } = getElectronRuntime();
    const wc =
      (remote && typeof remote.getCurrentWebContents === 'function' && remote.getCurrentWebContents()) ||
      (remote && typeof remote.getCurrentWindow === 'function' && remote.getCurrentWindow() && remote.getCurrentWindow().webContents);
    if (!wc || typeof wc.startDrag !== 'function') {
      return false;
    }

    const iconPath = this._getDragIconPath();
    const fallbackDataUrl =
      'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAQAAAC1+jfqAAAAE0lEQVR42mNk+M+AFzCOKhhJCgAEfgEB6l5XKwAAAABJRU5ErkJggg==';
    const nativeImg = (electron && electron.nativeImage) || (remote && remote.nativeImage);
    let iconArg = iconPath;
    if (!iconArg && nativeImg && typeof nativeImg.createFromDataURL === 'function') {
      // Minimal 16x16 transparent PNG fallback (zero external binary asset required)
      iconArg = nativeImg.createFromDataURL(fallbackDataUrl);
    }

    const payload = buildStartDragPayload(absPaths, iconArg);
    if (!payload) return false;

    this._activeNativeDrag = {
      tfiles: validTFiles,
      absPaths,
      startedAt: Date.now(),
    };

    try {
      evt.preventDefault();
      evt.stopPropagation();
      wc.startDrag(payload);
      return true;
    } catch (_err) {
      // Fallback: try with remote.nativeImage object if initial icon arg was rejected
      try {
        if (remote && remote.nativeImage) {
          const retryIcon =
            iconPath && typeof remote.nativeImage.createFromPath === 'function'
              ? remote.nativeImage.createFromPath(iconPath)
              : typeof remote.nativeImage.createFromDataURL === 'function'
                ? remote.nativeImage.createFromDataURL(fallbackDataUrl)
                : null;
          if (retryIcon) {
            const retryPayload = buildStartDragPayload(absPaths, retryIcon);
            wc.startDrag(retryPayload);
            return true;
          }
        }
      } catch (_err2) {
        this._activeNativeDrag = null;
      }
      return false;
    }
  }

  _installDragManagerHooks() {
    const dm = this.app && this.app.dragManager;
    if (!dm) return;

    if (typeof dm.dragFile === 'function' && !this._origDragFile) {
      this._origDragFile = dm.dragFile;
      const orig = this._origDragFile;
      dm.dragFile = (evt, file, source) => {
        if (file instanceof obsidian.TFile && shouldTriggerNativeDrag(evt, this.settings)) {
          if (this._startNativeOsDrag(evt, [file])) {
            return null;
          }
        }
        return orig.call(dm, evt, file, source);
      };
    }

    if (typeof dm.dragFiles === 'function' && !this._origDragFiles) {
      this._origDragFiles = dm.dragFiles;
      const orig = this._origDragFiles;
      dm.dragFiles = (evt, files, source) => {
        const tfiles = (Array.isArray(files) ? files : []).filter((f) => f instanceof obsidian.TFile);
        if (tfiles.length > 0 && shouldTriggerNativeDrag(evt, this.settings)) {
          if (this._startNativeOsDrag(evt, tfiles)) {
            return null;
          }
        }
        return orig.call(dm, evt, files, source);
      };
    }
  }

  _restoreDragManagerHooks() {
    const dm = this.app && this.app.dragManager;
    if (!dm) return;
    if (this._origDragFile) {
      dm.dragFile = this._origDragFile;
      this._origDragFile = null;
    }
    if (this._origDragFiles) {
      dm.dragFiles = this._origDragFiles;
      this._origDragFiles = null;
    }
  }

  _installDomDragAndSelfDropHooks() {
    // Capture-phase dragstart for tab headers (Alt+Drag) and internal links (Alt+Drag)
    // Note: Core File Explorer & File Tree Alternative flow through app.dragManager.dragFile / dragFiles
    // so both single-file and multi-file selections are preserved 100%.
    this.registerDomEvent(
      window,
      'dragstart',
      (evt) => {
        const target = evt && evt.target;
        if (!target || typeof target.closest !== 'function') return;

        // Open tab header Alt+Drag -> upload the open file directly into a browser
        if (this.settings.allowAltTabDrag && evt.altKey) {
          const tabHeader = target.closest('.workspace-tab-header');
          if (tabHeader) {
            const activeFile = this.app.workspace && this.app.workspace.getActiveFile ? this.app.workspace.getActiveFile() : null;
            if (activeFile instanceof obsidian.TFile) {
              this._startNativeOsDrag(evt, [activeFile]);
              return;
            }
          }
          // Internal link / image Alt+Drag -> upload the target attachment/note directly
          const linkFile = extractVaultPathFromDragTarget(target, this.app);
          if (linkFile) {
            this._startNativeOsDrag(evt, [linkFile]);
          }
        }
      },
      { capture: true }
    );

    // Self-drop shield: when a native CF_HDROP drag originating from THIS vault is dropped BACK into Obsidian,
    // prevent duplicate file import and execute native move-to-folder or insert-wikilink instead!
    this.registerDomEvent(
      window,
      'drop',
      async (evt) => {
        const active = this._activeNativeDrag;
        if (!active || Date.now() - active.startedAt > 120000) {
          this._activeNativeDrag = null;
          return;
        }
        const droppedFiles = evt && evt.dataTransfer && evt.dataTransfer.files ? Array.from(evt.dataTransfer.files) : [];
        const activeSet = new Set(active.absPaths.map((p) => p.toLowerCase()));
        const isSelfDrop =
          droppedFiles.length > 0 &&
          droppedFiles.every((f) => {
            const fp = (f && f.path) ? path.normalize(f.path).toLowerCase() : '';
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

        // Case 1: Dropped onto a folder -> move file(s) cleanly inside vault
        const folderEl = target.closest('.oz-folder-element[data-path], .nav-folder-title[data-path]');
        if (folderEl) {
          const folderPath = folderEl.getAttribute('data-path') || '';
          let moved = 0;
          for (const tf of active.tfiles) {
            const destPath = folderPath && folderPath !== '/' ? `${folderPath}/${tf.name}` : tf.name;
            if (destPath !== tf.path) {
              try {
                await this.app.fileManager.renameFile(tf, destPath);
                moved += 1;
              } catch (_err) {
                // ignore collision
              }
            }
          }
          if (moved > 0) {
            new obsidian.Notice(`${moved}개 파일 이동 완료 → ${folderPath || '/'}`);
          }
          return;
        }

        // Case 2: Dropped onto Markdown editor -> insert clean wikilinks
        const editorEl = target.closest('.cm-editor, .markdown-source-view');
        if (editorEl) {
          const view = this.app.workspace.getActiveViewOfType(obsidian.MarkdownView);
          if (view && view.editor && view.file) {
            const links = active.tfiles.map((tf) =>
              this.app.fileManager.generateMarkdownLink(tf, view.file.path)
            );
            const ed = view.editor;
            ed.replaceRange(links.join('\n'), ed.getCursor());
            return;
          }
        }
      },
      { capture: true }
    );

    this.registerDomEvent(window, 'dragend', () => {
      window.setTimeout(() => {
        this._activeNativeDrag = null;
      }, 250);
    });
  }

  copyFilesToWindowsClipboard(tfiles) {
    if (typeof process === 'undefined' || process.platform !== 'win32') {
      new obsidian.Notice('Windows Explorer file clipboard copy is only available on Windows.');
      return false;
    }
    const absPaths = [];
    for (const tf of tfiles || []) {
      const abs = resolveVaultAbsPath(this.app, tf.path);
      if (abs && fs.existsSync(abs)) {
        absPaths.push(abs);
      }
    }
    if (absPaths.length === 0) {
      new obsidian.Notice('복사할 실제 디스크 파일을 찾을 수 없습니다.');
      return false;
    }
    const ps = buildClipboardFileDropScript(absPaths);
    const encoded = encodePowershellUtf16LeBase64(ps);
    execFile(
      'powershell.exe',
      ['-NoProfile', '-NonInteractive', '-STA', '-WindowStyle', 'Hidden', '-EncodedCommand', encoded],
      { windowsHide: true, timeout: 8000 },
      (err) => {
        if (err) {
          new obsidian.Notice('Windows 파일 클립보드 복사에 실패했습니다.');
        } else {
          new obsidian.Notice(`Windows 파일 ${absPaths.length}개 복사 완료 — 브라우저/앱에서 Ctrl+V로 업로드하세요.`);
        }
      }
    );
    return true;
  }
}

NativeOsFileDragPlugin._internals = {
  DEFAULT_SETTINGS,
  resolveVaultAbsPath,
  buildStartDragPayload,
  encodePowershellUtf16LeBase64,
  buildClipboardFileDropScript,
  shouldTriggerNativeDrag,
  extractVaultPathFromDragTarget,
};

module.exports = NativeOsFileDragPlugin;
