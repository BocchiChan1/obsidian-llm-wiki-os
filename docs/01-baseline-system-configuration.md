# 01. 상시 운영 기본 시스템 구성 백과사전 (Obsidian LLM-Wiki OS Baseline — v3.4.0)

> **v3.4.0 아키텍처 전환 안내 (`2026-12-29`)**: 로컬 무거운 모델 스택(`Ollama`, `LanceDB`, `3-Model CoT`, `OpenDecider :8000`)은 기본 아키텍처에서 공식 퇴역했습니다. 기본 검색은 **0-AI 아웃링크 RAG v3 (`<50ms`, 0 VRAM, `$0`)**가 담당하고, LLM 추론 및 System-1 JSON 라우팅은 **무-VRAM `$0` 무료 API 캐스케이드**(`915.code-harness/,.code-harness.free-api-cascade.py`, `Groq ZDR → Cerebras → OpenRouter Free → Google Gemini`, 선택형 `CUSTOM_OPENAI_BASE_URL`)로 실행됩니다. 상세: [`11. v3.4 무료 API·21종 플러그인·YAML/PMEST 가이드`](11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md).

---

## 0. 시스템·하드웨어 권장사양 (3-Tier Baseline — 전 티어 GPU 불필요)

| 도입 티어 | 적용 범위 | OS · CPU · RAM | GPU · 디스크 | 런타임 요구사항 |
|:---|:---|:---|:---|:---|
| **Tier 1 (스타터 · GPU 불필요)** | 볼트 골격 · `500.Hub/` 홈페이지 · 21종 제로-텔레메트리 플러그인 & 13종 CSS 스니펫 · 0-AI RAG v3 · YAML/PMEST 품질 게이트 | Windows 10/11 · macOS · Linux · 4코어 CPU · **8GB RAM** | **GPU 불필요 (0GB VRAM)** · 1~2GB SSD | Python 3.12+ · Node 20+ · Obsidian 1.7+ |
| **Tier 2 (권장 표준 · 무료 API · GPU 불필요)** | Tier 1 + **`$0` 무료 API 캐스케이드 (`fast`/`balanced`/`deep` + System-1 JSON 라우터)** · 10-Layer `tcheck` · 9-Layer `gscan --deep` | Windows 11 · macOS · Linux · 6~8코어 CPU · **16GB RAM** | **GPU 불필요 (0GB VRAM)** · 3GB SSD | Tier 1 + 무료 API 키 (`GROQ_API_KEY` 등 환경변수) |
| **Tier 3 (풀 폴리글롯 · GPU 불필요)** | Tier 2 + Rust 4-크레이트 Coarse-FFI(`21.9x–38.6x`) + Go `vault-hub`(`:17940`) & `vault-rag` + 6-패널 멀티 CLI 오케스트레이션 | Windows 11 · macOS · Linux · 8~16코어 CPU · **16~32GB RAM** | **GPU 불필요 (0GB VRAM)** · 5GB SSD | Tier 2 + Rust 1.88+ · Go 1.24+ |

---

## 1. OS · Shell · Windowless Daemon & Scheduled Automation Baseline (`913.shell`)

### 1.1. `No-Console-Flash` 무창(Windowless) 백그라운드 데몬 표준
데스크톱 환경에서 백그라운드 워처·동기화 스크립트가 실행될 때 콘솔 창이 깜빡이면 작업 몰입이 깨지고 포커스를 탈취당합니다. 이를 물리적으로 차단하기 위해 다음 4대 원칙을 전역 강제합니다:

1. **서브프로세스 플래그 강제 (Windows)**: 모든 Python `subprocess` 및 Go `exec.Cmd` 호출 시 `CREATE_NO_WINDOW (0x08000000)` 및 `STARTUPINFO(dwFlags=STARTF_USESHOWWINDOW, wShowWindow=0)` / `HideWindow: true` 필수 지정.
2. **GUI 서브시스템 바이너리 사용**: 옵시디언 플러그인·Electron·백그라운드 워처에서 파이썬 호출 시 `python.exe` 대신 콘솔 할당이 없는 **`pythonw.exe`**(`windowsHide: true`, `shell: false`) 호출 (Linux/macOS는 표준 `systemd --user` / `launchd` 사용).
3. **무창 래퍼 경유 스케줄링**: Windows 작업 스케줄러에 `.bat`/`.cmd`를 직접 등록하지 않고 `wscript.exe //B //Nologo "<VAULT_ROOT>\900.maintenance\910.codey\913.shell\913-002.vbs\,.vbs.<task>.vbs"` (`WshShell.Run ..., 0, False`) 형태로만 등록.
4. **커널 네임드 뮤텍스 싱글톤(Singleton Lock)**: 주기적 스케줄러 중복 실행 및 Commit Charge 고갈을 막기 위해 `ObsidianVaultGitSyncSingleton`, `cdp_lock`, `Local\VaultHeavyModelInferMutex` (`GlobalMemoryStatusEx` 가드 병행), `RegistryLock`으로 단일 인스턴스를 유지.

### 1.2. 로컬 루프백(`127.0.0.1`) 권장 서비스 포트 맵 (Local TCP Port Map)

모든 포트는 루프백(`127.0.0.1`) 전용이며 환경변수로 자유롭게 재지정할 수 있습니다.

