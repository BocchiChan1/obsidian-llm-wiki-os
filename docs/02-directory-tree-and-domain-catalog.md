# 02. 전체 디렉토리 트리 & 도메인별 세부 리프 전수 카탈로그 (`000.Inbox` ~ `500.Hub` ~ `900.maintenance` — v3.0.0)

> 본 문서는 옵시디언 LLM-Wiki 볼트 **`v3.0.0`**의 **`000.Inbox` ~ `500.Hub` ~ `900.maintenance` 전 도메인·서브폴더·정규 리프 코드표**, **`100.Atlas` Pure Academic Worthiness Gate**, **`200.Docket/220.Work` 3-Stage 작업 파이프라인(`221.Mats → 222.Drafts → 223.Deliverables`)**, **`400.Archive/480.Publish/` 통합 출고 체계**, **`500.Hub/` 최상위 5종 플랫 포털**, **`912.vein` 12대 폴리글롯 코드·데이터 혈관 + `916.tools`**, **`921-500.utrskill` 최상위 우산 컨트롤 플레인 & `921-800.ruskill` 15편 분자 헌법**, **`921-300.corskill` 통합 블런더 SSOT**, 그리고 **`942.wiki` 온톨로지 허브 구조**를 빠짐없이 수록한 레퍼런스입니다. (`v2.0.x → v3.0.0` 매핑 상세: [`docs/08`](08-v3-architecture-and-security-gate-guide.ko.md))

---

## 1. 최상위 도메인 아키텍처 개요 (`Single Responsibility` · `Surface vs Raw` · `R-FOLDER-PARENT-NUM-03`)

- **대소문자 및 자동 넘버링 규율 (`R-FOLDER-PARENT-NUM-03`)**: 상위 카테고리 폴더(`000.Inbox`, `100.Atlas`, `110.Science`, `200.Docket`, `220.Work`, `300.Field`, `400.Archive`, `500.Hub`)는 **PascalCase**를 사용하고, 번호 리프(`111-001.astro`, `151-001.engineering`)·`logs`·커널 하위(`900.maintenance/910.codey`..`940.llm-wiki`)는 **소문자(lowercase)**를 고정하여 크로스 플랫폼 업그레이드 호환성을 유지합니다.

| 번호 대역 | 최상위 폴더 (`v3.0.0`) | 아키텍처 계층 | 표면 폴더 허용 파일 | 실제 마크다운(`.md`) 저장 위치 |
|:---:|:---|:---|:---|:---|
| **Root** | `.agents/`, `.cursor/`, `.obsidian/` | CLI 하네스·훅 미러 & 3-Tier 플러그인 | `AGENTS.md`, `hooks.json`, `SKILL.md`, `.mdc`, `manifest.json` | `920.prompt/921.skill/` (8계층 단일 SSOT 원본) |
| **`000`** | **`000.Inbox/`** | 임시 유입 버퍼 (상주 `0개` · Flat 원칙) | `AGENTS.md` (폴더노트 `000.Inbox.md`는 사용자 볼트에서 생성) | 분류 즉시 `941.raw/` 또는 `400.Archive/410.Library/411.Crawls/` 직통 이관 |
| **`100`** | **`100.Atlas/`** | 영구 지식 도서관 (`110`·`120` 순수 학문 게이트 · `140.Unproven` · `150.Practice`) | `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md` | `900.maintenance/940.llm-wiki/941.raw/100.Atlas/...` |
| **`200`** | **`200.Docket/`** | 루틴(`210.Routine`)·3단계 작업 파이프라인(`220.Work`)·타임라인(`230.Timeline`) | `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md` (`222.Drafts` 표면 허용) | `900.maintenance/940.llm-wiki/941.raw/200.Docket/...` (`222.Drafts` 예외) |
| **`300`** | **`300.Field/`** | 장기 집중(`310.Focus`) & 큐레이션 라운지(`320.Lounge`) | `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md` | `900.maintenance/940.llm-wiki/941.raw/300.Field/...` |
| **`400`** | **`400.Archive/`** | 불변 원본 라이브러리(`410`)·시각자산(`420`)·확정(`470`)·배포(`480.Publish`)·로그(`490.logs`) | 원본 바이너리 + `411.Crawls/` + `481.Deliverables/` + `482.Github/` | 추출 텍스트만 `941.raw/400.Archive/...` 수록 (`411.Crawls`·`482.Github` 예외) |
| **`500`** | **`500.Hub/`** | **최상위 UI Bento 멀티 홈페이지 허브 (5종 플랫 포털)** | `home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md`, `AGENTS.md` | **`941.raw` 이관 예외** (하위 폴더·숫자 접두어 영구 금지) |
| **`900`** | **`900.maintenance/`** | 자율 운영체제 커널 OSK (4언어 코드·`916.tools`·`921-500.utrskill`·15편 헌법·위키) | 시스템 코드·스킬·헌법·위키·로그 직접 보존 | 자체가 엔진 본진 (`941.raw` 이중 복제 안 함) |

