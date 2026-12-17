# 04. PMEST v2 + UDC 파일 명명법(`PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`) · `R-FOLDER-PARENT-NUM-01/02/03` v2 · 영구 `file_id` 해석 & 4단계 부트스트랩 가이드 (v3.1.0)

> 본 문서는 AI가 파일을 열어보지 않고도 파일명만으로 도메인·대상·공간·주제·행위·부제·문서역할을 100% 해독하게 만드는 **랑가나단(Ranganathan) PMEST v2 + UDC 최종 정본(`PMEST-KEBAB-AMP-DOLLAR-01` + `PMEST-ALIAS-SLOT-01`)**, **`R-FOLDER-PARENT-NUM-01/02/03` v2 부모 주도 자동 넘버링(YAML `child_numbering` · Capital-First 첫 영문자 대문자 / 소문자 고정 리프 · `900.maintenance` POSIX 소문자 예외)**, **노트 & 영구 폴더 `file_id` O(1) 해석(`folder-resolver.py`)과 8대상 연쇄 최신화 프로토콜**, 그리고 본 저장소(`v3.1.0`)를 클론한 뒤 **기존 인프라와 충돌(`0%`) 없이 4단계로 도입하는 실전 가이드**입니다. (`v3.1.0` 전체 개편 가이드: [`docs/08`](08-v3-architecture-and-security-gate-guide.ko.md))

---

## 1. PMEST v2 + UDC 최종 파일명 규격 (`PMEST-KEBAB-AMP-DOLLAR-01` · `PMEST-ALIAS-SLOT-01`)

```text
,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][={시간}][@{방법론_또는_정보성종류}][${별칭}].{역할type}.md
```

| 인용 순서 | 기호 | 패싯 (YAML 매핑) | 정의 및 작성 규칙 | 보편 예시 |
|:---:|:---:|:---|:---|:---|
| `1` | `,` / `,,` | **Personality (`personality`)** | 최상위 학문/도메인 및 하위 세부 분과 | `,f_sci,,cs` · `,a_sci,,eng` · `,n_sci,,astro` |
| `2` | `{ }` | **Target (`target`)** | 기술·표준·오픈소스·인물·작품 등 고유 대상 (`entity-canonical-dict.json` 정본 영문) | `{transformer}` · `{linux}` · `{python+rust}` |
| `3` | `~` | **Space (`space`)** | 국가·기관·플랫폼·출처 공간 (국적 형용사는 `;matter` 대신 `~korea` 등으로 승격) | `~arxiv` · `~kernel` · `~github` · `~korea&seoul` |
| `4` | `;` | **Matter (`matter`)** | 재사용 핵심 허브 개념 1~2개 (`-` 단일개념 케밥 미분할, `&` 교집합 `∩`, `+` 합집합 `∪`; `_` 금지) | `;attention-mechanism` · `;dyson-swarm&game-model` |
| `5` | `!` | **Energy (`energy`)** | 행위·과정·문제 해결·기능 동작 (`-` 케밥케이스, `&`, `+`; `_` 금지) | `!benchmark` · `!bug-fix` · `!deploy` |
| `6` | `=` | **Modular Time (`time`)** *(선택)* | 시간 중심 폴더 선택 타임스탬프 | `=2026-12-18` |
| `7` | `@` | **Method (`method`)** | 학술 방법론(`@comparative`, `@structural`, `@case_study`, `@causal`) 또는 정보 종류(`@spec`, `@guide`, `@dic`, `@review`) — 일반 노트는 생략; **`theme`/`analysis`/`summary` 영구 폐기** | `@comparative` · `@spec` · `@guide` |
| `8` | `$` | **Alias / Subtitle (`PMEST-ALIAS-SLOT-01`)** | `;matter` 남발 방지용 비태그 서술 부제·형제 구분 슬러그 (`-` 케밥케이스; **`matter:`·`energy:`·`tags:` 오염 `0건`**, 필요 시 `aliases:` 시드만 연동) | `$mercury-disassembly` · `$bill-progress` |
| `9` | `.type.md` | **Role (`type`)** | 단일 원소(`len(type) == 1`) 역할 타입. 일반 문헌 노트는 `.note.md` | `.note.md` · `.cskill.md` · `.rule.md` |

