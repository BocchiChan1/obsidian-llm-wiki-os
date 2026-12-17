# Curated Obsidian Plugins Suite (Obsidian LLM-Wiki OS)

> **11 universally practical, zero-telemetry Obsidian plugins** engineered for speed, safety, multimedia note-taking, and local-first knowledge workspaces.
> **11종의 범용 옵시디언 플러그인 스위트** — 무지연 성능, 데이터 손실 방지, 인앱 미디어 스튜디오, Bento 포털 허브, 로컬 AI 챗봇까지 단일 아키텍처로 통합했습니다.

---

## 1. Plugin Catalog (11 Curated Plugins)

### Flagship Plugins

| # | Plugin ID | Name | Highlights / 핵심 기능 | Platform |
|:-:|:---|:---|:---|:---:|
| 1 | [`media-studio`](./media-studio/) | **Media Studio (YouTube · RSS · HLS · PiP)** | Mini YouTube & RSS video home, subscriptions sidebar (auto-connects to `rss-dashboard` if installed), YouTube No-Cookie embed with Error 153 referer protection, Twitch/Vimeo/Bilibili/MP4/HLS (`.m3u8`) playback up to `5x`, floating PiP miniplayer, playlists, `#t=start,end` A-B loop, timestamp insertion, and frame screenshot capture. | Desktop / Mobile |
| 2 | [`vault-site-hub`](./vault-site-hub/) | **Vault Site Hub & Bento Multi-Portal** | Renders `500.Hub` (`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md`) and per-folder homepages as interactive Warm Obsidian Bento portals with live KPIs, **FREE Google DeepMind WeatherNext 3 (`WN3 → WN2 → OM`)** global weather strip (no API key needed; Seoul, Tokyo, New York, London, Paris, Sydney, Singapore, Berlin, San Francisco, Taipei + worldwide search), Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01`), D-Day countdowns, subfolder cards, and unified filter/sort engine. | Desktop / Mobile |
| 3 | [`safe-startup-mediator`](./safe-startup-mediator/) | **Safe Startup Mediator** | Zero-lag 4-layer performance engine: Vault I/O firewall & coalescing governor, startup indexing throttle & bulk-event shield, CSS render containment, large Markdown table virtualizer, mobile plugin guard, and optional opt-in localhost diagnostic bridge (`127.0.0.1:27129`, **OFF by default**). | Desktop / Mobile |

### Core Utility & Workflow Plugins

| # | Plugin ID | Name | Highlights / 핵심 기능 | Platform |
|:-:|:---|:---|:---|:---:|
| 4 | [`empty-save-guard`](./empty-save-guard/) | **Empty Save Guard** | Blocks accidental `0-byte` file wipes and catastrophic `>85%` Markdown body collapses (preserving frontmatter-only open-tab race wipes). Includes a 15-second intentional-delete override and instant reload-from-disk command. | Desktop / Mobile |
| 5 | [`maintenance-filter`](./maintenance-filter/) | **Maintenance Filter** | Independently hides maintenance/archive folders per UI surface — **Search, Quick Switcher, Link Suggest, Graph View, Backlinks, and Outgoing Links** — without overriding Obsidian's built-in `userIgnoreFilters`. Default hidden folders: `900.maintenance`, `900.maintenance/940.llm-wiki/941.raw`. | Desktop / Mobile |
| 6 | [`native-os-file-drag`](./native-os-file-drag/) | **Native OS File Drag (Windows CF_HDROP)** | Provides Windows Explorer-identical native `CF_HDROP` drag-out (`Electron webContents.startDrag`) from File Explorer, recent files, and open tab headers directly into browsers and external desktop apps (Chrome, Edge, Brave, Discord, Slack, etc.), while preserving internal vault moves and wikilink insertion. Includes right-click Windows file copy (`Ctrl+V` upload). | Windows Desktop |
| 7 | [`pdf-power-enhancer`](./pdf-power-enhancer/) | **PDF Power Enhancer** | Floating 5-color callout quote palette on PDF text selection, clean line-break text copy (rejoins hyphenated wraps), instant side-note insertion, `Alt+Drag` native vector crop embeds (`![[file.pdf#page=N&rect=...]]`), per-page PDF backlinks modal, and outline/bookmark manager. | Desktop / Mobile |
| 8 | [`media-speed-controller`](./media-speed-controller/) | **Media Speed Controller** | Floating & status-bar playback speed controller up to `5.0x` for all embedded `<audio>` / `<video>` elements, with pitch preservation, keyboard commands, and automatic timeline position resume. | Desktop |
| 9 | [`plugin-usage-tracker`](./plugin-usage-tracker/) | **Plugin Usage Tracker** | Zero-lag real usage telemetry for installed community plugins (tracks actual command executions, custom view interactions, UI toolbar clicks, and note codeblocks while ignoring startup auto-restored tabs) to accurately spot unused or low-use plugins. | Desktop / Mobile |
| 10 | [`status-bar-collapse`](./status-bar-collapse/) | **Status Bar Collapse** | Prevents long Obsidian status bars from overflowing into the editor by confining overflow to horizontal scroll and adding a sticky left-edge `‹ / ›` collapse/expand toggle. | Desktop / Mobile |

### Companion Local AI Plugin (Packaged in Sibling Directory)

| # | Plugin ID | Name | Location & Highlights | Platform |
|:-:|:---|:---|:---|:---:|
| 11 | `llm-wiki-chat` | **Spe-chan · LLM Wiki Read-Only Chat** | Located at [`../spe-chan-obsidian-plugin/`](../spe-chan-obsidian-plugin/). Local read-only AI sidebar chat backed by `940.llm-wiki` + hybrid vector retrieval (`Harrier-OSS` 1024d + `Jina Reranker` + 3-Model CoT). | Desktop |

---

## 2. Manual Installation / 수동 설치 방법

Each plugin folder is completely self-contained (`manifest.json`, `main.js`, and optional `styles.css`) — no build step required.

1. Locate your vault's community plugins folder:
   ```text
   <YOUR_VAULT>/.obsidian/plugins/
   ```
2. Copy one or more plugin directories from `packages/obsidian-plugins/<plugin-id>/` (and optionally `packages/spe-chan-obsidian-plugin/` as `.obsidian/plugins/llm-wiki-chat/`) into `<YOUR_VAULT>/.obsidian/plugins/<plugin-id>/`:
   ```powershell
   # Example (Windows PowerShell)
   Copy-Item -Recurse ".\packages\obsidian-plugins\empty-save-guard" "<YOUR_VAULT>\.obsidian\plugins\empty-save-guard"
   ```
3. Restart Obsidian (or click **Reload plugins** in **Settings → Community plugins**).
4. Enable the installed plugin(s) in **Settings → Community plugins**.

### Optional Setup Notes
- **`vault-site-hub`**: Create `500.Hub/home.md` (and optionally `today.md`, `projects.md`, `spaces.md`, `knowledge.md`) containing a ```` ```site-hub ```` code block (e.g., `portal: home`) to render the Bento Command Portal. WeatherNext 3 fetches free ensemble forecasts via Open-Meteo with zero API key setup.
- **`media-studio`**: Works standalone with any pasted YouTube, Twitch, Vimeo, Bilibili, MP4/WebM, or `.m3u8` URL. If you also use the `rss-dashboard` community plugin, Media Studio automatically bridges your subscribed video feeds into its sidebar & home grid.
- **`safe-startup-mediator`**: Safe defaults are enabled out of the box (core File Explorer is **not** disabled, and the localhost diagnostic bridge on `127.0.0.1:27129` is **OFF** by default unless you explicitly enable it in settings).

---

## 3. Windows Compatibility Notes / Windows 호환성 안내

- **`native-os-file-drag`**: Designed specifically for Windows Electron (`webContents.startDrag` native `CF_HDROP` drag-out + PowerShell `System.Windows.Forms.Clipboard::SetFileDropList` for `Ctrl+V` file uploads). Uses an inline base64 drag icon fallback — zero external `.png` assets required.
- **`media-studio`**: On desktop Electron (Windows/macOS/Linux), optionally registers a non-destructive `webRequest.onBeforeSendHeaders` hook to enforce strict cookie-free `youtube-nocookie.com` embeds and fix YouTube Error 153 (`Referer` header on `app://` origins).
- **Zero Compositor Lag (No Backdrop Blur)**: Every plugin stylesheet and inline style in this suite strictly avoids GPU-heavy CSS backdrop blur filters to prevent Electron/Chromium compositor frame drops on Windows.

---

## 4. Zero-Telemetry & Privacy Guarantee / 프라이버시 보장

- **Zero External Telemetry**: None of the plugins send analytics, crash reports, usage metrics, or vault contents to external servers. (`plugin-usage-tracker` stores statistics exclusively in your local `.obsidian/plugins/plugin-usage-tracker/data.json`.)
- **No Pre-Baked User Data**: Zero `data.json`, cookies, logs, caches, personal URLs, or personal binary assets are shipped in this repository.
- **Explicit Network Calls Only**:
  - `vault-site-hub` contacts Open-Meteo (`ensemble-api.open-meteo.com`, `api.open-meteo.com`, `air-quality-api.open-meteo.com`, `geocoding-api.open-meteo.com`) **only** when the WeatherNext 3 widget is enabled, and optional local Ollama (`127.0.0.1:11434`) only on explicit AI exploration action.
  - `media-studio` loads only the video embeds / RSS feeds that you open or subscribe to, with `youtube-nocookie.com` privacy mode enabled by default.
  - All other 8 plugins perform **zero network requests**.