---

## 2. `100.Atlas` 영구 지식 도서관 세부 리프 전수 코드표

> **Pure Academic Worthiness Gate (`110`·`120` 순수 학문 전용)**: `110.Science/`와 `120.Humanities/`에는 이론·학술·검증 가능한 객관 지식만 배치하며, 실무·전문기술·커리어·생활·동료 지식은 `150.Practice/`로 라우팅합니다.

### 2.1. `110.Science/` — PMEST v2 `46`개 정규 학문 리프 전수 표 (영문 약어 ASCII 오름차순 번호 고정)

| 상위 분과 | 폴더 번호·이름 | PMEST 기호 | 영문 학문명 | 한글 학문명 | 표준 YAML 태그 |
|:---|:---|:---|:---|:---|:---|
| `111.Natural-science` | `111-001.astro` | `,n_sci,,astro` | Astronomy | 천문학 | `n_sci/astro` |
| `111.Natural-science` | `111-002.biol` | `,n_sci,,biol` | Biology | 생물학 | `n_sci/biol` |
| `111.Natural-science` | `111-003.chem` | `,n_sci,,chem` | Chemistry | 화학 | `n_sci/chem` |
| `111.Natural-science` | `111-004.earth` | `,n_sci,,earth` | Earth Science | 지구과학 | `n_sci/earth` |
| `111.Natural-science` | `111-005.phys` | `,n_sci,,phys` | Physics | 물리학 | `n_sci/phys` |
| `112.Formal-science` | `112-001.cs` | `,f_sci,,cs` | Computer Science | 컴퓨터과학 | `f_sci/cs` |
| `112.Formal-science` | `112-002.dec` | `,f_sci,,dec` | Decision Theory | 의사결정론 | `f_sci/dec` |
| `112.Formal-science` | `112-003.dsci` | `,f_sci,,dsci` | Data Science | 데이터과학 | `f_sci/dsci` |
| `112.Formal-science` | `112-004.gt` | `,f_sci,,gt` | Game Theory | 게임이론 | `f_sci/gt` |
| `112.Formal-science` | `112-005.info` | `,f_sci,,info` | Information Theory | 정보이론 | `f_sci/info` |
| `112.Formal-science` | `112-006.logic` | `,f_sci,,logic` | Logic | 논리학 | `f_sci/logic` |
| `112.Formal-science` | `112-007.math` | `,f_sci,,math` | Mathematics | 수학 | `f_sci/math` |
| `112.Formal-science` | `112-008.stat` | `,f_sci,,stat` | Statistics | 통계학 | `f_sci/stat` |
| `112.Formal-science` | `112-009.syst` | `,f_sci,,syst` | Systems Science | 시스템과학 | `f_sci/syst` |
| `113.Applied-science` | `113-001.actuar` | `,a_sci,,actuar` | Actuarial Science | 보험수리학 | `a_sci/actuar` |
| `113.Applied-science` | `113-002.agri` | `,a_sci,,agri` | Agriculture | 농학 | `a_sci/agri` |
| `113.Applied-science` | `113-003.arch` | `,a_sci,,arch` | Architecture | 건축학 | `a_sci/arch` |
| `113.Applied-science` | `113-004.dent` | `,a_sci,,dent` | Dentistry | 치의학 | `a_sci/dent` |
| `113.Applied-science` | `113-005.eng` | `,a_sci,,eng` | Engineering | 공학 | `a_sci/eng` |
| `113.Applied-science` | `113-006.envsci` | `,a_sci,,envsci` | Environmental Science | 환경과학 | `a_sci/envsci` |
| `113.Applied-science` | `113-007.ergon` | `,a_sci,,ergon` | Ergonomics | 인간공학 | `a_sci/ergon` |
| `113.Applied-science` | `113-008.foodsci` | `,a_sci,,foodsci` | Food Science | 식품과학 | `a_sci/foodsci` |
| `113.Applied-science` | `113-009.forens` | `,a_sci,,forens` | Forensic Science | 법과학 | `a_sci/forens` |
| `113.Applied-science` | `113-010.hsci` | `,a_sci,,hsci` | Health Science | 보건학 | `a_sci/hsci` |
| `113.Applied-science` | `113-011.lis` | `,a_sci,,lis` | Library & Information Science | 문헌정보학 | `a_sci/lis` |
| `113.Applied-science` | `113-012.med` | `,a_sci,,med` | Medicine | 의학 | `a_sci/med` |
| `113.Applied-science` | `113-013.mil` | `,a_sci,,mil` | Military Science | 군사학 | `a_sci/mil` |
| `114.Social-science` | `114-001.anthro` | `,s_sci,,anthro` | Anthropology | 인류학 | `s_sci/anthro` |
| `114.Social-science` | `114-002.archaeo` | `,s_sci,,archaeo` | Archaeology | 고고학 | `s_sci/archaeo` |
| `114.Social-science` | `114-003.busadm` | `,s_sci,,busadm` | Public / Business Admin | 행정학 | `s_sci/busadm` |
| `114.Social-science` | `114-004.comm` | `,s_sci,,comm` | Communication Studies | 커뮤니케이션학 | `s_sci/comm` |
| `114.Social-science` | `114-005.crim` | `,s_sci,,crim` | Criminology | 범죄학 | `s_sci/crim` |
| `114.Social-science` | `114-006.cultst` | `,s_sci,,cultst` | Cultural Studies | 문화연구 | `s_sci/cultst` |
| `114.Social-science` | `114-007.demo` | `,s_sci,,demo` | Demography | 인구학 | `s_sci/demo` |
| `114.Social-science` | `114-008.devst` | `,s_sci,,devst` | Development Studies | 개발학 | `s_sci/devst` |
| `114.Social-science` | `114-009.econ` | `,s_sci,,econ` | Economics | 경제학 | `s_sci/econ` |
| `114.Social-science` | `114-010.edsci` | `,s_sci,,edsci` | Education Science | 교육학 | `s_sci/edsci` |
| `114.Social-science` | `114-011.geog` | `,s_sci,,geog` | Human Geography | 인문지리학 | `s_sci/geog` |
| `114.Social-science` | `114-012.hist` | `,s_sci,,hist` | History | 역사학 | `s_sci/hist` |
| `114.Social-science` | `114-013.juris` | `,s_sci,,juris` | Jurisprudence | 법학 | `s_sci/juris` |
| `114.Social-science` | `114-014.ling` | `,s_sci,,ling` | Linguistics | 언어학 | `s_sci/ling` |
| `114.Social-science` | `114-015.mgmt` | `,s_sci,,mgmt` | Management | 경영학 | `s_sci/mgmt` |
| `114.Social-science` | `114-016.polisci` | `,s_sci,,polisci` | Political Science | 정치학 | `s_sci/polisci` |
| `114.Social-science` | `114-017.psych` | `,s_sci,,psych` | Psychology | 심리학 | `s_sci/psych` |
| `114.Social-science` | `114-018.soc` | `,s_sci,,soc` | Sociology | 사회학 | `s_sci/soc` |
| `114.Social-science` | `114-019.socwk` | `,s_sci,,socwk` | Social Work | 사회복지학 | `s_sci/socwk` |

