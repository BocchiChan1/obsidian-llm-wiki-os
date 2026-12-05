# 02. 전체 디렉토리 트리 & 도메인별 세부 리프 전수 카탈로그 (`000.inbox` ~ `500.hub` ~ `900.maintenance` — v2.0.0)

> 본 문서는 옵시디언 LLM-Wiki 볼트의 **`000.inbox` ~ `500.hub` ~ `900.maintenance` 전 도메인·서브폴더·정규 리프 코드표**, **`400.resource/480.outbox/` 통합 출고 체계**, **`500.hub/` 최상위 5종 플랫 포털**, **`912.vein` 12대 폴리글롯 코드·데이터 혈관**, **`921-700.ruskill` 15편 분자 헌법 & `921-300.corskill` 통합 블런더 SSOT**, 그리고 **`942.wiki` 온톨로지 허브 구조**를 빠짐없이 수록한 레퍼런스입니다.

---

## 1. 최상위 도메인 아키텍처 개요 (`Single Responsibility` & `Surface vs Raw Separation`)

| 번호 대역 | 최상위 폴더 | 아키텍처 계층 | 표면 폴더 허용 파일 | 실제 마크다운(`.md`) 저장 위치 |
|:---:|:---|:---|:---|:---|
| **Root** | `.agents/`, `.cursor/`, `.obsidian/` | CLI 하네스·훅 미러 & 3-Tier 플러그인 | `AGENTS.md`, `hooks.json`, `SKILL.md`, `.mdc`, `manifest.json` | `920.prompt/921.skill/` (SSOT 원본) |
| **`000`** | `000.inbox/` | 임시 유입 버퍼 (상주 `0개` 원칙) | `AGENTS.md` (폴더노트 `000.inbox.md`는 사용자 볼트에서 생성) | 분류 즉시 `941.raw/` 또는 `420-004.digests/` 직통 이관 |
| **`100`** | `100.vault/` | 영구 객관 지식 도서관 (46개 학문·인문·직무) | `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md` | `900.maintenance/940.llm-wiki/941.raw/100.vault/...` |
| **`200`** | `200.plan/` | 루틴·실시간 작업지(`221.workpaper` 9-Kind)·타임라인 | `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md` (`221`은 작업 파일 허용) | `900.maintenance/940.llm-wiki/941.raw/200.plan/...` |
| **`300`** | `300.areas/` | 장기 프로젝트(`310`) & 지속 관심·실천 영역(`320`) | `{folder}.md`, `,.map.*`, `,.base.*`, `AGENTS.md` | `900.maintenance/940.llm-wiki/941.raw/300.areas/...` |
| **`400`** | `400.resource/` | 비-마크다운 원본 아카이브 & 통합 출고장(`480.outbox`) | 원본 바이너리 + `481.deliverables/` 단일 정본 + `482.github/` | 추출 텍스트만 `941.raw/400.resource/...` 수록 (`482.github` 예외) |
| **`500`** | **`500.hub/`** | **최상위 UI Bento 멀티 홈페이지 허브 (5종 플랫 포털)** | `home.md`, `today.md`, `projects.md`, `spaces.md`, `knowledge.md`, `AGENTS.md` | **`941.raw` 이관 예외** (하위 폴더·숫자 접두어 영구 금지) |
| **`900`** | `900.maintenance/` | 자율 운영체제 커널 OSK (4언어 코드·15편 헌법·에이전트·위키) | 시스템 코드·스킬·헌법·위키·로그 직접 보존 | 자체가 엔진 본진 (`941.raw` 이중 복제 안 함) |

---

## 2. `100.vault` 지식 도서관 세부 리프 전수 코드표

### 2.1. `110.science/` — PMEST v2 `46`개 정규 학문 리프 전수 표 (영문 약어 ASCII 오름차순 번호 고정)

