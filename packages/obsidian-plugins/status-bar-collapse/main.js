'use strict';

const obsidian = require('obsidian');

const COLLAPSE_KEY = 'status-bar-collapse:collapsed';

class StatusBarCollapsePlugin extends obsidian.Plugin {
  async onload() {
    if (obsidian.Platform && obsidian.Platform.isMobile) {
      return;
    }
    this._setupRetries = 0;
    this._setupTimer = null;
    this._unloaded = false;
    // 상태표시줄은 layout 준비 후에야 DOM 에 존재한다.
    this.app.workspace.onLayoutReady(() => this._setup());
  }

  _setup() {
    if (this._unloaded || (obsidian.Platform && obsidian.Platform.isMobile)) {
      return;
    }
    const statusBar = document.body && document.body.querySelector('.status-bar');
    if (!statusBar) {
      const maxRetries = 15;
      this._setupRetries = (this._setupRetries || 0) + 1;
      if (this._setupRetries > maxRetries) {
        return;
      }
      // 드물게 늦게 그려지는 경우 제한 횟수 내에서 재시도
      this._setupTimer = window.setTimeout(() => {
        this._setupTimer = null;
        this._setup();
      }, 400);
      return;
    }
    this._statusBar = statusBar;

    // 토글 핸들을 상태표시줄 내부 항목으로 추가 (CSS order 로 좌측 끝에 고정)
    const item = this.addStatusBarItem();
    item.addClass('sbc-toggle');
    item.setAttribute('aria-label', '상태표시줄 접기/펴기');
    item.setAttribute('role', 'button');
    this._toggleEl = item;
    this.registerDomEvent(item, 'click', () => this._toggle());

    // 마지막 상태 복원
    const collapsed = window.localStorage.getItem(COLLAPSE_KEY) === '1';
    this._apply(collapsed);
  }

  _toggle() {
    const collapsed = !this._statusBar.classList.contains('sbc-collapsed');
    this._apply(collapsed);
    window.localStorage.setItem(COLLAPSE_KEY, collapsed ? '1' : '0');
  }

  _apply(collapsed) {
    this._statusBar.classList.toggle('sbc-collapsed', collapsed);
    if (this._toggleEl) {
      // 펼침 상태: '‹' (접기 유도) / 접힘 상태: '›' (펴기 유도)
      this._toggleEl.setText(collapsed ? '›' : '‹');
      this._toggleEl.setAttribute(
        'aria-label',
        collapsed ? '상태표시줄 펴기' : '상태표시줄 접기'
      );
    }
  }

  onunload() {
    this._unloaded = true;
    if (this._setupTimer) {
      window.clearTimeout(this._setupTimer);
      this._setupTimer = null;
    }
    if (this._statusBar) {
      this._statusBar.classList.remove('sbc-collapsed');
    }
  }
}

module.exports = StatusBarCollapsePlugin;
