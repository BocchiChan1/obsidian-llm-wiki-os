# 08. Obsidian LLM-Wiki OS `v3.0.0` 아키텍처 · 보안 게이트(`gscan`) · Turbo Hybrid & Mission Control 가이드

> **언어 / Language**: **한국어 (`08-v3-architecture-and-security-gate-guide.ko.md`, 현재)** · **[English (`08-v3-architecture-and-security-gate-guide.md`)](08-v3-architecture-and-security-gate-guide.md)**
>
> 본 문서는 **Obsidian LLM-Wiki OS `v3.0.0`**의 5대 핵심 도약 — **`v2.0.x → v3.0.0` 보편 폴더 분류 체계 개편**, **`gscan` 5-Layer 오픈소스 Git Pre-Push 보안 게이트**, **Turbo Hybrid 검색 아키텍처(`bm25s` + Hub-Damped PPR + 3-Way RRF)**, **Unified Domain Supervisor Fleet & Native Desktop Mission Control(`:17945`) 블루프린트**, 그리고 **`repatch_existing_vault.py --mode upgrade` 기반 무손실 업그레이드 체크리스트**를 정리한 심층 가이드입니다.

---

## 1. `v2.0.x → v3.0.0` 보편 폴더 분류 체계 전면 개편

`v3.0.0`은 기존 `v2.0.x`의 소문자 최상위 분류를 단일 책임 원칙(Single Responsibility)이 더욱 선명한 도메인 구조로 승격했습니다. 동시에 [`scripts/repatch_existing_vault.py`](../scripts/repatch_existing_vault.py)와 `vault-profile.json`이 구버전 `v2.0.x` 폴더와 신버전 `v3.0.0` 폴더를 모두 인식하므로 기존 볼트 업그레이드 시 **100% 역호환**을 보장합니다.

### 1.1. `v2.0.x → v3.0.0` 최상위 도메인 완전 매핑표

| 대역 | 구버전 `v2.0.x` 경로 | `v3.0.0` 정규 경로 | 핵심 구조 개선 내용 |
|:---:|:---|:---|:---|
| **`000`** | `000.inbox/` | **`000.Inbox/`** | 상주 파일 `0개`·Flat 임시 수집 버퍼 (`000.Inbox/AGENTS.md`). 유입 즉시 `941.raw/` 또는 `400.Archive/410.Library/411.Crawls/`로 직통 분류. |
| **`100`** | `100.vault/` (`110.science` ~ `160.calendar`) | **`100.Atlas/`** (`110.Science`, `120.Humanities`, `130.Protoscience`, `140.Unproven`, `150.Practice`) | **Pure Academic Worthiness Gate** 도입 (`110.Science` + `120.Humanities`는 검증 가능한 순수 학술·이론 전용; 실무·커리어·생활·동료 지식은 `150.Practice/`로 분리; `140.Unproven/`을 `141.Pseudo` + `142.Myths` 2대 격리 구역으로 단순화; `160.calendar`는 `200.Docket/230.Timeline/`으로 통합). |
| **`200`** | `200.plan/` (`220.tasks/221.workpaper`) | **`200.Docket/`** (`210.Routine`, **`220.Work`**, `230.Timeline`) | `220.Work/` 하위에 **3-Stage 작업 파이프라인** 구축: **`221.Mats`**(불변 원재료) → **`222.Drafts`**(진행 초안·실시간 작업지, `941.raw` 표면 예외, 9-Kind 모듈라이저) → **`223.Deliverables`**(완료 확정본). `210.Routine/{211.Rest,212.Upkeep,213.Health}` 및 `230.Timeline/` 정렬. |
| **`300`** | `300.areas/` (`310.projects`, `320.domains`) | **`300.Field/`** (`310.Focus`, `320.Lounge`) | 장기 집중 작업 영역(`310.Focus/{311.Projects,312.Writing,313.Creative}`)과 큐레이션 관심·실천 영역(`320.Lounge/{321.Media,322.Culture,323.Hobbies,324.Practice}`)을 명확히 분리. 운영 트러블슈팅은 `921-200.taskill/`에 격리. |
| **`400`** | `400.resource/` (`410.documents`, `420.source`, `430.assets`, `480.outbox`, `490.log`) | **`400.Archive/`** (`410.Library`, `420.Visuals`, `470.Finals`, **`480.Publish`**, `490.logs`) | Copy-Only 원본 라이브러리(`410.Library/{411.Crawls,412.Records,413.Certificates}`; `411.Crawls` 표면 예외), 시각 자산(`420.Visuals/{421.Captures,422.Ui-assets,423.Gallery}`), 제출 완료 아카이브(`470.Finals/471.Submissions`), 대외 출고·공개 배포(`480.Publish/{481.Deliverables,482.Github}`; `482.Github` 표면 예외), 통합 로그(`490.logs/`) 체계화. |
| **`500`** | `500.hub/` | **`500.Hub/`** | 플랫 5포털 Warm Obsidian Bento 허브(`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md`, `AGENTS.md`). **빈 화면 방지 가드(`R-VSH-BLANK-GUARD-01`)** 및 `500.Hub`/`500.hub` 대소문자 무관 매칭 적용. |
| **`900`** | `900.maintenance/` (`921-700.ruskill`, `921-800.wfskill`) | **`900.maintenance/`** (`+ 916.tools/`, **`921-400.wfskill`**, **`921-500.utrskill`**, **`921-800.ruskill`**, `921-900.logs`) | 플러그인·관제 UI 워크스페이스 `916.tools/` 신설 및 `921.skill/`을 8계층 단일 스킬 트리로 개편(**`921-500.utrskill` 최상위 우산 컨트롤 플레인** + **`921-800.ruskill` 15편 분자 헌법**). 커널 하위(`910.codey`~`940.llm-wiki`)는 OS 간 업그레이드 호환성을 위해 디스크 소문자 유지. |

