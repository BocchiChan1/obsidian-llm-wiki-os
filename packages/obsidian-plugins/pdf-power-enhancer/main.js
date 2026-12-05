'use strict';

const obsidian = require('obsidian');

const CALLOUT_PALETTE = [
  { id: 'yellow', callout: 'important', label: '노랑 (중요)', color: '#eab308' },
  { id: 'green', callout: 'tip', label: '초록 (핵심/팁)', color: '#22c55e' },
  { id: 'blue', callout: 'info', label: '파랑 (개념/정보)', color: '#3b82f6' },
  { id: 'purple', callout: 'quote', label: '보라 (인용)', color: '#a855f7' },
  { id: 'red', callout: 'warning', label: '빨강 (주의/오류)', color: '#ef4444' },
];

const DEFAULT_DATA = {
  autoInsertIntoSplitNote: false,
  cleanLineBreaks: true,
  bookmarks: {},
};

function cleanPdfSelectedText(rawText) {
  if (!rawText || typeof rawText !== 'string') return '';
  let text = rawText.replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  // Rejoin hyphenated English line breaks
  text = text.replace(/([A-Za-z])-\n([A-Za-z])/g, '$1$2');
  // Preserve explicit paragraph breaks (double newline), collapse single PDF wrap newlines
  text = text.replace(/\n{2,}/g, '\u0000');
  text = text.replace(/[ \t]*\n[ \t]*/g, ' ');
  text = text.replace(/\u0000/g, '\n\n');
  text = text.replace(/[ \t]{2,}/g, ' ').trim();
  return text;
}

function buildPdfDeepLink(fileName, pageNum, opts) {
  const options = opts || {};
  const parts = [`page=${Math.max(1, Number(pageNum) || 1)}`];
  if (options.selection) {
    parts.push(`selection=${options.selection}`);
  }
  if (options.rect) {
    parts.push(`rect=${options.rect}`);
  }
  const subpath = '#' + parts.join('&');
  const alias = options.alias || `${fileName}, p.${Math.max(1, Number(pageNum) || 1)}`;
  if (options.embed) {
    return `![[${fileName}${subpath}]]`;
  }
  return `[[${fileName}${subpath}|${alias}]]`;
}

function formatCalloutQuote(calloutType, linkText, quoteText) {
  const safeType = calloutType || 'quote';
  const lines = String(quoteText || '')
    .split('\n')
    .map((ln) => `> ${ln}`);
  return `> [!${safeType}] ${linkText}\n${lines.join('\n')}\n`;
}

function computePdfSelectionParam(selection, pageEl) {
  if (!selection || selection.rangeCount === 0 || !pageEl) return null;
  const textLayer = pageEl.querySelector('.textLayer');
  if (!textLayer) return null;
  const spans = Array.from(textLayer.querySelectorAll('span[role="presentation"], span'));
  if (spans.length === 0) return null;

  const range = selection.getRangeAt(0);
  const findSpanAndOffset = (node, offset) => {
    let cur = node;
    while (cur && cur !== textLayer) {
      if (cur.nodeType === 1 && cur.tagName === 'SPAN') {
        const idx = spans.indexOf(cur);
        if (idx >= 0) {
          return [idx, Math.max(0, Number(offset) || 0)];
        }
      }
      cur = cur.parentNode;
    }
    return null;
  };

  const startInfo = findSpanAndOffset(range.startContainer, range.startOffset);
  const endInfo = findSpanAndOffset(range.endContainer, range.endOffset);
  if (!startInfo || !endInfo) return null;
  return `${startInfo[0]},${startInfo[1]},${endInfo[0]},${endInfo[1]}`;
}