| 상위 분과 | 폴더 번호·이름 | PMEST 기호 | 영문 학문명 | 한글 학문명 | 표준 YAML 태그 |
|:---|:---|:---|:---|:---|:---|
| `111.natural-science` | `111-001.astro` | `,n_sci,,astro` | Astronomy | 천문학 | `n_sci/astro` |
| `111.natural-science` | `111-002.biol` | `,n_sci,,biol` | Biology | 생물학 | `n_sci/biol` |
| `111.natural-science` | `111-003.chem` | `,n_sci,,chem` | Chemistry | 화학 | `n_sci/chem` |
| `111.natural-science` | `111-004.earth` | `,n_sci,,earth` | Earth Science | 지구과학 | `n_sci/earth` |
| `111.natural-science` | `111-005.phys` | `,n_sci,,phys` | Physics | 물리학 | `n_sci/phys` |
| `112.formal-science` | `112-001.cs` | `,f_sci,,cs` | Computer Science | 컴퓨터과학 | `f_sci/cs` |
| `112.formal-science` | `112-002.dec` | `,f_sci,,dec` | Decision Theory | 의사결정론 | `f_sci/dec` |
| `112.formal-science` | `112-003.dsci` | `,f_sci,,dsci` | Data Science | 데이터과학 | `f_sci/dsci` |
| `112.formal-science` | `112-004.gt` | `,f_sci,,gt` | Game Theory | 게임이론 | `f_sci/gt` |
| `112.formal-science` | `112-005.info` | `,f_sci,,info` | Information Theory | 정보이론 | `f_sci/info` |
| `112.formal-science` | `112-006.logic` | `,f_sci,,logic` | Logic | 논리학 | `f_sci/logic` |
| `112.formal-science` | `112-007.math` | `,f_sci,,math` | Mathematics | 수학 | `f_sci/math` |
| `112.formal-science` | `112-008.stat` | `,f_sci,,stat` | Statistics | 통계학 | `f_sci/stat` |
| `112.formal-science` | `112-009.syst` | `,f_sci,,syst` | Systems Science | 시스템과학 | `f_sci/syst` |
| `113.applied-science` | `113-001.actuar` | `,a_sci,,actuar` | Actuarial Science | 보험수리학 | `a_sci/actuar` |
| `113.applied-science` | `113-002.agri` | `,a_sci,,agri` | Agriculture | 농학 | `a_sci/agri` |
| `113.applied-science` | `113-003.arch` | `,a_sci,,arch` | Architecture | 건축학 | `a_sci/arch` |
| `113.applied-science` | `113-004.dent` | `,a_sci,,dent` | Dentistry | 치의학 | `a_sci/dent` |
| `113.applied-science` | `113-005.eng` | `,a_sci,,eng` | Engineering | 공학 | `a_sci/eng` |
| `113.applied-science` | `113-006.envsci` | `,a_sci,,envsci` | Environmental Science | 환경과학 | `a_sci/envsci` |
| `113.applied-science` | `113-007.ergon` | `,a_sci,,ergon` | Ergonomics | 인간공학 | `a_sci/ergon` |
| `113.applied-science` | `113-008.foodsci` | `,a_sci,,foodsci` | Food Science | 식품과학 | `a_sci/foodsci` |
| `113.applied-science` | `113-009.forens` | `,a_sci,,forens` | Forensic Science | 법과학 | `a_sci/forens` |
| `113.applied-science` | `113-010.hsci` | `,a_sci,,hsci` | Health Science | 보건학 | `a_sci/hsci` |
| `113.applied-science` | `113-011.lis` | `,a_sci,,lis` | Library & Information Science | 문헌정보학 | `a_sci/lis` |
| `113.applied-science` | `113-012.med` | `,a_sci,,med` | Medicine | 의학 | `a_sci/med` |
| `113.applied-science` | `113-013.mil` | `,a_sci,,mil` | Military Science | 군사학 | `a_sci/mil` |
| `114.social-science` | `114-001.anthro` | `,s_sci,,anthro` | Anthropology | 인류학 | `s_sci/anthro` |
| `114.social-science` | `114-002.archaeo` | `,s_sci,,archaeo` | Archaeology | 고고학 | `s_sci/archaeo` |
| `114.social-science` | `114-003.busadm` | `,s_sci,,busadm` | Public / Business Admin | 행정학 | `s_sci/busadm` |
| `114.social-science` | `114-004.comm` | `,s_sci,,comm` | Communication Studies | 커뮤니케이션학 | `s_sci/comm` |
| `114.social-science` | `114-005.crim` | `,s_sci,,crim` | Criminology | 범죄학 | `s_sci/crim` |
| `114.social-science` | `114-006.cultst` | `,s_sci,,cultst` | Cultural Studies | 문화연구 | `s_sci/cultst` |
| `114.social-science` | `114-007.demo` | `,s_sci,,demo` | Demography | 인구학 | `s_sci/demo` |
| `114.social-science` | `114-008.devst` | `,s_sci,,devst` | Development Studies | 개발학 | `s_sci/devst` |
| `114.social-science` | `114-009.econ` | `,s_sci,,econ` | Economics | 경제학 | `s_sci/econ` |
| `114.social-science` | `114-010.edsci` | `,s_sci,,edsci` | Education Science | 교육학 | `s_sci/edsci` |
| `114.social-science` | `114-011.geog` | `,s_sci,,geog` | Human Geography | 인문지리학 | `s_sci/geog` |
| `114.social-science` | `114-012.hist` | `,s_sci,,hist` | History | 역사학 | `s_sci/hist` |
| `114.social-science` | `114-013.juris` | `,s_sci,,juris` | Jurisprudence | 법학 | `s_sci/juris` |
| `114.social-science` | `114-014.ling` | `,s_sci,,ling` | Linguistics | 언어학 | `s_sci/ling` |
| `114.social-science` | `114-015.mgmt` | `,s_sci,,mgmt` | Management | 경영학 | `s_sci/mgmt` |
| `114.social-science` | `114-016.polisci` | `,s_sci,,polisci` | Political Science | 정치학 | `s_sci/polisci` |
| `114.social-science` | `114-017.psych` | `,s_sci,,psych` | Psychology | 심리학 | `s_sci/psych` |
| `114.social-science` | `114-018.soc` | `,s_sci,,soc` | Sociology | 사회학 | `s_sci/soc` |
| `114.social-science` | `114-019.socwk` | `,s_sci,,socwk` | Social Work | 사회복지학 | `s_sci/socwk` |

