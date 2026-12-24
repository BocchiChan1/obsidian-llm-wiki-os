# Curated Obsidian CSS Snippets Pack (Obsidian LLM-Wiki OS)

> **13 zero-lag, strictly scoped Obsidian CSS snippets** designed for performance, clean typography, Bento homepages, and plugin visual polish.
> **13종의 무지연·스코프 격리 옵시디언 CSS 스니펫 모음** — GPU 컴포지터 프레임 드랍을 막고, Bento 홈 대시보드·컬러 프리셋·YAML 숨김·이미지 정렬·플러그인 UI를 깔끔하게 다듬습니다.

---

## 1. Snippet Catalog (13 Universal Snippets)

### Performance, Layout & Theme (Core)

| # | Filename | Purpose / 핵심 기능 | Scope |
|:-:|:---|:---|:---|
| 1 | [`plugin.perf-compositor-guard.css`](./plugin.perf-compositor-guard.css) | Strips GPU-heavy `backdrop-filter: blur(...)` from heavy upstream community plugins (`rss-dashboard`, `obsidian-task-progress-bar`, `stock-blocks`, `tasks-calendar-wrapper`, `memory-palace-3d`) via `backdrop-filter: none !important` without forking upstream CSS. Survives **Update all** 100%. | Targeted plugin classes |
| 2 | [`style.home-bento.css`](./style.home-bento.css) | Complete Bento Homepage design system (`> [!hero]`, `> [!home-nav]`, `> [!kpi-row]`, `> [!haven]`, `> [!vcard-*]`, `> [!panel-*]`) with responsive breakpoints and dark accent tokens. | `cssclasses: [home-bento]` only |
| 3 | [`theme.color-tone.preset.css`](./theme.color-tone.preset.css) | Warm Amber Dark & Light color tone preset (`--accent-*`, `--bg*`, `--tx*`, heading colors, Bento & Site Hub tokens). Pair with the `theme-color-presets` plugin or customize directly. | Dark & Light theme variables |
| 4 | [`style.hide-yaml.css`](./style.hide-yaml.css) | Hides frontmatter properties cleanly in **Reading** and **Live Preview** while keeping YAML editable in **Source** mode (`Ctrl+E`). Zero global bleed. | `cssclasses: [hide-yaml]` only |
| 5 | [`style.hide-title-bar.css`](./style.hide-title-bar.css) | Hides inline title / header clutter per note when enabled via `cssclasses`. | Class-scoped |
| 6 | [`style.hide-file-explorer.css`](./style.hide-file-explorer.css) | Minimalist helper snippet for vaults using `vault-file-tree` (`Side File Tree`) or dual-pane navigation. | File explorer container |
| 7 | [`image.alignment.css`](./image.alignment.css) | Clean image alignment, sizing, and callout-safe visual framing for Markdown image embeds. | Embedded images |

### Plugin Visual Polish

| # | Filename | Target Plugin / 대상 플러그인 | Highlights |
|:-:|:---|:---|:---|
| 8 | [`plugin.tabs.css`](./plugin.tabs.css) | Obsidian Tabs plugin | Refined tab borders, spacing, and dark-mode contrast |
| 9 | [`plugin.llm-wiki-chat.css`](./plugin.llm-wiki-chat.css) | `llm-wiki-chat` (`packages/spe-chan-obsidian-plugin/`) | Clean sidebar chat layout, message bubbles, and code blocks |
| 10 | [`plugin.activity-graph.css`](./plugin.activity-graph.css) | Activity Graph / Heatmap views | Compact heatmap cell geometry and color clarity |
| 11 | [`plugin.flowcharts.css`](./plugin.flowcharts.css) | Flowchart / Diagram embeds | Crisp edges and readable dark/light labels |
| 12 | [`plugin.grafika.css`](./plugin.grafika.css) | Grafika / Chart embeds | Clean container padding and responsive width |
| 13 | [`plugin.graphviz.css`](./plugin.graphviz.css) | Graphviz / DOT renders | High-contrast SVG strokes and dark-mode readability |

---

## 2. Installation / 설치 방법

### Option A — Automated via Repatch CLI (Recommended)

```bash
python -B -X utf8 scripts/repatch_existing_vault.py --target "<YOUR_VAULT>" --mode repatch --with-css --apply
```

### Option B — Manual Copy

1. Copy desired `.css` files into `<YOUR_VAULT>/.obsidian/snippets/`.
2. Open Obsidian **Settings → Appearance → CSS snippets**.
3. Click the reload icon and toggle ON the snippets you want.

---

## 3. Design Guarantees

- **Zero Compositor Blur**: Zero active `backdrop-filter: blur(...)` declarations (the only occurrences are `backdrop-filter: none !important` inside `plugin.perf-compositor-guard.css` to explicitly neutralize upstream blur).
- **Zero Personal Data**: No personal images, local paths, private communities, or character banners are included.
- **UTF-8 (LF) Clean**: All snippets are verified by `scripts/audit_public_release.py` and `gscan --deep`.
