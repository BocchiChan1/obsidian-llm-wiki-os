# Curated Obsidian Plugins Suite (Obsidian LLM-Wiki OS v3.4.0)

> **21 universally practical, zero-telemetry Obsidian plugins** engineered for speed, data-loss prevention, multimedia note-taking, dual-pane navigation, Ink/PDF editing, system control, custom plugin profiles, Bento portals, and Zero-VRAM 0-AI RAG + Free-API workspaces.
> **21종의 범용 옵시디언 플러그인 스위트** — 무지연 성능 엔진(`core-perf-engine`), 프로필 기반 플러그인 매니저(`custom-plugin-manager`), 시스템 관제 센터(`vault-control-center`), 데이터 손실 방지, 듀얼-패널 파일 트리, PDF 필기 스튜디오, 테마 컬러 프리셋, 일정 크로놀로지, 인앱 미디어 스튜디오, Bento 포털 허브, 무-VRAM 무료 API 위키 챗봇까지 단일 아키텍처로 통합했습니다.

---

## 1. Plugin Catalog (21 Curated Plugins)

### Newly Added & Upgraded in `v3.4.0`

| # | Plugin ID | Name | Highlights / 핵심 기능 | Platform |
|:-:|:---|:---|:---|:---:|
| 1 | [`core-perf-engine`](./core-perf-engine/) | **Core Performance Engine (`v1.2.0`, NEW)** | Adaptive idle-frame governor, layout-thrash prevention, and compositor-safe workspace performance engine for large vaults. | Desktop / Mobile |
| 2 | [`custom-plugin-manager`](./custom-plugin-manager/) | **Custom Plugin Manager (`v1.0.0`, NEW)** | Profile-driven plugin group manager with one-click preset switching, batch enable/disable, and startup diagnostics. | Desktop / Mobile |
| 3 | [`vault-control-center`](./vault-control-center/) | **System Control Center (`v2.0.0`, NEW)** | Unified sidebar command center for vault health checks, governance actions, and multi-CLI status inspection. | Desktop |
| 4 | [`safe-startup-mediator`](./safe-startup-mediator/) | **Safe Startup Mediator (`v1.5.0`, UPDATED)** | Zero-lag 4-layer performance engine: Vault I/O firewall & coalescing governor, startup indexing throttle & bulk-event shield, Split-Brain auto-healer, render containment, large table virtualizer, mobile plugin guard, and optional localhost diagnostic bridge (`127.0.0.1:27129`, **OFF by default**). | Desktop / Mobile |
| 5 | [`vault-freedraw-pdf`](./vault-freedraw-pdf/) | **InkPDF Studio (`v1.1.1`, UPDATED)** | All-in-one PDF freehand drawing, color-coded callout quotes, vector crop embeds, annotation merging, clean text extraction, and dynamic `LOCALAPPDATA` Python resolution (unifies & expands `pdf-power-enhancer`). | Desktop / Mobile |
| 6 | [`plugin-usage-tracker`](./plugin-usage-tracker/) | **Plugin Usage Tracker (`v1.2.0`, UPDATED)** | Zero-lag real usage telemetry for installed community plugins (commands, custom views, UI toolbar clicks, note codeblocks) to spot unused or low-use plugins accurately. | Desktop / Mobile |

### Flagship & Core Suites

| # | Plugin ID | Name | Highlights / 핵심 기능 | Platform |
|:-:|:---|:---|:---|:---:|
| 7 | [`vault-file-tree`](./vault-file-tree/) | **Side File Tree (`v3.0.0`)** | High-performance dual-pane folder & file tree with `941.Raw` mirror drag routing, smart asset shortening, version family grouping, and adaptive signal-noise filtering. | Desktop / Mobile |
| 8 | [`vault-chronology`](./vault-chronology/) | **Schedule Axis (`v2.0.0`)** | Activity & timeline chronology sidebar with Primary/Feed/Noise tier classification, domain grouping, and clean humanized note titles. | Desktop / Mobile |
| 9 | [`vault-ui-core`](./vault-ui-core/) | **UI Shield (`v1.1.0`)** | Unified desktop UI helper combining Windows native `CF_HDROP` drag-out, collapsible status bar, and compositor-safe UX guards (unifies `native-os-file-drag` + `status-bar-collapse`). | Desktop |
| 10 | [`theme-color-presets`](./theme-color-presets/) | **Theme & Background Color Presets (`v1.0.0`)** | Instant Dark & Light color tone presets (`Warm Amber`, `Slate Cool Blue`, plus custom presets), live CSS variable preview, optional banner snippet sync, and opt-in localhost bridge (**OFF by default**). | Desktop / Mobile |
| 11 | [`vault-upstream-patches`](./vault-upstream-patches/) | **Safe Patch Guard (`v1.0.0`)** | Non-destructive sentinel verifying upstream community plugin safety patches & Tier-B fork coexistence (`vault-file-tree`, `vault-chronology`, `vault-freedraw-pdf`) + `plugin.perf-compositor-guard.css` health. | Desktop / Mobile |
| 12 | [`graph-tag-selector`](./graph-tag-selector/) | **Graph Tag Hub (`v1.0.0`)** | Lightweight interactive tag filter panel for Obsidian Graph View to toggle multi-tag slices cleanly without clutter. | Desktop / Mobile |
| 13 | [`media-studio`](./media-studio/) | **Media Studio (YouTube · RSS · HLS · PiP)** | Mini YouTube & RSS video home, subscriptions sidebar (auto-bridges `rss-dashboard`), YouTube No-Cookie embed with Error 153 referer protection, Twitch/Vimeo/Bilibili/MP4/HLS playback up to `5x`, floating PiP miniplayer, playlists, `#t=start,end` A-B loop, and frame capture. | Desktop / Mobile |
| 14 | [`vault-site-hub`](./vault-site-hub/) | **Vault Site Hub & Bento Multi-Portal** | Renders `500.Hub` (`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md`) as interactive Bento portals with live KPIs, **FREE Google DeepMind WeatherNext 3 (`WN3 → WN2 → OM`)** global weather strip (no API key), Blank-Page Root Guard, D-Day countdowns, and filter/sort engine. | Desktop / Mobile |
| 15 | [`empty-save-guard`](./empty-save-guard/) | **Empty Save Guard (`v1.1.0`)** | Blocks accidental `0-byte` file wipes and catastrophic `>85%` Markdown body collapses. Includes a 15-second intentional-delete override and instant reload-from-disk command. | Desktop / Mobile |
| 16 | [`maintenance-filter`](./maintenance-filter/) | **Maintenance Filter (`v1.0.0`)** | Independently hides maintenance/archive folders per UI surface — **Search, Quick Switcher, Link Suggest, Graph View, Backlinks, and Outgoing Links** — without overriding Obsidian's built-in `userIgnoreFilters`. | Desktop / Mobile |

