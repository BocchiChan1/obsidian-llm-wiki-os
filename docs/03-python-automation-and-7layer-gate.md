# 03. 보편 폴리글롯·Python 자동화 도메인 · `VaultCli` 치트시트 · 10-Layer `tcheck` · 13-Rail Blunder Guard & `gscan` (v3.1.0)

> 본 문서는 클라우드 토큰을 85~95% 절감하는 **`VaultCli` 17종 + 폴리글롯/보안/플릿 심(`tpoly`, `vhub`, `truskill`, `tfastgrep`, `gscan`, `tfleet`)**, 불량 코드의 본진 유입을 원천 차단하는 **`911.test` 10-Layer 오픈소스 코드 승격 게이트(`tcheck`)**, 실시간 **`13-Rail` Blunder Guard (`blunder-guard.py` + `sentinel.py` + Rail 9 Anti-Bypass) & OSK**, **`gscan` 5-Layer Git Pre-Push 보안 게이트**, **`tpoly` + 12-Test Adversarial Shadow Diff Oracle**, 그리고 `912-001.py/`의 **보편 27대 자동화 도메인 아키텍처**(`220.Work/222.Drafts` 9-Kind 모듈라이저 · Lean-Math 원자 `.canvas` 분해기 · Turbo Hybrid 검색 포함) 명세서입니다. (`v3.1.0` 상세: [`docs/08`](08-v3-architecture-and-security-gate-guide.ko.md))

---

## 1. `VaultCli` 17종 핵심 단축 명령어 + 6종 폴리글롯·보안·플릿 심 완전 레퍼런스

`VaultCli` 래퍼, `912-001.py/,.py.cli.token-tools.py`, Rust `vault-rs.exe`, Go `vault-hub.exe`로 즉시 실행되는 표준 CLI 도구군입니다.

