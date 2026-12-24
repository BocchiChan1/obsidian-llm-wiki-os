'use strict';

const { Plugin, Notice } = require('obsidian');
const fs = require('fs');
const nodePath = require('path');

class GraphTagHubPlugin extends Plugin {
  async onload() {
    this._unloaded = false;
    this._controller = null;
    this._initError = null;
    try {
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      const basePath = (adapter && (typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : adapter.basePath)) || process.cwd();
      const configDir = (this.app && this.app.vault && this.app.vault.configDir) || '.obsidian';
      const pluginDir = nodePath.join(basePath, configDir, 'plugins', 'graph-tag-selector');
      const selectorJsPath = nodePath.join(pluginDir, 'graph-tag-selector.js');
      const selectorSrc = fs.readFileSync(selectorJsPath, 'utf8');
      const mod = { exports: {} };
      const loaderFn = new Function('require', 'module', 'exports', '__filename', '__dirname', selectorSrc);
      loaderFn(require, mod, mod.exports, selectorJsPath, pluginDir);
      const { GraphTagSelectorController } = mod.exports;
      this._controller = new GraphTagSelectorController(this.app, this);
      this._controller.init();
      console.log('[graph-tag-selector] Graph Tag Hub initialized');
    } catch (e) {
      this._initError = String((e && e.stack) || (e && e.message) || e);
      console.error('[graph-tag-selector] failed to init:', e);
    }

    this.addCommand({
      id: 'reset-graph-tag-scope',
      name: 'Graph Tag Hub: 그래프 범위 필터 초기화',
      callback: () => {
        const res = this.resetGraphAiScope();
        if (res && res.ok !== false) {
          new Notice('Graph Tag Hub: 전체 그래프 범위로 복원되었습니다.');
        }
      },
    });
  }

  onunload() {
    this._unloaded = true;
    if (this._controller) {
      try {
        this._controller.destroy();
      } catch (e) {
        console.error('[graph-tag-selector] destroy failed:', e);
      }
      this._controller = null;
    }
  }

  getGraphTagSelectorTelemetry() {
    if (!this._controller) {
      return { ok: false, error: this._initError || 'GraphTagSelectorController not initialized' };
    }
    return this._controller.getTelemetry();
  }

  async applyGraphAiAction(action) {
    if (!this._controller) {
      return { ok: false, error: this._initError || 'GraphTagSelectorController not initialized' };
    }
    return await this._controller.applyGraphAiAction(action);
  }

  resetGraphAiScope() {
    if (!this._controller) {
      return { ok: false, error: this._initError || 'GraphTagSelectorController not initialized' };
    }
    return this._controller.resetScopeFilter();
  }
}

module.exports = GraphTagHubPlugin;
