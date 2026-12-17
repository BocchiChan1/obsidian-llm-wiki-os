# 05. 4-언어 폴리글롯 가속 · OSK 커널 · Turbo Hybrid · Zero-Lag 하드포크 옵시디언 플러그인 아키텍처 (v3.1.0)

> 본 문서는 대규모 옵시디언 LLM-Wiki 볼트 **`v3.1.0`**에서 **수천~수만 개 문서의 스캔·감사·검색을 밀리초 단위로 가속하는 4언어 폴리글롯 엔진(`Rust` · `Go` · `Node.js ESM` · `Python`)**, **영구 폴더 `file_id` 해석과 OSK(Obsidian Space Kernel) · Turbo Hybrid (`bm25s` + SciPy CSR Hub-Damped PPR + 3-Way RRF)**, **`200.Docket/220.Work/222.Drafts` 9-Kind 모듈라이저 & Lean-Math 원자 `.canvas` 분해기**, 그리고 **Zero-Lag 하드포크 옵시디언 플러그인 생태계(`vault-site-hub` + 무료 WeatherNext 3 + `R-VSH-BLANK-GUARD-01` · `vault-file-tree` v2 + `916.tools/mobile-plugins` 34KB 분리 · `safe-startup-mediator` 4계층 컴포지터 · `vault-control-center` / Vault Mission Control v6.0 블루프린트 `:17945`)**의 심층 설계 명세서입니다. (`v3.1.0` 상세: [`docs/08`](08-v3-architecture-and-security-gate-guide.ko.md))

---

## 1. 4-언어 폴리글롯 가속 아키텍처 (`Rust` · `Go` · `Node.js` · `Python`)

단일 스크립트 언어(Python)만으로 수만 개 마크다운 파일의 정규식·YAML·아웃링크·위키 전수 스캔과 상주 캐시 서버, UI 렌더링까지 모두 처리하면 GIL 경합과 프로세스 기동 지연, 메모리 누적이 발생합니다. 본 아키텍처는 **`915.code-harness/,.code-harness.control-tower.py` *(설계 참조)*** 의 5축 결정론적 라우팅 모델 아래 **각 언어가 가장 압도적인 영역만 전담**하도록 역할을 분리합니다.

```mermaid
flowchart LR
    CT["915.code-harness / control-tower.py (Blueprint)<br/>5-Axis Polyglot Dispatch & Health Plane"]

    subgraph RS["912-002.rs — Rust 4-Crate Workspace"]
        R1["vault-core (file_id · SHA256 · YAML split)"]
        R2["vault-audit (Rayon Coarse-FFI · 21.9x–38.6x)"]
        R3["vault-cli (vault-rs.exe · 10 direct shims)"]
        R4["vault-accel (PyO3 GIL-free .pyd/.so)"]
    end

    subgraph GO["912-003.go — Go Zero-Dep Control Plane"]
        G1["vault-hub (:17940 · ~4MB heap · <2ms)"]
        G2["/id · /agents-map · /home-stats · /grep · /daemons"]
    end

    subgraph JS["912-004.mjs & .obsidian/plugins"]
        J1["Obsidian UI Plugins & Hard-Fork Ecosystem"]
        J2["Mobile Native 34KB Split & Test Suite"]
    end

    subgraph PY["912-001.py & 915.code-harness"]
        P1["Local AI Glue (3-Model CoT · Harrier · LanceDB · ONNX)"]
        P2["12-Test Shadow Diff Oracle & VAULT_NO_RUST=1 Rollback"]
    end

    CT --> RS
    CT --> GO
    CT --> JS
    CT --> PY
    GO -->|bounded Rayon exec| R3
    PY -->|Coarse-FFI py.allow_threads| R4
    PY -.->|instant VAULT_NO_RUST=1 fallback| PY
```

### 1.1. 4대 언어별 책임 경계 및 성능 지표