function convertScreenRectToPdfRect(screenRect, pageBox, pdfPageWidth, pdfPageHeight) {
  if (!screenRect || !pageBox || pageBox.width <= 0 || pageBox.height <= 0) return null;
  const w = Number(pdfPageWidth) || 595.28;
  const h = Number(pdfPageHeight) || 841.89;
  const rx1 = Math.max(0, Math.min(1, (screenRect.left - pageBox.left) / pageBox.width));
  const rx2 = Math.max(0, Math.min(1, (screenRect.right - pageBox.left) / pageBox.width));
  const ry1 = Math.max(0, Math.min(1, (screenRect.top - pageBox.top) / pageBox.height));
  const ry2 = Math.max(0, Math.min(1, (screenRect.bottom - pageBox.top) / pageBox.height));

  if (rx2 - rx1 < 0.01 || ry2 - ry1 < 0.01) return null;

  // PDF coordinate origin is bottom-left
  const x1 = Math.round(rx1 * w);
  const x2 = Math.round(rx2 * w);
  const y1 = Math.round((1 - ry2) * h);
  const y2 = Math.round((1 - ry1) * h);
  return `${Math.min(x1, x2)},${Math.min(y1, y2)},${Math.max(x1, x2)},${Math.max(y1, y2)}`;
}

function collectPdfBacklinks(app, pdfFile) {
  const results = [];
  if (!app || !pdfFile) return results;
  const resolved = (app.metadataCache && app.metadataCache.resolvedLinks) || {};
  const targetPath = pdfFile.path;

  for (const [srcPath, linksObj] of Object.entries(resolved)) {
    if (!linksObj || !Object.prototype.hasOwnProperty.call(linksObj, targetPath)) continue;
    const srcFile = app.vault.getAbstractFileByPath(srcPath);
    if (!srcFile) continue;
    const cache = app.metadataCache.getFileCache(srcFile);
    const refs = []
      .concat((cache && cache.links) || [])
      .concat((cache && cache.embeds) || []);
    const matchedPages = new Set();
    let matchedCount = 0;

    for (const ref of refs) {
      const linkStr = String((ref && ref.link) || '');
      const hashIdx = linkStr.indexOf('#');
      const baseLink = hashIdx >= 0 ? linkStr.slice(0, hashIdx) : linkStr;
      const dest = app.metadataCache.getFirstLinkpathDest(baseLink, srcPath);
      if (dest && dest.path === targetPath) {
        matchedCount += 1;
        const pageMatch = hashIdx >= 0 ? linkStr.slice(hashIdx).match(/page=(\d+)/i) : null;
        matchedPages.add(pageMatch ? parseInt(pageMatch[1], 10) : 0);
      }
    }

    if (matchedPages.size === 0) {
      matchedPages.add(0);
      matchedCount = Math.max(1, Number(linksObj[targetPath]) || 1);
    }

    for (const pNum of Array.from(matchedPages).sort((a, b) => a - b)) {
      results.push({
        sourcePath: srcPath,
        sourceName: srcFile.basename || srcPath,
        page: pNum,
        count: matchedCount,
      });
    }
  }

  results.sort((a, b) => a.page - b.page || a.sourceName.localeCompare(b.sourceName));
  return results;
}

class PdfBacklinksModal extends obsidian.Modal {
  constructor(app, plugin, pdfFile, pdfLeaf) {
    super(app);
    this.plugin = plugin;
    this.pdfFile = pdfFile;
    this.pdfLeaf = pdfLeaf;
  }

  onOpen() {
    this.modalEl.addClass('ppe-modal');
    const { contentEl } = this;
    contentEl.empty();
    contentEl.createEl('h3', { text: `PDF 백링크 · ${this.pdfFile.basename}` });

    const items = collectPdfBacklinks(this.app, this.pdfFile);
    if (items.length === 0) {
      contentEl.createDiv({
        cls: 'ppe-item-sub',
        text: '이 PDF를 인용하거나 임베드한 볼트 노트가 아직 없습니다.',
      });
      return;
    }

    const list = contentEl.createDiv({ cls: 'ppe-list' });
    for (const item of items) {
      const row = list.createDiv({ cls: 'ppe-item' });
      const main = row.createDiv({ cls: 'ppe-item-main' });
      main.createDiv({ cls: 'ppe-item-title', text: item.sourceName });
      main.createDiv({ cls: 'ppe-item-sub', text: item.sourcePath });

      const right = row.createDiv({ cls: 'ppe-header-btn' });
      if (item.page > 0) {
        const pageBtn = right.createEl('button', { cls: 'ppe-page-pill', text: `p.${item.page} 이동` });
        pageBtn.addEventListener('click', (evt) => {
          evt.stopPropagation();
          this.plugin.jumpPdfToPage(this.pdfLeaf, item.page);
          this.close();
        });
      } else {
        right.createSpan({ cls: 'ppe-page-pill', text: '문서 전체' });
      }

      row.addEventListener('click', () => {
        const f = this.app.vault.getAbstractFileByPath(item.sourcePath);
        if (f instanceof obsidian.TFile) {
          this.app.workspace.getLeaf('tab').openFile(f);
          this.close();
        }
      });
    }
  }
}

