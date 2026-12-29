# 08. Obsidian LLM-Wiki OS `v3.2.0` 아키텍처 · 2계층 헌법 · 아틀라스 게이트 · 보안 게이트(`gscan` + Engine A) · Turbo Hybrid & Mission Control v6.0 가이드

> **언어 / Language**: **한국어 (`08-v3-architecture-and-security-gate-guide.ko.md`, 현재)** · **[English (`08-v3-architecture-and-security-gate-guide.md`)](08-v3-architecture-and-security-gate-guide.md)**
>
> 본 문서는 **Obsidian LLM-Wiki OS `v3.2.0`**의 핵심 아키텍처 — **2계층 CLI 헌법(`VAULT.md` + 6종 CLI 오버레이 + 7개 L1 `*/AGENTS.md` + `VAULT-SKILL-921-ONLY-01`)**, **`v2.0.x → v3.2.0` 보편 폴더 분류 체계 및 3단계 출고 경계**, **아틀라스 가치·순수학문·정제 4대 게이트**, **`PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`**, **`R-FOLDER-PARENT-NUM-01/02/03` v2**, **`gscan` 5-Layer Git 보안 게이트 + Engine A (`git_secret_guard_pkg.py`) + Rail 13 이중 가드**, **Turbo Hybrid 검색(`bm25s` + Hub-Damped PPR + 3-Way RRF)**, **Vault Mission Control v6.0 블루프린트(`:17945`)**, 그리고 **`repatch_existing_vault.py --mode upgrade` 기반 무손실 업그레이드 체크리스트**를 정리한 심층 가이드입니다. (초보자 중앙집중화·Plan A/B·`shadow_centralize.py`는 [`docs/09`](09-safe-centralization-and-beginner-guard-guide.ko.md)를 참고하세요.)

---

## 1. `v2.0.x → v3.1.0` 보편 폴더 분류 체계 · 2계층 헌법 · 거버넌스 게이트

`v3.1.0`은 구버전 `v2.0.x` 소문자 최상위 구조를 단일 책임 원칙으로 승격하고 중복 루트/허브/스킬 미러 파일(`AGENTS.md`, `.agents/AGENTS.md`, `500.Hub/AGENTS.md`, `.agents/skills/`)을 영구 퇴역했습니다. 동시에 [`scripts/repatch_existing_vault.py`](../scripts/repatch_existing_vault.py)와 `vault-profile.json`이 구버전 `v2.0.x`와 `v3.x` 폴더를 모두 인식하므로 기존 볼트 업그레이드 시 **100% 역호환**을 보장합니다.

### 1.1. `v2.0.x → v3.1.0` 최상위 도메인 완전 매핑표 & 3단계 출고 경계