| 바인딩 주소 및 포트 | 권장 프로세스 / 데몬 | 핵심 프로토콜 및 아키텍처 역할 |
|:---|:---|:---|
| **`127.0.0.1:9110`** | Isolated Agent Browser CDP (`cdp_lock` 보호) | 에이전트 전용 격리 브라우저의 숨김 백그라운드 탭 DOM 추출 전용 포트 |
| **`127.0.0.1:9210`** | Isolated Agent Browser MCP (`/mcp`) | 멀티 CLI가 공용으로 연결하는 **Streamable HTTP 브라우저 MCP 서버** |
| **`127.0.0.1:17940`** | **`vault-hub.exe` (Go 무의존성 제어 평면)** | **4MB 힙 · `<2ms` 인메모리 캐시 & 데몬 관제 허브** (`/health`, `/id`, `/agents-map`, `/home-stats`, `/grep`, `/ruskill`, `/daemons`, `/refresh`) |
| **`127.0.0.1:17945`** | **Vault Mission Control v6.0 *(Blueprint / Local App)*** | **14-Theme 1.0x Obsidian Native 2D Flowboard · `14-Theme ↔ 18-Utrskill` 바인딩 · 세션별 `X-VMC-Token` CSRF · `POST /api/action/cancel` · 제로-렉 CSS 호버 스포트라이트(`backdrop-filter` 0건)** (`vault-control-center` 연동) |
| **`127.0.0.1:18793`** | `llm-wiki-readonly-chat.py` (Read-Only 웜 데몬, 선택) | **`sys.addaudithook` 커널 레벨 Read-Only 감옥** 위에서 0-AI 아웃링크 RAG v3 + `$0` 무료 API 캐스케이드 연동 사이드바 챗 브릿지 |
| **`127.0.0.1:27129`** | `safe-startup-mediator` Ghost Bridge (기본 OFF · opt-in) | 포커스 탈취 없는 옵시디언 플러그인 무중단 리로드(`reload-plugin`) · `data.json` 안전 비활성화 · DOM 시각 QA 브릿지 |

### 1.3. `913.shell` 셸 계층 구조 & 보편 스케줄러 블루프린트 (10대 표준 작업)
- **`913-001.bat/`**: CLI 단축 명령어 래퍼 및 원클릭 운영 런처 (Windows)
- **`913-002.vbs/`**: 콘솔 깜빡임 `0건`을 보장하는 무창 실행 래퍼 (Windows)
- **`913-003.xml/`**: Windows 작업 스케줄러 등록용 정규 XML (`Logon + SessionUnlock` 트리거 등)
- **`913-004.ps1/` & `913-005.sh/`**: PowerShell 및 POSIX(`bash`/`zsh`) 크로스플랫폼 오케스트레이션 스크립트
- **`913-006.icon/`**: 작업별 전용 아이콘 자산

| 순번 | 표준 스케줄러 작업명 | 권장 주기 / 트리거 | 핵심 자동화 역할 |
|:---:|:---|:---|:---|
| `01` | `obsidian-rag-registry-sync` | 변경 감지 / 일일 | 0-AI 아웃링크 RAG v3 샤드 증분 빌드(`rag.registry-engine.py build`) |
| `02` | `registry-auto-id` | 로그온 + 주기 스캔 | 신규 생성 마크다운 문서의 10자리 불변 `file_id` 및 폴더 `file_id` 맵(`folder-file-id-map.json`) 자동 갱신 |
| `03` | `ghost-outlink-healer` | 일일 1회 | 끊어진 유령 아웃링크(`ids_outlink`) 탐지 및 벡터·레지스트리 기반 자동 치유 |
| `04` | `sync-cli-constitution` | 변경 감지 / 일일 | `920.prompt/921.skill` 단일 스킬 루트(`VAULT-SKILL-921-ONLY-01`) → `VAULT.md` + 6종 CLI 오버레이(`CLAUDE`~`GROK`) · `.cursor/rules` 정기 동기화 (`.agents/skills/` 미러링 영구 금지) |
| `05` | `code-harness-daily-audit` | 일일 1회 | `915.code-harness/` 코어 하네스 메쉬(18종 기본 탑재 / 47모듈 설계 참조) · Rust `truskill` 15편 헌법(`921-800.ruskill`) 준수 여부 · `folder-resolver.py` 100% 커버리지 자동 감사 |
| `06` | `autonomous-surface-loop` | 상시 / 주기 워치 | `VAULT.md` + 7개 L1 `*/AGENTS.md`, `500.Hub/`, `922.baking`, `921.skill`(`921-500.utrskill` 포함), 표면 폴더(`000.Inbox`~`400.Archive`) 무결성 감시 |
| `07` | `blunder-embed-sync` | 변경 감지 폴링 | `921-300.corskill/*-blunders.md` 통합 블런더 SSOT의 `nomic-embed-text-v1.5` 768d NPZ 임베딩 갱신 |
| `08` | `inbox-activity-log` | 주기 스캔 | `000.Inbox` 및 `400.Archive` 유입 파일 활동 감사 로깅 (`490.logs`) |
| `09` | `vault-git-and-snapshot-backup` | 주기 / 일일 | 싱글톤 락 기반 Git 자동 백업 및 외장 증분 암호화 스냅샷 생성 (`vault-hub :17940` RAM 감사 연동) |
| `10` | `web-digest-collector` | 일일 (선택) | 지정된 RSS·웹 리서치·다이제스트 수집 및 `941.raw` 표준 마크다운 정제 적재 |

---

## 2. 0-AI Outlink RAG v3 & Zero-VRAM `$0` Free-API Cascade Baseline (`v3.4.0`)

### 2.1. `$0` 무료 API 캐스케이드 3-Tier 라우팅 (`packages/ai-stack/free-api-providers.json`)