| 언어 계층 | 정본 경로 (`912.vein/`) | 핵심 아티팩트 | 전담 워크로드 | 검증된 성능 & 안전 불변 조건 |
|:---|:---|:---|:---|:---|
| **Rust** | `912-002.rs/` (`vault-rs` 4-크레이트) | `vault-rs.exe` + `vault_accel.pyd` (PyO3) | `100+` 파일 병렬 스캔, Rayon YAML/아웃링크/헌법 전수 감사, 대량 원자 치환, 고속 텍스트 검색(`tfastgrep`) | • **Coarse-FFI 원칙**: Python↔Rust 간 1만 건 이상 dict 직렬화 병목을 제거하고 Rust 내부에서 완결 집계(`~470ms`, **`21.9x–38.6x` 가속**)<br/>• 외부 빌드 디렉터리(`%TEMP%\vault-rs-target`) 강제로 볼트 내부 `target/` 오염 `0B` |
| **Go** | `912-003.go/` (`vault-hub`) | `vault-hub.exe` (100% Go stdlib, `CGO_ENABLED=0`) | `127.0.0.1:17940` 루프백 상주 인메모리 캐시 & 백그라운드 데몬 RAM 감시(`/daemons`) | • **~4MB 힙** · **`<2ms`** `/id`·`/agents-map`·`/home-stats` 응답<br/>• 동시성 상한(`grep cap=4`, `ruskill cap=2`) 및 Windows `HideWindow` + `CREATE_NO_WINDOW` |
| **Node.js ESM** | `912-004.mjs/` + `.obsidian/plugins/` | `,.mjs.*` + 플러그인 번들 | 옵시디언 데스크톱·모바일 플러그인 UI, `916.tools/mobile-plugins/` 34KB 모바일 분할 빌드 및 자동 회귀 테스트 | • `node --check` 0 오류 · 외부 웹 호출은 CORS 안전 `obsidian.requestUrl` 어댑터 사용 |
| **Python** | `912-001.py/` (23종 기본 탑재) + `915.code-harness/` (18종 코어 / 47 블루프린트) | `,.py.<domain>.<action>.py` + 18 코어 하네스 | 로컬 AI/ML (`3-Model CoT`·`Harrier`·`LanceDB`·`Jina Reranker`·`OpenDecider`), PDF/수식/문서 변환, 10-Layer `tcheck`, Shadow Diff Oracle | • **즉시 롤백(`VAULT_NO_RUST=1`)**: 환경변수 1개로 Rust 경로를 즉시 우회해 순수 Python 정본으로 100% 폴백 |

### 1.2. Rust 4-크레이트 워크스페이스(`912-002.rs/`) 구조
1. **`crates/vault-core`**: `VAULT_ROOT` 앵커 탐색, `file_id`·영구 폴더 `file_id`(`folder_id::{dir_by_id, rel_by_id, name_by_id}`) 해석, SHA-256/BOM/EOL 검사, YAML 프론트매터 분리기.
2. **`crates/vault-audit`**: Rayon 멀티코어 감사 엔진 — `graph_scan`, `raw_guard_fp`, `yaml_check`, `agents_map`, `rename_vault`(GUARDIAN 원자적 임시파일 교체), `home_stats`, `registry_scan`, `fast_grep`, 그리고 PyO3 직렬화 병목을 제거한 **Coarse-FFI** `audit_ruskill_compliance_complete`.
3. **`crates/vault-cli`**: 단일 네이티브 바이너리(`vault-rs`)로 10개 초고속 CLI 심(`tsha`, `tid`, `tlinks`, `tskeleton`, `tslice`, `tdiff`, `tagents`, `truskill`, `tfastgrep`, `trbench`) 직접 구동.
4. **`crates/vault-accel`**: PyO3 Python 3.12 네이티브 확장 모듈(`py.allow_threads` GIL 해제)로 핵심 Python 유지보수 루프를 투명하게 가속.

