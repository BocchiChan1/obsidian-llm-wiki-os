---
title: "Vault Global Constitution (AGENTS.md)"
type: "cli"
version: "3.0.0"
---
# Obsidian LLM-Wiki OS — Global Agent Instructions & Lazy Load Map (v3.0.0)

### 0. Lazy Load Map (`규칙 갱생` — 도메인 작업 시 해당 L1 `AGENTS.md` 단 1개만 열람)

루트 헌법은 전역 안전 프로토콜만 보유합니다. 세부 폴더 작업 시 전 트리를 스캔하지 말고 아래 **L1 `AGENTS.md`**만 지연 로딩하십시오.

| 작업 도메인 | 열람할 L1 헌법 파일 |
|:---|:---|
| 임시 수집 · 직통 Raw 분류 | `000.Inbox/AGENTS.md` |
| 영구 지식 도서관 (`110`·`120` 순수 학문 · `140.Unproven` · `150.Practice`) | `100.Atlas/AGENTS.md` |
| 루틴 · 3단계 작업 파이프라인(`220.Work/{221.Mats,222.Drafts,223.Deliverables}`) · 타임라인 | `200.Docket/AGENTS.md` |
| 장기 집중(`310.Focus`) · 관심·실천 라운지(`320.Lounge`) | `300.Field/AGENTS.md` |
| 불변 원본 아카이브(`410.Library` · `420.Visuals` · `470.Finals` · `490.logs`) | `400.Archive/AGENTS.md` |
| 최종 검증 산출물 · 공개 배포 단일 출고장 (`481.Deliverables` · `482.Github`) | `400.Archive/480.Publish/AGENTS.md` |
| 최상위 UI Bento 멀티 홈페이지 허브 (5종 플랫 포털) | `500.Hub/AGENTS.md` |
| 4언어 폴리글롯 커널 · 47+ 하네스 · `921-500.utrskill` · `921-800.ruskill` · LLM-Wiki | `900.maintenance/AGENTS.md` |
| CLI 네이티브 스킬 미러 & `PreToolUse` 훅 인덱스 | `.agents/AGENTS.md` |

## 전역 핵심 프로토콜 (Core Protocols)

1. **GUARDIAN (무삭제 원칙)**: 기존 지식·데이터의 임의 삭제·요약 축소 금지. 수정 전 반드시 대상 섹션을 먼저 확인(`tskeleton` → `tslice`).
2. **인코딩 표준**: 모든 `.md`·`.py`·`.rs`·`.go`·`.mjs`·`.json`·`.yaml` 파일은 **`UTF-8 (no BOM)` + `LF`** 개행을 엄수 (`tsha <파일>`로 검증; `.bat`만 ASCII+CRLF).
3. **표면 뷰와 `941.raw` 본문 물리 분리 & `v3.0.0` 명명 정책**:
   - `100.Atlas`, `200.Docket`(`220.Work/222.Drafts` 제외), `300.Field`, `400.Archive`(`410.Library/411.Crawls` 및 `480.Publish/482.Github` 제외) 표면 폴더에는 `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md`만 유지하며, 일반 마크다운(`.md`) 노트는 `900.maintenance/940.llm-wiki/941.raw/<원래경로>/`에 생성합니다(`500.Hub/` 예외).
   - `R-FOLDER-PARENT-NUM-03`: 부모 카테고리 폴더는 PascalCase(`100.Atlas`, `220.Work`), 번호 리프(`001`/`002`/`003`) 및 `logs` 폴더는 소문자 고정을 권장하며, `vault-profile.json`을 통해 `v2.0.x` 볼트와도 역호환됩니다.
4. **4언어 폴리글롯 가속 & 영구 폴더 `file_id` 해석 (`folder-resolver.py`)**:
   - **Rust(`912-002.rs`)** 4-크레이트 워크스페이스(`vault-rs`/`vault_accel` PyO3 Coarse-FFI, `VAULT_NO_RUST=1` 즉시 파이썬 폴백), **Go(`912-003.go`)** `vault-hub` 상주 캐시·관제 허브(`:17940`), **Node.js ESM(`912-004.mjs`)** 플러그인·모바일 빌드, **Python(`912-001.py`)** AI/ONNX/LanceDB 글루로 역할을 분리합니다.
   - 코드 내 하드코딩 폴더 리터럴을 금지하고 `folder-resolver.py` + `,.json.folder-file-id-map.json` 기반 O(1) 영구 폴더 `file_id` 해석을 사용합니다.
5. **무분별한 전 트리 `grep` / 전체 `Read` 금지 — 전용 단축 도구 & Turbo Hybrid 1순위**:
   - 로컬 AI·벡터 검색(3-Model CoT + Turbo Hybrid `bm25s` + SciPy CSR Hub-Damped PPR + 3-Way RRF + Harrier 1024d + LanceDB + Jina Reranker + OpenDecider): `twiki`, `tgrep`, `hsearch`, `hsolve`, `hskill`, `hroute`
   - 마이크로 자동화: `houtlink`, `hspec`, `hclassify`, `hcode`
   - 토큰 90% 절감 열람·폴리글롯·보안·검수: `tskeleton`, `tslice`, `tid`, `tlinks`, `tsha`, `tdiff`, `tcheck`(10-Layer), `tpoly`, `vhub`, `truskill`, `tfastgrep`, **`gscan`**
6. **PMEST v2 + UDC 단일 기호 파일명 규격 · `921-500.utrskill` 우산 계층 · `921-800.ruskill` 15편 분자 헌법**:
   - 공식: `,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][@{방법론_또는_정보성종류}].{역할type}.md`
   - 권위 위계: `921-800.ruskill` (15편 분자 헌법 SSOT) > `921-500.utrskill` (최상위 우산 컨트롤 플레인) > 루트/CLI 지침 > 하위 스킬(`921-000.cskill`..`921-400.wfskill`) · `922.baking`.
7. **10-Layer `tcheck` · 13-Rail Blunder Guard · Global Git Pre-Push Security Gate (`gscan`)**:
   - 모든 신규·수정 코드는 `911.test/`에서 **10-Layer `tcheck`** 통과 후 `912.vein/`으로 승격하며, 실수 재발 방지는 `921-300.corskill/*-blunders.md` 단일 SSOT에 기록합니다.
   - 공개 GitHub 배포 전 **`gscan`** (`912-001.py/,.py.git.pre-push-guard.py`: Private Vault Kill-Switch → `noreply` 이메일 강제 → Gitleaks → TruffleHog → `scripts/audit_public_release.py --strict-layer5`) 통과 및 Rail 9 훅 우회 차단을 필수로 강제합니다.
8. **최종 산출물 출고 일원화 · No-Console-Flash · 격리 브라우저 원칙**:
   - 작업물은 `200.Docket/220.Work/{221.Mats → 222.Drafts → 223.Deliverables}` 3단계 파이프라인으로 관리하고, 최종 대외 출고·공개 배포 정본은 `400.Archive/480.Publish/{481.Deliverables,482.Github}`에 배치합니다.
   - 백그라운드 데몬은 콘솔 깜빡임을 원천 차단(`pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + 무창 래퍼)하고, 웹 자동화는 에이전트 전용 격리 브라우저(MCP `:9210` / CDP `:9110`)만 사용합니다.