`v3.4.0`부터 무거운 로컬 GPU 모델(`Ollama`, `3-Model CoT`, `OpenDecider :8000`, `LanceDB`)은 기본 스택에서 퇴역하고, **0-AI CPU 아웃링크 RAG v3 + 무-VRAM `$0` 무료 API 캐스케이드**로 전환되었습니다. 원클릭 패키징과 환경 진단기는 [`packages/ai-stack/`](../packages/ai-stack/README.md)에 수록되어 있습니다.

| 우선순위 / 티어 | 프로바이더 / 엔진 | 모델 (Tier별 기본값) | 비용 · VRAM | 볼트 내 전담 역할 |
|:---|:---|:---|:---|:---|
| **0순위 (검색 · 0-AI)** | **`0-AI Outlink RAG v3`** (Python + Go `vault-rag`) | 결정론적 토큰+1-hop 그래프+품질등급(S/A/B/C) | `$0` · **0 VRAM** | `<50ms` 한/영 노트·스킬·코드 검색, `similar`/`dupes`, 1-shot `atlas` |
| **1순위 (S0 ZDR 기본)** | **`Groq`** (`GROQ_API_KEY`) | `fast`: `openai/gpt-oss-20b` · `balanced`: `qwen/qwen3.8-27b` · `deep`: `openai/gpt-oss-120b` | `$0` · **0 VRAM** (ZDR 설정 가능) | System-1 JSON 의사결정 라우팅(`decide_systemone_free`), 지식 정제, 위키 요약·비평 |
| **2순위 페일오버** | **`Cerebras`** (`CEREBRAS_API_KEY`) | `llama-3.3-70b` | `$0` · **0 VRAM** | 고속 자동 페일오버 슬롯 |
| **3순위 페일오버** | **`OpenRouter Free`** (`OPENROUTER_API_KEY`) | `google/gemma-3-27b-it:free` · `nvidia/nemotron-3-ultra-550b-a55b:free` | `$0` · **0 VRAM** | 커뮤니티 `:free` 모델 페일오버 |
| **4순위 페일오버** | **`Google Gemini`** (`GEMINI_API_KEY`) | `gemini-2.5-flash` | `$0` · **0 VRAM** | Google AI Studio 무료 티어 페일오버 |
| **선택형 (Opt-in)** | **`custom-openai`** (`CUSTOM_OPENAI_BASE_URL`) | 사용자 지정 (`CUSTOM_OPENAI_MODEL`) | 사용자 환경 | 사내 프라이빗 게이트웨이 또는 자가 호스팅 OpenAI 호환 서버가 필요한 경우에만 선택 활성화 |

### 2.2. `914.data/rag-registry/` 0-AI 샤드 레지스트리 & OSK 무결성 추적
- **0-AI Outlink RAG v3 (`912-001.py/,.py.rag.registry-engine.py` + `912-003.go/cmd/vault-rag/`)**: 볼트 노트·스킬·코드를 `914.data/rag-registry/`에 경량 JSON 샤드로 컴파일하여 GPU·벡터 DB 없이 `<50ms`에 검색합니다.
- **YAML & PMEST 결정론적 게이트 (`v3.4.0` 신규)**: `915.code-harness/,.code-harness.yaml-frontmatter-layout.py`, `912-001.py/,.py.yaml.strict-validator.py`, `912-001.py/,.py.yaml.pmest-master-gate.py`가 LLM 호출 없이 프론트매터 순서·따옴표·PMEST 파일명 정합성을 전수 검증합니다.
- **SHA-256 규범 노후화 추적기 (`recheck-tracker`)**: 헌법·스킬·코드 변경 시 종속 문서 노후화를 자동 검출합니다 (롤백: `VAULT_NO_STALENESS_LINT=1`).
- *(참고: 구버전 `LanceDB` / `Ollama` 로컬 벡터 인프라는 `v3.4.0`에서 퇴역되었으며, 기존 볼트 업그레이드 시 사용자의 기존 `914.data/` 로컬 파일은 삭제하지 않고 보존합니다.)*

---

## 3. 6-패널 멀티 CLI 오케스트레이션 · `Alt+M` Live Steer · 네이티브 `PreToolUse` 훅

### 3.1. 6-역할 멀티 CLI 패널 편제 (`packages/ai-stack/templates/cli-roles.yaml`)

단일 세션에 모든 작업을 몰아넣지 않고, 멀티 패인 터미널 호스트 안에서 **6개 역할과 쓰기 소유권(`CLAIM`/`COORD`)을 명확히 분리**합니다. 실행 중인 패널에 방향을 실시간으로 교정할 때는 **`Alt+M` live steer**를 사용하며, `350자` 초과 또는 멀티라인 한글 지시는 ConPTY 문자 탈락을 막기 위해 `931.session/.../dispatch/,.steer.*.md` 파일로 스필 후 짧은 포인터 1줄만 전송합니다.

| 패널 역할명 | 권장 CLI / 모델 계층 | 전담 임무 및 권한 경계 |
|:---|:---|:---|
| **`Leader`** | 고추론 모델 CLI | 전체 아키텍처 총괄 지휘, 병렬 작업 배분(`fanout`), `CLAIM`/`COORD` 쓰기 경계 중재, 최종 5-Point 완료 검수 |
| **`Builder`** | 코딩 특화 플래그십 CLI | 대규모 신규 기능 구현, Rust/Go/Node/Python 폴리글롯 모듈 개발, 심층 리팩터링 |
| **`Worker`** | 고속 멀티태스크 CLI | 병렬 리서치, 문서 분자화, PMEST v2 일괄 정규화, 데이터 마이그레이션 실행 |
| **`Drone`** | 고속 스카우트·감사 CLI | 12-Test Shadow Diff 감사, 외부 스냅샷 백업, 영구 폴더 `file_id` 전수 스캔, 반복 검증 자동화 |
| **`Minion`** | IDE 통합 검증 CLI | 단위/통합 테스트 작성 및 `/loop` 기계 검증 통과(`PASS`) 시까지 자율 재작업 (`921-300.corskill` 선행 로드) |
| **`Peon`** | IDE 병렬 보조 CLI | 플러그인 격리 빌드, `node --check` · CSS 불변 검사, 동시 회귀 테스트 수행 |