### 2.2. `120.Humanities` · `130.Protoscience` · `140.Unproven` · `150.Practice`
- **`120.Humanities/`**: `121.Arts/` (문학·음악·시각예술·영화·미디어·창작 이론), `122.Thought/` (철학·종교·윤리·사상)
- **`130.Protoscience/`**: 정식 과학 성립 이전의 원형과학 기록
- **`140.Unproven/`** (구 `140.nonacademic`의 2대 핵심 격리 구역 통합): `141.Pseudo/`(유사·병리·정크·반과학 격리), `142.Myths/`(신화·전승·미검증 가설)
- **`150.Practice/`** (실용·응용 지식 — 반드시 하위 폴더로 세분화하며 bare `150.Practice` 직접 배정 금지):
  - `151.Expertise/`: `151-001.engineering/`, `151-002.cli/`, `151-003.obsidian/`, `151-004.research/` (사용자 전문 분야에 맞게 확장)
  - `152.Career/`: 커리어·직무·포트폴리오·실무 아키텍처 레퍼런스
  - `153.Living/`: 생활 지식·자기관리·실용 가이드
  - `154.Peers/`: 협업·커뮤니티·네트워크 레퍼런스
- *(구 `160.calendar/`는 시계열 단일 책임 원칙에 따라 `200.Docket/230.Timeline/`으로 통합되었습니다.)*