### 2.2. `120.humanity` · `130.protoscience` · `140.nonacademic` · `150.occupation` · `160.calendar`
- **`120.humanity/`**: `121.arts/` (문학·음악·시각예술·영화·미디어·창작 이론), `122.thought/` (철학·종교·윤리·사상)
- **`130.protoscience/`**: 정식 과학 성립 이전의 원형과학 기록
- **`140.nonacademic/`**: `141.pathological-science/`(병리과학), `142.junk-science/`(정크 사이언스), `143.pseudoscience/`(유사과학), `144.antiscience/`(반과학)
- **`150.occupation/`** (반드시 하위 폴더로 세분화하며 bare `150.occupation` 직접 배정 금지):
  - `151.specialized/`: `151-001.engineering/`, `151-002.cli/`, `151-003.obsidian/`, `151-004.research/` (사용자 전문 분야에 맞게 확장)
  - `152.work/`: 직무·실무 지식 및 프로젝트 레퍼런스 정본
  - `153.learning/`: 자기주도 학습·독학·자격 준비 노트
- **`160.calendar/`**: 연간·분기·월간 캘린더 마스터 노트

---

## 3. `200.plan` · `400.resource/480.outbox` · `500.hub` 핵심 운영 도메인 카탈로그

### 3.1. `200.plan/220.tasks/221.workpaper/` — 9-Kind 실시간 작업지 모듈라이저
- `200.plan/220.tasks/` 하위에는 오직 **`221.workpaper/`**만 유지합니다(최종 완성 산출물은 `400.resource/480.outbox/`로 단일 출고).
- `workpaper.modularizer.py` 및 `vault-file-tree` v2가 작업지 파일을 **9대 역할 버킷(`wp-hub` · `wp-canvas` · `wp-mnemonic` · `wp-final` · `wp-hw` · `wp-ref` · `wp-symbol` · `wp-asset` · `wp-archive`)**으로 자동 분류하고 `_VerNN` 2자리 버전과 `.pdf.annot.json` 필기 사이드카를 원자적으로 보호합니다.

### 3.2. `400.resource/480.outbox/` — 최종 산출물 & 공개 배포 단일 정본
- **`481.deliverables/`** (`410.documents/`와 1:1 대칭 구조):
  - `481-001.pdf/` (최종 PDF), `481-002.slides/` (프레젠테이션 슬라이드), `481-003.docs/` (문서/스프레드시트), `481-004.md/` (정본 마크다운), `481-005.notebooks/` (노트북/코드 산출물), `481-999.log/` (출고 감사 로그), `_superseded/` (구버전 자동 격리).
- **`482.github/`**: 공개 GitHub 아키텍처·오픈소스 블루프린트 배포 스테이징 구역(`941.raw` 이관 예외).