class PdfOutlineBookmarksModal extends obsidian.Modal {
  constructor(app, plugin, pdfFile, pdfLeaf) {
    super(app);
    this.plugin = plugin;
    this.pdfFile = pdfFile;
    this.pdfLeaf = pdfLeaf;
    this.query = '';
  }

  async onOpen() {
    this.modalEl.addClass('ppe-modal');
    const { contentEl } = this;
    contentEl.empty();
    contentEl.createEl('h3', { text: `PDF 목차 · 북마크 (${this.pdfFile.basename})` });

    const curPage = this.plugin.getCurrentPdfPage(this.pdfLeaf);
    const bar = contentEl.createDiv({ cls: 'ppe-header-btn' });
    const searchInput = bar.createEl('input', { type: 'search', placeholder: '목차 / 북마크 검색...' });
    searchInput.style.flex = '1';

    const bmBtn = bar.createEl('button', { text: `현재 p.${curPage} 북마크 추가/해제`, cls: 'mod-cta' });
    bmBtn.addEventListener('click', async () => {
      await this.plugin.toggleBookmark(this.pdfFile.path, curPage);
      this.onOpen();
    });

    const listWrap = contentEl.createDiv({ cls: 'ppe-list' });
    const outlineItems = await this.plugin.extractPdfOutline(this.pdfLeaf);

    const renderList = () => {
      listWrap.empty();
      const q = this.query.trim().toLowerCase();
      const bookmarks = this.plugin.getBookmarks(this.pdfFile.path);

      if (bookmarks.length > 0) {
        listWrap.createDiv({ cls: 'ppe-section-title', text: `내 북마크 (${bookmarks.length})` });
        for (const bm of bookmarks) {
          const label = bm.label || `북마크 p.${bm.page}`;
          if (q && !label.toLowerCase().includes(q) && !String(bm.page).includes(q)) continue;
          const row = listWrap.createDiv({ cls: 'ppe-item' });
          row.createDiv({ cls: 'ppe-item-title', text: label });
          row.createSpan({ cls: 'ppe-page-pill', text: `p.${bm.page}` });
          row.addEventListener('click', () => {
            this.plugin.jumpPdfToPage(this.pdfLeaf, bm.page);
            this.close();
          });
        }
      }

      listWrap.createDiv({ cls: 'ppe-section-title', text: `PDF 목차 (${outlineItems.length})` });
      if (outlineItems.length === 0) {
        listWrap.createDiv({ cls: 'ppe-item-sub', text: '이 PDF에는 내장 목차(Outline)가 없습니다. 상단 버튼으로 페이지를 북마크하세요.' });
      } else {
        for (const item of outlineItems) {
          if (q && !item.title.toLowerCase().includes(q)) continue;
          const row = listWrap.createDiv({ cls: 'ppe-item' });
          const titleEl = row.createDiv({ cls: 'ppe-item-title', text: `${'  '.repeat(item.depth)}${item.title}` });
          titleEl.style.paddingLeft = `${item.depth * 12}px`;
          if (item.page > 0) {
            row.createSpan({ cls: 'ppe-page-pill', text: `p.${item.page}` });
          }
          row.addEventListener('click', () => {
            if (item.page > 0) this.plugin.jumpPdfToPage(this.pdfLeaf, item.page);
            this.close();
          });
        }
      }
    };

    searchInput.addEventListener('input', () => {
      this.query = searchInput.value;
      renderList();
    });
    renderList();
  }
}