| 카테고리 | 단축 명령 | 내부 연결 엔진 | 핵심 동작 및 토큰·시간 절감 효과 |
|:---|:---|:---|:---|
| **로컬 AI 검색·결심 (6종)** | `twiki "<질의>" [--top 6]` | 로컬 **3-Model CoT** + `942.wiki` | 클라우드 토큰 `0원`으로 온톨로지 위키 허브 + 1-hop 아웃링크 요약 브리핑 |
| 로컬 AI 검색·결심 | `tgrep "<질의\|심볼>" [--top 6]` | 로컬 3-Model CoT + Python AST + `LanceDB` | 무차별 `grep` 대신 정확한 함수·섹션 줄 번호(`Lstart-Lend`)와 `tslice` 명령 반환 |
| 로컬 AI 검색·결심 | `hsearch "<질의>" [--table auto]` | `Turbo Hybrid` (`bm25s`+PPR+RRF) + `Harrier-OSS-v1-0.6B` + `LanceDB` + `Jina-Reranker-v3.5` | 위키·스킬·헌법·문서 노드 하이브리드 시맨틱·그래프 검색 (`VAULT_NO_TURBO_HYBRID=1` 즉시 롤백) |
| 로컬 AI 검색·결심 | `hsolve "<질의>" [--execute]` | 임베딩 + `OpenDecider-small` (`P>=0.85`) | 신뢰도 85% 이상(`sharp`) 시 LLM 개입 없이 매칭된 `.py` 스크립트 즉시 자동 실행 |
| 로컬 AI 검색·결심 | `hskill "<질의>" [--top 5]` | `skills_compact.lance` | 현재 작업에 필요한 `921.skill` 매뉴얼과 `code_id` 연결 스크립트 선별 |
| 로컬 AI 검색·결심 | `hroute "<질의>" [--fast]` | `OpenDecider` + `922.baking` | 작업 성격에 맞는 상위 베이킹 프롬프트 및 실행 모드(`sharp`/`split`) 라우팅 |
| **마이크로 자동화 (4종)** | `houtlink <파일> [--apply]` | `outlink.by-embedding.py` | YAML `ids_outlink`, `rule_id`, `skill_id`, `code_id` 임베딩 기반 자동 채움 |
| 마이크로 자동화 | `hspec <파일>` | `skill-standardizer.py` | 스킬/규칙 문서 상단 `skill_spec` / `rule_spec` 머신 리더블 블록 자동 생성 |
| 마이크로 자동화 | `hclassify <제목> [--body "..."]` | `harrier-decider.py` | 신규 노트의 PMEST `personality`, `tags`, 목적지 폴더, 아웃링크 자동 판별 |
| 마이크로 자동화 | `hcode <파일>` | `skill-resolver.py` | 스킬·규칙 문서에 대응하는 `912-001.py` 실행 스크립트 자동 매칭 |
| **구조 슬라이스·검수 (7종)** | `tskeleton <파일> [--max-lines 80]` | `vault-rs` / `token-tools.py` | 파일 전체 로드 없이 YAML 요약 + 헤딩 트리 / Python 클래스·함수 줄 번호만 추출 (**90% 토큰 절감**) |
| 구조 슬라이스·검수 | `tslice <파일> <섹션\|시작:끝>` | `vault-rs` / `token-tools.py` | 필요한 헤딩 섹션이나 함수·줄 범위만 핀셋 추출 |
| 구조 슬라이스·검수 | `tid <file_id\|stem>` | Go `vault-hub` (`<2ms`) / `vault-rs` | 10자리 불변 `file_id` ↔ 실제 디스크 파일 경로 O(1) 즉시 변환 |
| 구조 슬라이스·검수 | `tlinks <파일>` | `vault-rs` / `lookup-paths.py` | 문서의 `ids_outlink` 목록이 가리키는 실제 파일 경로 일괄 해석 |
| 구조 슬라이스·검수 | `tsha <파일...>` | `vault-rs` / `token-tools.py` | SHA12/SHA256 + `UTF-8 no BOM` + `LF` 개행 + 줄 수 1줄 즉시 증명 |
| 구조 슬라이스·검수 | `tdiff [--stat]` | `vault-rs` 초경량 Git 요약기 | 토큰 폭탄 없는 변경 파일·라인 통계 요약 |
| 구조 슬라이스·검수 | **`tcheck <파일> [--autofix] [--promote]`** | `test.protocol-gate.py` | **10-Layer 오픈소스 정적·동적·복잡도·퍼징 검수 및 4언어 `912.vein/` 승격 게이트** |
| **폴리글롯·커널 심 (4종)** | **`tpoly build-all --prune-debug`** | `polyglot.build-and-prune.py` | Rust(`%TEMP%\vault-rs-target`) + Go 통합 린트·테스트·릴리스 빌드·디버그 정리 |
| 폴리글롯·커널 심 | **`vhub <query\|daemons>`** | Go `vault-hub.exe` (`:17940`) | `<2ms` 인메모리 캐시 조회(`/id`, `/health`, `/home-stats`) 및 상주 데몬 RAM 감사(`/daemons`) |
| 폴리글롯·커널 심 | **`truskill [--json\|--limit 50]`** | Rust `vault-audit` Coarse-FFI | 15편 분자 헌법(`921-800.ruskill`) 4-존 + `.base` 전수 감사 (`~470ms`, `21.9x–38.6x` 가속) |
| 폴리글롯·커널 심 | **`tfastgrep "<패턴>" [--scope ...]`** | Rust `vault-cli` Rayon 스캐너 | 멀티코어 고속 텍스트·정규식 스캔 (계약 일치 Python 자동 폴백) |
| **보안·플릿 심 (2종)** | **`gscan [status\|scan .\|--deep]`** | `,.py.git.pre-push-guard.py` | **5-Layer Global Git Pre-Push 보안 게이트** (Vault Kill-Switch · `noreply` 강제 · Gitleaks v8 · TruffleHog v3 · `audit_public_release.py` 자동 체인) |
| 보안·플릿 심 | **`tfleet` / `tmaster`** | Unified Domain Supervisor Fleet | 멀티 테마 도메인 슈퍼바이저 플릿 상태 집계 및 Mission Control(`:17945`) 연동 |

---

## 2. `911.test` 10-Layer 코드 승격 게이트(`tcheck`) · `13-Rail` Blunder Guard · OSK

### 2.1. 10-Layer `tcheck` 검수 파이프라인 & 3단계 승격 프로토콜 (`R-VEIN-01`)