### 1.2. `921-500.utrskill` 우산 컨트롤 플레인 & 거버넌스 권위 위계

여러 하위 스킬에 중복되던 작업 전 사전 체크리스트, 도구 라우팅 경계, 보안 게이트 및 도메인 감독 정책을 **`921-500.utrskill/`** 최상위 우산 컨트롤 플레인으로 승격해 단일 지점에서 일괄 통제합니다:

```mermaid
flowchart TD
    R["1계층: 921-800.ruskill<br/>15편 분자 헌법 (최고 규범 SSOT)"]
    U["2계층: 921-500.utrskill<br/>우산 컨트롤 플레인 (사전 체크리스트 &amp; 도메인 교차 정책)"]
    G["3계층: 루트 및 L1 헌법<br/>AGENTS.md · CLAUDE.md · GEMINI.md · 도메인별 AGENTS.md"]
    S["4계층: 하위 실행 스킬 및 베이킹<br/>921-000.cskill · 921-100.txskill · 921-200.taskill<br/>921-300.corskill (블런더) · 921-400.wfskill · 922.baking"]

    R --> U --> G --> S
```

### 1.3. 부모 주도 YAML `child_numbering` & PascalCase 부모 / 소문자 리프 규율 (`R-FOLDER-PARENT-NUM-03`)

`v3.0.0`은 하위 폴더 넘버링과 대소문자 규칙을 부모 폴더 노트의 YAML 프론트매터에 명시하여 자동화 스크립트의 추측을 제거합니다:

- **PascalCase 부모 / 소문자 리프(Lowercase-Leaf) 정책**:
  - **상위 카테고리 폴더**(`000.Inbox`, `100.Atlas`, `110.Science`, `111.Natural-science`, `200.Docket`, `220.Work`, `221.Mats`, `300.Field`, `310.Focus`, `400.Archive`, `480.Publish`, `500.Hub`)는 **PascalCase**를 사용합니다.
  - **번호 말단 리프**(`111-001.astro` ~ `114-019.socwk`, `151-001.engineering` ~ `151-004.research`), **`logs` 폴더**(`490.logs`, `919.logs`, `921-900.logs`, `939.logs`, `949.logs`), 그리고 **커널 기본 축**(`900.maintenance`, `910.codey`, `920.prompt`, `930.agent`, `940.llm-wiki`)은 대소문자를 구분하는 Linux/macOS 환경의 무중단 업그레이드를 위해 **소문자 고정**을 유지합니다.
- **YAML `child_numbering` 속성**:
  - 대분류 부모 폴더는 `child_numbering: "000+100"` 또는 `"100+100"`을 선언해 100/10단위 구조 분기를 정의합니다.
  - 말단 리프 컨테이너는 `child_numbering: "001"`을 선언해 3자리 제로패딩 순차 리프(`{parent}-{seq}.{slug}`, 예: `112-001.cs`) 규칙을 단일 진실 공급원(SSOT)으로 고정합니다.

---