class PdfPowerEnhancerPlugin extends obsidian.Plugin {
  async onload() {
    this.data = Object.assign({}, DEFAULT_DATA, (await this.loadData()) || {});
    if (!this.data.bookmarks || typeof this.data.bookmarks !== 'object') {
      this.data.bookmarks = {};
    }
    this._floatingBar = null;
    this._rectOverlay = null;
    this._rectDrag = null;

    this.addCommand({
      id: 'copy-pdf-page-deeplink',
      name: 'PDF 현재 페이지 딥링크 복사',
      callback: () => this.copyActivePdfPageLink(),
    });

    this.addCommand({
      id: 'open-pdf-backlinks',
      name: 'PDF 페이지별 백링크(인용 노트) 보기',
      callback: () => this.openActivePdfBacklinks(),
    });

    this.addCommand({
      id: 'open-pdf-outline-bookmarks',
      name: 'PDF 목차 · 페이지 북마크 열기',
      callback: () => this.openActivePdfOutlineBookmarks(),
    });

    this.addCommand({
      id: 'toggle-pdf-page-bookmark',
      name: 'PDF 현재 페이지 북마크 토글',
      callback: async () => {
        const leaf = this.getActivePdfLeaf();
        if (!leaf || !leaf.view || !leaf.view.file) {
          new obsidian.Notice('활성 PDF 뷰가 없습니다.');
          return;
        }
        const page = this.getCurrentPdfPage(leaf);
        const added = await this.toggleBookmark(leaf.view.file.path, page);
        new obsidian.Notice(added ? `북마크 추가: p.${page}` : `북마크 해제: p.${page}`);
      },
    });

    // Floating quote palette on text selection inside PDF viewer (never touches Freedraw canvas strokes)
    this.registerDomEvent(document, 'mouseup', (evt) => {
      if (this._floatingBar && this._floatingBar.contains(evt.target)) return;
      window.setTimeout(() => this._maybeShowSelectionBar(evt), 25);
    });

    this.registerDomEvent(document, 'mousedown', (evt) => {
      if (this._floatingBar && !this._floatingBar.contains(evt.target)) {
        this._hideFloatingBar();
      }
      this._maybeStartAltRectDrag(evt);
    });

    this.registerDomEvent(document, 'mousemove', (evt) => {
      if (this._rectDrag) this._updateAltRectDrag(evt);
    });

    this.registerDomEvent(document, 'mouseup', (evt) => {
      if (this._rectDrag) this._finishAltRectDrag(evt);
    });

    this.registerEvent(
      this.app.workspace.on('active-leaf-change', () => {
        this._hideFloatingBar();
        this._injectPdfHeaderActions();
      })
    );

    this.app.workspace.onLayoutReady(() => {
      this._injectPdfHeaderActions();
    });
  }

  onunload() {
    this._hideFloatingBar();
    this._clearRectOverlay();
    document.querySelectorAll('.ppe-injected-action').forEach((el) => el.remove());
  }

  getActivePdfLeaf() {
    const active = this.app.workspace.activeLeaf;
    if (active && active.view && typeof active.view.getViewType === 'function' && active.view.getViewType() === 'pdf') {
      return active;
    }
    const leaves = this.app.workspace.getLeavesOfType('pdf');
    return leaves.length > 0 ? leaves[0] : null;
  }

  getCurrentPdfPage(leaf) {
    try {
      const child = leaf && leaf.view && leaf.view.viewer && leaf.view.viewer.child;
      const pv = child && child.pdfViewer;
      if (pv && Number.isFinite(pv.currentPageNumber)) {
        return Math.max(1, Math.floor(pv.currentPageNumber));
      }
    } catch (_err) {
      // ignore
    }
    return 1;
  }

  jumpPdfToPage(leaf, pageNum) {
    try {
      const child = leaf && leaf.view && leaf.view.viewer && leaf.view.viewer.child;
      const pv = child && child.pdfViewer;
      if (pv) {
        pv.currentPageNumber = Math.max(1, Math.floor(pageNum));
      }
    } catch (_err) {
      // ignore
    }
  }