### 3.2. 네이티브 `PreToolUse` / `PostToolUse` 훅 (`.agents/hooks.json`)
- **`blunder-guard.py` (13-Rail + 2 Soft-Rail + Rail 9 Anti-Bypass)**: `write_file`/`edit_file`/`run_command` 실행 직전·직후 `<25ms` 내로 H1/H2 위반(볼트 노트), 퇴역 경로 재생성, GUARDIAN 65% 축소, 실물 마우스 탈취, 하드코딩 폴더 리터럴, 둠루프, 64KB 블라인드 리드, 시크릿 푸시, **`--no-verify`·`core.hooksPath` 훅 우회(`gscan` 보호)** 등을 물리 차단하고 SHA-256 해시 체인 감사 로그를 남깁니다.
- **`enforce-hydrogen.py` (서브에이전트 모델 라우팅 강제)**: 저품질 레거시 경량 모델 호출을 런타임에 즉시 차단(`deny`)하고 검증된 고속 모델 계층 또는 세션 상속(`inherit`)만 허용합니다.
- **`intent.constraint-gate.py`**: 사용자가 명시적으로 배제한 대체 기술·구조를 무단 삽입하려는 파일 쓰기를 즉시 거부합니다.

### 3.3. `921.skill/` 단일 스킬 루트(`VAULT-SKILL-921-ONLY-01`) & 핵심 보편 스킬 도메인 (`7종`)

> **`VAULT-SKILL-921-ONLY-01` (`v3.1.0`)**: `.agents/skills/` 복제 미러는 영구 퇴역되었습니다. 아래 7종 핵심 보편 스킬과 모든 도메인·규칙·블런더 문서는 오직 **`900.maintenance/920.prompt/921.skill/`** 단일 정본에서만 관리됩니다.

| 순번 | 핵심 보편 스킬 도메인 (`921.skill/` SSOT) | 핵심 기능 및 자동 활성화 시점 |
|:---:|:---|:---|
| `01` | **`agent-desktop`** (`921-200.taskill`) | OS 네이티브 접근성 트리(UIA) 기반 무간섭 데스크톱 앱 검사·검증 표준 (픽셀 추측 금지) |
| `02` | **`bases`** (`921-100.txskill`) | 옵시디언 코어 데이터베이스 뷰(`.base`) 필터·수식·카드 레이아웃 설계 규격 |
| `03` | **`browser-automation`** (`921-200.taskill`) | 사용자의 일상 브라우저와 분리된 격리 브라우저(`127.0.0.1:9210/mcp`) 백그라운드 제어 표준 |
| `04` | **`canvas.json`** (`921-100.txskill`) | 옵시디언 JSON Canvas(`.canvas`) 노드·엣지·그룹 시각 다이어그램 및 Lean-Math 원자 맵 규격 |
| `05` | **`loop`** (`921-400.wfskill`) | `/loop` 명시 호출 시 테스트+로그+재작업을 `Pass`까지 반복하는 자율 검증 루프 |
| `06` | **`markdown`** (`921-100.txskill`) | 볼트 마크다운 H3+ 헤딩(`PAT-SKILL-12`), `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias` 및 YAML 작성 표준 |
| `07` | **`test-code-inspector`** (`921-000.cskill`) | `911.test` **10-Layer** 정적·동적·복잡도·퍼징 코드 검수 및 3단계 승격 게이트 (`tcheck`) |

---

## 4. `915.code-harness/` Kernel & Self-Healing Catalog (18 Shipped Core Modules / 47-Module Full Reference Blueprint)

> **기본 탑재 vs. 풀 레퍼런스 블루프린트 구분**: 본 공개 저장소의 `900.maintenance/910.codey/915.code-harness/`에는 즉시 실행 가능한 **핵심 18개 모듈**(`#03 decider-engine`, `#06 file-resolver`, `#07 file-tracker`, `#09 folder-resolver`, `#12 harrier-decider`, `#13 helper`, `#14 id`, `#15 lookup-paths`, `#20 model-lifecycle`, `#26 preop-backup`, `#28 raw-guard`, `#30 registry-lock`, `#31 registry`, `#33 safety-governor`, `#35 sentinel`, `#42 test-gate`, `#43 variable`, `#47 yaml`)이 기본 탑재되어 있습니다. 아래 표의 나머지 29개 항목(`control-tower.py`, `outlink-healer.py` 등)은 대규모 프로덕션 볼트 확장 시 참조할 수 있는 **전체 47-모듈 레퍼런스 블루프린트 패턴**입니다.