### 3.3. `500.hub/` — 최상위 5종 플랫 UI Bento 멀티 홈페이지 허브
- **절대 구조 규칙**: 하위 폴더 생성 금지 · 숫자 접두어 금지 · `941.raw` 이관 예외 · 영단어 **5종 플랫 포털**만 배치:
  - `500.hub/home.md` (`portal: home`): 통합 관제 홈 (Navbar · Hero · 6-KPI · WeatherNext 3 115px Strip · Command Bento · 6-Domain Cards · Recent Stream)
  - `500.hub/today.md` (`portal: today`): 일간 실행 · 마감 레일 · 루틴 트래커
  - `500.hub/projects.md` (`portal: projects`): 장기 프로젝트 · `221.workpaper` 현황판
  - `500.hub/spaces.md` (`portal: spaces`): 일상 관심·취미·실천 영역 포털
  - `500.hub/knowledge.md` (`portal: knowledge`): `100.vault` 46개 학문 리프 & `942.wiki` 온톨로지 탐색 허브
  - `500.hub/AGENTS.md`: L1 포털 규약 헌법

---

## 4. `900.maintenance` 핵심 혈관 (`912.vein` 12종) · 15편 분자 헌법 · `942.wiki` 허브

### 4.1. `910.codey/912.vein/` 12대 폴리글롯 코드 & 정형 데이터 혈관 (`912-001` ~ `912-012`)

코드 실행 중요도 순으로 4대 언어 정본 소스(`001`~`004`)와 8대 구조화 데이터 프레임(`005`~`012`)을 영구 분리합니다.

| 폴더명 | 파일 접두어 / 포맷 | 전담 코드 · 데이터 · 시스템 역할 |
|:---|:---|:---|
| **`912-001.py/`** | `,.py.<domain>.<action>.py` | Python 오케스트레이션, 로컬 AI/ML/ONNX/LanceDB 글루, 10-Layer `tcheck`, Shadow Diff Oracle |
| **`912-002.rs/`** | `,.rs.<crate>.<module>.rs` | **Rust 4-크레이트 워크스페이스** (`vault-core`, `vault-audit`, `vault-cli`, `vault-accel` PyO3 Coarse-FFI) |
| **`912-003.go/`** | `go.vault-hub.<module>.go` | **Go 무의존성 제어 평면·캐시 허브** (`vault-hub.exe`, `127.0.0.1:17940`, `<2ms` 조회 · 데몬 RAM 감시) |
| **`912-004.mjs/`** | `,.mjs.*` | Node.js ESM 스크립트, 옵시디언 플러그인 회귀 테스트 및 모바일 34KB 빌드 파이프라인 |
| `912-005.yaml/` | `,.yaml.frame.*.yaml` / `stem-leaf.yaml` | 도메인별 YAML 프론트매터 표준 템플릿 및 46개 학문 리프·폴더 번호 매핑 사전 |
| `912-006.md/` | `,.md.*` | 워크플로우 주입용 마크다운 프롬프트 조각 |
| `912-007.html/` | `,.html.*` | 리포트·대시보드 렌더링용 HTML 템플릿 |
| `912-008.json/` | `,.json.folder-file-id-map.json` 등 | **영구 폴더 `file_id` 정본 맵**, 고유명사 영문 표준 사전, 캘리브레이션 상태 캐시 |
| `912-009.base/` | `912-009-001.bases` | 옵시디언 Bases 데이터베이스 뷰 마스터 스키마 |
| `912-010.txt/` | `,.txt.*` | 외부 RAG 업로드용 압축 텍스트 번들 |
| `912-011.npz/` | `,.npz.*` | 768차원 NumPy 압축 블런더 임베딩 행렬 (`nomic-embed-text-v1.5`) |
| `912-012.csv/` | `,.csv.*` | 정량 데이터셋 및 매핑 테이블 |

### 4.2. `921-700.ruskill/` 15편 분자 헌법 & `921-300.corskill/` 통합 블런더 SSOT

과거 파편화되어 있던 **124개 개별 규칙 문서**를 단 1건의 규칙·테이블·예시 누락 없이 **1개 총람 인덱스 + 14편 분자 헌법(`00-index` ~ `14`)**으로 무손실 통합했으며, 구 규칙 스템과 구 `file_id`를 `aliases:`에 전수 보존해 O(1) 위키링크 역호환을 보장합니다.