| 대역 | 구버전 `v2.0.x` / `v3.0` 경로 | `v3.1.0` 정규 경로 | 핵심 구조 개선 내용 |
|:---:|:---|:---|:---|
| **Root** | `AGENTS.md` · `.agents/AGENTS.md` · `.agents/skills/` | **`VAULT.md`** + **6종 Tier-2 CLI 오버레이**(`CLAUDE`~`GROK`) + **7개 L1 `*/AGENTS.md`** | 2계층 상속으로 루트 중복 제거; **`VAULT-SKILL-921-ONLY-01`**(`921.skill/` 단일 스킬 루트); **`R-SKILL-LANG-01`**(Protocol English 기본 + 이중언어 `aliases:` + `translate_policy: "keep-ko"`). |
| **`000`** | `000.inbox/` | **`000.Inbox/`** | 상주 파일 `0개`·Flat 임시 수집 버퍼 (`000.Inbox/AGENTS.md`). 유입 즉시 `941.raw/` 또는 `400.Archive/410.Library/411.Crawls/`로 직통 분류. |
| **`100`** | `100.vault/` (`110.science` ~ `160.calendar`) | **`100.Atlas/`** (`110.Science`, `120.Humanities`, `130.Protoscience`, `140.Unproven`, `150.Practice`) | `ATLAS-WORTHINESS-GATE-01`, `ATLAS-ACADEMIC-110-120-GATE-01`, `PURE-KNOWLEDGE-DISTILL-01`, `KOREAN-DISTILL-GATE-01` 강제; `160.calendar`는 `200.Docket/230.Timeline/`으로 영구 통합. |
| **`200`** | `200.plan/` (`220.tasks/221.workpaper`) | **`200.Docket/`** (`210.Routine`, **`220.Work`**, `230.Timeline`) | `220.Work/` **3-Stage 작업 파이프라인**(3종 모두 `RAW_EXEMPT`): **`221.Mats`**(불변 원재료) → **`222.Drafts`**(진행 초안·9-Kind 모듈라이저) → **`223.Deliverables`**(**출고 1단계**: 완료된 활성 작업 확정본). `230.Timeline/`이 일일 회고·일정·시계열 타임라인 전담. |
| **`300`** | `300.areas/` (`310.projects`, `320.domains`) | **`300.Field/`** (`310.Focus`, `320.Lounge`) | 장기 집중 작업(`310.Focus/{311.Projects,312.Writing,313.Creative}`)과 큐레이션 관심·실천(`320.Lounge/{321.Media,322.Culture,323.Hobbies,324.Practice}`) 분리. 운영 트러블슈팅은 `921-200.taskill/`에 격리. |
| **`400`** | `400.resource/` (`410.documents`, `420.source`, `430.assets`, `480.outbox`, `490.log`) | **`400.Archive/`** (`410.Library`, `420.Visuals`, `470.Finals`, **`480.Publish`**, `490.logs`) | Copy-Only 원본 라이브러리(`411.Crawls` `RAW_EXEMPT`), 시각 자산(`420.Visuals`), **출고 2단계**(`470.Finals/471.Submissions`: 읽기 전용 제출 확정 아카이브), **출고 3단계**(`480.Publish/{481.Deliverables,482.Github}`: 외부 배포 정본 및 공개 GitHub 스테이징, `482.Github` `RAW_EXEMPT`). |
| **`500`** | `500.hub/` · `500.Hub/AGENTS.md` | **`500.Hub/`** | 플랫 5포털 Warm Obsidian Bento 허브(`home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md` 전용 — `500.Hub/AGENTS.md` 영구 퇴역) + **빈 화면 방지 가드(`R-VSH-BLANK-GUARD-01`)** 및 대소문자 무관 매칭. |
| **`900`** | `900.maintenance/` (`914.data/mobile-plugins`, `921-700.ruskill`, `921-800.wfskill`, `931-001.herdr`) | **`900.maintenance/`** (`912-001.py/` 24종 기본 스크립트, `915.code-harness/` 18종 기본 코어 / 47모듈 블루프린트, `914.data/` 번호형·비번호형 `{onnx,lance}` 이중 자동 감지, `916.tools/mobile-plugins`, `921-400.wfskill`, `921-500.utrskill`, `921-800.ruskill`, `931-001.multi-cli`, `942-500.deep-atlas`) | 모바일 플러그인을 `916.tools/mobile-plugins/`로 이전, `931-001.herdr`를 `931-001.multi-cli/`로 중복 제거, `942-500.deep-atlas/` 신설, `914.data/{onnx,lance}` 이중 경로 자동 감지 지원, 커널 하위(`910.codey`~`940.llm-wiki`)는 명시적 POSIX 소문자 예외 유지. |

- **3단계 산출물 출고 경계 (3-Stage Output Lifecycle)**:
  1. **1단계 — `200.Docket/220.Work/223.Deliverables/`**: 활성 작업 스트림 내에서 완성된 작업 확정본 (작업 진행 맥락에서 검수·연계 유지).
  2. **2단계 — `400.Archive/470.Finals/471.Submissions/`**: 공식 제출이 끝난 뒤 영구 보존하는 읽기 전용 제출 완료 아카이브.
  3. **3단계 — `400.Archive/480.Publish/`**: 외부·공개 배포 전용 허브 — `481.Deliverables/`는 대외 배포용 검증 단일 정본(내부 완료본 `223.Deliverables/`와 명확히 구분), `482.Github/`는 `gscan` 게이트를 통과하는 공개 GitHub 스테이징.

### 1.2. 2계층 CLI 헌법 · `VAULT-SKILL-921-ONLY-01` & 거버넌스 권위 위계