## 2. `gscan` — 5-Layer 오픈소스 Git Pre-Push 보안 게이트

개인 옵시디언 볼트와 공개 오픈소스 저장소를 같은 워크스테이션에서 함께 운영할 때 가장 치명적인 사고는 ① 개인 볼트 자체를 외부 원격 저장소로 푸시하거나 시크릿·개인정보가 유출되는 것, ② GitHub `noreply` 주소 대신 개인 소비자 이메일이 커밋 이력에 남는 것입니다.

`v3.0.0`은 저장소 바깥(`%USERPROFILE%/.config/git/` 또는 `~/.config/git/`)에 개인 차단 규칙을 분리 보관하는 범용 **5-Layer Git 보안 게이트**(`900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py`, 단축 심 **`gscan`**)를 기본 탑재했습니다.

```mermaid
flowchart LR
    PUSH["git push / git commit / gscan ."]
    G1["Gate 1: Private Vault 킬스위치<br/>동적 볼트 앵커 탐색<br/>(개인 볼트 외부 원격 푸시 원천 차단)"]
    G2["Gate 2: Noreply 신원 잠금<br/>git config + 전체 커밋 검사<br/>(*@users.noreply.github.com 전용)"]
    G3["Gate 3: Gitleaks v8<br/>시크릿 + 외부 gitleaks.personal.toml<br/>(--redact --no-banner)"]
    G4["Gate 4: TruffleHog v3<br/>Git 이력 및 파일시스템<br/>심층 시크릿 스캔 (--fail)"]
    G5["Gate 5: 저장소 공개 릴리즈 감사<br/>scripts/audit_public_release.py<br/>--strict-layer5 자동 연쇄 실행"]
    PASS["PASS (exit 0) — 푸시 허용"]
    BLOCK["BLOCK (exit 1) — 푸시 차단<br/>+ 복구 가이드 출력"]

    PUSH --> G1 --> G2 --> G3 --> G4 --> G5 --> PASS
    G1 -.->|위반| BLOCK
    G2 -.->|위반| BLOCK
    G3 -.->|유출| BLOCK
    G4 -.->|시크릿| BLOCK
    G5 -.->|감사 실패| BLOCK
```

### 2.1. 5대 물리 차단 계층 + Rail 9 AI 우회 방지

| 게이트 / 통제 계층 | 검증 메커니즘 | 물리 차단 대상 |
|:---|:---|:---|
| **Gate 1 — Private Vault 킬스위치** | 동적 볼트 루트 앵커 탐색 (사용자명 하드코딩 `0건`) | 개인 볼트 내부에서 외부 네트워크 원격(`https://`, `ssh://`, `git@`, `github.com` 등)으로 푸시하는 행위를 무조건 차단 (격리된 TEMP 로컬 테스트 원격만 예외 허용). |
| **Gate 2 — `noreply` 신원 잠금** | `_load_identity_policy()` + `_validate_identity_pair()` | 유효 `git config`, `GIT_AUTHOR_*`/`GIT_COMMITTER_*` 환경변수 및 **발송 대상 전체 커밋**에 `^(?:[0-9]+\+)?[A-Za-z0-9_-]+@users\.noreply\.github\.com$` 패턴 강제. 개인 소비자 이메일 도메인 및 `~/.config/git/identity-policy.json`의 금지 실명 차단. |
| **Gate 3 — Gitleaks v8** | `gitleaks git/dir --config ~/.config/git/gitleaks.personal.toml --redact` | API 키, 토큰, PEM 개인키 및 저장소 외부에 분리 보관된 개인 PII 패턴 탐지·차단. |
| **Gate 4 — TruffleHog v3** | `trufflehog git/filesystem --json --fail --no-verification` | 발송 커밋 범위 또는 전체 Git 이력/작업 트리의 심층 시크릿 스캔. |
| **Gate 5 — 공개 릴리즈 감사 자동 연쇄** | `scripts/audit_public_release.py --strict-layer5` | 대상 저장소에 `scripts/audit_public_release.py`가 존재하면 Layer 1·1B·1C·2·3·4 및 엄격 Layer 5(`CREATE_NO_WINDOW`)까지 자동 연쇄 검증. |
| **Rail 9 — AI 우회 방지 (`blunder-guard.py`)** | 네이티브 `PreToolUse` 훅 (`.agents/hooks.json`) | AI 에이전트가 `git commit/push --no-verify`, `-c core.hooksPath=...`, 훅 무력화, 개인 이메일 `git config` 덮어쓰기를 시도하면 실행 직전 물리 차단. |