  async extractPdfOutline(leaf) {
    const flat = [];
    try {
      const child = leaf && leaf.view && leaf.view.viewer && leaf.view.viewer.child;
      const doc = child && child.pdfViewer && child.pdfViewer.pdfDocument;
      if (!doc || typeof doc.getOutline !== 'function') return flat;
      const outline = await doc.getOutline();
      if (!Array.isArray(outline)) return flat;

      const walk = async (items, depth) => {
        for (const item of items) {
          let pageNum = 0;
          try {
            let dest = item.dest;
            if (typeof dest === 'string') dest = await doc.getDestination(dest);
            if (Array.isArray(dest) && dest[0]) {
              const idx = await doc.getPageIndex(dest[0]);
              pageNum = idx + 1;
            }
          } catch (_err) {
            pageNum = 0;
          }
          flat.push({ title: String(item.title || '제목 없음'), page: pageNum, depth });
          if (Array.isArray(item.items) && item.items.length > 0) {
            await walk(item.items, Math.min(4, depth + 1));
          }
        }
      };
      await walk(outline, 0);
    } catch (_err) {
      // ignore
    }
    return flat;
  }

  getBookmarks(pdfPath) {
    const arr = this.data.bookmarks[pdfPath];
    return Array.isArray(arr) ? arr : [];
  }

  async toggleBookmark(pdfPath, pageNum) {
    const list = this.getBookmarks(pdfPath).slice();
    const idx = list.findIndex((b) => b.page === pageNum);
    let added = false;
    if (idx >= 0) {
      list.splice(idx, 1);
    } else {
      list.push({ page: pageNum, label: `p.${pageNum} 북마크` });
      list.sort((a, b) => a.page - b.page);
      added = true;
    }
    this.data.bookmarks[pdfPath] = list;
    await this.saveData(this.data);
    return added;
  }

  _injectPdfHeaderActions() {
    const leaves = this.app.workspace.getLeavesOfType('pdf');
    for (const leaf of leaves) {
      const header = leaf && leaf.view && leaf.view.containerEl && leaf.view.containerEl.querySelector('.view-actions');
      if (!header || header.querySelector('.ppe-injected-action')) continue;

      const blBtn = document.createElement('a');
      blBtn.className = 'clickable-icon view-action ppe-injected-action';
      blBtn.setAttribute('aria-label', 'PDF 페이지별 백링크 보기');
      obsidian.setIcon(blBtn, 'link-2');
      blBtn.addEventListener('click', () => {
        if (leaf.view && leaf.view.file) {
          new PdfBacklinksModal(this.app, this, leaf.view.file, leaf).open();
        }
      });

      const olBtn = document.createElement('a');
      olBtn.className = 'clickable-icon view-action ppe-injected-action';
      olBtn.setAttribute('aria-label', 'PDF 목차 · 북마크 열기');
      obsidian.setIcon(olBtn, 'bookmark');
      olBtn.addEventListener('click', () => {
        if (leaf.view && leaf.view.file) {
          new PdfOutlineBookmarksModal(this.app, this, leaf.view.file, leaf).open();
        }
      });

      header.prepend(olBtn);
      header.prepend(blBtn);
    }
  }

  async copyActivePdfPageLink() {
    const leaf = this.getActivePdfLeaf();
    if (!leaf || !leaf.view || !leaf.view.file) {
      new obsidian.Notice('활성 PDF 뷰가 없습니다.');
      return;
    }
    const page = this.getCurrentPdfPage(leaf);
    const link = buildPdfDeepLink(leaf.view.file.name, page, {});
    await this._copyText(link);
    new obsidian.Notice(`PDF 페이지 링크 복사: p.${page}`);
  }

  openActivePdfBacklinks() {
    const leaf = this.getActivePdfLeaf();
    if (!leaf || !leaf.view || !leaf.view.file) {
      new obsidian.Notice('활성 PDF 뷰가 없습니다.');
      return;
    }
    new PdfBacklinksModal(this.app, this, leaf.view.file, leaf).open();
  }

  openActivePdfOutlineBookmarks() {
    const leaf = this.getActivePdfLeaf();
    if (!leaf || !leaf.view || !leaf.view.file) {
      new obsidian.Notice('활성 PDF 뷰가 없습니다.');
      return;
    }
    new PdfOutlineBookmarksModal(this.app, this, leaf.view.file, leaf).open();
  }

  _findSideMarkdownEditor() {
    const mdLeaves = this.app.workspace.getLeavesOfType('markdown');
    for (const l of mdLeaves) {
      if (l && l.view && l.view.editor) {
        return { leaf: l, editor: l.view.editor, file: l.view.file };
      }
    }
    return null;
  }

