---
title: "Vault Global Constitution (AGENTS.md)"
type: "cli"
version: "2.0.0"
---
# Obsidian LLM-Wiki Vault — Global Agent Instructions & Lazy Load Map (v2.0.0)

### 0. Lazy Load Map (`규칙 갱생` — 도메인 작업 시 해당 L1 `AGENTS.md` 단 1개만 열람)

루트 헌법은 전역 안전 프로토콜만 보유합니다. 세부 폴더 작업 시 전 트리를 스캔하지 말고 아래 **L1 `AGENTS.md`**만 지연 로딩하십시오.

| 작업 도메인 | 열람할 L1 헌법 파일 |
|:---|:---|
| 임시 수집 · 직통 Raw 분류 | `000.inbox/AGENTS.md` |
| 영구 지식 도서관 (46개 학문 리프 · 인문 · 직무) | `100.vault/AGENTS.md` |
| 루틴 · 실시간 작업지(`221.workpaper` 9-Kind) · 타임라인 | `200.plan/AGENTS.md` |
| 장기 프로젝트(`310`) · 관심·실천 영역(`320`) | `300.areas/AGENTS.md` |
| 비-마크다운 원본 보존소 (`Copy-Only`) | `400.resource/AGENTS.md` |
| 최종 검증 산출물 · 공개 배포 단일 출고장 (`481` · `482`) | `400.resource/480.outbox/AGENTS.md` |
| 최상위 UI Bento 멀티 홈페이지 허브 (5종 플랫 포털) | `500.hub/AGENTS.md` |
| 코드(4언어 폴리글롯) · 47대 하네스 · 15편 헌법 · LLM-Wiki | `900.maintenance/AGENTS.md` |
| CLI 네이티브 스킬 미러 & `PreToolUse` 훅 인덱스 | `.agents/AGENTS.md` |

## 전역 핵심 프로토콜 (Core Protocols)

1. **GUARDIAN (무삭제 원칙)**: 기존 지식·데이터의 임의 삭제·요약 축소 금지. 수정 전 반드시 대상 섹션을 먼저 확인(`tskeleton` → `tslice`).
2. **인코딩 표준**: 모든 `.md`·`.py`·`.rs`·`.go`·`.mjs`·`.json`·`.yaml` 파일은 **`UTF-8 (no BOM)` + `LF`** 개행을 엄수 (`tsha <파일>`로 검증).
3. **표면 뷰와 `941.raw` 본문 물리 분리**: `100.vault`, `200.plan`(`221.workpaper` 제외), `300.areas`, `400.resource` 표면 폴더에는 `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md`만 유지하며, 일반 마크다운(`.md`) 노트는 `900.maintenance/940.llm-wiki/941.raw/<원래경로>/`에 생성합니다(`500.hub/` 및 `482.github/` 예외). `gen_vault_note_from_title()`과 `raw-guard.py`가 상시 동기화합니다.
4. **4언어 폴리글롯 가속 & 영구 폴더 `file_id` 해석 (`folder-resolver.py`)**:
   - **Rust(`912-002.rs`)** 4-크레이트 워크스페이스(`vault-rs`/`vault_accel` PyO3 Coarse-FFI, `VAULT_NO_RUST=1` 즉시 파이썬 폴백), **Go(`912-003.go`)** `vault-hub` 상주 캐시·관제 허브(`:17940`), **Node.js ESM(`912-004.mjs`)** 플러그인·모바일 빌드, **Python(`912-001.py`)** AI/ONNX/LanceDB 글루로 역할을 분리합니다.
   - 코드 내 하드코딩 폴더 리터럴을 금지하고 `folder-resolver.py` + `,.json.folder-file-id-map.json` 기반 O(1) 영구 폴더 `file_id` 해석을 사용합니다.
5. **무분별한 전 트리 `grep` / 전체 `Read` 금지 — 전용 단축 도구 1순위**:
   - 로컬 AI·벡터 검색(3-Model CoT + Harrier 1024d + LanceDB + Jina Reranker + OpenDecider): `twiki`, `tgrep`, `hsearch`, `hsolve`, `hskill`, `hroute`
   - 마이크로 자동화: `houtlink`, `hspec`, `hclassify`, `hcode`
   - 토큰 90% 절감 열람·폴리글롯·검수: `tskeleton`, `tslice`, `tid`, `tlinks`, `tsha`, `tdiff`, `tcheck`(10-Layer), `tpoly`, `vhub`, `truskill`, `tfastgrep`
6. **PMEST v2 + UDC 단일 기호 파일명 규격 & 15편 분자 헌법 (`921-700.ruskill`)**:
   - 공식: `,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][@{방법론_또는_정보성종류}].{역할type}.md`
   - 일반 문헌 노트는 `.note.md` (`type: ["note"]`)로 종결하며 모든 노트는 10자리 불변 `file_id`를 보유합니다.
   - 볼트 규칙 SSOT는 `921-700.ruskill/,.ruskill.constitution.00-index.md` + `01..14` 15편 분자 헌법으로 통합 관리합니다.
7. **10-Layer `tcheck` · 13-Rail Blunder Guard · `921-300.corskill` 통합 블런더 SSOT**:
   - 모든 신규·수정 코드는 `911.test/`에서 **10-Layer `tcheck`** 통과 후 `912.vein/`으로 승격합니다.
   - 코드·구조 결함 수정 및 실수 재발 시 `921-300.corskill/*-blunders.md` 통합 블런더 SSOT 및 관련 `921.skill`에 같은 턴에 이중 기록하며, 네이티브 `PreToolUse` 훅(`blunder-guard.py` 13-Rail · 모델 라우팅 강제 · `intent.constraint-gate.py`)과 `sentinel.py`가 런타임 위반을 물리 차단합니다.
8. **최종 산출물 출고 일원화 · No-Console-Flash · 격리 브라우저 원칙**:
   - 모든 최종 검증 산출물(`481.deliverables/`)과 공개 배포 스테이징(`482.github/`)은 `400.resource/480.outbox/` 단일 정본으로 통합합니다(`200.plan/220.tasks/`는 실시간 작업지 `221.workpaper/`만 유지).
   - 백그라운드 데몬은 콘솔 깜빡임을 원천 차단(`pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + 무창 래퍼)하고, 웹 자동화는 에이전트 전용 격리 브라우저(MCP `:9210` / CDP `:9110`)만 사용합니다.