| 순번 | 모듈 파일명 (`915.code-harness/`) | 대표 공개 심볼 | 핵심 아키텍처 방어·제어·복구 역할 |
|:---:|:---|:---|:---|
| `01` | `,.code-harness.accent-color.py` | — | 옵시디언 테마 강조색 설정 위임 호환성 래퍼 (`setting.accent-color.py` 연결) |
| `02` | **` ,.code-harness.control-tower.py `** | `PolyglotDispatch`, `audit_inventory`, `probe_vault_hub` | **4언어 폴리글롯 중앙 제어 평면(OSK Control Tower)**: 5축 결정론적 언어/패널 라우터, Go `vault-hub :17940` 헬스 프로브, 마이그레이션 ROI 및 중복 섀도우 감사 |
| `03` | `,.code-harness.decider-engine.py` | `resolve_vault_root`, `load_decider_state`, `save_decider_state` | OpenDecider 로컬 확률 판단 상태 관리, 세션 라우팅 로그 및 임계값(`P >= 0.85`) 결정 엔진 |
| `04` | `,.code-harness.embedding-registry.py` | `RegistryEntry`, `rel`, `normalize_target` | `file_id` 레지스트리 엔트리 파싱 및 임베딩 벡터 인덱스 대상 정규화 모듈 |
| `05` | `,.code-harness.fault-tolerance.py` | `resolve_anchor_vault_root`, `purge_vault_bytecode`, `get_mitigation_log` | 백그라운드 프로세스 과부하 방지(`PressureGovernor`), 바이트코드 정화 및 범용 장애 격리 하네스 |
| `06` | `,.code-harness.file-resolver.py` | — | 레거시 파일 경로 해석 호환 래퍼 (`file-tracker.py`로 단일 위임) |
| `07` | `,.code-harness.file-tracker.py` | `is_excluded`, `iter_md_files`, `iter_all_files` | 10자리 불변 `file_id` ↔ 실제 볼트/Raw 파일 경로 O(1) 인덱스 빌더 및 탐색기 |
| `08` | `,.code-harness.folder-activity-log.py` | `resolve_path`, `rel`, `is_relative_to` | 프로파일 기반 폴더 변경 스냅샷, SHA256 무결성 검증 및 JSONL 활동 감사 로거 |
| `09` | **` ,.code-harness.folder-resolver.py `** | `dir_by_id`, `path_by_id`, `rel_dir_by_id`, `folder_name_by_id` | **영구 폴더 `file_id` 해석기 (`100%` O(1), `~1.6µs/call`)**: `,.json.folder-file-id-map.json` + 실시간 리네임 자가 치유로 코드 내 폴더 경로 하드코딩 `0건` 달성 |
| `10` | `,.code-harness.folder.py` | `get_folder_hierarchy`, `resolve_parent`, `name_key_for_folder` | 폴더 계층 트리 해석, 상위/하위 이름 키 추출 및 폴더 노트(`{folder}/{folder}.md`) 경로 표준화 |
| `11` | `,.code-harness.harness.py` | — | 신규 파이썬 스크립트 공통 의무 임포트 하네스 (표준 인코딩·경로·예외 보호 계층) |
| `12` | `,.code-harness.harrier-decider.py` | `load_id_maps`, `resolve_vault_or_raw_path`, `resolve_fid_and_stem` | `Harrier-OSS-v1-0.6B` + `LanceDB` + `Jina-Reranker-v3.5` + `OpenDecider` 하이브리드 검색·결심 통합 엔진 |
| `13` | `,.code-harness.helper.py` | `import_id`, `gen_id`, `register` | 공통 ID 발급(`gen_id`), 레지스트리 등록·조회(`register`/`lookup`) 핵심 유틸리티 |
| `14` | `,.code-harness.id.py` | `reset_cache`, `parse_registry_row`, `registry_outlink_target` | 볼트 전역 10자리 `file_id` 파싱, 아웃링크 키 매핑 및 레지스트리 캐시 단일 책임 모듈 |
| `15` | `,.code-harness.lookup-paths.py` | `resolve_file`, `resolve_folder`, `format_path` | CLI/스크립트용 `file_id` 및 폴더 ID → 실제 디스크 경로 고속 변환기 |
| `16` | `,.code-harness.markdown-ref-policy.py` | `RefIssue`, `rel`, `iter_md_files` | 마크다운 본문 내 깨진 위키링크, 분할 참조 및 산문 인용 규격 감사·정규화 엔진 |
| `17` | `,.code-harness.mkdn.py` | `extract_wikilinks`, `build_wikilink`, `to_wikilink_or_marker` | YAML 프론트매터 분리(`yaml_split`), 위키링크 추출·조립 단일 책임 파서 |
| `18` | `,.code-harness.mobile-folder-healer.py` | `find_vault_root`, `is_protected_canonical_rel`, `normalize_legacy_rel` | 멀티 기기 동기화 과정에서 생기는 비정규 레거시 폴더 경로 탐지 및 정규 리프 자동 치유기 |
| `19` | `,.code-harness.mobile-sync-governor.py` | `find_vault_root`, `discover_and_heal_base_targets`, `should_ban_file_for_mobile` | 모바일·클라우드 동기화 제외 대상 필터링, 34KB 모바일 플러그인 보호 및 Bases 뷰 타깃 자동 복구 거버너 |
| `20` | `,.code-harness.model-lifecycle.py` | `patch_truststore_ssl`, `resolve_hf_local_snapshot`, `avail_commit_gb` | 로컬 AI 모델 메모리 가용량 점검(`avail_commit_gb`), `Local\VaultHeavyModelInferMutex` 직렬화 및 SSL 패치 관리 |
| `21` | `,.code-harness.outcome-verifier.py` | `ExecutionContract`, `VerificationOutcome`, `EscalationReceipt` | 에이전트 작업 실행 계약(`ExecutionContract`) 및 산출물 실존·무결성 기계 검증기 |
| `22` | `,.code-harness.outlink-healer.py` | `now_iso_str`, `log_line`, `load_embedding_cache` | 끊어진 `ids_outlink` 위키링크를 임베딩·레지스트리 기반으로 자동 복구하는 자가 치유기 |
| `23` | `,.code-harness.path-healer.py` | `now_iso`, `explain_resolution`, `resolve_any_path` | 폴더 깊이 오판(`.parents[N]`) 및 이동된 경로를 상시 스캔·복구하는 토폴로지 치유 엔진 |
| `24` | `,.code-harness.plugin.style.engine.py` | `StyleSettingsManager` | 옵시디언 Style Settings 플러그인 CSS 변수 패턴 기반 자동 동기화 엔진 |
| `25` | `,.code-harness.plugin.variable.py` | — | 옵시디언 플러그인 제어용 공통 설정 상수 모듈 |
| `26` | `,.code-harness.preop-backup.py` | `find_vault_root`, `find_zstd`, `ensure_preop_backup` | 대규모 리네임·마이그레이션 직전 볼트 외부 `zstd` 초고속 사전 스냅샷 백업 생성·복원 안전망 |
| `27` | `,.code-harness.py-update-log.py` | `rel`, `sha256_file`, `iter_py_files` | 볼트 내 모든 `.py` 코드의 SHA256 변경 이력을 `919.logs`에 자동 기록하는 코드 감사기 |
| `28` | `,.code-harness.raw-guard.py` | `find_vault_root`, `now_iso`, `today_str` | 표면 폴더(`000.Inbox`~`400.Archive`) 일반 `.md` 생성을 감지해 `941.raw/`로 즉시 이관(`RAW_EXEMPT_PREFIXES`: `200.Docket/220.Work/{221.Mats,222.Drafts,223.Deliverables}` · `400.Archive/410.Library/411.Crawls/` · `400.Archive/480.Publish/482.Github/` · `500.Hub/`)하고 `,.map.*`·`,.base.*` 자동 갱신 |
| `29` | `,.code-harness.recovery-harness.py` | `resolve_vault_root`, `now_iso`, `sha12_bytes` | 비정상 작업 중단·파일 손상 감지 시 체크포인트 및 SHA12 대조 기반 자동 복구 하네스 |
| `30` | `,.code-harness.registry-lock.py` | `RegistryLockTimeout`, `lock_depth`, `registry_lock` | 멀티 에이전트 동시 접근 시 레지스트리 경합을 막는 공유 락(`RegistryLock`) 및 원자적 파일 쓰기(`atomic_write_text`) |
| `31` | `,.code-harness.registry.py` | `load_registry_text`, `save_registry_text`, `update_registry_text` | 레지스트리 마크다운 테이블 로드·저장·인덱싱 단일 책임 모듈 |
| `32` | `,.code-harness.rule-heading-id.py` | `HeadingIssue`, `HeadingRow`, `rel` | `921-800.ruskill` 15편 분자 헌법 헤딩 정합성 및 레거시 앵커 정화 감사기 |
| `33` | `,.code-harness.safety-governor.py` | `resolve_vault_root`, `now_iso`, `get_opensource_stack_status` | `file_id` 등록 중요 파일에 대한 무단 삭제(`unlink`/`rmtree`), 대량 삭제 서킷브레이커 및 위험 명령을 커널 레벨에서 물리 차단(`R-SAFE-01..20`) |
| `34` | `,.code-harness.safety-governor.shadow.py` | `resolve_vault_root`, `now_iso`, `get_opensource_stack_status` | `safety-governor.py` 손상 대비 이중화 섀도우 미러 모듈 (무중단 방어 연속성 보장) |
| `35` | **` ,.code-harness.sentinel.py `** | `resolve_vault_root`, `clamp_escaped_vault_path`, `install_runtime_hooks` | **13-Rail 연동 감시자**: 실수·질책 발생 시 `921-300.corskill/*-blunders.md` + `921.skill` 이중 기록 누락 적발 시 `COMPLIANCE_BLOCKED` 처벌 집행 및 모델 라우팅 감사 |
| `36` | `,.code-harness.setting.accent-color.py` | `AccentColorManager` | 볼트 상태·모드별 옵시디언 강조색(Accent Color) 코어 제어 매니저 |
| `37` | `,.code-harness.setting.graph.engine.py` | `is_knowledge_surface_dir`, `contains_knowledge_surface`, `compute_dynamic_maintenance_exclusions` | 지식 표면 폴더와 유지보수(`900.maintenance`) 폴더를 구분해 그래프 뷰 제외 필터를 동적 계산하는 엔진 |
| `38` | `,.code-harness.skill-resolver.py` | `resolve_skills_for_task`, `get_preloaded_context` | 작업 질의에 맞는 `921.skill` 문서를 시스템 차원에서 자동 탐색·선주입하는 리졸버 |
| `39` | `,.code-harness.skill-standardizer.py` | `sha12_text`, `OnnxCrossEncoderReranker`, `SkillAIStandardizerEngine` | 고밀도 임베딩 + ONNX 리랭커 기반 스킬 문서 구조·메타데이터 표준화 엔진 |
| `40` | `,.code-harness.smoke-verifier.py` | `capture_bg_window`, `ghost_cursor_act`, `run_full_smoke` | 포커스 스틸(`SetForegroundWindow`) 없는 백그라운드 창 캡처(`PrintWindow`) 및 UI 스모크 검증기 |
| `41` | `,.code-harness.stack.py` | `resolve_vault_root`, `load_fault_tolerance`, `get_breaker` | 서킷 브레이커(`CircuitBreaker`) 및 코드 하네스 공통 스택 초기화 로더 |
| `42` | `,.code-harness.test-gate.py` | `GateIssue`, `CommandResult`, `rel` | `911.test` → `912.vein` → `cskill` 3단계 승격 게이트 및 15편 헌법·하네스 핵심 검증 로직 |
| `43` | `,.code-harness.variable.py` | `calculate_next_heading`, `load_file_content` | `VAULT_ROOT` 앵커 탐색 및 `915.code-harness` 전역 경로·상수 단일 진실 공급원(SSOT) |
| `44` | `,.code-harness.virtual-fs.py` | `heal_path`, `VaultMetaPathFinder`, `install` | `VaultMetaPathFinder` 파이썬 임포트 훅 및 이동된 경로 접근을 런타임에 안전 리다이렉트하는 가상 파일시스템 |
| `45` | `,.code-harness.yaml-frontmatter-layout.py` | `LayoutIssue`, `rel`, `clean_frontmatter_boundaries` | 전 도메인 마크다운 YAML 프론트매터 키 순서·경계선 정규화 린터 |
| `46` | `,.code-harness.yaml-rule-drift.py` | `DriftIssue`, `rel`, `issue` | `921-800.ruskill` 15편 헌법과 실제 노트 YAML 속성 간 드리프트(괴리) 전수 탐지기 |
| `47` | `,.code-harness.yaml.py` | `list_frames`, `load_frame`, `now_iso` | `gen_vault_note_from_title()` — PMEST v2 파일명 + 표준 YAML + `941.raw` 라우팅 + `file_id` 원클릭 생성 코어 엔진 |