### 2.2. 초기 설정 및 일상 `gscan` 검증 명령

개인 차단 목록(`~/.config/git/identity-policy.json`, `~/.config/git/gitleaks.personal.toml`)을 저장소 외부에 배치하고 GitHub `noreply` 신원을 설정한 뒤 배포 전 `gscan`을 실행합니다:

```powershell
# 1) 공개 저장소용 안전한 GitHub noreply 신원 설정 (예시 가상 핸들)
git config --local user.name "YourHandle"
git config --local user.email "123456+YourHandle@users.noreply.github.com"

# 2) 전역 보안 게이트 헬스 점검 (Gitleaks, TruffleHog, 훅, noreply 신원)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py status

# 3) 현재 저장소 전수 수동 감사 (Git 이력 + 작업 트리 + audit_public_release.py)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan .

# 4) TruffleHog 파일시스템 심층 스캔 포함
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan . --deep
```

*(macOS/Linux에서는 `python3 -B -X utf8`를 사용하거나 설치된 단축 명령 `gscan status` / `gscan .`을 실행합니다.)*

---

## 3. Turbo Hybrid 검색 아키텍처 (`bm25s` + Hub-Damped PPR + 3-Way RRF)

대규모 지식 볼트에서 순수 벡터 검색은 고유 약어·심볼 정확 매칭을 놓치기 쉽고, 일반 페이지랭크(PageRank)는 아웃링크가 수백 개인 목차(MOC)·허브 노트에 점수가 쏠려 정작 핵심 원자 노트가 밀리는 문제가 발생합니다.

`v3.0.0`은 세 가지 이질적 신호를 초고속으로 융합하면서 **환경변수 1개로 1초 만에 즉시 롤백**할 수 있는 **Turbo Hybrid 검색 아키텍처**를 정립했습니다:

```mermaid
flowchart LR
    Q["사용자 / 에이전트 질의"]
    T1["트랙 A: bm25s (mmap)<br/>고속 정밀 어휘·약어 BM25<br/>+ mtime 변경 무효화 캐시"]
    T2["트랙 B: 고밀도 시맨틱 벡터<br/>Harrier-OSS-v1-0.6B (1024d ONNX)<br/>+ LanceDB 코사인 하한"]
    T3["트랙 C: 위키 그래프 구조<br/>SciPy CSR Hub-Damped PPR<br/>(초고차수 허브 편향 감쇠)"]
    RRF["3-Way Reciprocal Rank Fusion<br/>score(d) = sum 1 / (k + rank_i(d)), k = 30"]
    RR["교차 인코더 정밀 재순위화<br/>Jina-Reranker-v3.5"]
    OUT["근거 각주 상위 Top-K 문맥<br/>(클라우드 토큰 $0)"]

    Q --> T1 --> RRF
    Q --> T2 --> RRF
    Q --> T3 --> RRF
    RRF --> RR --> OUT
```

### 3.1. 핵심 구성 요소 및 안전 롤백

1. **`bm25s` 메모리 맵(`mmap`) 어휘 인덱스**: 볼트 외부 캐시에 희소 BM25 인덱스를 메모리 매핑해 콜드 스타트 지연을 제거하고, 파일 `mtime`/크기 지문으로 결정론적 캐시 무효화를 수행합니다.
2. **SciPy CSR Hub-Damped Personalized PageRank (PPR)**: 볼트의 `[[위키링크]]` 및 `ids_outlink` 엣지를 압축 희소 행렬(CSR)로 구성하고, 어휘·시맨틱 상위 시드에서 개인화 페이지랭크를 전개합니다. 이때 초고차수 허브(폴더 맵·총람 인덱스)에 차수 감쇠(Hub Damping)를 적용해 실제 근거가 담긴 말단 원자 노트가 상위에 올라오도록 보장합니다.
3. **3-Way Reciprocal Rank Fusion (`RRF`, `k = 30`)**: 어휘(`bm25s`), 시맨틱(`Harrier-OSS-v1-0.6B` / `LanceDB`), 그래프(`Hub-Damped PPR`) 순위를 스케일 독립적인 역순위 합산(`k=30`)으로 결합한 뒤 선택적 `Jina-Reranker-v3.5` 교차 리랭킹을 적용합니다.
4. **1초 즉시 롤백 스위치**:
   - `VAULT_NO_TURBO_HYBRID=1` — `v3.0.0` Turbo Hybrid(`bm25s` + Hub-Damped PPR + 3-Way RRF)를 즉시 우회해 기존 OSK 검색 경로로 폴백합니다.
   - 기존 `VAULT_NO_LEXICAL_SQLITE=1`, `VAULT_NO_OSK_FUSION=1`, `VAULT_NO_STALENESS_LINT=1`, `VAULT_NO_RUST=1`과 독립 조합 가능합니다.