신규·수정 코드는 반드시 **`911.test/` 스테이징(FAIL→PASS 로그) → `tcheck` 10-Layer 통과 → `912.vein/`(`912-001.py` / `912-002.rs` / `912-003.go` / `912-004.mjs`) 승격 및 `921-000.cskill` 자동 생성**의 3단계 게이트를 거쳐야 합니다.

| 계층 | 검수 엔진 / 규칙 | 핵심 차단 대상 및 산출 증빙 |
|:---:|:---|:---|
| **Layer 1** | `ast.parse` + `py_compile` | Python 문법 오류, 들여쓰기 파손, 깨진 바이트 시퀀스 1차 차단 |
| **Layer 2** | Vault Encoding & Hook Guard | `UTF-8 (no BOM)` + `LF` 개행, `encoding="utf-8"` 누락, PowerShell/OS 호환성 결함 차단 |
| **Layer 3** | `Ruff` (`911.test/.ruff.toml`) | `E9`, `F`(미정의 심볼), `B`(Bugbear), `PLE`(Pylint Errors), `RUF` 결함 패턴 린트 |
| **Layer 4** | `Pyflakes` + `Mypy` | 교차 심볼 검증 및 정적 타입·`None` 역참조·속성 불일치 탐지 |
| **Layer 5** | `Bandit (-lll)` + `Vulture (>=90%)` | 고위험 AST 보안 취약점(셸 인젝션·약한 해시·시크릿) 차단 및 데드코드 탐지 |
| **Layer 6** | `Pytest` / `--help` Smoke Gate | 실제 단위/스모크 테스트 통과 확인 및 `911.test/,.test.log.<slug>-{pass\|fail}.txt` 자동 발급 |
| **Layer 7** | Historical Failure Guard (`R-PY-01..10`, `R-SAFE-01..05`) | 역대 볼트 파이썬 실패 패턴(`CREATE_NO_WINDOW` 누락, `.parents[N]` 하드코딩, `_inbox` Move, `file_id` 삭제 시도 등) 정적 차단 |
| **Layer 8** | AST Taint & Dynamic Loader Guard (`R-PY-11..24`) | 콤마 경로 동적 임포트 `sys.modules` 선등록 누락(`R-PY-11`), 대량 변이 루프 오염, 라이브 폴더 경로 하드코딩(`R-PY-24`), 레거시 모델 호출(`R-PY-23`) 차단 |
| **Layer 9** | `Radon` (CC/MI) + Contract Hazard Gate | 모든 함수의 McCabe 순환 복잡도(Cyclomatic Complexity) 및 유지보수성 지수(MI) 경고·분해 유도 |
| **Layer 10** | `Hypothesis` Property-Based Adversarial Path Fuzzing + PEP 578 Audit | 유니코드 NFC/NFD·공백·특수문자·경계 경로 무작위 퍼징 및 감사 훅 샌드박스 무결성 검증 |

### 2.2. 실시간 `13-Rail` + 2 Soft-Rail Blunder Guard (`blunder-guard.py` + `sentinel.py`) & OSK

**OSK(Obsidian Space Kernel)**는 네이티브 `PreToolUse`/`PostToolUse` 훅(`.agents/hooks.json`) 위에서 `<25ms`로 동작하는 **13-Rail 실시간 방화벽**과 `sentinel.py` 감시자를 결합해 실수를 사전에 물리 차단합니다:

| 레일 그룹 | 세부 가드 레일 | 런타임 차단·감시 내용 |
|:---|:---|:---|
| **구조·콘텐츠 보호** | **Rail 1** (H1/H2 차단) · **Rail 2** (경계/퇴역 폴더 재생성 차단) · **Rail 3** (GUARDIAN `>=65%` 축소·모지바케 차단) | 볼트 노트 H1/H2 위반, 퇴역 경로 재생성, 불변 감사 로그 변조, 대량 요약 삭제 원천 봉쇄 |
| **OS·경로 안전** | **Rail 4a** (실물 마우스·위험 셸 차단) · **Rail 4b** (영구 폴더 `file_id` 강제) | `SetCursorPos`/`pyautogui`/`rm -rf`/`git reset --hard`/브라우저 `taskkill` 및 하드코딩 경로 차단 |
| **루프·편집 규율** | **Rail 5** (Doom-Loop 서킷브레이커) · **Rail 6** (Read-Before-Edit) · **Rail 7** (Post-Edit AST/JSON + SHA-256 해시체인) | 반복 핑퐁 루프 중단, 핵심 SSOT 선열람 강제, 편집 직후 구문 검증 및 변조 불가 감사 체인 기록 |
| **도구·토큰·자기보호** | **Rail 8a-c** (도구 우선 / 무차별 `grep` 차단 / `>64KB` 블라인드 리드 차단) · **Rail 9** (하네스 자기보호 & `gscan` Anti-Bypass) | `tskeleton`/`tslice` 강제, `hooks.json` 무력화·`--no-verify`·`core.hooksPath` 우회·개인 이메일 `git config` 덮어쓰기 즉시 차단 |
| **동적 규칙·회고** | **Rail 10a-b** (동적 T1 코드·시크릿 푸시 차단 & `R-SAFE-20`) · **Rail 11** (Active Post-Reflexion + `node --check`) · **Soft 2종** | `git push` 시크릿 유출 차단, 표면 `.md` 오염 방지, JS 구문 검사 및 `921-300.corskill` 블런더 미기록 시 `sentinel.py` `COMPLIANCE_BLOCKED` 집행 |

### 2.3. `tpoly` 통합 폴리글롯 빌드 · 12-Test Adversarial Shadow Diff Oracle · 즉시 롤백

```powershell
# 1. Rust (외부 %TEMP%\vault-rs-target 강제) + Go 통합 린트·테스트·배포·디버그 아티팩트 정리
tpoly build-all --prune-debug

# 2. Rust vs 순수 Python 12-Test Adversarial Shadow Diff + Go Hub E2E 오라클 검증 (선택 설계 참조)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rust.shadow-diff-oracle.py

# 3. 장애·회귀 의심 시 환경변수 1개로 즉시 순수 Python 정본으로 무중단 롤백
$env:VAULT_NO_RUST = "1"
```

### 2.4. 표준 `.ruff.toml` 설정 (`910.codey/911.test/.ruff.toml`)

```toml
# 911.test Open-Source Automated Error Detection Config (Ruff)
target-version = "py312"
line-length = 140

[lint]
# F = Pyflakes (undefined names, unused/missing imports, syntax errors)
# E9 = AST/Syntax errors
# B = flake8-bugbear (mutable defaults, loop variable capture, bug patterns)
# PLE = Pylint Errors (bad argument counts, nonlocal/global errors)
# RUF = Ruff-specific bug detection rules
select = ["F", "E9", "B", "PLE", "RUF012", "RUF013", "RUF015"]
ignore = ["F401", "B007", "B904", "B905"]
```

---

## 3. `912-001.py/` 보편 27대 자동화 도메인 아키텍처 카탈로그

> **기본 탑재 스크립트(22종) vs. 전체 27대 도메인 네이밍 블루프린트**: 본 저장소의 `900.maintenance/910.codey/912.vein/912-001.py/`에는 핵심 **22개 Python 스크립트**(`agy.hook.blunder-guard`, `agy.hook.enforce-hydrogen`, `agy.hook.intent-trigger`, `audit.ruskill-and-py-tools`, `cli.install-vaultcli-shims`, `cli.token-tools`, `git.pre-push-guard`, `intent.constraint-gate`, `llm-wiki.engine`, `llm-wiki.lexical-index`, `llm-wiki.recheck-tracker`, `outbox.map-sync`, `plugin.llm-wiki-readonly-chat`, `polyglot.build-and-prune`, `rag.registry-engine`, `registry.register-path`, `rename.folder`, `rename.vault`, `spe-chan.maintenance-governor`, `spe-chan.md-rule-healer`, `sync.cli`, `test.protocol-gate`, `vault.agents-map` 중 현역 핵심)가 기본 탑재되어 있습니다 *(구 `spe-chan.personal-rsi` 및 `embedding.auto-sync`는 `v3.3.1`에서 퇴역)*. 아래 표의 나머지 스크립트명은 대규모 확장 시 동일한 `,.py.<domain>.<action>.py` 규약을 따르는 **레퍼런스 설계 패턴**입니다.