### 1.3. Go `vault-hub` (`127.0.0.1:17940`) 제어 평면 엔드포인트
- `GET /health`: 허브 상태, 업타임, Go 힙(MB), 고루틴 수, 캐시 갱신 경과 시간.
- `GET /id?q=<query>`: `file_id`, 대소문자 무관 스템, `[[wikilink]]`, 부분 문자열 서브밀리초(`<2ms`) 조회.
- `GET /agents-map` · `GET /home-stats`: 캐시된 `vault-rs` JSON 스냅샷 반환(`?fresh=1` 실시간 강제 갱신).
- `GET /grep?q=...` · `GET /ruskill?limit=50`: 동시성 제한(Bounded Concurrency) + 타임아웃 보호 실행.
- `GET /daemons`: 볼트 관련 상주 프로세스(`pythonw`, `vault-hub`, `node`)의 실시간 메모리 감사(`>250MB` 시 `high_ram_alert`).
- `POST /refresh`: 중복 병합(Coalesced) 비동기 캐시 재빌드(`202 Accepted`).

### 1.4. 통합 빌드 & 12-Test Adversarial Shadow Diff Oracle
- **통합 빌드 (`tpoly build-all --prune-debug`)**: `cargo fmt --check` → `cargo clippy --all-targets -- -D warnings` → `cargo test` → `cargo build --release --target-dir %TEMP%\vault-rs-target` → `go test ./...` → `go build` → 릴리스 바이너리 원자적 배포 후 디버그 아티팩트(`~2.5GB`) 자동 정리.
- **12-Test Adversarial Shadow Diff Oracle**: Rust 출력과 순수 Python 참조 구현의 결과를 한글 NFC/NFD, 경계 경로, 특수 기호, 비-UTF8 파일까지 1:1 바이트 단위로 대조(`exact_match=True`)해야만 릴리스 승인을 허가합니다.

---

## 2. 영구 폴더 `file_id` 해석 · OSK 커널 · Workpaper 9-Kind & Lean-Math `.canvas`

### 2.1. 영구 폴더 `file_id` 해석 (`folder-resolver.py` — `100%` O(1) 무하드코딩)
볼트가 성장하면서 폴더 번호나 이름을 리팩터링할 때 스크립트 속 경로 리터럴(`"100.Atlas/110.Science/..."`)이 깨지는 고질적 문제를 근본 해결합니다.
- **단일 정본 매핑**: `912-008.json/,.json.folder-file-id-map.json`이 볼트 내 모든 폴더 노트의 10자리 불변 `file_id` ↔ 상대 경로를 보관합니다.
- **4언어 + 플러그인 공용 해석 API**:
  - Python: `915.code-harness/,.code-harness.folder-resolver.py` (`dir_by_id` / `path_by_id` / `rel_dir_by_id` / `folder_name_by_id`, 핫패스 캐시 `~1.6µs/call` + 실시간 리네임 자가 치유)
  - Rust: `vault_core::folder_id::{dir_by_id, rel_by_id, name_by_id}`
  - Go: `go.vault-hub.folder-id.go` (`DirByID`, `RelByID`, `NameByID`)
  - Node ESM & Obsidian Plugins: `,.mjs.core.folder-id.mjs` (`dirById`, `relById`, `nameById`) 및 `resolveFolderById(fid, fallback, app)` (라이브 `metadataCache` 자가 치유 포함)
- **자동 감사 (`file-id-path-enforcer.py`)**: 전 언어 코드베이스에서 라이브 폴더 리터럴 하드코딩을 탐지하고 `file_id` 해석 호출로 일괄 마이그레이션합니다.

### 2.2. OSK (Obsidian Space Kernel) 통합 계층
OSK는 볼트의 운영체제 커널 역할을 수행하는 4대 축의 총합입니다:
1. **Control Plane (`control-tower.py` *(설계 참조)* + `vault-hub :17940`)**: 4언어 폴리글롯 디스패치, 프로세스 헬스·RAM 감시, `file_id` 인메모리 서빙.
2. **Runtime Protection Plane (`blunder-guard.py` 13-Rail + `safety-governor.py` + `sentinel.py` + `virtual-fs.py`)**: 네이티브 `PreToolUse`/`PostToolUse` 훅, 무단 삭제 물리 차단, 실수/스킬 이중 기록 감시, 경로 이탈 자동 리다이렉트.
3. **Storage & Surface Plane (`raw-guard.py` + `folder-resolver.py` + `registry-lock.py`)**: 표면 뷰 ↔ `941.raw` 본문 분리, 공유 락 기반 원자적 쓰기(`tmp -> os.replace`).
4. **Verification Plane (`tcheck` 10-Layer + `Shadow Diff Oracle` + `outcome-verifier.py`)**: 승격 전 10중 정적·동적·퍼징 게이트와 5-Point 완료 증명(`path + SHA12 + EXIT=0 + encoding/heading + live check`).