---

## 4. Unified Domain Supervisor Fleet & Native Desktop Mission Control (`:17945`)

로컬 AI 데몬, 벡터 증분 동기화, 멀티 CLI 세션, 옵시디언 플러그인이 함께 동작할 때 상태가 여러 터미널에 흩어지면 장애 감지가 늦어집니다. `v3.0.0`은 외부 네트워크 노출 `0%`의 루프백 통합 관제 아키텍처를 정의합니다:

```mermaid
flowchart TD
    subgraph FLEET["Unified Domain Supervisor Fleet (tfleet / tmaster)"]
        F1["지식·위키 슈퍼바이저<br/>(941.raw · 942.wiki · Turbo Hybrid)"]
        F2["코드·보안 게이트 슈퍼바이저<br/>(911.test · tcheck · gscan)"]
        F3["동기화·백업 슈퍼바이저<br/>(Git 싱글톤 · preop-backup · 490.logs)"]
        F4["멀티 CLI·허브 슈퍼바이저<br/>(vault-hub :17940 · RAM 감시)"]
    end

    MC["Native Desktop Mission Control<br/>127.0.0.1:17945 (Loopback HTTP + SSE)<br/>세션별 X-VMC-Token CSRF 방어"]
    FB["1.0x 네이티브 2D Flowboard<br/>backdrop-filter 0건 (R-UI-04)<br/>선명한 실시간 노드·엣지 토폴로지"]
    VCC["vault-control-center 플러그인 블루프린트<br/>옵시디언 내장 관제 표면<br/>+ Ghost Bridge (:27129)"]

    FLEET --> MC
    MC --> FB
    MC <--> VCC
```

### 4.1. 핵심 설계 계약

| 구성 요소 | 포트 / 명령 | 보안 및 성능 불변 계약 |
|:---|:---|:---|
| **Unified Domain Supervisor Fleet** | `tfleet` / `tmaster` | 도메인별 헬스 워커를 동시성 상한 내에서 통합 관리하고 표준 JSON 스냅샷 및 `vault-hub`(`127.0.0.1:17940/daemons`) RAM 임계치(`>250 MB`) 경보를 집계합니다. |
| **루프백 Mission Control 서버** | **`127.0.0.1:17945`** | 오직 `127.0.0.1` 루프백에만 바인딩됩니다(외부 LAN/WAN 노출 `0%`). 모든 상태 변경 요청은 세션별 동적 발급 **`X-VMC-Token` CSRF 헤더**를 fail-closed로 검증합니다. |
| **1.0x 네이티브 2D Flowboard** | Mission Control 캔버스 | 데몬·검색·슈퍼바이저 토폴로지를 **`backdrop-filter` `0건`(`R-UI-04`)**의 1.0x 네이티브 선명도로 렌더링하여 GPU 컴포지터 부하를 제거합니다. |
| **`vault-control-center` 블루프린트** | 옵시디언 플러그인 표면 | Mission Control(`:17945`)과 `safe-startup-mediator` Ghost Bridge(`:27129`)를 결합해 OS 창 포커스를 뺏지 않고 옵시디언 내부에서 플릿 상태 확인과 안전 리로드를 수행합니다. |

---

## 5. 안전한 `v2.0.x → v3.0.0` 업그레이드 체크리스트 (`repatch_existing_vault.py`)

기존 `v2.0.x` 볼트는 **기존 노트를 단 하나도 옮기거나 폴더 이름을 억지로 바꾸지 않고도** `v3.0.0` 커널로 무파괴 업그레이드할 수 있습니다. `scripts/repatch_existing_vault.py`(`ENGINE_VERSION = "3.0.0"`)는 `v3.0.0`(`000.Inbox`~`500.Hub`)과 구버전 `v2.0.x`(`000.inbox`~`500.hub`) 최상위 폴더를 모두 관리 대상으로 인식하며, `500.Hub`/`500.hub`를 대소문자 무관 감지하고 수정 전 SHA-256 롤백 스냅샷을 자동 생성합니다.