루트 파일 중복과 `.agents/skills/` 미러 드리프트를 없애기 위해 `v3.1.0`은 4계층 권위 위계와 H3+ 헤딩 바닥 규칙(`PAT-SKILL-12`)을 강제합니다:

```mermaid
flowchart TD
    R["1계층 권위: 921-800.ruskill<br/>15편 분자 헌법 (최고 규범 SSOT)"]
    U["2계층 권위: 921-500.utrskill<br/>우산 컨트롤 플레인 (18 울트라 스킬 &amp; 사전 정책)"]
    G["3계층 권위: 2계층 루트 헌법<br/>VAULT.md (공통 기준선) -&gt; 6종 오버레이 (CLAUDE · GEMINI · CURSOR · CODEX · OPENCODE · GROK)"]
    S["4계층 권위: 7개 L1 도메인 AGENTS.md &amp; 하위 스킬<br/>000..400/480.Publish/900 AGENTS.md · 921-000..400 (단일 루트: VAULT-SKILL-921-ONLY-01) · 922.baking"]

    R --> U --> G --> S
```

### 1.3. 아틀라스 4대 게이트 & `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`

1. **아틀라스 품질·라우팅·정제 4대 게이트**:
   - **`ATLAS-WORTHINESS-GATE-01`**: 유입 문서를 `REJECT_NON_INFORMATIVE`(`150.Practice/` 포함 `100.Atlas/` 전역 승격 전면 금지 — 잡담·AI 거절·일회성 가격/출시 확인·일회성 디버그 로그 차단), `PRACTICAL_NON_ACADEMIC`, `ACADEMIC_SCHOLARLY`로 판별합니다. 자동 격리는 `origin_chat:` 유입분에만 적용되어 수동 작성 노트와 `@catalog` 노트를 항상 보호합니다.
   - **`ATLAS-ACADEMIC-110-120-GATE-01`**: 검증 가능한 `ACADEMIC_SCHOLARLY` 이론·수식·알고리즘·학술 비평만 `110.Science/`·`120.Humanities/`에 배치하고, `PRACTICAL_NON_ACADEMIC` 실용·시험·OS/CLI·생활 가이드는 `150.Practice/` 또는 `300.Field/320.Lounge/`로 라우팅합니다.
   - **`PURE-KNOWLEDGE-DISTILL-01` & `KOREAN-DISTILL-GATE-01`**: 채팅 대화 턴·화자 논쟁·AI 메타 비평 및 미번역 영어 덤프를 `$0` Groq S0 ZDR 합성을 통해 백과사전형 H3/H4 순수 지식 노트로 정제합니다(`0 MiB` 로컬 GPU).
2. **`PMEST-KEBAB-AMP-DOLLAR-01` + `PMEST-ALIAS-SLOT-01`**:
   - 정본 공식: `,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][={시간}][@{방법론}][${별칭}].{역할type}.md`
   - **`-`**: 단일 복합 개념 케밥케이스 — YAML 파싱 시 절대 단어별로 미분할(`;national-security-law` → `matter: ["national-security-law"]`, `!bug-fix` → `energy: ["bug-fix"]`).
   - **`&`**: 서로 다른 개념 교집합(`∩`, `;dyson-swarm&game-model` → `matter: ["∩", "dyson-swarm", "game-model"]`).
   - **`+`**: 알파벳순 대등 병렬 합집합(`∪`, `{python+rust}`).
   - **`_`**: 고유명사 엔티티·도메인 고정 코드(`,f_sci`)·`@case_study` 전용(`;matter`/`!energy`/`$alias` 사용 금지).
   - **`$alias`** (`PMEST-ALIAS-SLOT-01`): `@method` 뒤 비태그 서술 부제·구분어 슬롯(`$mercury-disassembly`, `$bill-progress`) — `matter:`·`energy:`·`tags:` 오염 **`0건`**.

### 1.4. 부모 주도 YAML `child_numbering` & Capital-First v2 규율 (`R-FOLDER-PARENT-NUM-01/02/03` v2)

`v3.1.0`은 하위 폴더 넘버링과 대소문자 규칙을 부모 폴더 노트의 YAML 프론트매터에 명시하여 자동화 스크립트의 추측을 제거합니다:

- **Capital-First / 소문자 고정 계약 (`R-FOLDER-PARENT-NUM-03` v2)**:
  - **Capital-First (첫 영문자 1자만 대문자 — PascalCase 아님)**: 3자리 대분류(`NNN.Slug`) 및 100단위 하이픈(`NNN-X00.Slug`, `sub_num % 100 == 0`) 폴더는 슬러그의 **첫 영문자 1자만** 대문자로 표기합니다 — 예: `000.Inbox`, `100.Atlas`, `111.Natural-science`, `200.Docket`, `220.Work`, `422.Ui-assets`, `480.Publish`, `500.Hub`.
  - **소문자 고정 (`Lowercase-Fixed`)**: 모든 `001`/`002`/`003` 단위 번호 리프(`NNN-MMM.slug`, `sub_num % 100 != 0` — 예: `111-001.astro`, `151-001.engineering`, `912-001.py`)와 모든 `log`/`logs` 폴더(`490.logs`, `919.logs`, `921-900.logs`, `939.logs`, `949.logs`)는 소문자를 고정합니다.
  - **명시적 POSIX 크로스플랫폼 소문자 예외**: `900.maintenance/` 하위 커널 축(`910.codey`, `911.test`, `912.vein`, `913.shell`, `914.data`, `915.code-harness`, `916.tools`, `920.prompt`, `921.skill`, `930.agent`, `940.llm-wiki`, `941.raw`, `942.wiki`)은 Windows·macOS·대소문자 구분 Linux 간 `--mode upgrade` 호환성을 위해 디스크 소문자 예외를 유지합니다.
- **부모 폴더 노트 YAML `child_numbering` 전체 명세 (`R-FOLDER-PARENT-NUM-02`)**:
  - `"001"`: 3자리 순차 리프(`PPP-001`, `PPP-002`, `PPP-003` — `111`~`114`, `151.Expertise`, `912.vein`).
  - `"000+100"`: 0 시작 100단위 계층(`PPP-000`, `PPP-100`, `PPP-200` — `921.skill`).
  - `"100+100"`: 100 시작 100단위 계층(`PPP-100`, `PPP-200`, `PPP-300` — `942.wiki`).
  - `"<START>+<STEP>"`: 사용자 정의 시작·간격(예: `"101+1"`, `"201+1"`, `"000+1"`).
  - `"decade"`(`XX1..XX9`, 예: `220.Work`, `910.codey`) · `"century"`(`X10..X90`, 예: `200.Docket`, `900.maintenance`).
  - `"none"` + 선택 `child_numbering_exclude: [...]`: 자동 넘버링 비활성화 또는 특정 보조 폴더 제외.

---

## 2. `gscan` — 5-Layer 오픈소스 Git Pre-Push 보안 게이트

개인 옵시디언 볼트와 공개 오픈소스 저장소를 같은 워크스테이션에서 함께 운영할 때 가장 치명적인 사고는 ① 개인 볼트 자체를 외부 원격 저장소로 푸시하거나 시크릿·개인정보가 유출되는 것, ② GitHub `noreply` 주소 대신 개인 소비자 이메일이 커밋 이력에 남는 것입니다.

`v3.1.0`(`v3.0.0` 도입)은 저장소 바깥(`%USERPROFILE%/.config/git/` 또는 `~/.config/git/`)에 개인 차단 규칙을 분리 보관하는 범용 **5-Layer Git 보안 게이트**(`900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py`, 단축 심 **`gscan`**)를 기본 탑재했습니다.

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
| **Engine A — 개인 볼트 `pre-commit` & `audit-tracked` (`git_secret_guard_pkg.py`)** | 24종 결정론적 시크릿 탐지기 + 금지 비밀 파일명(`.env*`, `*.pem`, `*.key`, `vault-profile.local.json`) + `packages/ai-stack/templates/gitleaks.vault-secrets-only.toml` | 개인 볼트 로컬 커밋 시 일반 개인 노트·로컬 경로는 막지 않으면서 실제 API 키·토큰·비밀 파일의 커밋·이력 오염을 fail-closed로 원천 차단(`audit-tracked`로 전체 추적 파일 일괄 감사). |
| **Rail 9 & Rail 13 — AI 우회·초보자 이중 가드 (`blunder-guard.py`)** | 네이티브 `PreToolUse` 훅 (`.agents/hooks.json`, Claude/Gemini/Cursor/Codex/OpenCode 통합) | AI 에이전트의 `git --no-verify`/`hooksPath` 우회 차단(Rail 9) + `protected_zones`·`contributor_zones`(Zone A/B/C)·재귀 삭제/`schtasks`/`robocopy /MIR`·평문 시크릿 쓰기(MultiEdit 포함) 물리 차단 + 한/영 Plan A/B 안내(Rail 13). |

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