---

## 3. `200.Docket` · `300.Field` · `400.Archive` · `500.Hub` 핵심 운영 도메인 카탈로그

### 3.1. `200.Docket/` — 루틴 · 3-Stage 작업 파이프라인(`220.Work`) · 타임라인
- **`210.Routine/`**: `211.Rest/` (휴식·회복), `212.Upkeep/` (일간/주간 유지·정리), `213.Health/` (건강·운동 루틴).
- **`220.Work/` (3-Stage Work Pipeline)**:
  - **`221.Mats/`**: 작업 원재료·소스·참고 자료 (원본 무손실 보존).
  - **`222.Drafts/`**: 진행 중인 작업물·초안·실시간 작업지 (**`941.raw` 표면 이관 예외**; `workpaper.modularizer.py` 및 `vault-file-tree`가 9대 역할 버킷 `wp-hub`~`wp-archive`, `_VerNN` 2자리 버전, `.pdf.annot.json` 필기 사이드카를 원자적으로 보호).
  - **`223.Deliverables/`**: 작업 완료 확정본 (최종 대외 제출·공개 배포 정본은 `400.Archive/480.Publish/`로 연결).
- **`230.Timeline/`**: 일일 회고(`daily-feedback`), 연·분기·월 캘린더 마스터 및 시계열 기록.

### 3.2. `300.Field/` — 장기 집중(`310.Focus`) & 큐레이션 라운지(`320.Lounge`)
- **`310.Focus/`**: `311.Projects/` (진행 중인 장기 프로젝트), `312.Writing/` (장문 집필·에세이), `313.Creative/` (창작·디자인 워크스페이스).
- **`320.Lounge/`**: `321.Media/` (미디어·영상·독서 노트), `322.Culture/` (문화·트렌드 아카이브), `323.Hobbies/` (지속 취미), `324.Practice/` (반복 연습·드릴 로그).
- *(운영 트러블슈팅·앱 설정 가이드는 `320.Lounge` 대신 `900.maintenance/920.prompt/921.skill/921-200.taskill/`에 기록합니다.)*