- **패싯 내부 4대 결합 연산자 (`PMEST-KEBAB-AMP-DOLLAR-01`)**:
  - **`-` (하이픈 — 단일 복합 개념 케밥케이스, 절대 미분할)**: `;matter`, `!energy`, `$alias`에서 하나의 개념을 이루는 케밥케이스 연결에 사용하며 YAML 파싱 시 **단어별로 쪼개지 않습니다** (`;national-security-law` → `matter: ["national-security-law"]`, `!bug-fix` → `energy: ["bug-fix"]`).
  - **`&` (앰퍼샌드 — 교집합 `∩` / 벽-그림 중첩 전용)**: 동일 패싯 내 서로 다른 개념의 교집합(`∩`)에만 사용합니다 (`;dyson-swarm&game-model` → `matter: ["∩", "dyson-swarm", "game-model"]`).
  - **`+` (플러스 — 합집합 `∪` / UDC 대등 병렬 전용)**: 동일 패싯 내 대등한 복수 대상을 **알파벳순 정렬**로 나열합니다 (`{python+rust}`, `;dyson-swarm+matrioshka-brain`).
  - **`_` (언더스코어 — 고유명사·도메인 고정 코드·`@case_study` 전용)**: 고유명사 엔티티(`{entity_name}`), 도메인 고정 코드(`,f_sci`, `,n_sci`, `,a_sci`, `,s_sci`), `@case_study`에만 허용하며 `;matter`·`!energy`·`$alias`에서는 사용을 금지합니다.
- **비태그 부제 슬롯 `$alias` (`PMEST-ALIAS-SLOT-01`)**:
  - `;matter`에는 재사용 가능한 핵심 허브 1~2개만 남기고, 세부 각도나 사례 구분은 `@method` 뒤·`.{type}` 앞의 `$alias`로 분리합니다 (예: `,n_sci,,astro;dyson-swarm&game-model$mercury-disassembly.note.md`). `$alias`는 `matter:`·`energy:`·`tags:`에 절대 유입되지 않습니다 (`0` 오염).
- **폴더 명명 및 부모 주도 자동 넘버링 (`R-FOLDER-PARENT-NUM-01/02/03` v2)**:
  - **Capital-First (첫 영문자 1자만 대문자 — PascalCase 아님)**: 3자리 대분류(`NNN.Slug`) 및 100단위 하이픈(`NNN-X00.Slug`) 폴더는 첫 영문자 1자만 대문자로 표기합니다 (`000.Inbox`, `100.Atlas`, `111.Natural-science`, `220.Work`, `422.Ui-assets`, `500.Hub`).
  - **소문자 고정 (`Lowercase-Fixed`)**: `001`/`002`/`003` 단위 번호 리프(`111-001.astro`, `151-001.engineering`, `912-001.py`)와 모든 `log`/`logs` 폴더(`490.logs`, `919.logs`, `921-900.logs`, `939.logs`, `949.logs`)는 소문자를 고정합니다.
  - **POSIX 크로스플랫폼 소문자 예외**: `900.maintenance/910.codey`..`940.llm-wiki` 커널 기본 경로는 Windows/macOS/Linux 간 `--mode upgrade` 호환성을 위해 디스크 소문자 예외를 유지합니다.
  - **부모 폴더 노트 YAML `child_numbering`**: `"001"`(`PPP-001..`), `"000+100"`(`PPP-000, 100..`), `"100+100"`(`PPP-100, 200..`), `"<START>+<STEP>"`(예: `"101+1"`, `"201+1"`), `"decade"`(`XX1..XX9`), `"century"`(`X10..X90`), `"none"`(자동 넘버링 비활성화) 및 `child_numbering_exclude`로 하위 폴더 넘버링을 단일 진실 공급원(SSOT)으로 제어합니다.

---

## 2. 노트 & 영구 폴더 `file_id` O(1) 해석 · 안전 리네임 & `8대상 연쇄 최신화 매트릭스`

### 2.1. 이중 영구 식별자 체계 (노트 `file_id` + 폴더 `file_id` 100% O(1))
1. **문서 10자리 불변 `file_id` + `ids_outlink`**: 모든 노트는 생성 시 `registry.register-path.py`를 통해 고유 10자리 ID(예: `ex7k9m2p4q`)를 부여받으며, 파일명을 전면 개편하거나 폴더를 이동해도 `tid <file_id>` · `vault-hub :17940/id` · `file-tracker.py`가 O(1) 해시 테이블로 최신 디스크 경로를 즉시 반환합니다.
2. **영구 폴더 `file_id` 해석 (`folder-resolver.py` + `,.json.folder-file-id-map.json`)**:
   - 모든 폴더 노트에도 불변 10자리 `file_id`를 부여하여 **코드 내 폴더 경로 리터럴 하드코딩을 `0건`**으로 제거합니다.
   - **4언어 + 플러그인 공용 해석**: Python `folder-resolver.py`(`dir_by_id` / `path_by_id` / `rel_dir_by_id`, 핫패스 `~1.6µs/call`), Rust `vault_core::folder_id`, Go `go.vault-hub.folder-id.go`, Node ESM `,.mjs.core.folder-id.mjs`, 옵시디언 플러그인 `resolveFolderById()`가 동일한 정본 맵을 공유하므로 **어느 폴더의 번호나 이름을 변경해도 단 하나의 스크립트도 깨지지 않습니다**.