# 5) 현재 저장소의 모든 추적(tracked) 파일 Engine A 24종 시크릿 일괄 감사
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py audit-tracked .
```

*(macOS/Linux에서는 `python3 -B -X utf8`를 사용하거나 설치된 단축 명령 `gscan status` / `gscan .`을 실행합니다.)*

---

## 3. 검색 아키텍처 (`v3.4.0` 0-AI 아웃링크 RAG v3 기본 & 구 Turbo Hybrid 참고)

> **v3.4.0 업데이트 (`2026-12-29`)**: 무거운 로컬 모델·벡터 DB 의존성(`Ollama`, `LanceDB`, `Harrier-OSS-v1-0.6B`, `Jina-Reranker-v3.5`, `OpenDecider :8000`)은 **기본 아키텍처에서 공식 퇴역**했습니다. 일상 검색은 **VRAM `0GB` · 토큰 `$0`**의 **0-AI 아웃링크 RAG v3**(`912-001.py/,.py.rag.registry-engine.py` + Go `912-003.go/cmd/vault-rag/`)가 CPU에서 `<50ms`로 처리하고, LLM 추론은 **무-VRAM `$0` 무료 API 캐스케이드**(`915.code-harness/,.code-harness.free-api-cascade.py`)로 실행됩니다. 상세: [`docs/11`](11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md). 아래 섹션은 어휘+그래프 하이브리드 설계 참고용으로 보존됩니다.

대규모 지식 볼트에서 순수 벡터 검색은 고유 약어·심볼 정확 매칭을 놓치기 쉽고, 일반 페이지랭크(PageRank)는 아웃링크가 수백 개인 목차(MOC)·허브 노트에 점수가 쏠려 정작 핵심 원자 노트가 밀리는 문제가 발생합니다.

`v3.1.0`(`v3.0.0` 도입)은 세 가지 이질적 신호를 초고속으로 융합하면서 **환경변수 1개로 1초 만에 즉시 롤백**할 수 있는 **Turbo Hybrid 검색 아키텍처**를 제공합니다:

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
   - `VAULT_NO_TURBO_HYBRID=1` — Turbo Hybrid(`bm25s` + Hub-Damped PPR + 3-Way RRF)를 즉시 우회해 기존 OSK 검색 경로로 폴백합니다.
   - 기존 `VAULT_NO_LEXICAL_SQLITE=1`, `VAULT_NO_OSK_FUSION=1`, `VAULT_NO_STALENESS_LINT=1`, `VAULT_NO_RUST=1`과 독립 조합 가능합니다.

---

## 4. Unified Domain Supervisor Fleet & Vault Mission Control v6.0 (`:17945`) *(아키텍처 블루프린트 / 로컬 앱)*

로컬 AI 데몬, 벡터 증분 동기화, 멀티 CLI 세션, 옵시디언 플러그인이 함께 동작할 때 상태가 여러 터미널에 흩어지면 장애 감지가 늦어집니다. `v3.1.0`은 외부 네트워크 노출 `0%`의 루프백 통합 관제 **아키텍처 블루프린트 / 로컬 앱**인 **Vault Mission Control v6.0**을 정의합니다 (참고: 본 공개 저장소는 아키텍처 계약을 명세하며 컴파일된 데스크톱 바이너리는 번들하지 않습니다):

```mermaid
flowchart TD
    subgraph FLEET["Unified Domain Supervisor Fleet (tfleet / tmaster · 14-Theme &lt;-&gt; 18-Utrskill)"]
        F1["지식·위키 슈퍼바이저<br/>(941.raw · 942.wiki · 942-500.deep-atlas · Turbo Hybrid)"]
        F2["코드·보안 게이트 슈퍼바이저<br/>(911.test · tcheck · gscan)"]
        F3["동기화·백업 슈퍼바이저<br/>(Git 싱글톤 · preop-backup · 490.logs)"]
        F4["멀티 CLI·허브 슈퍼바이저<br/>(vault-hub :17940 · RAM 감시)"]
    end

    MC["Vault Mission Control v6.0 (로컬 앱 / 블루프린트)<br/>127.0.0.1:17945 (Loopback HTTP + SSE)<br/>세션별 X-VMC-Token CSRF · POST /api/action/cancel"]
    FB["14-Theme 1.0x Obsidian 네이티브 2D Flowboard<br/>제로-렉 CSS 호버 스포트라이트 · backdrop-filter 0건 (R-UI-04)<br/>14-Theme &lt;-&gt; 18-Utrskill 실시간 바인딩"]
    VCC["vault-control-center 플러그인 블루프린트<br/>옵시디언 내장 관제 표면<br/>+ Ghost Bridge (:27129)"]

    FLEET --> MC
    MC --> FB
    MC <--> VCC