#### 2.2.1. 스페짱(Spe-chan) 로컬 AI OSK 4-Step 실측 벤치마크 & 1초 롤백 스위치
로컬 하이브리드 검색(Harrier-OSS-v1-0.6B + LanceDB + SQLite BM25)과 규범 무결성 검증을 Windows NTFS 대규모 볼트에서 스트레스 테스트한 실측치입니다. 각 단계는 환경변수 1개로 즉시 이전 동작으로 되돌립니다.

| OSK 단계 | 최적화 메커니즘 | 실측 결과 (Windows NTFS) | 1초 롤백 |
|:---:|:---|:---|:---|
| **Step 1** | NTFS SQLite WAL 동시성 잠금 최적화 | 동시 읽기 `14,034`회, 오류 `0`건 | 기본 SQLite WAL |
| **Step 2** | 외부 `%LOCALAPPDATA%` SQLite BM25 사이드카 | 콜드 쿼리 `1.11~3.52 ms` (약 `25×` 가속), 1파일 증분 갱신 `8.39 ms` | `VAULT_NO_LEXICAL_SQLITE=1` |
| **Step 3** | OSK Fusion + Harrier 실측 코사인 하한 `0.624` | `Hit@1` `20→22/30`, `MRR` `0.7242→0.7589`, 음성대조 기권 `10/10` | `VAULT_NO_OSK_FUSION=1` |
| **Step 4** | SHA-256 규범 노후화 추적기 (`recheck-tracker`) | 규범 연결 `1,434`개 엣지 추적, 오탐 `0`건 | `VAULT_NO_STALENESS_LINT=1` |
| **v3 Turbo** | **Turbo Hybrid (`bm25s` mmap + SciPy CSR Hub-Damped PPR + 3-Way RRF `k=30`)** | 어휘·시맨틱·그래프 3중 융합 + mtime 캐시 (허브 편향 감쇠) | `VAULT_NO_TURBO_HYBRID=1` |

### 2.3. `200.Docket/220.Work/222.Drafts` 9-Kind 모듈라이저 (`workpaper.modularizer.py` *(설계 참조)*)
`200.Docket/220.Work/` 3단계 파이프라인(`221.Mats → 222.Drafts → 223.Deliverables` — **3종 모두 `RAW_EXEMPT`**) 중 **`222.Drafts/`**는 실시간 표면 작업을 허용하는 작업장입니다. 파일이 급증해도 혼란이 생기지 않도록 다음 **9대 역할 버킷(`workpaper-kind`)**과 버전 규격을 자동 표준화합니다:

| 버킷 코드 | 역할 분류 | 자동 규칙 및 보호 장치 |
|:---|:---|:---|
| `wp-hub` | 프로젝트·주제 총괄 허브 노트 | 최상단 고정, 하위 모듈 인덱스 연결 |
| `wp-canvas` | 개념도·아키텍처·수식 `.canvas` 맵 | 자연 숫자 정렬(`00→01→ALL`) 및 스마트 표시명 단축 |
| `wp-mnemonic` | 기억술·암기·복습 연결 노트 | FSRS/RPG 복습 메타데이터 연동 |
| `wp-final` | 출고 직전 최종 후보본 | 검증 후 `223.Deliverables/` 및 `400.Archive/480.Publish/` 단일 정본 승격 대상 |
| `wp-hw` | 실습·분석·실행 작업 시트 | `_VerNN` 2자리 제로패딩 버전 표준화 |
| `wp-ref` | 참고 자료·추출 요약·명세서 | 원본 Read-Only 참조 연결 |
| `wp-symbol` | 원자 기호·용어·정의 시트 | Lean-Math 수식 분해기 심볼 환경(`01.atoms/*.md`) 연계 |
| `wp-asset` | 첨부 PDF·주석 사이드카·다이어그램 | `.pdf` + `.pdf.annot.json` + `_merged.pdf` 원자적 무손실 보호 |
| `wp-archive` | 구버전 격리 보관소 (`99.archive/`) | 무삭제 격리 보관 + 홈 KPI 및 최근 수정 스트림 노이즈 자동 제외 |