### 3.3. `400.Archive/` — 불변 라이브러리 · 시각자산 · 확정 · 대외 출고(`480.Publish`)
- **`410.Library/`**: `411.Crawls/` (외부 수집 코퍼스·웹 다이제스트, `raw-guard` 표면 예외), `412.Records/` (원본 문서·레퍼런스 기록, Copy-Only 불변), `413.Certificates/` (증빙·자격 원본).
- **`420.Visuals/`**: `421.Captures/` (스크린샷·캡처), `422.Ui-assets/` (아이콘·UI 다이어그램 에셋), `423.Gallery/` (시각 갤러리).
- **`470.Finals/`**: `471.Submissions/` (최종 제출 완료 스냅샷 아카이브).
- **`480.Publish/`** (구 `480.outbox` 단일 출고장 계승):
  - **`481.Deliverables/`**: 검증 완료된 최종 대외 제출 단일 정본 (재발행 시 구버전 분리 보관).
  - **`482.Github/`**: 공개 GitHub 아키텍처·오픈소스 블루프린트 배포 스테이징 (`941.raw` 이관 예외; 푸시 전 `gscan` + `scripts/audit_public_release.py --strict-layer5` 필수 통과).
- **`490.logs/`**: `400.Archive` 전 영역 파일 활동 통합 감사 로그.

### 3.4. `500.Hub/` — 최상위 5종 플랫 UI Bento 멀티 홈페이지 허브
- **절대 구조 규칙**: 하위 폴더 생성 금지 · 숫자 접두어 금지 · `941.raw` 이관 예외 · 영단어 **5종 플랫 포털**만 배치 (`R-VSH-BLANK-GUARD-01` 빈 화면 방지 가드 적용):
  - `500.Hub/home.md` (`portal: home`): 통합 관제 홈 (Navbar · Hero · 6-KPI · WeatherNext 3 115px Strip · Command Bento · 6-Domain Cards · Recent Stream)
  - `500.Hub/today.md` (`portal: today`): 일간 실행 · 마감 레일 · 루틴 트래커
  - `500.Hub/projects.md` (`portal: projects`): 장기 프로젝트 · `200.Docket/220.Work` 현황판
  - `500.Hub/spaces.md` (`portal: spaces`): `300.Field` 집중 영역 및 라운지 포털
  - `500.Hub/knowledge.md` (`portal: knowledge`): `100.Atlas` 46개 학문 리프 & `942.wiki` 온톨로지 탐색 허브
  - `500.Hub/AGENTS.md`: L1 포털 규약 헌법

---

## 4. `900.maintenance` 핵심 혈관 (`912.vein` 12종 + `916.tools`) · 8계층 `921.skill` (`utrskill` · 15편 헌법) · `942.wiki` 허브

### 4.1. `910.codey/912.vein/` 12대 폴리글롯 코드 & 정형 데이터 혈관 (`912-001` ~ `912-012`) & `916.tools/`

코드 실행 중요도 순으로 4대 언어 정본 소스(`001`~`004`)와 8대 구조화 데이터 프레임(`005`~`012`)을 영구 분리하며, 플러그인·관제 UI 소스는 `910.codey/916.tools/` 워크스페이스에서 관리합니다.