  _insertIntoSideNote(markdownBlock) {
    const target = this._findSideMarkdownEditor();
    if (!target) {
      new obsidian.Notice('열려 있는 마크다운 노트가 없어 클립보드에만 복사했습니다.');
      return false;
    }
    const ed = target.editor;
    const cursor = ed.getCursor();
    ed.replaceRange(`\n${markdownBlock}\n`, cursor);
    new obsidian.Notice(`노트에 삽입 완료: ${target.file ? target.file.basename : 'Markdown'}`);
    return true;
  }

  async _copyText(text) {
    try {
      await navigator.clipboard.writeText(text);
    } catch (_err) {
      // Fallback
    }
  }

  _hideFloatingBar() {
    if (this._floatingBar) {
      this._floatingBar.remove();
      this._floatingBar = null;
    }
  }

  _maybeShowSelectionBar(evt) {
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed || sel.rangeCount === 0) return;
    const rawText = sel.toString();
    if (!rawText || rawText.trim().length < 2) return;

    const range = sel.getRangeAt(0);
    const common = range.commonAncestorContainer;
    const baseEl = common && common.nodeType === 1 ? common : common && common.parentElement;
    if (!baseEl) return;

    const pageEl = baseEl.closest('.pdf-viewer .page[data-page-number]');
    if (!pageEl) return;

    const pdfLeaf = this.getActivePdfLeaf();
    if (!pdfLeaf || !pdfLeaf.view || !pdfLeaf.view.file) return;

    const fileName = pdfLeaf.view.file.name;
    const pageNum = parseInt(pageEl.getAttribute('data-page-number') || '1', 10) || 1;
    const selParam = computePdfSelectionParam(sel, pageEl);
    const cleanedText = this.data.cleanLineBreaks ? cleanPdfSelectedText(rawText) : rawText.trim();
    const deepLink = buildPdfDeepLink(fileName, pageNum, { selection: selParam });

    this._hideFloatingBar();
    const rect = range.getBoundingClientRect();
    const bar = document.createElement('div');
    bar.className = 'ppe-floating-bar';

    for (const item of CALLOUT_PALETTE) {
      const dot = document.createElement('button');
      dot.className = 'ppe-color-dot';
      dot.style.background = item.color;
      dot.setAttribute('aria-label', `${item.label} 콜아웃 인용 복사`);
      dot.setAttribute('title', `${item.label} 콜아웃 인용 복사`);
      dot.addEventListener('click', async () => {
        const quote = formatCalloutQuote(item.callout, deepLink, cleanedText);
        await this._copyText(quote);
        new obsidian.Notice(`${item.label} PDF 인용 복사 완료 (p.${pageNum})`);
        this._hideFloatingBar();
      });
      bar.appendChild(dot);
    }

    const div = document.createElement('span');
    div.className = 'ppe-divider';
    bar.appendChild(div);

    const insertBtn = document.createElement('button');
    insertBtn.className = 'ppe-bar-btn';
    insertBtn.textContent = '노트 삽입';
    insertBtn.addEventListener('click', async () => {
      const quote = formatCalloutQuote('quote', deepLink, cleanedText);
      await this._copyText(quote);
      this._insertIntoSideNote(quote);
      this._hideFloatingBar();
    });
    bar.appendChild(insertBtn);

    const linkBtn = document.createElement('button');
    linkBtn.className = 'ppe-bar-btn';
    linkBtn.textContent = '링크';
    linkBtn.addEventListener('click', async () => {
      await this._copyText(deepLink);
      new obsidian.Notice(`PDF 선택 딥링크 복사 (p.${pageNum})`);
      this._hideFloatingBar();
    });
    bar.appendChild(linkBtn);

    const txtBtn = document.createElement('button');
    txtBtn.className = 'ppe-bar-btn';
    txtBtn.textContent = '줄정리 복사';
    txtBtn.addEventListener('click', async () => {
      await this._copyText(cleanedText);
      new obsidian.Notice('줄바꿈 정리 텍스트 복사 완료');
      this._hideFloatingBar();
    });
    bar.appendChild(txtBtn);