### Step 1 — `v3.0.0` 소스 최신화 및 무변경 드라이런 확인

```powershell
# 별도로 클론해 둔 obsidian-llm-wiki-os 소스 저장소에서 실행:
git pull --ff-only

python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode upgrade `
  --with-hub `
  --plugins installed `
  --dry-run
```

*(macOS/Linux에서는 `python3 -B -X utf8`와 `"$OBSIDIAN_VAULT_ROOT"`를 사용합니다.)*

드라이런 결과에서 다음을 확인합니다:
- 구버전 `v2.0.x` 폴더(`100.vault`, `200.plan`, `300.areas`, `400.resource`)가 오분류·삭제·이동되지 않음.
- 기존 `500.hub/` 또는 `500.Hub/` 사용자 포털 페이지가 `skip_preserved`로 보존됨.
- 기존 `.obsidian/plugins/*/data.json`, `vault-profile.json` 커스텀 설정, `941.raw/`, `942.wiki/`, 로컬 모델이 100% 보존됨.

### Step 2 — 스냅샷 기반 안전 업그레이드 적용

```powershell
python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode upgrade `
  --with-hub `
  --plugins installed `
  --apply
```

출력된 `Snapshot ID`(예: `repatch-20261218T000000Z-xxxxxx`)를 기록해 둡니다.

### Step 3 — `v3.0.0` 4종 필수 검증 체크리스트

```powershell
# 1) 모의 볼트 & gscan 9/9 E2E 스모크 테스트 (클론한 소스 저장소 루트)
python -B -X utf8 tests/test_public_smoke.py

# 2) 5-Layer 공개 릴리즈·구문·링크 무결성 게이트 (클론한 소스 저장소 루트)
python -B -X utf8 scripts/audit_public_release.py --strict-layer5

# 3) 전역 Git Pre-Push 보안 게이트(gscan) 헬스 점검
python -B -X utf8 "$env:OBSIDIAN_VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.git.pre-push-guard.py" status

# 4) 대상 볼트 AGENTS.md 계약 검증
$env:VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"
python -B -X utf8 "$env:VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.vault.agents-map.py"
```

### Step 4 — 선택적 점진 폴더 전환 & 1-명령 바이트 단위 롤백

- **`hybrid_inplace` 그대로 유지 (무마찰)**: 기존 `v2.0.x` 또는 PARA 폴더 이름을 바꾸지 않고 `vault-profile.json`의 `domains.*`만 매핑한 채 `v3.0.0` 커널·`gscan`·Turbo Hybrid·플러그인을 바로 사용할 수 있습니다.
- **원할 때 `v3.0.0` 폴더명으로 점진 전환**: `100.vault → 100.Atlas`, `200.plan → 200.Docket`, `300.areas → 300.Field`, `400.resource → 400.Archive`, `500.hub → 500.Hub` 전환을 원할 때는 볼트 외부 백업 후 `,.py.rename.folder.py`로 실행하여 `file_id` 맵과 `941.raw` 동기화를 유지합니다.
- **1-명령 바이트 단위 롤백**:
  ```powershell
  python -B -X utf8 scripts/repatch_existing_vault.py `
    --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
    --rollback <SNAPSHOT_ID>
  ```

---

## 6. 연계 문서

- **[`02. 전체 디렉토리 트리 & 도메인별 세부 리프 전수 카탈로그`](02-directory-tree-and-domain-catalog.md)** — `v3.0.0` 전체 폴더·리프 규격(`000.Inbox` ~ `500.Hub` ~ `900.maintenance`).
- **[`03. 보편 폴리글롯·Python 자동화 도메인 · 10-Layer tcheck & gscan`](03-python-automation-and-7layer-gate.md)** — `VaultCli` 단축 심, 13-Rail Blunder Guard 및 27대 자동화 도메인.
- **[`06. 기존 옵시디언 볼트 마이그레이션 및 무파괴 리패치 가이드`](06-existing-vault-migration-and-repatch-guide.ko.md)** — 리패치, `vault-profile.json` 커스터마이징 및 롤백 매뉴얼.
- **[`07. 개인용 스페짱(Spe-chan) RSI 가이드`](07-personal-spe-chan-rsi-guide.ko.md)** — 제로 하드코딩 개인용 재귀적 자가개선 엔진.
- **[`scripts/README.md`](../scripts/README.md)** · **[`CHANGELOG.md`](../CHANGELOG.md)** — 검증 명령어 및 `v3.0.0` 전체 변경 이력.