| 폴더명 | 파일 접두어 / 포맷 | 전담 코드 · 데이터 · 시스템 역할 |
|:---|:---|:---|
| **`912-001.py/`** | `,.py.<domain>.<action>.py` | Python 오케스트레이션, 로컬 AI/ML/ONNX/LanceDB 글루, 10-Layer `tcheck`, **`gscan` (`git.pre-push-guard.py`)**, Shadow Diff Oracle |
| **`912-002.rs/`** | `,.rs.<crate>.<module>.rs` | **Rust 4-크레이트 워크스페이스** (`vault-core`, `vault-audit`, `vault-cli`, `vault-accel` PyO3 Coarse-FFI) |
| **`912-003.go/`** | `go.vault-hub.<module>.go` | **Go 무의존성 제어 평면·캐시 허브** (`vault-hub.exe`, `127.0.0.1:17940`, `<2ms` 조회 · 데몬 RAM 감시) |
| **`912-004.mjs/`** | `,.mjs.*` | Node.js ESM 스크립트, 옵시디언 플러그인 회귀 테스트 및 모바일 34KB 빌드 파이프라인 |
| `912-005.yaml/` | `,.yaml.frame.*.yaml` / `stem-leaf.yaml` | 도메인별 YAML 프론트매터 표준 템플릿 및 46개 학문 리프·폴더 번호 매핑 사전 |
| `912-006.md/` | `,.md.*` | 워크플로우 주입용 마크다운 프롬프트 조각 |
| `912-007.html/` | `,.html.*` | 리포트·대시보드 렌더링용 HTML 템플릿 |
| `912-008.json/` | `,.json.folder-file-id-map.json` 등 | **영구 폴더 `file_id` 정본 맵**, 고유명사 영문 표준 사전, `vault-profile.json`, 캘리브레이션 상태 캐시 |
| `912-009.base/` | `912-009-001.bases` | 옵시디언 Bases 데이터베이스 뷰 마스터 스키마 |
| `912-010.txt/` | `,.txt.*` | 외부 RAG 업로드용 압축 텍스트 번들 |
| `912-011.npz/` | `,.npz.*` | 768차원 NumPy 압축 블런더 임베딩 행렬 (`nomic-embed-text-v1.5`) |
| `912-012.csv/` | `,.csv.*` | 정량 데이터셋 및 매핑 테이블 |

### 4.2. `921.skill/` 8계층 단일 스킬 트리 · `921-500.utrskill` 우산 컨트롤 플레인 · `921-800.ruskill` 15편 분자 헌법

`v3.0.0`에서는 스킬 계층을 8단계로 정렬하고, **`921-500.utrskill/`(최상위 우산 컨트롤 플레인)**을 신설했으며, 15편 분자 헌법은 **`921-800.ruskill/`**, 워크플로우 스킬은 **`921-400.wfskill/`**로 배치했습니다:
- `921-000.cskill/` (도구 실행 계약) · `921-100.txskill/` (텍스트·플러그인) · `921-200.taskill/` (작업·운영 플레이북) · `921-300.corskill/` (코어·통합 블런더 SSOT) · **`921-400.wfskill/`** (멀티스텝 워크플로우) · **`921-500.utrskill/`** (우산 컨트롤 플레인 — 도메인별 상위 게이트 및 하위 스킬 조율) · **`921-800.ruskill/`** (15편 분자 헌법 SSOT) · `921-900.logs/` (스킬 감사 로그).
- 권위 위계: **`921-800.ruskill` > `921-500.utrskill` > 루트/CLI 헌법 > 하위 스킬(`921-000`~`921-400`) · `922.baking`**.

과거 파편화되어 있던 **124개 개별 규칙 문서**를 단 1건의 규칙·테이블·예시 누락 없이 **1개 총람 인덱스 + 14편 분자 헌법(`00-index` ~ `14`)**으로 무손실 통합했으며, 구 규칙 스템과 구 `file_id`를 `aliases:`에 전수 보존해 O(1) 위키링크 역호환을 보장합니다.