    document.body.appendChild(bar);
    const barW = bar.offsetWidth || 280;
    const left = Math.max(10, Math.min(window.innerWidth - barW - 10, (rect.left || evt.clientX) + (rect.width / 2) - (barW / 2)));
    const top = Math.max(10, (rect.top || evt.clientY) - 42);
    bar.style.left = `${left}px`;
    bar.style.top = `${top}px`;
    this._floatingBar = bar;
  }

  _clearRectOverlay() {
    if (this._rectOverlay) {
      this._rectOverlay.remove();
      this._rectOverlay = null;
    }
    this._rectDrag = null;
  }

  _maybeStartAltRectDrag(evt) {
    if (!evt.altKey || evt.button !== 0) return;
    const target = evt.target;
    if (!target || typeof target.closest !== 'function') return;
    const pageEl = target.closest('.pdf-viewer .page[data-page-number]');
    if (!pageEl) return;
    const pdfLeaf = this.getActivePdfLeaf();
    if (!pdfLeaf || !pdfLeaf.view || !pdfLeaf.view.file) return;

    evt.preventDefault();
    evt.stopPropagation();

    const overlay = document.createElement('div');
    overlay.className = 'ppe-rect-overlay';
    overlay.style.left = `${evt.clientX}px`;
    overlay.style.top = `${evt.clientY}px`;
    overlay.style.width = '0px';
    overlay.style.height = '0px';
    document.body.appendChild(overlay);

    this._rectOverlay = overlay;
    this._rectDrag = {
      startX: evt.clientX,
      startY: evt.clientY,
      pageEl,
      pdfLeaf,
      fileName: pdfLeaf.view.file.name,
      pageNum: parseInt(pageEl.getAttribute('data-page-number') || '1', 10) || 1,
    };
  }

  _updateAltRectDrag(evt) {
    if (!this._rectDrag || !this._rectOverlay) return;
    const x1 = Math.min(this._rectDrag.startX, evt.clientX);
    const y1 = Math.min(this._rectDrag.startY, evt.clientY);
    const w = Math.abs(evt.clientX - this._rectDrag.startX);
    const h = Math.abs(evt.clientY - this._rectDrag.startY);
    this._rectOverlay.style.left = `${x1}px`;
    this._rectOverlay.style.top = `${y1}px`;
    this._rectOverlay.style.width = `${w}px`;
    this._rectOverlay.style.height = `${h}px`;
  }

  async _finishAltRectDrag(evt) {
    const drag = this._rectDrag;
    this._clearRectOverlay();
    if (!drag) return;

    const screenRect = {
      left: Math.min(drag.startX, evt.clientX),
      top: Math.min(drag.startY, evt.clientY),
      right: Math.max(drag.startX, evt.clientX),
      bottom: Math.max(drag.startY, evt.clientY),
    };
    if (screenRect.right - screenRect.left < 12 || screenRect.bottom - screenRect.top < 12) {
      return;
    }

    const pageBox = drag.pageEl.getBoundingClientRect();
    let pdfW = 595.28;
    let pdfH = 841.89;
    try {
      const pv = drag.pdfLeaf.view.viewer.child.pdfViewer;
      const pageView = pv && typeof pv.getPageView === 'function' ? pv.getPageView(drag.pageNum - 1) : null;
      if (pageView && pageView.viewport && Array.isArray(pageView.viewport.viewBox)) {
        pdfW = pageView.viewport.viewBox[2] - pageView.viewport.viewBox[0];
        pdfH = pageView.viewport.viewBox[3] - pageView.viewport.viewBox[1];
      }
    } catch (_err) {
      // use A4 default ratio
    }

    const rectParam = convertScreenRectToPdfRect(screenRect, pageBox, pdfW, pdfH);
    if (!rectParam) return;
    const embed = buildPdfDeepLink(drag.fileName, drag.pageNum, { rect: rectParam, embed: true });
    await this._copyText(embed);
    if (evt.shiftKey) {
      this._insertIntoSideNote(embed);
    } else {
      new obsidian.Notice(`PDF 벡터 영역 임베드 복사 완료 (p.${drag.pageNum})`);
    }
  }
}

PdfPowerEnhancerPlugin._internals = {
  CALLOUT_PALETTE,
  cleanPdfSelectedText,
  buildPdfDeepLink,
  formatCalloutQuote,
  computePdfSelectionParam,
  convertScreenRectToPdfRect,
  collectPdfBacklinks,
};

module.exports = PdfPowerEnhancerPlugin;