---

## 5. `.obsidian/` 3-Tier Hard-Fork Plugin Architecture & Zero-Lag Rules

상세 플러그인 설계는 [`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](05-polyglot-kernel-and-obsidian-plugin-architecture.md)를 참조하십시오.

### 5.1. Tier A (자체 제작) & Tier B (독립 하드포크 `R-PLUGIN-FORK-01`) 핵심 플러그인 (11종)

| 순번 | 플러그인 ID | 계층 | 핵심 엔지니어링 역할 |
|:---:|:---|:---:|:---|
| `01` | **`vault-site-hub`** | Tier A | `500.Hub/` 5종 플랫 Bento 포털 + 무료 **Google DeepMind WeatherNext 3** (`WN3→WN2→OM`) 슬림 날씨 스트립 + `0ms` SWR 캐시 + **빈 화면 방지 가드(`R-VSH-BLANK-GUARD-01`)** (`packages/homepage-hub/`) |
| `02` | **`vault-file-tree`** | Tier B | v2/v3 독립 로컬 포크: PMEST v2 4계층 중복 패싯 생략 · Workpaper 9-Kind · 시맨틱폭 가드 · **모바일 34KB 네이티브 분리(`R-MOBILE-PLUGIN-OVERLAY-01`)** |
| `03` | **`safe-startup-mediator`** | Tier A | **4계층 Zero-Lag 컴포지터 방화벽** + `4ms` 프레임 거버너 + **Ghost Bridge (`:27129`)** 무간섭 리로드·DOM 감사 |
| `04` | **`llm-wiki-chat`** | Tier A | `:18793` Read-Only 커널 감옥(`sys.addaudithook`) 연동 로컬 3-Model CoT + Harrier 1024d + Jina Reranker 근거 각주 위키 챗봇 |
| `05` | **`vault-chronology`** | Tier B | 2축 볼트 캘린더 · 루틴/마감 자동 검증 · 우측 사이드바 단일 통합 가드 |
| `06` | **`vault-freedraw-pdf`** | Tier B | 60fps PDF 잉크 필기 · `±8` 페이지 버퍼 · 7-Layer `_merged.pdf` 락 · 3-Way 외부 디스크 병합 |
| `07` | **`memory-palace-3d`** | Tier A | `.glb` 3D 건축 공간 안에 기억술 오브젝트와 표면 텍스트 각인을 배치하는 네이티브 3D 지식의 궁전 |
| `08` | **`media-studio`** | Tier A | RSS 기반 비디오·HLS VOD 통합 플레이어, Live Preview 인라인 시크, `#t=시작,끝` 구간반복, 타임스탬프·스크린샷 삽입 |
| `09` | **`rpg-spaced-repetition`** | Tier A | PMEST v2 노트 타입 기반 FSRS 간격 반복 + 로컬 AI 답변·난이도 자동 채점 + 3D 기억의 궁전 연계 |
| `10` | **`maintenance-filter` & `empty-save-guard`** | Tier A | `900.maintenance`·`941.raw` 독립 토글 필터 및 에디터 경쟁 상태 `0B` 빈 파일 덮어쓰기 원천 차단 |
| `11` | **`vault-upstream-patches`** | Tier A | Tier C 순수 업스트림 플러그인의 업데이트 덮어쓰기 감지 센티널 및 `plugin.perf-compositor-guard.css` 적용 |

### 5.2. 범용 실용 옵시디언 플러그인 11종 패키지 카탈로그 (`packages/obsidian-plugins/` & `packages/spe-chan-obsidian-plugin/`)

| 순번 | 플러그인 ID | 핵심 기능 |
|:---:|:---|:---|
| `01`~`04` | `media-studio` · `llm-wiki-chat` · `vault-site-hub` · `safe-startup-mediator` | RSS/HLS 미디어 노트 스튜디오 · 스페짱 Read-Only 위키 챗(`:18793`) · `500.Hub` Bento + WeatherNext 3 · 4계층 무렉 방화벽(`:27129`) |
| `05`~`08` | `empty-save-guard` · `maintenance-filter` · `native-os-file-drag` · `pdf-power-enhancer` | `0B` 빈 파일 덮어쓰기 차단 · `900`/`941.raw` 독립 토글 필터 · OS 네이티브 파일 드래그 · 대용량 PDF 인용·탐색 가속 |
| `09`~`11` | `media-speed-controller` · `plugin-usage-tracker` · `status-bar-collapse` | 임베드 미디어 재생속도 단축키 제어 · 플러그인 사용 빈도/부하 계측 · 상태표시줄 원클릭 접기 가드 |

### 5.3. Tier C 보편 커뮤니티·코어 추천 플러그인 (12종)

| 분류 | 추천 플러그인 ID | 볼트 아키텍처 내 활용 목적 |
|:---|:---|:---|
| **구조·데이터베이스** | `folder-notes`, 코어 `Bases`, `dataview`, `tag-wrangler` | 표면 폴더 `{folder}.md` 안내판 + `941.raw` 노트의 실시간 표/카드 데이터베이스 뷰 |
| **작업·일정 관리** | `obsidian-tasks-plugin`, `obsidian-kanban`, `calendar-bases`, `chronos` | `200.Docket` 작업(`220.Work`)·마감·타임라인(`230.Timeline`)·칸반 보드 시각화 |
| **시각화·다이어그램** | `obsidian-excalidraw-plugin`, `drawio-obsidian`, `floating-toc`, `obsidian-footnotes` | 아키텍처 스케치, SVG 다이어그램, 장문 목차 탐색, 학술 각주 관리 |

### 5.4. `.obsidian/` 코어 설정 운영 4대 철칙
1. **표면 뷰(`{folder}.md` + `,.map.*` + `,.base.*`)와 본문(`941.raw`) 물리 분리**: 파일 탐색기 트리가 대량 노트로 마비되지 않도록 표면 폴더는 안내판과 데이터베이스 뷰만 렌더링 (`500.Hub/` 플랫 5포털 · `220.Work/{221.Mats,222.Drafts,223.Deliverables}` · `411.Crawls/` · `482.Github/` 예외).
2. **하드포크 격리 & 모바일 34KB 분리 (`R-PLUGIN-FORK-01` · `R-MOBILE-PLUGIN-OVERLAY-01`)**: 커스텀 개조 플러그인은 독립 ID로 포크해 `Update All` 충돌을 영구 차단하고, 모바일 경량 빌드는 **`916.tools/mobile-plugins/`**에 분리 보관.
3. **Electron `Partitions` 보존 원칙**: 캐시 정리 시 `IndexedDB` 및 순수 Chromium 캐시만 정리하고, 플러그인 활성화 토큰이 담긴 `Partitions` 폴더는 절대 이동·삭제하지 않아 Restricted Mode 초기화 사고를 원천 방지.
4. **Zero-Lag 컴포지터 & Data-Race 가드 (`R-UI-04` · `R-DATA-RACE-01`)**: 전역 `backdrop-filter` `0건`, 실행 중 플러그인 `data.json` 수정 전 Ghost Bridge `:27129` `disableOnly:true` 선행 언로드.

---

## 6. Isolated Browser, Remote Queue, 3-Way Sync & Off-Vault Encrypted Backup

| 영역 | 권장 구성 패턴 | 핵심 아키텍처 및 안전 수칙 |
|:---|:---|:---|
| **에이전트 전용 격리 브라우저** | Dedicated MCP/CDP Browser (`:9210` / `:9110`) | • 사용자의 일상 브라우저와 프로필·프로세스를 100% 분리(`R-SAFE-14`, `taskkill` 금지)<br/>• 모든 자동화는 백그라운드 탭에서만 수행하여 사용자 창 포커스 탈취 `0건` 보장 |
| **브라우저 북마크 동기화** | `bookmark-obsidian-sync.py` + `Search-First` 사이드패널 | • 북마크 벡터 검색 + 백그라운드 본문 수집 + 실시간 웹 검색 병렬 결합<br/>• 브라우저 북마크 폴더 ↔ 옵시디언 폴더 1:1 양방향 동기화 |
| **비동기 원격 작업 큐** | `931.session/.../.remote/pending` + `remote-bridge.py` | • 모바일/외부 기기에서 파일 드롭 또는 웹훅으로 작업 지시를 투입하면 로컬 멀티 CLI가 실행 후 `400.Archive/480.Publish/`로 결과 배출 |
| **3중 실시간 동기화** | **Git** + **P2P/Cloud Sync Mirror** + **Pre-Op Snapshot** | • **Git**: 싱글톤 락 데몬(`sync.git.py`)을 통한 버전 관리 및 롤백<br/>• **외부/모바일 미러**: `_inbox/` 실시간 미러링 (**절대 Move/삭제 금지, Copy-Only 불변 원칙**)<br/>• **사전 스냅샷**: 대규모 마이그레이션 직전 볼트 외부 `preop-backup.py`(`zstd`) 자동 백업 |
| **외부 물리 분리 보안 금고** | `<EXTERNAL_PRIVATE_VAULT>` + `AES-256` + `OS ACL` | • 민감 금융·복구키·인증서는 메인 볼트 바깥 디렉터리로 물리 분리하여 Git·AI 훅 노출 원천 차단<br/>• 파일명 헤더 암호화(`7-Zip -mhe=on` 또는 `Kopia` 암호화 스냅샷) + OS ACL 접근 잠금 이중화 |
