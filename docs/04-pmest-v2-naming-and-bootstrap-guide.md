# 04. PMEST v2 + UDC 파일 명명법 · 영구 `file_id` 해석 · 원자적 리네임 & 4단계 부트스트랩 가이드 (v3.0.0)

> 본 문서는 AI가 파일을 열어보지 않고도 파일명만으로 도메인·대상·공간·주제·행위·문서역할을 100% 해독하게 만드는 **랑가나단(Ranganathan) PMEST v2 + UDC 단일 기호 문법**, **`R-FOLDER-PARENT-NUM-03` 부모 주도 자동 넘버링(YAML `child_numbering` · PascalCase 부모 / 소문자 리프)**, **노트 & 영구 폴더 `file_id` O(1) 해석(`folder-resolver.py`)과 8대상 연쇄 최신화 프로토콜**, 그리고 본 저장소(`v3.0.0`)를 클론한 뒤 **기존 인프라와 충돌(`0%`) 없이 4단계로 도입하는 실전 가이드**입니다. (`v3.0.0` 전체 개편 가이드: [`docs/08`](08-v3-architecture-and-security-gate-guide.ko.md))

---

## 1. PMEST v2 + UDC 단일 기호 파일명 규격

```text
,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][@{방법론_또는_정보성종류}].{역할type}.md
```

| 인용 순서 | 기호 | 패싯 (YAML 매핑) | 정의 및 작성 규칙 | 보편 예시 |
|:---:|:---:|:---|:---|:---|
| `1` | `,` / `,,` | **Personality (`personality`)** | 최상위 학문/도메인 및 하위 세부 분과 | `,f_sci,,cs` · `,a_sci,,eng` · `,occ,,dev` |
| `2` | `{ }` | **Target (`target`)** | 기술·표준·오픈소스·인물·작품 등 고유 대상 (`entity-canonical-dict.json` 정본 영문) | `{transformer}` · `{linux}` · `{python+rust}` |
| `3` | `~` | **Space (`space`)** | 국가·기관·플랫폼·출처 공간 | `~arxiv` · `~kernel` · `~github` |
| `4` | `;` | **Matter (`matter`)** | 문서가 다루는 핵심 재료·단일 개념·피행위 대상 | `;attention-mechanism` · `;scheduler` · `;ci-pipeline` |
| `5` | `!` | **Energy (`energy`)** | 행위·과정·문제 해결·기능 동작 | `!benchmark` · `!bug-fix` · `!deploy` |
| `6` | `@` | **Method (`method`)** | 학술 방법론(`@comparative`, `@structural`, `@causal`) 또는 정보 종류(`@spec`, `@guide`, `@dic`, `@review`) — 일반 문헌 노트는 생략 | `@comparative` · `@spec` · `@guide` |
| `7` | `.type.md` | **Role (`type`)** | 단일 원소(`len(type) == 1`) 역할 타입. 일반 노트는 `.note.md` | `.note.md` · `.cskill.md` · `.rule.md` |

- **패싯 내부 결합 연산자 3원칙**:
  - `_` (언더바): 단일 개념 내부의 띄어쓰기 연결 (`linear_algebra`)
  - `-` (하이픈): 동일 패싯 내 벽-그림(전체-부분) 중첩 (`attention-mechanism`)
  - `+` (플러스): 동일 패싯 내 대등한 두 대상 알파벳순 병렬 연결 (`{python+rust}`)
- **폴더 명명 및 부모 주도 자동 넘버링 (`R-FOLDER-PARENT-NUM-03`, `v3.0.0`)**:
  - 상위 도메인·카테고리 폴더는 **PascalCase**(`000.Inbox`, `100.Atlas`, `200.Docket`, `220.Work`, `300.Field`, `400.Archive`, `500.Hub`), 말단 번호 리프(`111-001.astro`, `151-001.engineering`)·`logs`·커널 하위(`900.maintenance/910.codey`..`940.llm-wiki`)는 **소문자(lowercase)**를 고정합니다.
  - 부모 폴더 노트 YAML의 `child_numbering` 속성(`001` 순차 리프 vs `000+100`/`100+100` 대분류)이 하위 폴더 넘버링 규칙을 단일 진실 공급원(SSOT)으로 정의합니다.

---

## 2. 노트 & 영구 폴더 `file_id` O(1) 해석 · 안전 리네임 & `8대상 연쇄 최신화 매트릭스`