```

### 4.1. Vault Mission Control v6.0 핵심 설계 계약 *(블루프린트 / 로컬 앱)*

| 구성 요소 | 포트 / 엔드포인트 / 명령 | 보안 및 성능 불변 계약 |
|:---|:---|:---|
| **Unified Domain Supervisor Fleet** | `tfleet` / `tmaster` | **14대 테마 ↔ 18대 우산 스킬(`921-500.utrskill`)** 간 도메인 헬스 워커를 동시성 상한 내에서 통합 관리하고 표준 JSON 스냅샷 및 `vault-hub`(`127.0.0.1:17940/daemons`) RAM 임계치(`>250 MB`) 경보를 집계합니다. |
| **루프백 Mission Control v6.0 서버** | **`127.0.0.1:17945`**<br/>`POST /api/action/cancel` | 오직 `127.0.0.1` 루프백에만 바인딩됩니다(외부 LAN/WAN 노출 `0%`). 모든 상태 변경 요청은 세션별 동적 발급 **`X-VMC-Token` CSRF 헤더**를 fail-closed로 검증하며 `POST /api/action/cancel`로 실행 작업을 안전 취소합니다. |
| **14-Theme 1.0x Obsidian 네이티브 2D Flowboard** | Mission Control 캔버스 | 14대 도메인 테마 토폴로지를 **제로-렉 CSS 호버 스포트라이트**와 **`backdrop-filter` `0건`(`R-UI-04`)**의 1.0x 네이티브 선명도로 렌더링하여 GPU 컴포지터 부하를 제거합니다. |
| **`vault-control-center` 블루프린트** | 옵시디언 플러그인 표면 | Mission Control v6.0(`:17945`)과 `safe-startup-mediator` Ghost Bridge(`:27129`)를 결합해 OS 창 포커스를 뺏지 않고 옵시디언 내부에서 플릿 상태 확인·취소·안전 리로드를 수행합니다. |

---

## 5. 안전한 `v2.0.x / v3.0.0 / v3.1.0 → v3.2.0` 업그레이드 체크리스트 (`repatch_existing_vault.py`)

기존 `v2.0.x`, `v3.0.0`, `v3.1.0` 볼트는 **기존 노트를 단 하나도 옮기거나 폴더 이름을 억지로 바꾸지 않고도** `v3.2.0` 커널로 무파괴 업그레이드할 수 있습니다. `scripts/repatch_existing_vault.py`(`ENGINE_VERSION = "3.2.0"`)는 `v3.x`(`000.Inbox`~`500.Hub`)와 구버전 `v2.0.x`(`000.inbox`~`500.hub`) 최상위 폴더를 모두 관리 대상으로 인식하며, 사용자 `vault-profile.json` 오버라이드를 보존한 채 `v3.2.0` 신규 키(`zones`, `safety`, `device`, `display_aliases`, `llm`)를 딥 백필하고, 기기 전용 `vault-profile.local.json`, 누락된 `VAULT.md` + 6종 CLI 오버레이 + 7개 정규 L1 `*/AGENTS.md` + 입문 스킬 3종을 비파괴 설치(`allow_overwrite=False`)하며 수정 전 SHA-256 롤백 스냅샷을 자동 생성합니다.

### Step 1 — `v3.2.0` 소스 최신화 및 무변경 드라이런 확인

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
- 기존 `.obsidian/plugins/*/data.json`, `vault-profile.json` 커스텀 설정, `941.raw/`, `942.wiki/`, 로컬 모델(`914-009.onnx`/`onnx`, `914-010.lance`/`lance`)이 100% 보존됨.
- 볼트 내 퇴역 `v2/v3.0` 아티팩트(`AGENTS.md`, `.agents/skills/`, `100.vault/160.calendar/` 등)는 자동 삭제 없이 `warnings`로 안전한 수동 정리 안내가 출력됨.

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

### Step 3 — `v3.2.0` 4종 필수 검증 체크리스트

```powershell
# 1) 모의 볼트 · gscan · Shadow Centralize · Rail 13 11/11 E2E 스모크 테스트 (클론한 소스 저장소 루트)
python -B -X utf8 tests/test_public_smoke.py

# 2) 5-Layer 공개 릴리즈·구문·링크 무결성 게이트 (클론한 소스 저장소 루트)
python -B -X utf8 scripts/audit_public_release.py --strict-layer5

# 3) 전역 Git Pre-Push 보안 게이트(gscan) 헬스 점검
python -B -X utf8 "$env:OBSIDIAN_VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.git.pre-push-guard.py" status

# 4) 대상 볼트 VAULT.md & 7 L1 */AGENTS.md 계약 검증
$env:VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"
python -B -X utf8 "$env:VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.vault.agents-map.py"
```

### Step 4 — 선택적 점진 폴더 전환 & 1-명령 바이트 단위 롤백

- **`hybrid_inplace` 그대로 유지 (무마찰)**: 기존 `v2.0.x` 또는 PARA 폴더 이름을 바꾸지 않고 `vault-profile.json`의 `domains.*`만 매핑한 채 `v3.1.0` 커널·2계층 헌법·`gscan`·Turbo Hybrid·플러그인을 바로 사용할 수 있습니다.
- **원할 때 `v3.1.0` 폴더명으로 점진 전환**: `100.vault → 100.Atlas`, `200.plan → 200.Docket`, `300.areas → 300.Field`, `400.resource → 400.Archive`, `500.hub → 500.Hub` 전환을 원할 때는 볼트 외부 백업 후 `,.py.rename.folder.py`로 실행하여 `file_id` 맵과 `941.raw` 동기화를 유지합니다.
- **1-명령 바이트 단위 롤백**:
  ```powershell
  python -B -X utf8 scripts/repatch_existing_vault.py `
    --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
    --rollback <SNAPSHOT_ID>
  ```