### 2.4. Lean-Math 원자 `.canvas` 분해기 (`canvas.lean-math-decomposer.py` *(설계 참조)*)
복잡한 수학·공학 수식을 통째로 암기·설명하는 대신, **Lean 4 / Mathlib4 타입 심볼 환경**에서 영감을 받아 수식을 더 이상 쪼갤 수 없는 원자 기호·연산자 노드로 자동 분해하고 옵시디언 `.canvas` 연결 완결성을 기계 감사하는 4-엔진 파이프라인입니다:
1. **Engine 1 (`pylatexenc` `LatexWalker`)**: 무오류 LaTeX SLT(Symbol Layout Tree) 추출.
2. **Engine 2 (`latex2mathml` + `defusedxml`)**: W3C Presentation MathML XML AST(`<mi>`, `<mo>`, `<msub>`, `<mfrac>`, `<msqrt>` 등) 구조화.
3. **Engine 3 (`Speech-Rule-Engine` 선택 연동)**: W3C Semantic Tree(`<stree>`) 기반 의미적 함수 적용·암묵적 곱셈·깊이(`depth:N`) 판별.
4. **Engine 4 (`SymPy` OPT + Typed Symbol Environment)**: 대수식 심볼릭 OPT 교차 검증 및 원자 기호 시트 대조를 통해 `UNDECLARED_ATOM`(미선언 기호), `UNWIRED_ATOM`(미연결 엣지), `UNDER_DECOMPOSED_FORMULA`(과소 분해 수식) 결함을 12-Gate로 기계적 검출.

---

## 3. Zero-Lag 하드포크 옵시디언 플러그인 생태계 (`.obsidian/plugins/`)

### 3.1. 3-Tier 플러그인 포크 격리 정책 (`R-PLUGIN-FORK-01`)
커뮤니티 플러그인을 직접 개조한 상태에서 옵시디언의 `Update All` 버튼을 누르면 커스텀 패치가 통째로 덮어씌워지는 치명적 사고가 발생합니다. 이를 원천 차단하기 위해 모든 플러그인을 3개 계층으로 물리 격리합니다:

| 계층 | 정책 및 소유권 | 대표 플러그인 | 업데이트·보호 전략 |
|:---|:---|:---|:---|
| **Tier A — 순수 자체 제작** | 신규 독자 ID 부여 (업스트림 충돌 `0%`) | `vault-site-hub`, `safe-startup-mediator`, `llm-wiki-chat`, `memory-palace-3d`, `media-studio`, `rpg-spaced-repetition`, `vault-upstream-patches` | 전 코드·테스트 자체 관리 + 모바일 분리 빌드 연동 |
| **Tier B — 독립 로컬 하드포크** | 업스트림 플러그인을 완전히 독립된 새 ID로 승격 포크 | `vault-file-tree` (v2/v3), `vault-chronology`, `vault-freedraw-pdf` | `community-plugins.json`을 독립 ID로 전환하여 `Update All` 덮어쓰기 물리 차단 |
| **Tier C — 순수 업스트림** | 원본 코드 무수정 유지 | `folder-notes`, `dataview`, `obsidian-tasks-plugin`, `obsidian-excalidraw-plugin` 등 | `vault-upstream-patches` 센티널 감시 + `plugin.perf-compositor-guard.css` 외부 CSS 가드 + 스냅샷 잠금 |

### 3.2. 핵심 플러그인별 아키텍처 명세