### Standalone Legacy-Compatible Plugins

| # | Plugin ID | Name | Highlights / 핵심 기능 | Platform |
|:-:|:---|:---|:---|:---:|
| 17 | [`native-os-file-drag`](./native-os-file-drag/) | **Native OS File Drag (Standalone)** | Standalone Windows `CF_HDROP` drag-out + clipboard upload helper (also unified inside `vault-ui-core`). | Windows Desktop |
| 18 | [`pdf-power-enhancer`](./pdf-power-enhancer/) | **PDF Power Enhancer (Standalone)** | Standalone floating 5-color PDF callout quote palette, `Alt+Drag` vector crops, and per-page backlinks (also expanded inside `vault-freedraw-pdf`). | Desktop / Mobile |
| 19 | [`media-speed-controller`](./media-speed-controller/) | **Media Speed Controller (Standalone)** | Standalone `5.0x` playback speed controller with pitch preservation and position resume (also integrated in `media-studio`). | Desktop |
| 20 | [`status-bar-collapse`](./status-bar-collapse/) | **Status Bar Collapse (Standalone)** | Standalone sticky `‹ / ›` status-bar overflow guard (also unified inside `vault-ui-core`). | Desktop / Mobile |

### Companion AI Wiki Plugin (Packaged in Sibling Directory)

| # | Plugin ID | Name | Location & Highlights | Platform |
|:-:|:---|:---|:---|:---:|
| 21 | `llm-wiki-chat` | **Spechan AI Chat · LLM Wiki Read-Only Chat (`v2.0.0`, UPDATED)** | Located at [`../spe-chan-obsidian-plugin/`](../spe-chan-obsidian-plugin/). Read-only AI sidebar chat (**English-default UI**) backed by `940.llm-wiki` + **0-AI Outlink RAG v3** + **Zero-VRAM `$0` Free-API Cascade**. | Desktop |

---

## 2. Manual & Automated Installation / 설치 방법

Each plugin folder is completely self-contained (`manifest.json`, `main.js`, and optional `styles.css`) — no build step required.

### Option A — Automated via Repatch CLI (Recommended)

```bash
# Install minimal core plugins + curated CSS snippets
python -B -X utf8 scripts/repatch_existing_vault.py --target "<YOUR_VAULT>" --mode repatch --plugins minimal --with-css --apply

# Or install all 21 universal plugins + 13 curated CSS snippets
python -B -X utf8 scripts/repatch_existing_vault.py --target "<YOUR_VAULT>" --mode repatch --plugins all --with-css --apply
```

### Option B — Manual Copy

1. Copy desired plugin folders from `packages/obsidian-plugins/<plugin-id>/` (and optionally `packages/spe-chan-obsidian-plugin/` as `.obsidian/plugins/llm-wiki-chat/`) into `<YOUR_VAULT>/.obsidian/plugins/`.
2. Copy curated CSS snippets from [`../obsidian-css/`](../obsidian-css/) into `<YOUR_VAULT>/.obsidian/snippets/` (recommended: `plugin.perf-compositor-guard.css`, `style.home-bento.css`, `theme.color-tone.preset.css`).
3. Restart Obsidian (or click **Reload plugins** in **Settings → Community plugins**) and enable the plugins you want.

---

## 3. Zero-Telemetry, Safe Defaults & Privacy Guarantee / 프라이버시 보장

- **Zero External Telemetry**: None of the 21 plugins send analytics, crash reports, usage metrics, or vault contents to external servers.
- **Zero Pre-Baked Personal Data**: Zero `data.json`, personal names, student IDs, cookies, local user paths, or personal media assets are shipped. Every plugin is verified with `node --check`, `scripts/audit_public_release.py`, and our 9-layer security scanner stack (`gscan --deep`).
- **Safe Opt-In Local Bridges**: Both `safe-startup-mediator` (`127.0.0.1:27129`) and `theme-color-presets` (`127.0.0.1:27131`) keep their optional localhost diagnostic bridges **OFF by default**, and `safe-startup-mediator` leaves Obsidian's core File Explorer enabled by default.
- **Zero Compositor Lag**: Active CSS `backdrop-filter: blur(...)` is strictly avoided across all plugin stylesheets (only `backdrop-filter: none !important` overrides are used to neutralize laggy upstream plugins).