### 2.1. 이중 영구 식별자 체계 (노트 `file_id` + 폴더 `file_id` 100% O(1))
1. **문서 10자리 불변 `file_id` + `ids_outlink`**: 모든 노트는 생성 시 `registry.register-path.py`를 통해 고유 10자리 ID(예: `ex7k9m2p4q`)를 부여받으며, 파일명을 전면 개편하거나 폴더를 이동해도 `tid <file_id>` · `vault-hub :17940/id` · `file-tracker.py`가 O(1) 해시 테이블로 최신 디스크 경로를 즉시 반환합니다.
2. **영구 폴더 `file_id` 해석 (`folder-resolver.py` + `,.json.folder-file-id-map.json`)**:
   - 모든 폴더 노트에도 불변 10자리 `file_id`를 부여하여 **코드 내 폴더 경로 리터럴 하드코딩을 `0건`**으로 제거합니다.
   - **4언어 + 플러그인 공용 해석**: Python `folder-resolver.py`(`dir_by_id` / `path_by_id` / `rel_dir_by_id`, 핫패스 `~1.6µs/call`), Rust `vault_core::folder_id`, Go `go.vault-hub.folder-id.go`, Node ESM `,.mjs.core.folder-id.mjs`, 옵시디언 플러그인 `resolveFolderById()`가 동일한 정본 맵을 공유하므로 **어느 폴더의 번호나 이름을 변경해도 단 하나의 스크립트도 깨지지 않습니다**.
3. **탐색기 수동 이름 변경 금지**:
   - 일반 노트 리네임은 `,.py.rename.vault.py --batch "OLD>NEW"`로 수행합니다.
   - 대규모 폴더 재배치·리네임은 반드시 볼트 외부 백업 후 **`912-001.py/,.py.rename.guardian.py`**(단일패스 최장일치 치환 · 위상정렬 이동 · SHA-256 롤백 매니페스트 · `0-stale` 감사) 및 `,.py.rename.folder.py`로 단일 트랜잭션 처리합니다.

### 2.2. 구조·이름 변경 시 필수 `8대상 연쇄 최신화 매트릭스`
- ① **`921-300.corskill/*-blunders.md`** (통합 블런더 SSOT에 결함·변경 사유 선기록)
- ② **`912-005.yaml/,.yaml.stem-leaf.yaml`** & **`912-008.json/,.json.folder-file-id-map.json`** (폴더 번호·약어·`file_id` 매핑 갱신)
- ③ **`filename`** (실제 디스크 및 `941.raw` 경로 변경)
- ④ **`{folder}.md` / `,.map.*` / `,.base.*`** (표면 폴더 안내판·뷰 갱신)
- ⑤ **`912.vein/` (`py`/`rs`/`go`/`mjs`) & `915.code-harness`** (폴리글롯 코드 검증 및 `tpoly` 재빌드)
- ⑥ **루트 `AGENTS.md` / `CLAUDE.md` / `GEMINI.md` & 해당 L1 `AGENTS.md`** (Lazy Load Map 동기화)
- ⑦ **`921.skill` (`921-500.utrskill` 포함) & `.agents/skills` 미러** (`sync.cli.py` 동기화)
- ⑧ **`921-800.ruskill/,.ruskill.constitution.00..14`** (15편 분자 헌법 SSOT 반영)

---

## 3. 빠른 시작 (4-Step Bootstrap Quickstart — v3.0.0)

```bash
# Step 1: v3.0.0 저장소 클론 (000.Inbox ~ 500.Hub ~ 900.maintenance 표준 골격 + packages/ 즉시 확보)
git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault
cd my-vault

# Step 2: 옵시디언(Obsidian)에서 my-vault/ 열기 + 500.Hub/ 홈페이지 포털 활성화
# - 500.Hub/{home,today,projects,spaces,knowledge}.md 포털 확인
# - packages/homepage-hub/ (Warm Obsidian Bento CSS + 무료 WeatherNext 3 클라이언트 + R-VSH-BLANK-GUARD-01) 적용
# - 표면 폴더(000.Inbox~400.Archive)는 뷰 전용으로 유지하고 본문 노트는 900.maintenance/940.llm-wiki/941.raw/ 하위에 격리
#   (예외: 200.Docket/220.Work/222.Drafts, 400.Archive/410.Library/411.Crawls, 400.Archive/480.Publish/482.Github, 500.Hub)

# Step 3: 로컬 AI 스택 (packages/ai-stack/) + 10-Layer tcheck + gscan 보안 게이트 + 선택형 폴리글롯(Rust/Go) 활성화
python -m venv .venv
# pip install -r packages/ai-stack/requirements-ai.txt
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py status
# (선택) Rust 912-002.rs + Go 912-003.go 빌드: tpoly build-all --prune-debug (롤백: VAULT_NO_RUST=1)

# Step 4: 외부 프로덕션 서버·파이프라인과는 오직 000.Inbox/ <-> 400.Archive/480.Publish/ 파일 드롭으로만 느슨하게 연동 (충돌 0%)
```