#### ① `vault-site-hub` — `500.Hub/` Warm Obsidian Bento & 무료 Google DeepMind WeatherNext 3 위젯
- **5종 플랫 포털 렌더링**: `500.Hub/{home,today,projects,spaces,knowledge}.md`의 `site-hub` 코드 블록을 7-Section Bento 대시보드(`Navbar → Hero → 6-KPI → WeatherNext 3 115px Strip → Command Bento → 6-Domain Cards → Recent Stream`)로 렌더링합니다 (`500.Hub`/`500.hub` 대소문자 무관 인식 및 `v3.1.0` 도메인 경로 호환).
- **무료 WeatherNext 3 슬림 날씨 스트립 (API 키 `0개` · CORS 안전 `obsidian.requestUrl`)**:
  - **3단계 자동 폴백 체인**: `ensemble-api.open-meteo.com` **`google_weathernext3_ensemble_mean` (`WN3`)** → **`google_weathernext2_ensemble_mean` (`WN2`)** → **`api.open-meteo.com/v1/forecast` (`OM`)**.
  - **대기질 & 도시 스왑**: `air-quality-api.open-meteo.com`(`PM2.5`/`PM10` 4등급 AQI 배지) + `geocoding-api.open-meteo.com`(다국어 도시 검색) + 국제 도시 가로 스왑 덱(`Seoul`, `Tokyo`, `New York`, `London`, `Paris`, `Sydney` 등 최대 6개 핀 고정) + `utc_offset_seconds` 기반 정확한 현지 시각 슬라이싱.
  - **`0ms` SWR 디스크 캐시**: `data.json` 20분 TTL LRU 캐시(최대 14개 도시)로 포털 진입 즉시 `0ms` 페인트 후 백그라운드 부분 갱신(`.vsh-weather-body`).
  - 스타터 패키지는 [`packages/homepage-hub/`](../packages/homepage-hub/README.md)에 즉시 재사용 가능한 형태로 패키징되어 있습니다.
- **5대 Zero-Lag UI 불변 규칙**:
  - `R-UI-01`: 모든 인터랙티브 버튼에 명시적 `appearance`/`box-shadow`/`background` 리셋 강제.
  - `R-UI-04`: 데스크톱·모바일 전역 `backdrop-filter` `0건` 및 `transition: all` `0건` (유니코드 이모지 대신 Lucide SVG 전용).
  - `R-VSH-SCROLL-01`: Obsidian 프리뷰 형제 요소에 `display: none !important` 금지(음수 `offsetTop` → `scrollTop=0` 스냅 유발) — 플로우 보존 `0px` collapse + `ResizeObserver` 사용.
  - `R-VSH-STARTUP-01`: 이미 마운트된 `.vsh-root`에 불필요한 강제 `rerender(true)` 금지.
  - `R-VSH-BLANK-GUARD-01` (`v3.0+` / `v3.1.0`): 포털 CSS 가시성 규칙을 `:has(.vsh-portal-block .vsh-root)`로 범위 한정하고 렌더링을 `try/catch` 폴백으로 감싸 일반 노트나 오류 시에도 빈 화면이 발생하지 않도록 물리 차단.

#### ② `vault-file-tree` v2 & 모바일 34KB 전용 분리 아키텍처 (`R-MOBILE-PLUGIN-OVERLAY-01`)
- **데스크톱 엔진 (`vault-file-tree`)**: $O(\text{Folders})$ 바텀업 집계(`<0.4ms`), rAF vsync 병합, PMEST v2 4계층 중복 패싯 표시 생략, `220.Work/222.Drafts` 9-Kind 버킷 분류(`wp-hub`~`wp-archive`), 시맨틱 보존 시각폭 가드(`<=29.5` ASCII 등가폭, 오버플로우 `0.00%`), 자연 숫자 정렬(`00→01→ALL`), `941.raw` 스마트 미러 드래그 통합.
- **Android WebView 모바일 네이티브 34KB 분리 (`916.tools/mobile-plugins/`)**:
  - 데스크톱 풀 번들(`~950KB`)을 모바일 WebView에 그대로 동기화하면 기동 지연과 메모리 스파이크가 발생합니다.
  - **`R-MOBILE-PLUGIN-OVERLAY-01`** 규정에 따라 `916.tools/mobile-plugins/vault-file-tree/main.js`는 **Node/Electron/Buffer 의존성 `0건`의 순수 경량 `~34KB` 모바일 네이티브 빌드**로 영구 분리 보존하며, 자동 회귀 테스트 게이트(`mobile-plugins.build-and-test.mjs`)가 데스크톱 번들의 오덮어쓰기를 원천 차단합니다.

