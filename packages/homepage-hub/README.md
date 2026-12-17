# `packages/homepage-hub` — 500.Hub Warm Obsidian Bento & WeatherNext 3 Starter Package (v3.1.0)

> **`500.Hub/` 최상위 5종 플랫 홈페이지 포털 + Warm Obsidian Bento UI + 무료 Google DeepMind WeatherNext 3 날씨 스트립**을 누구나 자신의 옵시디언 볼트에 즉시 이식·커스터마이징할 수 있도록 패키징한 오픈소스 스타터 키트입니다.

---

## 1. 패키지 구성 파일

| 파일명 | 역할 | 핵심 규격 및 가드레일 |
|:---|:---|:---|
| [`home-layout-schema.json`](home-layout-schema.json) | 7-Section Bento 레이아웃 & 디자인 토큰 스키마 | `Navbar → Hero → 6-KPI → WeatherNext 3 (115px) → Command Bento → 6-Domain Cards → Recent Stream` |
| [`styles.warm-obsidian.css`](styles.warm-obsidian.css) | Warm Obsidian Bento 기본 스타일시트 | `R-UI-04` (`backdrop-filter` 0건), `R-UI-01` (명시적 버튼 리셋), `transition: all` 금지, `R-VSH-SCROLL-01` 스크롤 점프 방지 |
| [`weathernext3-client.mjs`](weathernext3-client.mjs) | 독립 실행형 무료 WeatherNext 3 + AQI + Geocoding 클라이언트 | `WN3 → WN2 → OM` 3단계 자동 폴백, API 키 0개, `utc_offset_seconds` 현지시각 슬라이싱, 20분 SWR LRU 캐시 |
| [`manifest.starter.json`](manifest.starter.json) | `vault-site-hub` 옵시디언 플러그인 스타터 매니페스트 (참조용 — 실행 번들은 [`../obsidian-plugins/vault-site-hub/`](../obsidian-plugins/vault-site-hub/)) | `isDesktopOnly: false` (데스크톱 + Android/iOS 모바일 공용), 독립 로컬 포크 격리(`R-PLUGIN-FORK-01`) |

---

## 2. `500.Hub/` 5종 플랫 포털 구조 (Quick Install)

루트 `500.Hub/`에는 하위 폴더와 숫자 접두어 없이 **영단어 5개 파일**만 배치합니다(`941.raw` 이관 예외; 볼트 전역 규칙은 루트 `VAULT.md`(또는 `space.md`) 및 7대 L1 도메인 `*/AGENTS.md`(`000.Inbox`, `100.Atlas`, `200.Docket`, `300.Field`, `400.Archive`, `400.Archive/480.Publish`, `900.maintenance`)에서 관리하며 `500.Hub/`에는 별도 `AGENTS.md`를 두지 않습니다):

```text
500.Hub/
├─ home.md         # portal: home       (통합 관제 홈 + WeatherNext 3 + 6-KPI + Command Bento)
├─ today.md        # portal: today      (일간 루틴 · 마감 레일 · 오늘의 실행 보드)
├─ projects.md     # portal: projects   (장기 프로젝트 · 작업지 200.Docket/220.Work/222.Drafts 현황)
├─ spaces.md       # portal: spaces     (지속 관심·취미·실천 영역 300.Field 포털)
└─ knowledge.md    # portal: knowledge  (100.Atlas 46개 학문 리프 · 942.wiki 탐색 허브)
```

각 포털 노트는 다음과 같이 `type: ["ui"]` 프론트매터와 `site-hub` 코드 블록만 포함합니다:

````markdown
---
title: "home"
cssclasses:
  - site-hub-page
  - home-bento
type:
  - "ui"
---
```site-hub
portal: home
```
````

---

## 3. 설치 및 커스터마이징 절차

1. **포털 스캐폴드 확인**: 클론된 저장소의 `500.Hub/` 5개 포털 노트를 그대로 사용합니다.
2. **실행 번들 설치**: 실제로 `500.Hub/`의 `site-hub` 코드 블록을 렌더링하는 실행 번들은 **[`../obsidian-plugins/vault-site-hub/`](../obsidian-plugins/vault-site-hub/)** 의 `main.js` · `manifest.json` · `styles.css` 3개 파일입니다. 이 3개를 `<VAULT_ROOT>/.obsidian/plugins/vault-site-hub/`로 그대로 복사하고 Obsidian에서 활성화합니다. 이 패키지의 `manifest.starter.json`·`styles.warm-obsidian.css`는 직접 번들을 빌드·커스터마이징할 때 쓰는 참조용 스타터이며, 그 자체로는 `main.js`가 없어 동작하지 않습니다.
3. **WeatherNext 3 모듈 (선택·커스터마이징)**: 위 번들에는 WN3 클라이언트가 이미 내장되어 있어 추가 작업이 필요 없습니다. 자체 번들을 만드는 경우에만 `weathernext3-client.mjs`를 임포트하고, Obsidian 환경에서는 CORS 우회를 위해 `fetchJson` 어댑터에 `obsidian.requestUrl`을 주입합니다:
   ```js
   import { createWeatherNextClient, DEFAULT_WORLD_CITIES } from "./weathernext3-client.mjs";

   const weatherClient = createWeatherNextClient({
     requestJson: async (url) => {
       const res = await requestUrl({ url, method: "GET" });
       return res.json;
     },
     cities: DEFAULT_WORLD_CITIES,
   });
   const data = await weatherClient.getCityWeather("seoul");
   ```
4. **Zero-Lag 불변 조건 검증**:
   - `backdrop-filter` 0건 (`R-UI-04`)
   - `transition: all` 0건 (명시적 속성 `transform`/`opacity`/`border-color`만 허용)
   - 유니코드 이모지 0건 (Lucide SVG 아이콘 전용)
   - Preview sibling에 `display: none !important` 금지 (`R-VSH-SCROLL-01` — 플로우 보존 `0px` collapse 사용)
   - Blank-Page Root Guard (`R-VSH-BLANK-GUARD-01` — `:has(.vsh-portal-block .vsh-root)` 스코핑 + `render()` `try/catch` 폴백으로 일반 노트 백지화 원천 차단)

---

## 4. 단독 CLI 동작 테스트 (Node.js 20+)

```bash
node --check packages/homepage-hub/weathernext3-client.mjs
```
