---
title: "Vault Global Constitution (GEMINI.md)"
type: "cli"
version: "3.0.0"
---
# Obsidian LLM-Wiki OS — Gemini / Antigravity Global Instructions & Lazy Load Map (v3.0.0)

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
3. **표면 뷰와 `941.raw` 본문 물리 분리**: `100.Atlas`, `200.Docket`(`220.Work/222.Drafts` 제외), `300.Field`, `400.Archive`(`411.Crawls`·`482.Github` 제외) 표면 폴더에는 폴더 노트·맵·베이스·`AGENTS.md`만 유지하며 일반 `.md` 노트는 `900.maintenance/940.llm-wiki/941.raw/<원래경로>/`에 생성합니다(`500.Hub/` 예외).
4. **4언어 폴리글롯 가속 & 영구 폴더 `file_id` 해석 (`folder-resolver.py`)**: Rust(`912-002.rs`), Go `vault-hub`(`912-003.go`, `:17940`), Node ESM(`912-004.mjs`), Python(`912-001.py`) 역할 분리 및 O(1) 폴더 `file_id` 해석을 준수합니다.
5. **전용 단축 도구 & Turbo Hybrid 1순위**: `twiki`, `tgrep`, `hsearch`, `hsolve`, `hskill`, `hroute`, `tskeleton`, `tslice`, `tid`, `tlinks`, `tsha`, `tdiff`, `tcheck`(10-Layer), `tpoly`, `vhub`, `truskill`, `tfastgrep`, **`gscan`**.
6. **PMEST v2 · `921-500.utrskill` · `921-800.ruskill`**: `921-800.ruskill` (15편 분자 헌법) > `921-500.utrskill` (우산 컨트롤 플레인) > 루트/CLI 지침 > 하위 스킬 순서를 따릅니다.
7. **10-Layer `tcheck` · 13-Rail Blunder Guard · `gscan` 5-Layer Git Pre-Push Gate**: 공개 배포 전 `gscan` (Gitleaks + TruffleHog + `noreply` 강제 + `audit_public_release.py --strict-layer5`) 통과 및 Rail 9 훅 우회 차단을 필수로 강제합니다.
8. **3단계 작업 파이프라인 · No-Console-Flash · 격리 브라우저**: `220.Work/{221.Mats → 222.Drafts → 223.Deliverables}` → `400.Archive/480.Publish/` 출고 흐름, `CREATE_NO_WINDOW (0x08000000)` 무창 실행, 격리 브라우저(`:9210`) 원칙을 준수합니다.