| 편번 | 분자 헌법 문서 (`921-800.ruskill/`) | 핵심 규율 도메인 |
|:---:|:---|:---|
| **`00`** | `,.ruskill.constitution.00-index.md` | 전체 헌법 총람 인덱스 · 구 규칙 124종 → 신 조항 100% 무손실 매핑표 |
| `01` | `,.ruskill.constitution.01-folder-000-300.md` | `000.Inbox`, `100.Atlas`(46개 과학 리프·인문·실천), `200.Docket`(`220.Work` 3-Stage), `300.Field` 폴더 구조 규칙 |
| `02` | `,.ruskill.constitution.02-folder-400-500-900.md` | `400.Archive`(`410.Library`~`480.Publish`), `500.Hub`(플랫 5포털), `900.maintenance`, `942.wiki` 폴더 규칙 |
| `03` | `,.ruskill.constitution.03-naming-pmest-symbol.md` | PMEST v2 + UDC 단일 기호 패싯 파일명 문법, `R-FOLDER-PARENT-NUM-03` 넘버링·케이싱, 금지 패턴 18종 |
| `04` | `,.ruskill.constitution.04-yaml-core-props.md` | 코어 YAML 프론트매터, 큰따옴표 규격, `file_id`, `calender`, `created_date`, `child_numbering` |
| `05` | `,.ruskill.constitution.05-yaml-pmest-facets.md` | PMEST v2 8대 패싯 속성, 단일 `type` 일치, 계층 태그 표준 |
| `06` | `,.ruskill.constitution.06-markdown-format.md` | H3+ 헤딩 계층, O(1) `file_id` 위키링크, 코드블록·표·LaTeX·시각 증거·GUARDIAN 무손실 원칙 |
| `07` | `,.ruskill.constitution.07-deliverables-and-schedules.md` | 산출물 3-Stage 파이프라인(`220.Work` → `480.Publish`), 품질/검증 게이트, 일정·TaskNotes·루틴 YAML 표준 |
| `08` | `,.ruskill.constitution.08-agent-governance.md` | 멀티 CLI 공유 세션·태스크·상태판, 서브에이전트 모델 라우팅 강제, `921-500.utrskill` 및 블런더 거버넌스 |
| `09` | `,.ruskill.constitution.09-code-and-test-gates.md` | No-Console-Flash 무창 실행, 코드 7대 온톨로지·`@spec-list`, `911.test → 912.vein → cskill` 승격 게이트, `gscan` & `R-SAFE` |
| `10` | `,.ruskill.constitution.10-naming-maintenance-outlink.md` | `900.maintenance` 공통 접두어(`,.<type>.*`), 버전/날짜 컨벤션, `920.prompt`·`922.baking`·아웃링크 명명 |
| `11` | `,.ruskill.constitution.11-skill-baking-wfskill-arch.md` | `922.baking` 진입 아키텍처, `921-400.wfskill` 5대 계약, `921-500.utrskill` 우산 계층, `921.skill` 본문 규격 |
| `12` | `,.ruskill.constitution.12-rule-and-memory-meta-format.md` | 헌법 문서 표준 헤딩·4-Tier 키워드 불릿 체계 및 블런더 기록(`Fail`/`Why`/`Rule`/`Apply`) 포맷 |
| `13` | `,.ruskill.constitution.13-yaml-system-and-domain-frames.md` | `rule`, `skill`, `cskill`, `utrskill`, `baking`, `cli`, `folder`, `daily`, `maintenance`, `report` YAML 프레임 스키마 |
| `14` | `,.ruskill.constitution.14-spaced-repetition-and-mnemonics.md` | FSRS/RPG 간격 반복 카드, LaTeX 수식 Cloze 분절 보호, 3D 기억의 궁전 연계 규격 |

- **통합 블런더 SSOT (`921-300.corskill/*-blunders.md`)**: 모든 CLI의 실수·재발 결함·재발 방지 규칙은 `921-300.corskill/` 하위의 모델별 블런더 SSOT로 일원화되어 세션 시작 시 자동 인덱싱되고 `sentinel.py`와 `blunder-guard.py`가 실시간 연동 검증합니다.

### 4.3. `940.llm-wiki/942.wiki/` 온톨로지 & 도메인 리파이너리 허브 구조

| 순번 | 위키 허브 하위 경로 | 아키텍처 역할 |
|:---:|:---|:---|
| `01` | `942.wiki/942-100.overview/` | 볼트 전체 위키 총괄 목차, 그래프 통계, 린트·합성 요약 허브 |
| `02` | `942.wiki/942-200.entities/` | PMEST 6대 온톨로지 루트 인덱스 (`personality`, `space`, `target`, `matter`, `energy`, `concepts`, `code-ontology`) |
| `03` | `942.wiki/942-300.sources/` | `400.Archive` 외부 문서·아티클·도서 출처 매핑 허브 |
| `04` | `942.wiki/942-400.refinery/` | `000.Inbox`~`900.maintenance` 최상위 도메인별 정제 아웃링크 허브 (위키 엔진 첫 실행 시 생성되며 본 레포에는 `.gitkeep`만 포함) |