---

## 6. 연계 문서

- **[`02. 전체 디렉토리 트리 & 도메인별 세부 리프 전수 카탈로그`](02-directory-tree-and-domain-catalog.md)** — `v3.1.0` 전체 폴더·리프 규격(`000.Inbox` ~ `500.Hub` ~ `900.maintenance`).
- **[`03. 보편 폴리글롯·Python 자동화 도메인 · 10-Layer tcheck & gscan`](03-python-automation-and-7layer-gate.md)** — `VaultCli` 단축 심, 13-Rail Blunder Guard 및 27대 자동화 도메인.
- **[`04. PMEST v2 명명법 & 부트스트랩 가이드`](04-pmest-v2-naming-and-bootstrap-guide.md)** — `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias` 및 `R-FOLDER-PARENT-NUM-01/02/03` v2.
- **[`06. 기존 옵시디언 볼트 마이그레이션 및 무파괴 리패치 가이드`](06-existing-vault-migration-and-repatch-guide.ko.md)** — 리패치, `vault-profile.json` 커스터마이징 및 롤백 매뉴얼.
- **[`10. v3.3 0-AI RAG v3 · CSS · 플러그인 · 9중 보안 가이드`](10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md)** — 9중 `gscan --deep`, 13종 CSS, 18종 플러그인, 0-AI RAG v3 및 무료 API 캐스케이드.
- **[`scripts/README.md`](../scripts/README.md)** · **[`CHANGELOG.md`](../CHANGELOG.md)** — 검증 명령어 및 `v3.1.0` 전체 변경 이력.