| 편번 | 분자 헌법 문서 (`921-700.ruskill/`) | 핵심 규율 도메인 |
|:---:|:---|:---|
| **`00`** | `,.ruskill.constitution.00-index.md` | 전체 헌법 총람 인덱스 · 구 규칙 124종 → 신 조항 100% 무손실 매핑표 |
| `01` | `,.ruskill.constitution.01-folder-000-300.md` | `000.inbox`, `100.vault`(46개 과학 리프·인문·직무), `200.plan`, `300.areas` 폴더 구조 규칙 |
| `02` | `,.ruskill.constitution.02-folder-400-500-900.md` | `400.resource`(`410`~`480.outbox`), `500.hub`(플랫 5포털), `900.maintenance`, `942.wiki` 폴더 규칙 |
| `03` | `,.ruskill.constitution.03-naming-pmest-symbol.md` | PMEST v2 + UDC 단일 기호 패싯 파일명 문법, 금지 패턴 18종, 통합 블런더 전환 규칙 |
| `04` | `,.ruskill.constitution.04-yaml-core-props.md` | 코어 YAML 프론트매터, 큰따옴표 규격, `file_id`, `calender`, `created_date` |
| `05` | `,.ruskill.constitution.05-yaml-pmest-facets.md` | PMEST v2 8대 패싯 속성, 단일 `type` 일치, 계층 태그 표준 |
| `06` | `,.ruskill.constitution.06-markdown-format.md` | H3+ 헤딩 계층, O(1) `file_id` 위키링크, 코드블록·표·LaTeX·시각 증거·GUARDIAN 무손실 원칙 |
| `07` | `,.ruskill.constitution.07-deliverables-and-schedules.md` | 산출물 3-Tier 라이프사이클(`480.outbox`), 품질/검증 게이트, 일정·TaskNotes·루틴 YAML 표준 |
| `08` | `,.ruskill.constitution.08-agent-governance.md` | 멀티 CLI 공유 세션·태스크·상태판, 서브에이전트 모델 라우팅 강제, AI 표준 식별자 및 블런더 거버넌스 |
| `09` | `,.ruskill.constitution.09-code-and-test-gates.md` | No-Console-Flash 무창 실행, 코드 7대 온톨로지·`@spec-list`, `911.test → 912.vein → cskill` 승격 게이트, `R-SAFE` |
| `10` | `,.ruskill.constitution.10-naming-maintenance-outlink.md` | `900.maintenance` 공통 접두어(`,.<type>.*`), 버전/날짜 컨벤션, `920.prompt`·`922.baking`·아웃링크 명명 |
| `11` | `,.ruskill.constitution.11-skill-baking-wfskill-arch.md` | `922.baking` 진입 아키텍처, `921-800.wfskill` 5대 계약, `921.skill` 본문·헤딩·리스트 규격 |
| `12` | `,.ruskill.constitution.12-rule-and-memory-meta-format.md` | 헌법 문서 표준 헤딩·4-Tier 키워드 불릿 체계 및 블런더 기록(`Fail`/`Why`/`Rule`/`Apply`) 포맷 |
| `13` | `,.ruskill.constitution.13-yaml-system-and-domain-frames.md` | `rule`, `skill`, `cskill`, `baking`, `cli`, `folder`, `daily`, `maintenance`, `report` YAML 프레임 스키마 |
| `14` | `,.ruskill.constitution.14-spaced-repetition-and-mnemonics.md` | FSRS/RPG 간격 반복 카드, LaTeX 수식 Cloze 분절 보호, 3D 기억의 궁전 연계 규격 |

- **통합 블런더 SSOT (`921-300.corskill/*-blunders.md`)**: 모든 CLI의 실수·재발 결함·재발 방지 규칙은 `921-300.corskill/` 하위의 모델별 블런더 SSOT로 일원화되어 세션 시작 시 자동 인덱싱되고 `sentinel.py`와 `blunder-guard.py`가 실시간 연동 검증합니다.

### 4.3. `940.llm-wiki/942.wiki/` 온톨로지 & 도메인 리파이너리 허브 구조

| 순번 | 위키 허브 하위 경로 | 아키텍처 역할 |
|:---:|:---|:---|
| `01` | `942.wiki/942-100.overview/` | 볼트 전체 위키 총괄 목차, 그래프 통계, 린트·합성 요약 허브 |
| `02` | `942.wiki/942-200.entities/` | PMEST 6대 온톨로지 루트 인덱스 (`personality`, `space`, `target`, `matter`, `energy`, `concepts`, `code-ontology`) |
| `03` | `942.wiki/942-300.sources/` | `400.resource` 외부 문서·아티클·도서 출처 매핑 허브 |
| `04` | `942.wiki/942-400.refinery/` | `000.inbox`~`900.maintenance` 최상위 도메인별 정제 아웃링크 허브 (`942-001.inbox` ~ `942-900.maintenance` — 위키 엔진 첫 실행 시 생성되며 본 레포에는 `.gitkeep`만 포함) |