3. **탐색기 수동 이름 변경 금지**:
   - 일반 노트 리네임은 `,.py.rename.vault.py --batch "OLD>NEW"`로 수행합니다.
   - 대규모 폴더 재배치·리네임은 반드시 볼트 외부 백업(`,.code-harness.preop-backup.py`) 후 기본 탑재된 **`912-001.py/,.py.rename.folder.py`** 및 `,.py.rename.vault.py`(또는 확장 `,.py.rename.guardian.py` *(설계 참조)*)로 단일 트랜잭션 처리합니다.

### 2.2. 구조·이름 변경 시 필수 `8대상 연쇄 최신화 매트릭스`
- ① **`921-300.corskill/*-blunders.md`** (통합 블런더 SSOT에 결함·변경 사유 선기록)
- ② **`912-005.yaml/,.yaml.stem-leaf.yaml`** & **`912-008.json/,.json.folder-file-id-map.json`** (폴더 번호·약어·`file_id` 매핑 갱신)
- ③ **`filename`** (실제 디스크 및 `941.raw` 경로 변경)
- ④ **`{folder}.md` / `,.map.*` / `,.base.*`** (표면 폴더 안내판·뷰 갱신)
- ⑤ **`912.vein/` (`py`/`rs`/`go`/`mjs`) & `915.code-harness`** (폴리글롯 코드 검증 및 `tpoly` 재빌드)
- ⑥ **`VAULT.md` / 6종 CLI 오버레이(`CLAUDE`~`GROK`) & 해당 7개 L1 `*/AGENTS.md`** (Lazy Load Map 동기화)
- ⑦ **`921.skill/` 단일 스킬 루트 (`VAULT-SKILL-921-ONLY-01`: `921-500.utrskill` 포함; `.agents/skills/` 미러링 금지)**
- ⑧ **`921-800.ruskill/,.ruskill.constitution.00..14`** (15편 분자 헌법 SSOT 반영)

---

## 3. 빠른 시작 (4-Step Bootstrap Quickstart — v3.1.0)

```bash
# Step 1: v3.1.0 저장소 클론 (000.Inbox ~ 500.Hub ~ 900.maintenance 표준 골격 + VAULT.md + 6종 CLI 오버레이 + packages/ 즉시 확보)
git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault
cd my-vault

# Step 2: 옵시디언(Obsidian)에서 my-vault/ 열기 + 500.Hub/ 홈페이지 포털 활성화
# - 500.Hub/{home,today,projects,spaces,knowledge}.md 포털 확인
# - packages/homepage-hub/ (Warm Obsidian Bento CSS + 무료 WeatherNext 3 클라이언트 + R-VSH-BLANK-GUARD-01) 적용
# - 표면 폴더(000.Inbox~400.Archive)는 뷰 전용으로 유지하고 본문 노트는 900.maintenance/940.llm-wiki/941.raw/ 하위에 격리
#   (RAW_EXEMPT: 200.Docket/220.Work/{221.Mats,222.Drafts,223.Deliverables}, 400.Archive/410.Library/411.Crawls, 400.Archive/480.Publish/482.Github, 500.Hub)

# Step 3: 로컬 AI 스택 (packages/ai-stack/) + 10-Layer tcheck + gscan 보안 게이트 + 선택형 폴리글롯(Rust/Go) 활성화
python -m venv .venv
# pip install -r packages/ai-stack/requirements-ai.txt
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py status
# (선택) Rust 912-002.rs + Go 912-003.go 빌드: tpoly build-all --prune-debug (롤백: VAULT_NO_RUST=1)

# Step 4: 외부 프로덕션 서버·파이프라인과는 오직 000.Inbox/ <-> 400.Archive/480.Publish/ 파일 드롭으로만 느슨하게 연동 (충돌 0%)
```