모든 파이썬 스크립트는 **` ,.py.<domain>.<action>.py `** 명명 규약과 `@spec-list` 메타데이터 계약을 따릅니다.

| 순번 | 도메인 키 (`<domain>`) | 대표 스크립트 네이밍 패턴 (`912-001.py/`) | 보편 자동화 역할 |
|:---:|:---|:---|:---|
| `01` | **`llm-wiki`** | `,.py.llm-wiki.engine.py`, `,.py.plugin.llm-wiki-readonly-chat.py` | `941.raw` 스캔, `942.wiki` 허브 컴파일, `:18793` Read-Only 3-Model CoT 챗봇 데몬 |
| `02` | **`rag-registry`** | `,.py.rag.registry-engine.py`, `,.py.embedding.memory.py` | 0-AI 아웃링크 RAG v3 샤드 빌드·검색, 선택형 768d NPZ 블런더 검색 |
| `03` | **`rag`** | `,.py.rag.chunker.py`, `,.py.rag.cli.py`, `,.py.rag.actions.py` | 마크다운 헤딩 기반 의미 청킹 및 Turbo Hybrid (`bm25s` + Hub-Damped PPR + 3-Way RRF) RAG 검색 액션 |
| `04` | **`outlink`** | `,.py.outlink.by-embedding.py`, `,.py.outlink.common.py`, `,.py.outlink.code-wikilink.purge.py` | 임베딩 기반 `ids_outlink` 자동 추천 및 코드 블록 오탐 위키링크 정리 |
| `05` | **`registry`** | `,.py.registry.register-path.py`, `,.py.registry.fast-rebuild.py`, `,.py.registry.ghost-outlink-healer.py` | 10자리 불변 `file_id` 발급, 인덱스 재빌드, 끊어진 아웃링크 자동 치유 |
| `06` | **`yaml`** | `,.py.yaml.mistake.py`, `,.py.yaml.bulk.update.py`, `,.py.yaml.required-check.py` | YAML 프론트매터 일괄 검증·갱신 및 `921-300.corskill` 통합 블런더 표준 기록 |
| `07` | **`rename`** | `,.py.rename.guardian.py`, `,.py.rename.folder.py`, `,.py.rename.vault.py` | 단일패스 최장일치 대량 안전 리네임(SHA-256 롤백 매니페스트), 폴더·파일 원자 치환 |
| `08` | **`folder`** | `,.py.folder.init.py`, `,.py.folder.discover.py`, `,.py.code.file-id-path-enforcer.py` | 폴더 노트 초기화, 폴더 트리 탐색, **영구 폴더 `file_id` 전 언어 무하드코딩 강제** |
| `09` | **`audit`** | `,.py.audit.ruskill-and-py-tools.py`, `,.py.audit.ids-outlink-map.py`, `,.py.audit.body-structure.py` | 15편 헌법 준수 감사(Rust Coarse-FFI 연동), 아웃링크 무결성 검증, 문서 구조 린트 |
| `10` | **`rule`** | `,.py.rule.fix.encoding-bulk.py`, `,.py.rule.fix.clean-yaml-v2.py` | `UTF-8 no BOM + LF` 일괄 교정 및 15편 헌법 위반 자동 수정 |
| `11` | **`test`** | `,.py.test.protocol-gate.py`, `,.py.test.smoke-runner.py` | `911.test` **10-Layer** 정적·동적·복잡도·퍼징 승격 게이트(`tcheck`) 및 스모크 테스트 |
| `12` | **`polyglot` / `rust`** | `,.py.polyglot.build-and-prune.py`, `,.py.rust.shadow-diff-oracle.py` | **`tpoly` Rust+Go 통합 빌드·디버그 정리** 및 **12-Test Adversarial Shadow Diff Oracle** |
| `13` | **`skill`** | `,.py.skill.ai-standardizer.py`, `,.py.skill.code-freshness.py`, `,.py.skill.body-links.fill.py` | 8계층 스킬(`921-000`~`921-500.utrskill`~`921-800.ruskill`) 메타데이터 표준화, 연결 `.py` 신선도 검증, 본문 참조 링크 자동 연결 |
| `14` | **`baking`** | `,.py.baking.decider.py`, `,.py.baking.create.py` | `OpenDecider` 기반 작업 목적별 진입 프롬프트(`922.baking`) 자동 라우팅 |
| `15` | **`memory`** | `,.py.memory.harness.py`, `,.py.memory.checkpoint.py` | `921-300.corskill/*-blunders.md` + `921.skill` 이중 자동 캡처(`auto-capture`) 및 체크포인트 롤백 |
| `16` | **`sync`** | `,.py.sync.cli.py`, `,.py.sync.git.py`, `,.py.home.sync-dashboard.py` | `921.skill` 단일 루트(`VAULT-SKILL-921-ONLY-01`) CLI 연동, 싱글톤 Git 자동 동기화, **`500.Hub/` KPI 동기화** |
| `17` | **`backup`** | `,.py.backup.snapshot.py`, `,.py.backup.archive-tar.py` | 볼트 외부 증분 중복제거 스냅샷 백업 및 병렬 `.zst` 아카이빙 |
| `18` | **`graph`** | `,.py.graph.color-and-map.py`, `,.py.graph.semantic-note-links.py` | 도메인별 자동 아웃링크 지도(`,.map.*`) 생성 및 그래프 색상 매핑 (`500.Hub` 연동) |
| `19` | **`base`** | `,.py.base.generate.py` | 각 표면 폴더의 옵시디언 Bases(`.base`) 데이터베이스 뷰 자동 생성 |
| `20` | **`workpaper`** | **` ,.py.workpaper.modularizer.py `** | **`200.Docket/220.Work/222.Drafts` 9-Kind 모듈라이저**: `wp-hub`~`wp-archive` 분류, `_VerNN` 표준화, `.pdf.annot.json` 원자 보호 |
| `21` | **`canvas`** | **` ,.py.canvas.lean-math-decomposer.py `**, `,.py.canvas.merge-modules.py` | **Lean-Math 4-엔진 원자 `.canvas` 분해기** (`pylatexenc`·`MathML`·`SRE`·`SymPy` 12-Gate 완결성 감사) |
| `22` | **`md` / `pdf`** | `,.py.md.heading-restructure.py`, `,.py.pdf.convert.to-md.py`, `,.py.pdf.merge-annotations.py` | 마크다운 헤딩 계층 정규화, PDF 텍스트 추출 및 사이드카 필기 주석 무손실 병합 |
| `23` | **`cli`** | `,.py.cli.token-tools.py`, `,.py.cli.install-vaultcli-shims.py` | 17종 토큰 절감 CLI + 폴리글롯/커널 심 통합 설치·관리 |
| `24` | **`agent`** | `,.py.agent.handoff-trigger.py`, `,.py.agent.workspace-sync.py`, `,.py.agent.logger.py` | 6-패널 멀티 CLI 핸드오프, `Alt+M` live steer 스필, `932.tasks` 자동 로깅, 세션 감사 |
| `25` | **`hook`** | `,.py.agy.hook.blunder-guard.py`, `,.py.agy.hook.enforce-hydrogen.py`, `,.py.intent.constraint-gate.py` | 네이티브 `PreToolUse`/`PostToolUse` **13-Rail Blunder Guard**, 모델 라우팅 강제, 제약 위반 차단 |
| `26` | **`observability` / `system`** | `,.py.observability.summary.py`, `,.py.maintenance.autonomous-loop.py`, `,.py.vault.agents-map.py`, `,.py.outbox.map-sync.py` | 에이전트 원장 집계, 자율 표면 무결성 감시 루프, `VAULT.md` + 7 L1 `*/AGENTS.md` 계약 검증, `400.Archive/480.Publish` 출고 동기화 |
| `27` | **`git` (Security Gate)** | **` ,.py.git.pre-push-guard.py ` (`gscan`)** | **5-Layer Global Git Pre-Push / Pre-Commit 보안 게이트**: Private Vault Kill-Switch · `noreply` 강제 · Gitleaks v8 · TruffleHog v3 · `scripts/audit_public_release.py` 자동 체인 |