#### ③ `safe-startup-mediator` — 4계층 Zero-Lag 컴포지터 방화벽 & Ghost Bridge (`:27129`)
- **4계층 무렉(Zero-Lag) 격리 구조**:
  1. **Startup & Event Throttler**: 대형 볼트 기동·인덱싱 중 비필수 리렌더 폭주를 제어하되 구조 이벤트(`file-created`/`folder-created`/`renamed`)는 절대 드롭하지 않고 `unload` 시 100% 플러시(`R-SSM-NO-DROP-01`).
  2. **4ms Frame Budget Governor**: 프레임당 작업 예산을 `4.0ms` 청크로 분할 스케줄링하여 대형 마크다운 표·아웃링크 패인 스크롤 시 60fps 유지.
  3. **Compositor CSS Firewall**: `backdrop-filter`, 과도한 `box-shadow`, `transition: all`에 의한 GPU 레이어 폭증을 전역 억제.
  4. **Ghost Bridge (`127.0.0.1:27129`)**: 포커스 탈취(`SetForegroundWindow`)나 마우스 간섭(`user_mouse_touched=False`) 없이 플러그인 무중단 리로드(`reload-plugin`), `data.json` 안전 편집 전 일시 비활성화(`R-DATA-RACE-01`), DOM 상태 감사(`dom-audit`: `missing=[]`, `modals=[]`, `notices=[]`)를 수행하는 로컬 검증 브릿지.

#### ④ 기타 핵심 전문 플러그인 6종
| 플러그인 ID | 계층 | 핵심 엔지니어링 기능 |
|:---|:---:|:---|
| **`llm-wiki-chat`** | Tier A | `127.0.0.1:18793` Read-Only 커널 감옥(`sys.addaudithook`) 연동 로컬 3-Model CoT + Harrier 1024d + Jina Reranker 각주 위키 챗봇 |
| **`vault-chronology`** | Tier B | 2축 볼트 캘린더 + 루틴·마감 자동 검증 + 우측 사이드바 단일 통합 가드 |
| **`vault-freedraw-pdf`** | Tier B | 60fps PDF 잉크 필기, `±8` 페이지 버퍼, 7-Layer `_merged.pdf` 락, 3-Way 외부 디스크 병합, `941.raw` 보호 |
| **`memory-palace-3d`** | Tier A | `.glb` 3D 건축 공간 안에 기억술 오브젝트와 표면 텍스트 각인을 배치하는 네이티브 3D 지식의 궁전 |
| **`media-studio`** | Tier A | RSS 기반 비디오·HLS VOD 통합 플레이어, Live Preview 인라인 시크, `#t=시작,끝` 구간반복, 타임스탬프·스크린샷 노트 삽입 |
| **`rpg-spaced-repetition`** | Tier A | PMEST v2 노트 타입 연동 FSRS 간격 반복, 로컬 AI 답변/난이도 자동 채점, 3D 기억의 궁전 연동 |
| **`vault-control-center`** *(v3.1.0 Architecture Blueprint / Local App)* | Tier A | **Vault Mission Control v6.0**(`127.0.0.1:17945` · `X-VMC-Token` CSRF · `POST /api/action/cancel` · 제로-렉 CSS 호버 스포트라이트) · 14-Theme 1.0x Obsidian Native 2D Flowboard · `14-Theme ↔ 18-Utrskill` 바인딩 옵시디언 내장 관제 표면 |
