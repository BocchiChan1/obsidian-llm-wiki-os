# Obsidian LLM-Wiki OS (`obsidian-llm-wiki-os`) · v3.4.0 무-VRAM `$0` 무료 API 캐스케이드 · 0-AI RAG v3 · 21종 플러그인 & 13종 CSS 스니펫 · YAML/PMEST 게이트 · 9중 보안 게이트(`gscan --deep`)

[![Repository](https://img.shields.io/badge/repo-obsidian--llm--wiki--os-24201c?style=flat-square)](https://github.com/BocchiChan1/obsidian-llm-wiki-os)
[![Architecture Version](https://img.shields.io/badge/version-3.4.0-e2b86b?style=flat-square)](VERSION)
[![Release Date](https://img.shields.io/badge/updated-2026--12--29-1c1916?style=flat-square)](CHANGELOG.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-6bbf8a?style=flat-square)](LICENSE)
![Platform: Windows 10/11 · macOS · Linux](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-0078d6?style=flat-square)
![Obsidian 1.7+](https://img.shields.io/badge/obsidian-1.7%2B-7c3aed?style=flat-square)
![Zero GPU Required](https://img.shields.io/badge/GPU-0%20VRAM%20%7C%20Free--API%20%2B%200--AI%20RAG-16a34a?style=flat-square)

> 🌐 **Language / 언어**: **[🇺🇸 English (`README.md`)](README.md)** · **🇰🇷 한국어 (`README.ko.md`, 현재 문서)**

### ✨ Obsidian LLM-Wiki OS v3.4.0 핵심 특징

- **무-VRAM `$0` 무료 API 캐스케이드 전면 전환 & 로컬 모델 기본 스택 퇴역 (`v3.4.0` 신규)**: 무거운 로컬 GPU 모델 스택(`Ollama`, `LanceDB`, `3-Model CoT`, `OpenDecider :8000`, `ollama-models.json`, `docker-compose.ai.yml`)을 기본 아키텍처에서 공식 퇴역했습니다! 일상 검색은 CPU에서 `50ms` 미만으로 동작하는 **0-AI 품질 랭킹 아웃링크 RAG v3**(Python + Go `vault-rag`)가 전담하고, LLM 추론과 System-1 JSON 라우팅은 순수 stdlib `915.code-harness/,.code-harness.free-api-cascade.py`(**Groq Zero-Data-Retention `fast`/`balanced`/`deep` → Cerebras → OpenRouter `:free` → Google Gemini**, 선택형 `CUSTOM_OPENAI_BASE_URL`) + [`packages/ai-stack/free-api-providers.json`](packages/ai-stack/free-api-providers.json) · [`env.free-api.example`](packages/ai-stack/env.free-api.example)로 동작합니다 ([`docs/11`](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md))
- **21종 제로-텔레메트리 옵시디언 플러그인(`+3` 신규 · `+4` 업그레이드) & 13종 무블러 CSS 스니펫 최신화 (`v3.4.0` 신규)**: 신규 플러그인 3종(**`core-perf-engine`** `v1.2.0`, **`custom-plugin-manager`** `v1.0.0`, **`vault-control-center`** `v2.0.0`) 추가 + 4종 업그레이드(**`safe-startup-mediator`** `v1.5.0`, **`vault-freedraw-pdf`** `v1.1.1`, **`plugin-usage-tracker`** `v1.2.0`, **`llm-wiki-chat`** `v2.0.0`) + [`packages/obsidian-css/`](packages/obsidian-css/README.md) CSS 스니펫 7종 최신화 ([`packages/obsidian-plugins/`](packages/obsidian-plugins/README.md))
- **신규 결정론적 YAML · PMEST 품질 게이트 3종 (`v3.4.0` 신규)**: `915.code-harness/,.code-harness.yaml-frontmatter-layout.py`(표준 키 순서·쌍따옴표 정규화), `912-001.py/,.py.yaml.strict-validator.py`(볼트 전역 YAML 스키마 검증), `912-001.py/,.py.yaml.pmest-master-gate.py`(PMEST v2 파일명↔YAML·`file_id` 일치 검증) 기본 탑재 — AI 토큰 `0원` · VRAM `0GB`
- **9중 다층 오픈소스 보안·개인정보 게이트 (`gscan --deep`)**: `git_multi_scanner_pkg.py`(**MongoDB Kingfisher Rust Vectorscan** + **Yelp `detect-secrets`** + **Skyscanner `whispers`** + **Google `osv-scanner`** + **CSS/SVG/이미지 메타데이터 스캔**)를 신원 잠금 + Engine A(24종) + Gitleaks v8 + TruffleHog v3 + `audit_public_release.py --strict-layer5` 위에 중첩 통합 ([`docs/10`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md))
- **복사 우선(Copy-First) 그림자 중앙집중화 · 초보자 이중 가드 · 스타터 티어**: [`scripts/shadow_centralize.py`](scripts/shadow_centralize.py), **이중 가드(Dual Guard)**(`blunder-guard.py` **Rail 13** + `VAULT.md` `CONSERVATIVE-GUARD-01`), **`--tier starter | standard | full`**, 기기 전용 `vault-profile.local.json`, [`docs/09`](docs/09-safe-centralization-and-beginner-guard-guide.ko.md) 기본 탑재
- **2계층 CLI 헌법 & 단일 스킬 루트 (`VAULT-SKILL-921-ONLY-01`)**: Tier-1 **[`VAULT.md`](VAULT.md)** + **6종 Tier-2 CLI 오버레이**([`CLAUDE.md`](CLAUDE.md) · [`GEMINI.md`](GEMINI.md) · [`CURSOR.md`](CURSOR.md) · [`CODEX.md`](CODEX.md) · [`OPENCODE.md`](OPENCODE.md) · [`GROK.md`](GROK.md)) + **7개 L1 도메인 `*/AGENTS.md`**, `R-SKILL-LANG-01`, `921.skill/` 단일 정본 체계 확립
- **보편 폴더 분류체계 · PMEST v2 최종 연산자 & 아틀라스 게이트**: **`000.Inbox` · `100.Atlas` · `200.Docket`(`220.Work/{221.Mats → 222.Drafts → 223.Deliverables}`) · `300.Field` · `400.Archive`(`410.Library`/`420.Visuals`/`470.Finals`/`480.Publish`) · `500.Hub` · `900.maintenance`**, **Capital-First** `R-FOLDER-PARENT-NUM-01/02/03` v2 및 **`PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`** ([`docs/04`](docs/04-pmest-v2-naming-and-bootstrap-guide.md) · [`docs/08`](docs/08-v3-architecture-and-security-gate-guide.ko.md))
- **기존 볼트 무손실 리패치 & 원자적 `--rollback`**: 운영 중인 옵시디언 볼트에 노트 삭제 `0건`으로 덧씌우고 `vault-profile.json` 딥 백필·`--tier starter`·`--with-css`·플러그인/gitignore 무손실 병합·macOS/Linux `.sh`·원클릭 `--rollback` 지원 ([`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.ko.md) · [`scripts/repatch_existing_vault.py`](scripts/repatch_existing_vault.py))
- **4언어 폴리글롯 커널 & 500.Hub Bento**: Rust(`pyo3 0.29.3`, `serde_json 1.0.157`, CVE 0건)·Go(`vault-hub :17940` + `vault-rag`)·Python·Node 폴리글롯 커널 + `500.Hub/` Bento 포털(무료 WeatherNext 3 포함) + **21종 실용 플러그인** + **13종 무블러 CSS 스니펫** *(자매 프라이버시/광고차단 오픈소스 프로젝트: [`BocchiChan1/uguard-zero`](https://github.com/BocchiChan1/uguard-zero))*

> **[🏛️ Repository Overview | 보편 오픈소스 아키텍처 설계도 — `obsidian-llm-wiki-os` v3.4.0]**
> 누구나 신규 볼트뿐 아니라 **이미 운영 중인 자신의 옵시디언(Obsidian) 지식 볼트**에도 **GPU `0GB` VRAM** 환경에서 즉시 무손실 이식할 수 있도록 설계된 **'`v3.4.0` 보편 폴더 구조(`000.Inbox` ~ `500.Hub` ~ `900.maintenance`) · 0-AI 품질 랭킹 아웃링크 RAG v3(Python+Go, `<50ms`, `$0`) · 무-VRAM `$0` 무료 API 캐스케이드(`Groq ZDR → Cerebras → OpenRouter Free → Gemini`) · 복사 우선 그림자 중앙집중화(`shadow_centralize.py`) · 초보자 이중 가드(`Rail 13` + `CONSERVATIVE-GUARD-01`) · 2계층 CLI 헌법(`VAULT.md` + 6종 오버레이 + 7개 L1 `*/AGENTS.md`) · 9중 Git 보안 게이트(`gscan --deep` + Engine A 24종) · 결정론적 YAML/PMEST 품질 게이트 3종 · 4언어 폴리글롯 커널(`Rust`/`Go`/`Node`/`Python` — 최상위 Python 26종 + 코어 하네스 20종 기본 탑재) · 8계층 단일 스킬 SSOT(입문 스킬 카드 7종) · `500.Hub/` Zero-Lag Bento 포털 · 21종 제로-텔레메트리 옵시디언 플러그인 · 13종 무블러 CSS 스니펫'** 공개 블루프린트입니다.
> - **신규 볼트 클론**: `git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault`
> - **기존 볼트 무손실 리패치 (사전 드라이런)**: `python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --raw-mode hybrid_inplace --with-hub --with-css --plugins minimal --dry-run`
> - **비개발자·기획자**는 별도 GPU 없이 일반 노트북에서도 각 섹션의 **아키텍처 다이어그램, 가이드(`docs/06`~`11`), 무-GPU 사양표, 스타터 패키지(`packages/`)**만으로 전체 지식 체계를 즉시 도입할 수 있습니다.
> - **엔지니어·시스템 아키텍트**는 기존 볼트에 무손실 리패치하거나 표준 폴더 골격(`000.Inbox` ~ `500.Hub` ~ `900.maintenance`), 2계층 지연 로딩 헌법([`VAULT.md`](VAULT.md) + 6종 CLI 오버레이 + 7개 L1 `*/AGENTS.md`), 상세 명세서(`docs/01`~`11`), 스타터 패키지(`packages/`)를 그대로 적용하여 **기존 로컬 환경·외부 서버와 포트·코드 충돌(`0%`) 없이 독립된 자율형 지식 볼트**를 구축할 수 있습니다.
> - **릴리즈 무결성 게이트**: `python -B -X utf8 scripts/audit_public_release.py --strict-layer5` + `python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan . --deep` (Kingfisher + detect-secrets + whispers + osv-scanner + Gitleaks + TruffleHog + `noreply` 신원 검증 + 5-Layer 개인정보·시크릿·폴리글롯 구문·구조·무창 실행 게이트).

> **[📚 Deep-Dive Documentation Index | 심층 레퍼런스 & 스타터 패키지 바로가기]**
> - **[`docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md`](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md)** ([🇺🇸 EN](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.md)) — **`v3.4.0` 가이드 (신규): 무-VRAM `$0` 무료 API 캐스케이드(로컬 Ollama/LanceDB 퇴역) · 21종 제로-텔레메트리 플러그인(`+3` 신규 · `+4` 업그레이드) · CSS 7종 최신화 · YAML/PMEST 결정론적 품질 게이트 3종**
> - **[`docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md)** ([🇺🇸 EN](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md)) — **`v3.3.0` 가이드: 9중 `gscan --deep` 보안 스택(Kingfisher·detect-secrets·whispers·osv-scanner·메타데이터) · 13종 CSS 스니펫(`packages/obsidian-css/`) · 0-AI RAG v3(Python+Go) · 1줄 규칙 넛지**
> - **[`docs/09-safe-centralization-and-beginner-guard-guide.ko.md`](docs/09-safe-centralization-and-beginner-guard-guide.ko.md)** ([🇺🇸 EN](docs/09-safe-centralization-and-beginner-guard-guide.md)) — **`v3.2.0` 안전 중앙집중화 · 초보자 이중 가드(`Rail 13` + `CONSERVATIVE-GUARD-01`) · 복사 우선 `shadow_centralize.py` · `--tier starter` · 다중 기여자 Zone A/B/C · Plan A/B & 무료 API vs 로컬 LLM 가이드**
> - **[`docs/08-v3-architecture-and-security-gate-guide.ko.md`](docs/08-v3-architecture-and-security-gate-guide.ko.md)** ([🇺🇸 EN](docs/08-v3-architecture-and-security-gate-guide.md)) — **`v3.2.0` 아키텍처 가이드: 2계층 `VAULT.md` 헌법 · `v2 → v3.2` 폴더 개편 · 아틀라스 게이트 · `R-FOLDER-PARENT-NUM-01/02/03` v2 · `gscan` 5-Layer + Engine A 보안 게이트 · Turbo Hybrid RAG · Vault Mission Control v6.0 블루프린트**
> - **[`docs/06-existing-vault-migration-and-repatch-guide.ko.md`](docs/06-existing-vault-migration-and-repatch-guide.ko.md)** ([🇺🇸 EN](docs/06-existing-vault-migration-and-repatch-guide.md)) — **`v3.2.0` 기존 볼트 무손실 이식·리패치·`--tier starter`·버전 업그레이드(`v2.0.x/v3.0.0/v3.1.0→v3.2.0`)·macOS/Linux 이식성·원자적 롤백 완전 안내서**
> - **[`docs/01-baseline-system-configuration.md`](docs/01-baseline-system-configuration.md)** — **상시 운영 기본 시스템 구성 백과사전** (Windows Tier 1~3 권장사양 · `913.shell` 무창 데몬 · 루프백 포트 맵 `:17940` Go `vault-hub`·`:17945` Mission Control v6.0 포함 · 로컬 **3-Model CoT** & OSK 4-Step 벤치마크 · **18종 기본 탑재 / 47모듈 레퍼런스 코드 하네스 카탈로그** · 11종 번들 범용 플러그인)
> - **[`docs/02-directory-tree-and-domain-catalog.md`](docs/02-directory-tree-and-domain-catalog.md)** — **`000.Inbox` ~ `500.Hub` ~ `900.maintenance` 전 도메인 폴더·리프 카탈로그** (`100.Atlas` 46학문+가치·순수학문 게이트 · `200.Docket/220.Work` 3단계 파이프라인 · `300.Field` · `400.Archive/{410.Library,420.Visuals,470.Finals,480.Publish}` · `500.Hub` · `916.tools/mobile-plugins` · `921-500.utrskill` + `921-800.ruskill` · `942-500.deep-atlas`)
> - **[`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md)** — **보편 폴리글롯·Python 27대 자동화 도메인 · `VaultCli` 치트시트(`gscan` 포함) · `911.test` 10-Layer `tcheck` · 13-Rail Blunder Guard · `tpoly`**
> - **[`docs/04-pmest-v2-naming-and-bootstrap-guide.md`](docs/04-pmest-v2-naming-and-bootstrap-guide.md)** — **`PMEST-KEBAB-AMP-DOLLAR-01` + `$alias` 명명법 · `R-FOLDER-PARENT-NUM-01/02/03` v2 Capital-First · 노트 & 영구 폴더 `file_id` O(1) 해석(`folder-resolver.py`) · 안전 리네임 & 8대상 연쇄 최신화**
> - **[`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md)** — **4언어 폴리글롯 가속(`Rust` 4-크레이트 · `Go` `:17940` · `Node ESM` · `Python`) · OSK 커널 · Zero-Lag 하드포크 옵시디언 플러그인 생태계 & Mission Control v6.0 블루프린트**
> - **[`packages/homepage-hub/README.md`](packages/homepage-hub/README.md)** — **`500.Hub/` Warm Obsidian Bento 홈페이지 구조 & 무료 Google DeepMind WeatherNext 3 (`WN3→WN2→OM`) 스타터 패키지**
> - **[`packages/ai-stack/README.md`](packages/ai-stack/README.md)** — **무-VRAM 0-AI Outlink RAG v3 · `$0` 무료 API 캐스케이드(`free-api-providers.json` + `env.free-api.example`) · 10-Layer `tcheck` · 6-역할 멀티 CLI 원클릭 패키징**
> - **[`packages/obsidian-plugins/README.md`](packages/obsidian-plugins/README.md)**, **[`packages/obsidian-css/README.md`](packages/obsidian-css/README.md)** & **[`packages/spe-chan-obsidian-plugin/README.md`](packages/spe-chan-obsidian-plugin/README.md)** — **범용 실용 옵시디언 플러그인 21종 · 무블러 CSS 스니펫 13종 · 스페짱 AI Read-Only 위키 챗 플러그인(`v2.0.0`)**
> - **[`scripts/README.md`](scripts/README.md) · [`VAULT.md`](VAULT.md) / [`CLAUDE.md`](CLAUDE.md) / [`GEMINI.md`](GEMINI.md) / [`CURSOR.md`](CURSOR.md) / [`CODEX.md`](CODEX.md) / [`OPENCODE.md`](OPENCODE.md) / [`GROK.md`](GROK.md) · [`CHANGELOG.md`](CHANGELOG.md) · [`VERSION`](VERSION)** — **리패치 CLI · `shadow_centralize.py` · `gscan --deep` & 5-Layer 공개 검수기 · 2계층 루트 헌법 + 7개 L1 `*/AGENTS.md` & `v3.4.0` 변경 이력**

---

## 0. 시스템·하드웨어 권장사양 (3-Tier System & Hardware Requirements — 전 티어 GPU 불필요)

도입 목적과 보유 PC에 따라 일반 Windows·macOS·Linux 노트북에서 **NVIDIA GPU·Ollama·LanceDB 없이(`0GB` VRAM)** 단계적으로 도입할 수 있습니다.

| 도입 티어 | 권장 대상 워크로드 | OS · CPU · RAM | GPU · 저장공간 | 필수 런타임 스택 |
|:---|:---|:---|:---|:---|
| **Tier 1 (스타터 · GPU 불필요)** | 표준 볼트 골격 · `500.Hub/` 홈페이지 · **21종 제로-텔레메트리 플러그인** & **13종 CSS 스니펫** · 0-AI 아웃링크 RAG v3 · YAML/PMEST 품질 게이트 | **Windows 10/11 · macOS · Linux**<br/>4코어 CPU · **8GB RAM** | **GPU 불필요 (`0GB` VRAM)**<br/>**1~2GB SSD** | Python 3.12+ · Node 20+ · Obsidian 1.7+ |
| **Tier 2 (권장 표준 · 무료 API · GPU 불필요)** | Tier 1 + **`$0` 무료 API 캐스케이드 (`fast`/`balanced`/`deep` + System-1 JSON 라우터 · Groq ZDR → Cerebras → OpenRouter `:free` → Gemini)** · 10-Layer `tcheck` · 9-Layer `gscan --deep` | **Windows 11 · macOS · Linux**<br/>6~8코어 CPU · **16GB RAM** | **GPU 불필요 (`0GB` VRAM)**<br/>**3GB SSD** | Tier 1 + 무료 API 키 (`GROQ_API_KEY` 등 환경변수) |
| **Tier 3 (풀 폴리글롯 · GPU 불필요)** | Tier 2 + **Rust 4-크레이트 Coarse-FFI 가속(`21.9x–38.6x`)** + **Go `vault-hub`(`:17940`) & `vault-rag`** + **멀티 CLI 오케스트레이션** | **Windows 11 · macOS · Linux**<br/>8~16코어 CPU · **16~32GB RAM** | **GPU 불필요 (`0GB` VRAM)**<br/>**5GB SSD** | Tier 2 + **Rust 1.88+** · **Go 1.24+** |

> **빠른 시작 A — 신규 볼트 (`git clone`)**:
> ```bash
> git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git my-vault
> cd my-vault
> python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only
> ```
>
> **빠른 시작 B — 이미 쓰는 내 옵시디언 볼트에 무손실 리패치 (`v3.4.0` · 초보자 `--tier starter` 지원)**:
> ```bash
> git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git os-source
> # 1. 변경 예정 항목 사전 확인 (기본 dry-run · 디스크 쓰기 0건 · 초보자는 --tier starter 권장)
> python -B -X utf8 os-source/scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --tier starter --device-id "main-pc" --raw-mode hybrid_inplace --with-hub --plugins minimal --with-hooks --dry-run
> # 2. 동일 옵션으로 안전 적용 (적용 전 자동 스냅샷 생성 · 원클릭 --rollback 보장)
> python -B -X utf8 os-source/scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --tier starter --device-id "main-pc" --raw-mode hybrid_inplace --with-hub --plugins minimal --with-hooks --apply
> # 3. 흩어진 기존 스크립트 복사 우선(Copy-First) 그림자 점검 (원본 수정 0건)
> python -B -X utf8 os-source/scripts/shadow_centralize.py discover --roots "/path/to/legacy-scripts"
> # 4. 0-AI 아웃링크 RAG v3 색인 빌드 및 검색 (<50ms · 0 VRAM · 0원)
> python -B -X utf8 "/path/to/your-vault/900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py" build
> ```
> *(초보자이거나 여러 기기를 안전하게 정리 중이라면 [`docs/09`](docs/09-safe-centralization-and-beginner-guard-guide.ko.md)부터 읽어보세요 — 무료 클라우드 API vs 로컬 LLM 선택표 포함. macOS / Linux 사용자는 `./900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh --vault "/path/to/your-vault" --install-shims` 실행 가능. 전체 안내: [`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.ko.md) · [`docs/10`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md).)*

---

## 1. 시스템 전체 작동 구조 (한눈에 보는 v3.4.0 아키텍처)

```mermaid
flowchart TD
    subgraph IN["1. 입력 계층 (수집 · Read-Only 원본 보존)"]
        I1["000.Inbox (웹 리서치·다이제스트·메모 임시 버퍼 · Flat 0개 상주)"]
        I2["400.Archive (410.Library · 420.Visuals · 470.Finals · 480.Publish · 490.logs · Copy-Only 아카이브)"]
    end

    subgraph RAW_WIKI["2. 940.llm-wiki 2계층 지식 엔진 (무손실 격리 + 온톨로지 컴파일)"]
        R1["941.raw (무손실 원본 마크다운 격리 보관소)<br/>PMEST v2 파일명 · 표준 YAML · 10자리 불변 file_id 자동 부여"]
        R2["942.wiki (도메인별 아웃링크 위키 허브 & 6대 온톨로지 축)<br/>llm-wiki.engine.py 자동 컴파일 · 949.logs 상태 기록"]
    end

    subgraph AI_ENGINE["3. 무-VRAM 0-AI 아웃링크 RAG v3 + $0 무료 API 캐스케이드 계층 (GPU 0GB)"]
        A1["0-AI 품질 랭킹 아웃링크 RAG v3 (Python rag_registry_pkg + Go vault-rag · <50ms · 1-hop 그래프 부스트 · S/A/B/C 등급)"]
        A2["무-VRAM $0 무료 API 캐스케이드 (Groq ZDR fast/balanced/deep -> Cerebras -> OpenRouter :free -> Google Gemini)"]
        A3["System-1 JSON 라우터 (decide_systemone_free) & Read-Only Wiki Jail (:18793 · 선택형 CUSTOM_OPENAI_BASE_URL)"]
    end

    subgraph OSK_KERNEL["4. 4-언어 폴리글롯 OSK 커널 (26 Py + 20 코어 하네스) · YAML/PMEST 게이트 · 9중 보안 게이트 (910.codey)"]
        K1["Rust 912-002.rs (vault-rs 4-crate · Coarse-FFI 21.9x-38.6x · CVE 0건 · VAULT_NO_RUST=1 즉시 롤백)"]
        K2["Go 912-003.go (vault-hub :17940 ~4MB 힙 <2ms + cmd/vault-rag) + 미션 관제 블루프린트 (:17945)"]
        K3["Python 912-001.py (gscan --deep 9중 보안 + YAML 엄격 검증기 + PMEST 마스터 게이트) + folder-resolver.py (100% O(1))"]
        K4["911.test 10-Layer tcheck + shadow-staging + 13-Rail 이중 가드 (Rail 9 + Rail 13 보호구역/초보자 잠금) + sentinel.py"]
    end

    subgraph CLI_PROMPT["5. 6-패널 멀티 CLI 오케스트레이션 & 8계층 단일 스킬 SSOT (920.prompt)"]
        C1["921-800.ruskill 15편 분자 헌법 > 921-500.utrskill 우산 컨트롤 플레인 > 921-000..400 하위 스킬"]
        C2["921-300.corskill 통합 블런더 SSOT (*-blunders.md · 768d NPZ 회상)"]
        C3["6-역할 멀티 CLI (Leader · Builder · Worker · Drone · Minion · Peon) + Alt+M Live Steer"]
    end

    subgraph LIVE_SURFACE["6. 500.Hub Bento UI · 200.Docket 3단계 작업 파이프라인 · 느슨한 외부 배포 경계"]
        S1["500.Hub/ 플랫 5포털 (vault-site-hub Warm Obsidian Bento + 빈 화면 방지 가드 + WeatherNext 3)"]
        S2["200.Docket/220.Work (221.Mats -> 222.Drafts -> 223.Deliverables) + Zero-Lag 하드포크 플러그인"]
        S3["400.Archive/480.Publish (481.Deliverables 단일 정본 + 482.Github 공개 스테이징)"]
    end

    IN --> R1
    R1 --> R2
    R2 <--> AI_ENGINE
    OSK_KERNEL <--> R1
    OSK_KERNEL <--> AI_ENGINE
    CLI_PROMPT <--> OSK_KERNEL
    AI_ENGINE <--> LIVE_SURFACE
    OSK_KERNEL <--> LIVE_SURFACE
    CLI_PROMPT --> S3
```

---

## 2. 아키텍처 핵심 진화 및 경로 통합 이력 (`v1.0.0 → v2.0.x → v3.4.0`)

`v1.0.0`, `v2.0.x`, `v3.0`~`v3.3`을 거쳐 **`v3.4.0` (2026-12-29)**에서는 **0-AI 아웃링크 RAG v3 + 무-VRAM `$0` 무료 API 캐스케이드**, 2계층 CLI 헌법(`VAULT.md` + 6종 오버레이 + 7개 L1 `*/AGENTS.md`), 단일 스킬 루트(`VAULT-SKILL-921-ONLY-01`), 결정론적 YAML/PMEST 품질 게이트, 9중 GitHub 푸시 보안 게이트(`gscan --deep`), 그리고 21종 제로-텔레메트리 플러그인으로 완성했습니다. 모든 퇴역 경로는 `scripts/audit_public_release.py` Layer 4와 `blunder-guard.py` Rail 2가 물리 차단합니다.

| 진화 축 | 구 `v1/v2/v3.0~3.3` 경로 (퇴역) | **`v3.4.0` 정본 경로 / 아키텍처 (2026-12-29)** | 통합 이유 및 효과 |
|:---|:---|:---|:---|
| **① 지식 아틀라스 · 가치·학문·정제 게이트** | `100.vault/` (`120.humanity`, `140.nonacademic` 4구역, `150.occupation`, `160.calendar`) | **`100.Atlas/`** (`110.Science` [46리프], `120.Humanities`, `130.Protoscience`, `140.Unproven` [2구역], `150.Practice` [`151.Expertise`~`154.Peers`]) | `ATLAS-WORTHINESS-GATE-01`(`REJECT_NON_INFORMATIVE` 전면 차단·`origin_chat:` 보호), `ATLAS-ACADEMIC-110-120-GATE-01`, `PURE-KNOWLEDGE-DISTILL-01`, `KOREAN-DISTILL-GATE-01` 적용; `160.calendar`는 `200.Docket/230.Timeline`으로 통합 |
| **② 3단계 작업 파이프라인 & 3단계 출고 경계** | `200.plan/220.tasks/221.workpaper/` · `400.resource/480.outbox/` | **`200.Docket/220.Work/`** (`221.Mats` → `222.Drafts` → `223.Deliverables`, `RAW_EXEMPT`) → **`400.Archive/470.Finals/471.Submissions`** → **`400.Archive/480.Publish/{481.Deliverables,482.Github}`** | 완료 작업물(`223.Deliverables`) → 읽기 전용 제출 확정 아카이브(`471.Submissions`) → 외부·공개 배포(`481.Deliverables` 외부 정본 · `482.Github` 공개 스테이징) 3단계 경계 정립 |
| **③ 2계층 CLI 헌법 & 단일 스킬 루트** | 루트 `AGENTS.md` · `.agents/AGENTS.md` · `500.Hub/AGENTS.md` · `.agents/skills/` · `931-001.herdr` · `914.data/mobile-plugins` | **`VAULT.md`** + **6종 CLI 오버레이**(`CLAUDE`~`GROK`) + **7개 L1 `*/AGENTS.md`** · **`VAULT-SKILL-921-ONLY-01`**(`921.skill/` 단일 루트) · `931-001.multi-cli` · `916.tools/mobile-plugins` · `942-500.deep-atlas` | 루트 규칙 중복과 `.agents/skills/` 미러 드리프트 영구 제거, `R-SKILL-LANG-01` · H3+ `PAT-SKILL-12` · Layer 4 회귀 검사 강제 |
| **④ 우산 컨트롤 플레인 · `gscan` 5-Layer 보안 · Mission Control v6.0** | 6계층 `921.skill/`(`921-700.ruskill`, `921-800.wfskill`) · 본문 전용 PII 스캔 · 기본 BM25 | **8계층 `921.skill/`(`921-500.utrskill` + `921-800.ruskill`)** · **`gscan`(`Gitleaks`+`TruffleHog`+`noreply` 강제+Rail 9)** · **Turbo Hybrid(`bm25s`+PPR+RRF)** · **Vault Mission Control v6.0 블루프린트(`:17945`)** | GitHub 배포 시 이메일·비밀키 유출 `0건` 물리 보장 + CPU 50ms 미만 렉시컬 검색 + 14-Theme 1.0x 2D Flowboard 관제(`14-Theme ↔ 18-Utrskill`) |
| **⑤ 최상위 Bento 포털 (`500.Hub`)** | `900.maintenance/950.UI/` → `500.hub/` · `500.Hub/AGENTS.md` | **`500.Hub/`** (플랫 5포털 전용 + 빈 화면 방지 가드 `R-VSH-BLANK-GUARD-01`) | 대소문자 무시 매칭 + `:has(.vsh-portal-block .vsh-root)` CSS 격리로 일반 노트 빈 화면 버그 원천 차단 |
| **⑥ 무-VRAM 무료 API 전환 (`v3.4.0`)** | `packages/ai-stack/{ollama-models.json,docker-compose.ai.yml}` · 구 로컬 `Ollama`/`LanceDB`/`OpenDecider :8000` 기본 스택 | **0-AI 아웃링크 RAG v3**(`912-001.py/,.py.rag.registry-engine.py` + Go `vault-rag`) + **`$0` 무료 API 캐스케이드**(`free-api-providers.json`, `,.code-harness.free-api-cascade.py`) + **YAML/PMEST 게이트** | 전 티어 NVIDIA GPU 요구 사양을 **`0GB` VRAM**으로 제거하고 `<50ms` 결정론적 검색 + 고속 무료 클라우드 페일오버(`Groq ZDR → Cerebras → OpenRouter → Gemini`) 구현 |

---

## 3. 전체 볼트(Vault) 표준 디렉토리 트리 & 도메인별 역할 백과사전 (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`)

> **[핵심 설계 철학 (Open-Source LLM-Wiki Standard v3.1.0)]**
> 1. **3자리 숫자 프리픽스 + Capital-First / 소문자 고정 정책 (`R-FOLDER-PARENT-NUM-01/02/03` v2)**: 부모 폴더 노트 YAML `child_numbering`(`"001"`, `"000+100"`, `"100+100"`, `"<START>+<STEP>"`, `"decade"`, `"century"`, `"none"`, `child_numbering_exclude`)이 하위 넘버링을 제어합니다. `NNN.Slug` 및 `NNN-X00.Slug`는 **Capital-First(첫 영문자 1자만 대문자 — PascalCase 아님, 예: `111.Natural-science`, `422.Ui-assets`)**, `001`/`002`/`003` 단위 번호 리프(`111-001.astro`, `912-001.py`)와 `log`/`logs`(`490.logs`, `919.logs`)는 소문자로 고정합니다. 커널 하위(`900.maintenance/910.codey`~`940.llm-wiki`)는 대소문자 구분 Linux/macOS 업그레이드 호환성을 위해 명시적 POSIX 소문자 예외를 유지합니다.
> 2. **표면(Surface) 뷰와 원본(Raw) 데이터의 물리적 분리 (`RAW_EXEMPT_PREFIXES`)**: 표면 폴더(`000.Inbox`~`400.Archive`)에는 폴더 노트·맵·베이스 뷰·L1 `AGENTS.md`만 두고, 일반 마크다운(`.md`) 본문은 **`900.maintenance/940.llm-wiki/941.raw/<원래경로>/`**로 자동 이관합니다 (`200.Docket/220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `400.Archive/410.Library/411.Crawls/`, `400.Archive/480.Publish/482.Github/`, `500.Hub/` 예외).
> 3. **2계층 루트 헌법 + 7개 L1 `*/AGENTS.md` 지연 로딩 & 영구 폴더 `file_id`**: Tier-1 [`VAULT.md`](VAULT.md) + 6종 Tier-2 CLI 오버레이는 가볍게 유지하고 7개 L1 `*/AGENTS.md`만 지연 로딩하며, 코드는 `folder-resolver.py` + `vault-profile.json`으로 O(1) 접근합니다.

### 3.1. 전체 볼트 마스터 디렉토리 트리 (`v3.4.0`)

```text
my-vault/ (<VAULT_ROOT> — Obsidian Autonomous LLM-Wiki OS v3.4.0)
├─ VERSION / CHANGELOG.md / LICENSE / README.md / README.ko.md  ← [공개 블루프린트 메타·버전·변경이력]
├─ VAULT.md                                      ← [Tier-1 공통 기준선] 전 CLI 공통 프로토콜 및 7개 도메인 L1 Load Map (루트 AGENTS.md 퇴역)
├─ CLAUDE.md / GEMINI.md / CURSOR.md / CODEX.md / OPENCODE.md / GROK.md  ← [Tier-2 CLI 오버레이] 역할별 특화 6종 오버레이
├─ .agents/                                      ← [네이티브 훅·포크 하네스 허브 — VAULT-SKILL-921-ONLY-01: .agents/skills/ 및 .agents/AGENTS.md 금지]
│  ├─ hooks.json                                 ← 네이티브 PreToolUse/PostToolUse 훅 블루프린트 (13-Rail · Rail 9/13 우회차단 · 모델라우팅)
│  ├─ agents/                                    ← 서브에이전트 정의 (leader, builder, worker, drone, search, grep, audit)
│  └─ plugins/decider-fork-harness/              ← 4-Stage Fork Layer (sharp P>=0.85 코드직행 vs split 세션분기 · Free-API System-1)
├─ .cursor/ & .obsidian/                         ← [IDE 플레이스홀더 디렉터리 (.cursor/hooks.json은 사용자 선택 생성 -> ,.py.intent.constraint-gate.py) & 옵시디언 플러그인 생태계]
├─ docs/                                         ← [심층 아키텍처·리패치·보안·초보자 안전 중앙집중화·v3.4 무료 API 명세서 11권: 01~11 (06, 08~11 영/한 이중언어)]
├─ scripts/                                      ← [리패치 CLI (`repatch_existing_vault.py`), 복사 우선 그림자 중앙집중화 (`shadow_centralize.py`) & 5-Layer 공개 검수기]
├─ packages/                                     ← [원클릭 도입 스타터·CSS·플러그인 패키지 5종]
│  ├─ homepage-hub/                              ← 500.Hub Warm Obsidian Bento CSS + 레이아웃 스키마 + 무료 WeatherNext 3 클라이언트
│  ├─ ai-stack/                                  ← 무-VRAM 무료 API 캐스케이드(`free-api-providers.json` + `env.free-api.example`) · 10-Layer tcheck · 6-역할 CLI 패키징
│  ├─ spe-chan-obsidian-plugin/                  ← 스페짱 AI Read-Only 위키 챗 플러그인(`v2.0.0`, 0-AI RAG v3 + 무료 API 캐스케이드)
│  ├─ obsidian-plugins/                          ← 범용 제로-텔레메트리 실용 옵시디언 플러그인 20종 (+ `llm-wiki-chat` = 총 21종, 무-GPU Tier 1)
│  └─ obsidian-css/                              ← 엄선 무블러 스코프 격리 CSS 스니펫 13종 (`--with-css`)
│
├─ 000.Inbox/                                    ← [임시 수집함] 리서치·메모 임시 유입 (상주 0개 · Flat 원칙 · 000.Inbox/AGENTS.md)
│
├─ 100.Atlas/                                    ← [영구 지식 도서관 본관] 가치·순수학문 게이트(110·120)·원형과학(130)·미검증(140)·실용(150)
│  ├─ 110.Science/                               ← PMEST v2 46개 정규 학문 리프 체계 (영문 약어 ASCII 알파벳순 고정)
│  │  ├─ 111.Natural-science/                    ← 자연과학 5개 리프 (111-001.astro ~ 111-005.phys)
│  │  ├─ 112.Formal-science/                     ← 형식과학 9개 리프 (112-001.cs ~ 112-009.syst)
│  │  ├─ 113.Applied-science/                    ← 응용과학 13개 리프 (113-001.actuar ~ 113-013.mil)
│  │  └─ 114.Social-science/                     ← 사회과학 19개 리프 (114-001.anthro ~ 114-019.socwk)
│  ├─ 120.Humanities/                            ← 인문학 (121.Arts / 122.Thought)
│  ├─ 130.Protoscience/ & 140.Unproven/          ← 원형과학 및 미검증 2구역 격리 (141.Pseudo · 142.Myths)
│  └─ 150.Practice/                              ← 실용·전문기술·생활 (151.Expertise/{151-001~004}, 152.Career, 153.Living, 154.Peers)
│
├─ 200.Docket/                                   ← [루틴 · 3단계 작업 파이프라인 · 타임라인] (200.Docket/AGENTS.md)
│  ├─ 210.Routine/                               ← 자동화 루틴 (211.Rest, 212.Upkeep, 213.Health)
│  ├─ 220.Work/                                  ← 3단계 작업 파이프라인 (221.Mats -> 222.Drafts -> 223.Deliverables · 3종 모두 RAW_EXEMPT)
│  └─ 230.Timeline/                              ← 일일 회고·일정·시계열 타임라인
│
├─ 300.Field/                                    ← [장기 집중 · 큐레이션 라운지] (300.Field/AGENTS.md)
│  ├─ 310.Focus/                                 ← 장기 집중 프로젝트 (311.Projects, 312.Writing, 313.Creative)
│  └─ 320.Lounge/                                ← 큐레이션 관심·실천 영역 (321.Media, 322.Culture, 323.Hobbies, 324.Practice)
│
├─ 400.Archive/                                  ← [불변 원본 아카이브 · 시각자료 · 제출 확정본 · 외부 배포] (400.Archive/AGENTS.md)
│  ├─ 410.Library/                               ← 외부 수집 코퍼스·레퍼런스·증빙 (411.Crawls [RAW_EXEMPT], 412.Records, 413.Certificates)
│  ├─ 420.Visuals/                               ← 시각·UI 에셋 (421.Captures, 422.Ui-assets, 423.Gallery)
│  ├─ 470.Finals/                                ← 읽기 전용 제출 완료 아카이브 (471.Submissions)
│  ├─ 480.Publish/                               ← [통합 외부 배포 허브] (400.Archive/480.Publish/AGENTS.md)
│  │  ├─ 481.Deliverables/                       ← 외부 배포용 최종 정본 (진행 완료본 223.Deliverables와 분리)
│  │  └─ 482.Github/                             ← 공개 GitHub 아키텍처·블루프린트 배포 스테이징 (RAW_EXEMPT)
│  └─ 490.logs/                                  ← 400번대 전 영역 파일 활동 통합 감사 로그
│
├─ 500.Hub/                                      ← [최상위 UI Bento 멀티 홈페이지 허브] 플랫 영단어 5종 전용 (하위폴더·AGENTS.md 금지 · RAW_EXEMPT)
│  └─ home.md / today.md / projects.md / spaces.md / knowledge.md
│
└─ 900.maintenance/                              ← [OSK 자율 운영체제 커널 심장부] (900.maintenance/AGENTS.md · POSIX 소문자 예외)
   ├─ 910.codey/                                 ← 911.test (10-Layer tcheck + shadow-staging) · 912.vein (12대 폴리글롯 혈관 · 최상위 .py 26종, gscan --deep·0-AI RAG v3·YAML/PMEST 게이트 포함) · 913.shell · 914.data (rag-registry/) · 915.code-harness (20종 코어 하네스, free-api-cascade·yaml-frontmatter-layout 포함) · 916.tools/mobile-plugins · 919.logs
   ├─ 920.prompt/                                ← 921.skill (VAULT-SKILL-921-ONLY-01 8계층 SSOT: 921-500.utrskill + 921-800.ruskill + 921-300.corskill) · 922.baking · 928.custom
   ├─ 930.agent/                                 ← 931.session/931-001.multi-cli (6-역할 공유) · 932.tasks · 939.logs (불변 감사)
   └─ 940.llm-wiki/                              ← 941.raw (무손실 원본) · 942.wiki (942-100~400 + 942-500.deep-atlas + Turbo Hybrid RAG) · 949.logs
```

---

### 3.2. 최상위 도메인별(`000.Inbox` ~ `500.Hub`) 핵심 기능 및 전용 도구 매핑표

| 도메인 / 하위 폴더 | 핵심 기능 및 운영 규칙 | 연결된 전용 도구 및 CLI 단축 명령 |
|:---|:---|:---|
| **`000.Inbox/`**<br/>임시 수집함 | • 외부 크롤러·다이제스트·빠른 메모가 처음 떨어지는 Flat 임시 버퍼<br/>• 상주 파일 `0개` 원칙: 분류 즉시 `941.raw` 또는 `410.Library/411.Crawls`로 자동 이관 | • `,.code-harness.raw-guard.py` (상시 감지·이관)<br/>• `hclassify "<제목>" --body "..."` (도메인·태그 자동 판별) |
| **`100.Atlas/110.Science/`**<br/>46개 정규 학문 리프 | • 자연과학(5)·형식과학(9)·응용과학(13)·사회과학(19) 총 **46개 표준 학문 리프** 고정<br/>• **순수 학문 게이트**: `110`·`120`은 순수 학술 노트 전용, 실용·직무 노트는 `150.Practice/`로 라우팅 | • `915.code-harness/,.code-harness.yaml.py` (`gen_vault_note_from_title()`)<br/>• `912-005.yaml/,.yaml.stem-leaf.yaml`<br/>• `truskill` (Rust Coarse-FFI 15편 헌법 전수 감사) |
| **`100.Atlas/150.Practice/`**<br/>전문기술·커리어·생활 | • `151.Expertise`(엔지니어링, CLI, 옵시디언, 리서치), `152.Career`, `153.Living`, `154.Peers` | • `houtlink <파일> --apply` (아웃링크 자동 연결)<br/>• `tid <file_id>` / `vhub query "/id?q=..."` (`<2ms`) |
| **`200.Docket/`**<br/>루틴·3단계 작업·타임라인 | • `210.Routine`: 휴식·유지·건강 루틴<br/>• **`220.Work` (3단계 파이프라인 — 3종 모두 `RAW_EXEMPT`)**: `221.Mats`(불변 원재료) → `222.Drafts`(진행 작업) → `223.Deliverables`(완료 작업 확정본)<br/>• `230.Timeline`: 일일 회고·캘린더·시계열 기록 | • `tskeleton` / `tslice` / `tsha` · `,.code-harness.raw-guard.py`<br/>• `,.py.workpaper.modularizer.py` *(설계 참조)*<br/>• `,.py.canvas.lean-math-decomposer.py` *(설계 참조)* |
| **`300.Field/`**<br/>장기 집중·라운지 | • `310.Focus`: 장기 프로젝트(`311.Projects`), 장문 집필(`312.Writing`), 창작(`313.Creative`)<br/>• `320.Lounge`: 재사용 가능한 미디어(`321`), 문화(`322`), 취미(`323`), 실천(`324`) | • `912-008.json/,.json.entity-canonical-dict.json`<br/>• `,.code-harness.raw-guard.py` (표면/본문 자동 분리) |
| **`400.Archive/`**<br/>원본 아카이브 & 외부 배포 | • **`410.Library`**: 수집 코퍼스(`411.Crawls`, `RAW_EXEMPT`), 기록(`412`), 증빙(`413`) — **Copy-Only** 불변<br/>• **`420.Visuals`** (`421.Captures`, `422.Ui-assets`, `423.Gallery`) & **`470.Finals`** (`471.Submissions`)<br/>• **`480.Publish`**: 대외 최종 정본(`481.Deliverables/`) & 공개 GitHub 스테이징(`482.Github/`, `RAW_EXEMPT`) | • `,.py.git.pre-push-guard.py` (`gscan` 5-Layer 보안 게이트)<br/>• `,.py.outbox.map-sync.py` (배포 맵 동기화)<br/>• `tsha <파일>` (SHA12·UTF-8·줄 수 1줄 증명) |
| **`500.Hub/`**<br/>최상위 Bento 멀티 홈페이지 | • **플랫 영단어 5종 포털**(`home`, `today`, `projects`, `spaces`, `knowledge` — 하위 폴더·숫자 금지, `RAW_EXEMPT`)<br/>• `vault-site-hub` Warm Obsidian Bento + 빈 화면 방지 가드(`R-VSH-BLANK-GUARD-01`) + 무료 **Google DeepMind WeatherNext 3**(`WN3→WN2→OM`) | • `packages/homepage-hub/` & `packages/obsidian-plugins/vault-site-hub/` (기본 탑재 스타터·플러그인)<br/>• `,.py.home.sync-dashboard.py` *(설계 참조)* |
| **`<EXTERNAL_PRIVATE_VAULT>/`**<br/>볼트 외부 분리 보안 금고 | • 민감 금융 증빙·SSH 키·복구 키·개인 `~/.config/git/` 차단 규칙은 메인 볼트 바깥 별도 경로로 완전 분리하여 Git·클라우드·AI 훅 노출 원천 차단 | • OS ACL 잠금 (`icacls` / `chmod 700`)<br/>• `gscan` 외부 `%USERPROFILE%\.config\git\` 격리 |

---

### 3.3. 루트 숨김 시스템 폴더(`.agents` · `.cursor` · `.obsidian`) & 2계층 전역 헌법 지연 로딩(`Lazy Load Map`) — "규칙 갱생"

> **[⚡ 왜 2계층 "규칙 갱생"과 `VAULT-SKILL-921-ONLY-01`이 핵심인가?]**
> 하나의 거대한 프롬프트에 수천 줄의 규칙을 몰아넣으면 **프롬프트 부패(Context Rot)**가 발생하고, `.agents/skills/`에 스킬을 복제 미러링하면 이중화 드리프트가 발생합니다.
> `v3.1.0`은 이를 3단계로 해결합니다: **① Tier-1 [`VAULT.md`](VAULT.md)에 공통 불변 규칙과 7개 도메인 `Load Map`을 두고 6종 Tier-2 CLI 오버레이(`CLAUDE.md`~`GROK.md`)가 상속**, **② 세부 규칙은 오직 7개 L1 `*/AGENTS.md`로 지연 로딩(루트 `AGENTS.md` · `.agents/AGENTS.md` · `500.Hub/AGENTS.md` 영구 퇴역)**, **③ `900.maintenance/920.prompt/921.skill/`을 단일 스킬 루트로 고정(`VAULT-SKILL-921-ONLY-01`, `.agents/skills/` 금지)하고 `.agents/hooks.json` 네이티브 훅으로 런타임에 물리 강제**합니다.

| 계층 구분 | 파일 경로 | 핵심 내용 및 런타임 강제 메커니즘 | 검증·동기화 도구 |
|:---|:---|:---|:---|
| **Tier-1 공통 기준선 + 6종 Tier-2 CLI 오버레이**<br/>(항상 자동 로드) | [`VAULT.md`](VAULT.md) (공통 Tier-1)<br/>[`CLAUDE.md`](CLAUDE.md) · [`GEMINI.md`](GEMINI.md) · [`CURSOR.md`](CURSOR.md)<br/>[`CODEX.md`](CODEX.md) · [`OPENCODE.md`](OPENCODE.md) · [`GROK.md`](GROK.md) | • GUARDIAN 무삭제, `UTF-8 no BOM + LF`, H3+ `PAT-SKILL-12`, `VAULT-SKILL-921-ONLY-01`, `R-SKILL-LANG-01`, `PMEST-KEBAB-AMP-DOLLAR-01` + `$alias`, 아틀라스 게이트, `R-FOLDER-PARENT-NUM-01/02/03` v2, 10-Layer `tcheck`, `gscan` 5-Layer 보안 게이트, 7개 도메인 `Load Map` | • `,.py.sync.cli.py sync`<br/>• `,.py.vault.agents-map.py` (`tagents`, `exit 0`)<br/>• `scripts/audit_public_release.py --strict-layer5` |
| **7개 도메인별 L1 헌법**<br/>(해당 작업 시에만 열람) | `000.Inbox/AGENTS.md` · `100.Atlas/AGENTS.md`<br/>`200.Docket/AGENTS.md` · `300.Field/AGENTS.md`<br/>`400.Archive/AGENTS.md` · `400.Archive/480.Publish/AGENTS.md`<br/>`900.maintenance/AGENTS.md` | • 작업 도메인의 L1 `AGENTS.md` **단 1개만** 지연 로딩(`<=80`줄, H3+ `### 1. Do` / `### 2. Don't`)하여 초기 컨텍스트 토큰 소모량을 **90% 이상 감축** | • `,.py.vault.agents-map.py` (`exit 0`)<br/>• `tests/test_public_smoke.py`<br/>• `,.py.maintenance.autonomous-loop.py` *(설계 참조)* |
| **`.agents/` 훅 & 4-Stage Fork 하네스** | `.agents/hooks.json`<br/>`.agents/agents/`<br/>`.agents/plugins/decider-fork-harness/`<br/>*(선택 사용자 생성 `.cursor/hooks.json`)* | • **네이티브 `PreToolUse` / `PostToolUse`**: 13-Rail `blunder-guard.py`, 서브에이전트 모델 라우팅 강제(`enforce-hydrogen.py`), `intent.constraint-gate.py` *(Cursor IDE 사용자는 선택적으로 `.cursor/hooks.json`을 직접 생성해 기본 탑재된 `,.py.intent.constraint-gate.py`에 연결 가능 — `.cursor/`에는 사전 생성되지 않음)*<br/>• **4-Stage OpenDecider**: Stage 1(`:8000` 확률 $p$) → Stage 2(`sharp` $p \ge 0.85$ 코드 직행 vs `split` 세션 분기) → Stage 3(`search`/`grep`/`audit` 3병렬 스웜 + Git Worktree) → Stage 4(`Advisor · on call`) | • `,.py.agy.hook.blunder-guard.py --verify-chain` (SHA-256 감사 체인)<br/>• `,.py.intent.constraint-gate.py` |

---

### 3.4. 핵심 표준 분류 체계 레퍼런스 (`110.Science` 46개 학문 · `140.Unproven` · `220.Work` ↔ `480.Publish`)

#### 3.4.1. `100.Atlas/110.Science/` — PMEST v2 `46`개 정규 학문 리프 전수 코드표

| 상위 학문 분과 (PMEST `P`) | 리프 수 | 정규 학문 리프 폴더 (`{부모}-{번호}.{약어}` : 한글 학문명) 전수 목록 |
|:---|---:|:---|
| **`111.Natural-science/`**<br/>자연과학 (`,n_sci`) · `n_sci/<약어>` | **`5`개** | `111-001.astro`(천문학) · `111-002.biol`(생물학) · `111-003.chem`(화학) · `111-004.earth`(지구과학) · `111-005.phys`(물리학) |
| **`112.Formal-science/`**<br/>형식과학 (`,f_sci`) · `f_sci/<약어>` | **`9`개** | `112-001.cs`(컴퓨터과학) · `112-002.dec`(의사결정론) · `112-003.dsci`(데이터과학) · `112-004.gt`(게임이론) · `112-005.info`(정보이론) · `112-006.logic`(논리학) · `112-007.math`(수학) · `112-008.stat`(통계학) · `112-009.syst`(시스템과학) |
| **`113.Applied-science/`**<br/>응용과학 (`,a_sci`) · `a_sci/<약어>` | **`13`개** | `113-001.actuar`(보험수리학) · `113-002.agri`(농학) · `113-003.arch`(건축학) · `113-004.dent`(치의학) · `113-005.eng`(공학) · `113-006.envsci`(환경과학) · `113-007.ergon`(인간공학) · `113-008.foodsci`(식품과학) · `113-009.forens`(법과학) · `113-010.hsci`(보건학) · `113-011.lis`(문헌정보학) · `113-012.med`(의학) · `113-013.mil`(군사학) |
| **`114.Social-science/`**<br/>사회과학 (`,s_sci`) · `s_sci/<약어>` | **`19`개** | `114-001.anthro`(인류학) · `114-002.archaeo`(고고학) · `114-003.busadm`(행정학) · `114-004.comm`(커뮤니케이션학) · `114-005.crim`(범죄학) · `114-006.cultst`(문화연구) · `114-007.demo`(인구학) · `114-008.devst`(개발학) · `114-009.econ`(경제학) · `114-010.edsci`(교육학) · `114-011.geog`(인문지리학) · `114-012.hist`(역사학) · `114-013.juris`(법학) · `114-014.ling`(언어학) · `114-015.mgmt`(경영학) · `114-016.polisci`(정치학) · `114-017.psych`(심리학) · `114-018.soc`(사회학) · `114-019.socwk`(사회복지학) |

#### 3.4.2. `140.Unproven/` 격리 · `220.Work/` 3단계 파이프라인 · `400.Archive/` 배포 경계

| 구분 | 폴더 경로 및 세부 구조 | 데이터 무결성 및 운영 철칙 |
|:---|:---|:---|
| **미검증 격리 구역**<br/>(`100.Atlas/140.Unproven/`) | `141.Pseudo/`(유사과학) · `142.Myths/`(신화·통념) | 순수 학문(`110.Science`·`120.Humanities`) RAG 추론 오염 방지 물리 격리 |
| **3단계 작업 파이프라인 & 3단계 출고 경계**<br/>(`220.Work/` → `470.Finals/` → `480.Publish/`) | `200.Docket/220.Work/{221.Mats → 222.Drafts → 223.Deliverables}` (3종 모두 `RAW_EXEMPT`) → `400.Archive/470.Finals/471.Submissions` → `400.Archive/480.Publish/{481.Deliverables,482.Github}` | 진행 완료본(`223.Deliverables`) → 읽기 전용 제출 확정 아카이브(`471.Submissions`) → 외부 정본 배포(`481.Deliverables`) 및 공개 GitHub 스테이징(`482.Github`) 3단계 경계 분리 |
| **불변 라이브러리 & 시각자료**<br/>(`400.Archive/`) | • **`410.Library/`**: `411.Crawls/`(`RAW_EXEMPT`), `412.Records/`, `413.Certificates/`<br/>• **`420.Visuals/`**: `421.Captures/`, `422.Ui-assets/`, `423.Gallery/`<br/>• **`490.logs/`**: 400번대 통합 감사 로그 | 원본은 Copy-Only 무수정 보존하고, 공개 배포만 `480.Publish/482.Github`와 `gscan`(Gitleaks+TruffleHog+`audit_public_release.py --strict-layer5`) 통과 후 출고 |

---

## 4. `900.maintenance` 심장부 4대 서브시스템 (`910` ~ `940`) · Local AI OSK 커널 · Rust/Go 폴리글롯 · Multi-Agent CLI 명세

> **[💡 `900.maintenance` = OSK (Obsidian Space Kernel)]**
> UI 허브가 최상위 `500.Hub/`로 독립함에 따라, `900.maintenance/`는 순수 운영체제 커널인 **4대 계층 — 폴리글롯 코드·하네스(`910.codey`), 15편 헌법·스킬·통합 블런더(`920.prompt`), 6-역할 멀티 CLI 협업(`930.agent`), 2계층 LLM-Wiki 지식 엔진(`940.llm-wiki`)**으로 정예화되었습니다.

### 4.1. `910.codey/` — 4-언어 폴리글롯 12대 혈관 (24 Py) · 10-Layer `tcheck` · 18 코어 / 47 블루프린트 코드 하네스 · OSK

| 하위 폴더 | 폴더 기능 및 아키텍처 역할 | 내부 핵심 파일 · 엔진 · 도구 |
|:---|:---|:---|
| **`911.test/`**<br/>10-Layer 코드 검수·스테이징 허브 | • 신규·수정 코드를 본진(`912.vein/`)에 승격하기 전 시험 가동하는 격리 검증소 (`R-VEIN-01`)<br/>• **10-Layer `tcheck`**: `ast`/`encoding`/`ruff`/`pyflakes`/`mypy`/`bandit`/`vulture`/`pytest`/`R-PY-01..24`/`radon`(CC·MI)/`hypothesis`(경로 퍼징) 통과 후 4언어 자동 승격 | • `tcheck <파일> [--autofix] [--promote]`<br/>• `912-001.py/,.py.test.protocol-gate.py`<br/>• `.ruff.toml` · `,.test.status.md` (`CLAIM`/`COORD` 공용 상태판) |
| **`912.vein/` (`912-001` ~ `912-012`)**<br/>4-언어 폴리글롯 12대 코드·데이터 혈관 | • **`912-001.py/` (최상위 Python 스크립트 26종 + 서브패키지)**: Python 오케스트레이션, 0-AI 아웃링크 RAG v3(`rag.registry-engine.py` + `rag_registry_pkg/`), YAML·PMEST 게이트(`,.py.yaml.strict-validator.py`, `,.py.yaml.pmest-master-gate.py`), `gscan --deep` + Engine A + 9중 멀티스캐너(`git_multi_scanner_pkg.py`), `VaultCli`, `agents-map`, `VAULT_NO_RUST=1` 즉시 폴백<br/>• **`912-002.rs/`**: **Rust 4-크레이트 워크스페이스** (`vault-core`/`vault-audit`/`vault-cli`/`vault-accel` PyO3 Coarse-FFI **`21.9x–38.6x` 가속**, `pyo3 0.29.3`, `serde_json 1.0.157`, CVE `0건`, 외부 `%TEMP%\vault-rs-target` 강제)<br/>• **`912-003.go/`**: **Go 무의존성 제어 평면** (`vault-hub.exe` `127.0.0.1:17940`, ~4MB 힙, `<2ms` 캐시 조회 + `cmd/vault-rag/` 초고속 0-AI RAG CLI)<br/>• **`912-004.mjs/`**: Node.js ESM 워크스페이스 *(기본 탑재 ESM 클라이언트는 `packages/homepage-hub/weathernext3-client.mjs`, 모바일 빌드 파이프라인 설계 참조는 `docs/05`)*<br/>• **`912-005.yaml/` ~ `912-012.csv/`**: YAML 계약(`agents-map.yaml`, `stem-leaf.yaml`), 프롬프트 조각, HTML, JSON(`vault-profile.template.json`, 4-Ring·1줄 넛지 템플릿, 영구 폴더 `file_id` 맵), Bases, RAG 번들, NPZ, CSV | • `tpoly build-all --prune-debug` (`912-001.py/,.py.polyglot.build-and-prune.py`)<br/>• `vhub query /health` · `vhub daemons` · `truskill` · `tfastgrep`<br/>• `,.py.git.pre-push-guard.py` (`gscan --deep`) · `,.py.rag.registry-engine.py`<br/>• `,.py.yaml.strict-validator.py` · `,.py.yaml.pmest-master-gate.py`<br/>• `,.py.rename.vault.py` · `,.py.rename.folder.py` |
| **`913.shell/`**<br/>무창 런처 & 스케줄러 | • Windows `pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + `.vbs` 무창 래퍼 및 POSIX `sh`(`913-005.sh/`)로 콘솔 깜빡임 `0건` 보장 | • `913-001.bat/` ~ `913-006.icon/` (`913-004.ps1/,.ps1.bootstrap-windows.ps1`, `913-005.sh/bootstrap-unix.sh`) |
| **`914.data/` & `916.tools/`**<br/>0-AI RAG 샤드 · 선택 모델 · 모바일 34KB 플러그인 | • **`914.data/` 이중 경로 자동 감지**: 0-AI RAG 샤드(`rag-registry/`) 및 선택 로컬 모델(`914-009.onnx/`/`onnx/`, `.gitignore` 및 `repatch_existing_vault.py` 보호 대상)<br/>• **`916.tools/mobile-plugins/`**: Android WebView 전용 **34KB 모바일 네이티브 분할 플러그인** 워크스페이스 (`R-MOBILE-PLUGIN-OVERLAY-01`, 구 `914.data/mobile-plugins/`에서 이전) | • `,.py.rag.registry-engine.py build` (0-AI RAG v3 샤드 빌드)<br/>• `,.mjs.mobile-plugins.build-and-test.mjs` *(설계 참조)* |
| **`915.code-harness/`**<br/>**20종 기본 탑재 코어 하네스** | • **본 저장소 기본 탑재 20종 코어 모듈**: `free-api-cascade.py`(무-VRAM `$0` Groq ZDR·Cerebras·OpenRouter·Gemini 라우터 + `decide_systemone_free`), `yaml-frontmatter-layout.py`(표준 YAML 키 순서·쌍따옴표 정규화), `folder-resolver.py`(영구 폴더 `file_id` **`100%` O(1)** 해석, `~1.6µs/call`), `sentinel.py`, `safety-governor.py`, `raw-guard.py`, `yaml.py`(`gen_vault_note_from_title()`), `file-tracker.py`, `file-resolver.py`, `decider-engine.py`, `harrier-decider.py`, `helper.py`, `id.py`, `lookup-paths.py`, `model-lifecycle.py`, `preop-backup.py`, `registry-lock.py`, `registry.py`, `test-gate.py`, `variable.py` | • `,.code-harness.free-api-cascade.py`<br/>• `,.code-harness.yaml-frontmatter-layout.py`<br/>• `,.code-harness.folder-resolver.py`<br/>• `,.code-harness.sentinel.py` · `,.code-harness.safety-governor.py`<br/>• `,.code-harness.raw-guard.py` · `,.code-harness.yaml.py` |
| **`919.logs/`**<br/>감사·스냅샷·실행 로그 | • 코드 데몬, `tcheck` 리포트, `repatch-snapshots/`, SHA-256 해시 체인 `blunder-guard` 감사 로그 및 처벌 원장 보관 (`.gitignore` 제외) | • `,.json.cli-punishment-ledger.json` · `repatch-snapshots/` |

---

### 4.2. `920.prompt/` — 8계층 단일 스킬 SSOT (`921-500.utrskill` 우산 · `921-800.ruskill` 15편 분자 헌법 · `921-300.corskill` 블런더 SSOT)

하나의 거대한 프롬프트 대신 **역할별 8계층 스킬 폴더**로 분리했습니다. 권위 위계는 **`921-800.ruskill` (15편 분자 헌법)** → **`921-500.utrskill` (최상위 우산 컨트롤 플레인)** → 루트/CLI 지침 → 하위 스킬(`921-000`~`921-400`) 순입니다.

| 하위 폴더 | 파일 접두어 | 핵심 기능 및 v3.1.0 아키텍처 역할 (`VAULT-SKILL-921-ONLY-01`) |
|:---|:---|:---|
| **`921-000.cskill/`** | `,.cskill.*` | **도구 프로토콜 스킬**: `912.vein/` 스크립트와 `code_id`로 1:1 매핑되는 실행 매뉴얼 (`tcheck --promote` 시 AST 파싱 자동 생성) |
| **`921-100.txskill/`** | `,.txskill.*` | **텍스트·플러그인 스킬**: 마크다운 작성 포맷, 폴더 노트 규격, 옵시디언 플러그인 제어 규칙 |
| **`921-200.taskill/`** | `,.taskill.*` | **업무·도메인 스킬**: 브라우저 자동화, 문서 파이프라인, 플러그인 이력, 공개 저장소 정제(`git.public-repo-sanitize`) 등 실무 노하우 |
| **`921-300.corskill/`** | `,.corskill.*` | **코어 & 통합 블런더 SSOT**: GUARDIAN 원칙, 엔지니어링 노하우 플레이북, 그리고 **CLI별 통합 실수·재발 방지 원장(`*-blunders.md`)** 단일 정본 |
| **`921-400.wfskill/`** | `,.wfskill.*` | **표준 워크플로우 스킬**: 다단계 도구를 엮는 표준 절차서 (`audit.ruskill-and-py-tools`, `rename` 등) |
| **`921-500.utrskill/`** | `,.utrskill.*` | **최상위 우산 컨트롤 플레인**: Vault Mission Control v6.0 14대 테마와 실무 스킬·규칙을 `14-Theme ↔ 18-Utrskill`로 묶는 최상위 우산 스킬 계층 |
| **`921-800.ruskill/`** | `,.ruskill.constitution.00..14` | **15편 분자 헌법 (SSOT)**: 총람(`00-index`) + 제01~14편으로 124개 구 규칙 100% 무손실 통합 + `aliases` O(1) 위키링크 역호환 보장 |
| **`921-900.logs/` & `922.baking/` & `928.custom/`** | `,.baking.*` / `,.custom.*` | 스킬 감사 로그, 세션 진입 복합 프롬프트(`hroute` 라우팅) 및 CLI별 커스텀 시스템 프롬프트 미러 |

---

### 4.3. `930.agent/` — 6-역할 멀티 CLI 실시간 협업 · `Alt+M` Live Steer · 불변 감사 로그

| 하위 폴더 | 핵심 기능 및 작동 방식 | 주요 파일 및 프로토콜 |
|:---|:---|:---|
| **`931.session/931-001.multi-cli/`** | • **6-역할 패널(`Leader`, `Builder`, `Worker`, `Drone`, `Minion`, `Peon`)**의 최근 출력을 경량 스냅샷으로 공유<br/>• **`Alt+M` live steer**: 실행 중인 패널에 실시간 방향 교정 전달 (`>350자`/멀티라인 한글은 `dispatch/,.steer.*.md`로 스필 후 짧은 포인터 전송으로 ConPTY 탈락 0건)<br/>• 네이티브 `PreToolUse` 훅(`.agents/hooks.json`)으로 런타임 13-Rail 가드 및 모델 라우팅 강제 | • `,.session.share.md` (전체 패널 상태 요약 인덱스 — 1순위 열람)<br/>• `,.session.share.<role>.md`<br/>• `packages/ai-stack/templates/cli-roles.yaml` |
| **`932.tasks/932-001.multi-cli/`** | • 멀티 에이전트 작업 배정표 및 기계 검증 완료 로그 (`## Auto log` 하네스 자동 append, `CLAIM`/`COORD` 쓰기 경계 분리) | • `,.tasks.board.md` |
| **`939.logs/`** | • 모든 CLI 세션의 대화 이력과 감사 스냅샷을 영구 보존하는 Append-Only 불변 블랙박스 | • `,.log.<cli>.<timestamp>.md` |

---

### 4.4. `940.llm-wiki/` — 2계층 지식 엔진 (`941.raw` · `942.wiki`) · 0-AI 아웃링크 RAG v3 & `$0` 무료 API 캐스케이드

| 하위 폴더 | 핵심 기능 및 자동화 메커니즘 | 전용 도구 및 무-VRAM AI 스택 |
|:---|:---|:---|
| **`941.raw/`**<br/>무손실 원본 마크다운 정본 창고 | • `000.Inbox`~`400.Archive`의 모든 일반 마크다운(`.md`) 노트가 실제 저장되는 무손실 격리 보존소 (`RAW_EXEMPT_PREFIXES`: `220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `411.Crawls`, `500.Hub`, `482.Github`)<br/>• 도메인별 인벤토리 매니페스트(`,.raw.folders-overview.md`, `,.raw.list.<domain>.md`)를 위키링크 오염 없이 자동 유지 | • `,.code-harness.raw-guard.py` (실시간 자동 이관 및 `,.map.*`/`,.base.*` 동기화)<br/>• `gen_vault_note_from_title()` · `,.py.yaml.strict-validator.py` · `,.py.yaml.pmest-master-gate.py` |
| **`942.wiki/`**<br/>아웃링크 위키 허브 & 0-AI 아웃링크 RAG v3 | • **`942-100.overview/`**: 전체 위키 총괄·그래프·린트·합성 허브<br/>• **`942-200.entities/`**: PMEST 6대 온톨로지 축(`personality`, `space`, `target`, `matter`, `energy`, `concepts`) + `code-ontology` 자동 분류 위키<br/>• **`942-300.sources/`**: `400.Archive` 외부 출처 매핑 허브<br/>• **`942-400.refinery/`**: 최상위 도메인별 정제 아웃링크 허브<br/>• **`942-500.deep-atlas/`**: 도메인 교차 심층 아틀라스 합성 허브 | • **0-AI 아웃링크 RAG v3 (`<50ms`, `$0`, `0` VRAM)**: `,.py.rag.registry-engine.py` + `rag_registry_pkg/` + Go `cmd/vault-rag/` (한/영 S/A/B/C 품질 랭킹, 1-hop 그래프 부스트, `similar`/`dupes`/`atlas`)<br/>• **무-VRAM `$0` 무료 API 캐스케이드**: `,.code-harness.free-api-cascade.py` (**Groq ZDR `fast`/`balanced`/`deep` → Cerebras → OpenRouter `:free` → Google Gemini** + `decide_systemone_free` System-1 라우터 · 선택형 `CUSTOM_OPENAI_BASE_URL`) |
| **`949.logs/`** | • LLM-Wiki 컴파일러 빌드 상태·소요 시간·토큰 절감률 기록 | • `,.py.llm-wiki.engine.py status` |

#### 코딩 CLI 하네스 vs 무-VRAM 0-AI RAG v3 · `$0` 무료 API 캐스케이드 이원화 비교표

| 비교 항목 | ① 코딩 CLI 하네스 (`Leader`~`Peon`) | ② 0-AI 아웃링크 RAG v3 · `$0` 무료 API 캐스케이드 · OSK 폴리글롯 하네스 |
|:---|:---|:---|
| **담당 역할** | 고난도 아키텍처 설계, 복합 폴리글롯 구현, 심층 팩트체크, 최종 보고서 집필 | **대규모 문서·스킬 50ms 미만 결정론적 검색**, YAML/PMEST 정합성 검증, System-1 JSON 분류·라우팅, 읽기 전용 각주 질의응답 |
| **비용 · 하드웨어** | 사용 중인 코딩 CLI 쿼터 활용 (`trag`/`tskeleton`/`tslice`로 85~95% 절감) | **API 비용 `$0` · GPU VRAM `0GB` (일반 CPU 노트북에서 즉시 실행)** |
| **핵심 구성 요소** | • `VAULT.md` + 6종 CLI 오버레이 + 7개 L1 `*/AGENTS.md` & 15편 분자 헌법<br/>• 네이티브 `PreToolUse` **13-Rail `blunder-guard.py`** + 모델 라우팅 강제 + `intent.constraint-gate.py`<br/>• **`safety-governor.py`** + **`sentinel.py`** + **`tcheck`**(10-Layer 승격 게이트) | • **0-AI 아웃링크 RAG v3**: `,.py.rag.registry-engine.py` + Go `vault-rag`(`<50ms`, 1-hop 부스트, `similar`/`dupes`/`atlas`)<br/>• **무-VRAM 무료 API 캐스케이드**: Groq ZDR(`gpt-oss-20b`/`qwen3.8-27b`/`gpt-oss-120b`) → Cerebras → OpenRouter `:free` → Gemini + 선택형 `CUSTOM_OPENAI_BASE_URL`<br/>• **결정론적 YAML/PMEST 게이트**: `yaml-frontmatter-layout.py` · `yaml.strict-validator.py` · `yaml.pmest-master-gate.py`<br/>• **폴리글롯 가속**: Rust `vault-rs` (`21.9x–38.6x`) + Go `vault-hub` (`:17940`, `<2ms`) |

---

## 5. `500.Hub/` WeatherNext 3 홈페이지 & Zero-Lag 하드포크 옵시디언 플러그인 생태계

> **[⚡ 왜 하드포크 격리(`R-PLUGIN-FORK-01`)와 `500.Hub/` 독립이 필수인가?]**
> 대형 볼트에서 커뮤니티 플러그인을 직접 패치한 채 `Update All`을 누르면 수정 사항이 증발하고, 무거운 CSS(`backdrop-filter`)나 950KB 데스크톱 번들이 모바일 WebView로 흘러들면 극심한 렌더링 버벅임이 발생합니다. 상세 설계는 [`docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md`](docs/05-polyglot-kernel-and-obsidian-plugin-architecture.md)를 참조하십시오.

| 플러그인 / 시스템 | 계층 (`R-PLUGIN-FORK-01`) | 핵심 아키텍처 및 Zero-Lag 불변 규칙 |
|:---|:---:|:---|
| **`vault-site-hub`**<br/>(`500.Hub/` Bento 포털) | Tier A (자체 제작 · 번들) | • `500.Hub/{home,today,projects,spaces,knowledge}.md`를 **Warm Obsidian Bento** 7-Section 대시보드로 렌더링<br/>• **빈 화면 방지 근본 가드 (`R-VSH-BLANK-GUARD-01`)**: `:has(.vsh-portal-block .vsh-root)` CSS 격리 + `try/catch` 렌더 폴백 + 대소문자 무시 `500.Hub` 매칭<br/>• **무료 Google DeepMind WeatherNext 3 슬림 날씨 스트립 (~115px)**: API 키 `0개`, **`WN3 → WN2 → OM`** 자동 폴백 + 4등급 AQI + 글로벌 도시 검색 + 20분 SWR 캐시 ([`packages/homepage-hub/`](packages/homepage-hub/README.md)) |
| **`vault-file-tree` v2** *(설계 참조)*<br/>(+ 모바일 34KB 분리) | Tier B (독립 포크) | • $O(\text{Folders})$ 바텀업 집계(`<0.4ms`), PMEST v2 4계층 중복 패싯 생략, **`220.Work` 파이프라인 배지**, 시맨틱폭 가드(`<=29.5` 폭, 오버플로우 `0.00%`), `941.raw` 스마트 미러 드래그<br/>• **모바일 34KB 네이티브 분할 (`R-MOBILE-PLUGIN-OVERLAY-01`)**: 폴더 토글 시 스크롤 위치 영구 보존, 폴더 CRUD 메뉴, Node/Electron 의존성 `0건` |
| **`safe-startup-mediator`**<br/>(4계층 컴포지터 + `:27129`) | Tier A (자체 제작 · 번들) | • **4계층 무렉 방화벽**: 이벤트 스로틀링(`R-SSM-NO-DROP-01` 구조 이벤트 0드롭) · `4ms` 프레임 예산 거버너 · 컴포지터 CSS 방화벽 · **Ghost Bridge (`127.0.0.1:27129`)** 무간섭 리로드·`data.json` 안전 언로드(`R-DATA-RACE-01`)·DOM 감사 |
| **`llm-wiki-chat`**<br/>(`:18793` Read-Only Jail · `v2.0.0`) | Tier A (자체 제작 · 번들) | • `sys.addaudithook` 커널 레벨 Read-Only 감옥 위에서 **0-AI 아웃링크 RAG v3** + **무-VRAM `$0` 무료 API 캐스케이드**로 근거 각주(`[1]`, `[2]`)만 정밀 응답 |
| **`vault-chronology`** & **`vault-freedraw-pdf`** *(설계 참조)* | Tier B (독립 포크) | • 2축 볼트 캘린더·루틴 자동 검증·우측 사이드바 단일 통합 + 60fps PDF 잉크 필기(`±8` 페이지 버퍼 · 7-Layer `_merged.pdf` 락 · 3-Way 외부 디스크 병합) |
| **`media-studio`** *(번들)* · **`memory-palace-3d`** & **`rpg-spaced-repetition`** *(설계 참조)* | Tier A (자체 제작) | • RSS/HLS VOD 구간반복·타임스탬프 미디어 노트 스튜디오(`packages/obsidian-plugins/media-studio/`) + `.glb` 3D 지식의 궁전 및 PMEST v2 FSRS/RPG 간격 반복 설계 참조 |

---

## 6. 즉시 도입 가능한 v3.4.0 스타터 패키지 (`packages/`) & 범용 실용 옵시디언 플러그인 21종 카탈로그

복잡한 설명을 처음부터 직접 구현할 필요 없이, 핵심 모듈 5종 패키지(**21종 제로-텔레메트리 옵시디언 플러그인** + **13종 무블러 CSS 스니펫**)를 GPU 없는 일반 PC에서 바로 꺼내 쓸 수 있습니다:

### 6.1. 패키지 인덱스 (`packages/`)

| 패키지 경로 | 포함 내용 | 빠른 검증 명령 |
|:---|:---|:---|
| **[`packages/homepage-hub/`](packages/homepage-hub/README.md)** | `home-layout-schema.json` (7-Section Bento 스키마) · `styles.warm-obsidian.css` (`R-UI-01`/`R-UI-04` 준수) · `weathernext3-client.mjs` (독립형 무료 `WN3→WN2→OM` + AQI + Geocoding + SWR 클라이언트) · `manifest.starter.json` | `node --check packages/homepage-hub/weathernext3-client.mjs` |
| **[`packages/ai-stack/`](packages/ai-stack/README.md)** | `free-api-providers.json` · `env.free-api.example` · `pyproject.toml` · `requirements-ai.txt` · `bootstrap-ai-stack.py` · `templates/{hooks.json,cli-roles.yaml,gitleaks.vault-secrets-only.toml}` · `policies/universal_code_guards.json` | `python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only` |
| **[`packages/spe-chan-obsidian-plugin/`](packages/spe-chan-obsidian-plugin/README.md)** | **스페짱(Spechan) AI Read-Only 위키 챗 옵시디언 플러그인 (`v2.0.0`)** (`manifest.json`, `main.js`, `styles.css` — 0-AI 아웃링크 RAG v3 + 무-VRAM `$0` 무료 API 캐스케이드 + Read-Only Jail) | `node --check packages/spe-chan-obsidian-plugin/main.js` |
| **[`packages/obsidian-plugins/`](packages/obsidian-plugins/README.md)** | **범용 실용 옵시디언 플러그인 21종 카탈로그** (본 폴더 `20`종 + 상단 `llm-wiki-chat` = 총 `21`종 · 무-GPU Tier 1 설치 가이드 & Zero-Lag 규격) | `node --check <plugin-dir>/main.js` |
| **[`packages/obsidian-css/`](packages/obsidian-css/README.md)** | **엄선 무블러 CSS 스니펫 13종** (`plugin.perf-compositor-guard.css`, `style.home-bento.css`, `theme.color-tone.preset.css`, `style.hide-yaml.css` 등) | `python -B -X utf8 scripts/repatch_existing_vault.py --with-css --dry-run` |

### 6.2. 범용 실용 옵시디언 플러그인 21종 요약 표

*(플랫폼별 상세 카탈로그: [`packages/obsidian-plugins/README.md`](packages/obsidian-plugins/README.md))*

| 순번 | 플러그인 ID | 분류 | 핵심 기능 및 실전 활용 |
|:---:|:---|:---|:---|
| `01` | **`core-perf-engine`** *(신규 `v1.2.0`)* | 성능 · 엔진 | 대형 볼트를 위한 적응형 유휴 프레임 거버너, 레이아웃 스래싱 방지 및 워크스페이스 반응성 최적화 |
| `02` | **`custom-plugin-manager`** *(신규 `v1.0.0`)* | 플러그인 · 프리셋 | 프로필 기반 플러그인 그룹 원클릭 전환, 일괄 활성/비활성 및 기동 진단 |
| `03` | **`vault-control-center`** *(신규 `v2.0.0`)* | 관제 · 거버넌스 | 볼트 헬스체크·거버넌스 루틴·멀티 CLI 상태를 통합 관제하는 사이드바 커맨드 센터 |
| `04` | **`safe-startup-mediator`** *(`v1.5.0`)* | 성능 · 관제 | 4계층 Zero-Lag 컴포지터 방화벽, `4ms` 프레임 거버너, Split-Brain 자동 복구, Ghost Bridge (`:27129`, 기본 OFF) |
| `05` | **`vault-freedraw-pdf`** *(`v1.1.1`)* | PDF · 필기 스튜디오 | 올인원 PDF 잉크 필기, 5색 인용 콜아웃, 벡터 크롭 임베드, 주석 병합 및 텍스트 추출 |
| `06` | **`vault-file-tree`** *(`v3.0.0`)* | 탐색 · 파일 트리 | 초고속 듀얼-패널 폴더·파일 트리, `941.raw` 스마트 미러 드래그 및 신호-노이즈 필터링 |
| `07` | **`vault-chronology`** *(`v2.0.0`)* | 일정 · 타임라인 | Primary/Feed/Noise 티어 분류 기반 활동 크로놀로지 사이드바 및 가독성 제목 정규화 |
| `08` | **`vault-ui-core`** *(`v1.1.0`)* | UI · OS 쉴드 | Windows `CF_HDROP` 네이티브 드래그아웃, 접이식 상태표시줄 및 컴포지터 안전 UI 가드 통합 |
| `09` | **`theme-color-presets`** *(`v1.0.0`)* | 테마 · 프리셋 | 다크/라이트 컬러 톤 프리셋(`Warm Amber`, `Slate Cool Blue`) 즉시 전환 및 실시간 미리보기 |
| `10` | **`vault-upstream-patches`** *(`v1.0.0`)* | 안전 · 파수꾼 | 업스트림 커뮤니티 플러그인 안전 패치, 포크 공존 및 `plugin.perf-compositor-guard.css` 상태 감시 |
| `11` | **`graph-tag-selector`** *(`v1.0.0`)* | 그래프 · 필터 | 옵시디언 그래프 뷰용 경량 다중 태그 슬라이스 토글 패널 |
| `12` | **`media-studio`** | 미디어 · 학습 | RSS·HLS VOD 플레이어, YouTube No-Cookie 임베드, `#t=시작,끝` 구간반복, 플로팅 PiP 및 타임스탬프 삽입 |
| `13` | **`vault-site-hub`** | 대시보드 · UI | `500.Hub/` 5종 플랫 Warm Obsidian Bento 포털 + 빈 화면 방지 가드 + 무료 **WeatherNext 3**(`WN3→WN2→OM`) 날씨 스트립 |
| `14` | **`llm-wiki-chat`** *(`v2.0.0`)* | AI 위키 · 챗봇 | **스페짱 AI** Read-Only Jail(`:18793`) 사이드바 챗봇 — 0-AI 아웃링크 RAG v3 + 무-VRAM `$0` 무료 API 캐스케이드 연동 |
| `15` | **`empty-save-guard`** *(`v1.1.0`)* | 데이터 보호 | 우발적 `0B` 빈 파일 덮어쓰기 및 `>85%` 본문 유실 물리 차단 + 즉시 디스크 복원 |
| `16` | **`maintenance-filter`** *(`v1.0.0`)* | 탐색 · 필터 | `900.maintenance`·`941.raw` 시스템 영역을 검색·Quick Switcher·링크 제안·그래프·백링크별로 독립 숨김 |
| `17` | **`plugin-usage-tracker`** *(`v1.2.0`)* | 진단 · 계측 | 설치된 플러그인의 실제 사용 빈도와 기동 비용을 로컬 계측해 미사용 플러그인 정리 지원 (외부 전송 0건) |
| `18` | **`native-os-file-drag`** | 파일 연동 | 단독형 Windows `CF_HDROP` 파일 드래그아웃 도우미 (`vault-ui-core`에도 통합) |
| `19` | **`pdf-power-enhancer`** | PDF · 리서치 | 단독형 5색 PDF 인용 팔레트 및 벡터 크롭 (`vault-freedraw-pdf`로 확장 통합) |
| `20` | **`media-speed-controller`** | 미디어 제어 | 단독형 재생 속도 정밀 제어(`0.5x`~`5.0x`, `media-studio`에도 통합) |
| `21` | **`status-bar-collapse`** | 레이아웃 가드 | 단독형 상태표시줄 접기/펼치기 가드 (`vault-ui-core`에도 통합) |

---

## 7. 파일 이름만 봐도 내용이 다 보이는 `PMEST v2 + UDC` 네이밍 & 영구 `file_id` 안전 리네임

### 7.1. PMEST v2 파일명 공식 (`PMEST-KEBAB-AMP-DOLLAR-01` + `PMEST-ALIAS-SLOT-01`)
```text
,{상위P},,{하위P}[{대상}][~{공간}][;{물질}][!{에너지}][={시간}][@{방법론_또는_정보성종류}][${별칭}].{역할type}.md
```

| 순서 | 기호 | 패싯 이름 (YAML 속성) | 뜻 (무엇을 적는가?) | 보편 예시 |
|:---:|:---:|:---|:---|:---|
| **1** | **`,`** / **`,,`** | **P (Personality)** · `personality: ["상위", "하위"]` | 최상위 학문/도메인 및 하위 세부 분과 | `,f_sci,,cs` · `,a_sci,,eng` · `,n_sci,,astro` |
| **2** | **`{ }`** | **Target (고유 대상)** · `target: ["..."]` | 기술·프로젝트·오픈소스·인물·표준 (`entity-canonical-dict.json`) | `{transformer}` · `{linux}` · `{python+rust}` |
| **3** | **`~`** | **S (Space)** · `space: ["..."]` | 국가·기관·플랫폼·출처 공간 | `~arxiv` · `~kernel` · `~github` |
| **4** | **`;`** | **M (Matter)** · `matter: ["..."]` | 재사용 핵심 허브 개념 1~2개 (`-` 단일개념 케밥 미분할, `&` 교집합 `∩`, `+` 합집합 `∪`; `_` 금지) | `;attention-mechanism` · `;dyson-swarm&game-model` |
| **5** | **`!`** | **E (Energy)** · `energy: ["..."]` | 행위·과정·문제 해결·기능 동작 (`-` 케밥, `&`, `+`; `_` 금지) | `!benchmark` · `!bug-fix` · `!deploy` |
| **6** | **`=`** | **T (Modular Time)** *(선택)* | 시간 중심 폴더 선택 타임스탬프 | `=2026-12-18` |
| **7** | **`@`** | **Method (방법론·정보 종류)** · `method: ["..."]` | `@comparative`, `@structural`, `@case_study`, `@spec`, `@guide`, `@review` (일반 노트는 생략; `theme`/`analysis`/`summary` 영구 폐기) | `@comparative` · `@spec` · `@guide` |
| **8** | **`$`** | **Alias / 부제 슬롯** (`PMEST-ALIAS-SLOT-01`) | 비태그 서술 부제·형제 구분어 (`-` 케밥케이스; `matter:`·`energy:`·`tags:` 오염 **`0건`**) | `$mercury-disassembly` · `$bill-progress` |
| **9** | **`.note.md`** | **Role Type** · `type: ["note"]` | 단일 원소(`len(type) == 1`). 일반 문헌 노트는 `.note.md` | `.note.md` · `.cskill.md` · `.rule.md` |

- **완성 예시**: `,n_sci,,astro;dyson-swarm&game-model$mercury-disassembly.note.md` · `,f_sci,,cs{transformer}~arxiv;attention-mechanism!benchmark@comparative.note.md` · `,a_sci,,eng{linux}~kernel;scheduler!bug-fix@spec.note.md`
- **패싯 내부 4대 결합 연산자 (`PMEST-KEBAB-AMP-DOLLAR-01`)**: **`-`** 단일 복합 개념 케밥케이스(YAML 파싱 시 절대 미분할), **`&`** 교집합(`∩`), **`+`** 알파벳순 대등 병렬 합집합(`∪`), **`_`** 고유명사 엔티티·도메인 코드(`,f_sci`)·`@case_study` 전용(`;matter`/`!energy`/`$alias` 금지).
- **자동 생성 도구**: `915.code-harness/,.code-harness.yaml.py`의 `gen_vault_note_from_title()`로 파일명·YAML·아웃링크·`file_id`를 원클릭 생성합니다.

### 7.2. 노트 & 영구 폴더 `file_id` O(1) 안전 리네임 & 8대상 연쇄 최신화 매트릭스

| 안전 장치 | 핵심 도구 / 메커니즘 | 무결성 보장 원리 |
|:---|:---|:---|
| **① 노트 10자리 불변 `file_id`** | `registry.register-path.py` · `file-tracker.py` · `tid` · `vhub` | 문서명을 전면 개편하거나 폴더를 옮겨도 O(1) 해시 테이블로 최신 경로 즉시 추적 |
| **② 영구 폴더 `file_id` 해석 (`100%`)** | `folder-resolver.py` + `,.json.folder-file-id-map.json` + 4언어/플러그인 공용 API | 코드 내 폴더 경로 리터럴 하드코딩 `0건` — 어느 폴더 이름을 변경해도 단 하나의 스크립트도 깨지지 않음 (`~1.6µs/call`) |
| **③ 트랜잭션 안전 리네임** | `,.py.rename.folder.py` · `,.py.rename.vault.py` · `,.code-harness.preop-backup.py` *(및 `rename.guardian.py` · `outlink-healer.py` 설계 참조 확장)* | 볼트 외부 백업 후 단일패스 최장일치 치환 + 위상정렬 이동 + SHA-256 롤백 매니페스트 + `0-stale` 감사 |

- **8대상 연쇄 최신화 체크리스트**: ① `921-300.corskill/*-blunders.md` (변경·결함 선기록) → ② `stem-leaf.yaml` & `folder-file-id-map.json` → ③ 디스크 및 `941.raw` 파일·폴더명 → ④ `{folder}.md` / `,.map.*` / `,.base.*` → ⑤ `912.vein/` 4언어 코드 & `915.code-harness` → ⑥ `VAULT.md` / 6종 CLI 오버레이 / 7개 L1 `*/AGENTS.md` → ⑦ `921.skill` (`VAULT-SKILL-921-ONLY-01`: `921-500.utrskill` + 하위 스킬) → ⑧ `921-800.ruskill` 15편 분자 헌법.

---

## 8. 전용 `VaultCli` 단축 도구 치트시트 (`17 + 5`종) & 4대 실전 인터페이스

> 수천 줄짜리 파일이나 대규모 문서 집합을 통째로 읽지 않고, **로컬 AI·파이썬 AST·Rust/Go 네이티브 엔진이 필요한 줄(Line)만 핀셋 추출하여 클라우드 토큰을 85~95% 절감**합니다. 상세 명령표는 [`docs/03-python-automation-and-7layer-gate.md`](docs/03-python-automation-and-7layer-gate.md)를 참조하십시오.

| 카테고리 | 단축 명령어 | 핵심 동작 및 사용 예시 |
|:---|:---|:---|
| **0-AI RAG v3 · 무료 API 캐스케이드 · YAML/PMEST 게이트 (`v3.4.0`)** | `trag` (`vault-rag`) · `free-api-cascade` · `yaml.strict-validator` · `yaml.pmest-master-gate` | • `trag search "보안 게이트" --min-grade A` (`<50ms`, `$0` 토큰, `0` VRAM)<br/>• `free-api-cascade --ask "..." --tier fast --json-mode` (Groq ZDR → Cerebras → OpenRouter → Gemini)<br/>• `,.py.yaml.strict-validator.py` · `,.py.yaml.pmest-master-gate.py` (결정론적 YAML·PMEST 정합성 검증) |
| **마이크로 자동화 (4종)** | `houtlink` · `hspec` · `hclassify` · `hcode` | • `houtlink <파일> --apply --fast` (`ids_outlink`/`code_id` 자동 채움)<br/>• `hclassify "Lean Math Canvas Audit" --body "..."` (PMEST 패싯·목적지 자동 분류) |
| **토큰 90% 절감 열람 & 10-Layer 검수 (7종)** | `tskeleton` · `tslice` · `tid` · `tlinks` · `tsha` · `tdiff` · **`tcheck`** | • `tskeleton <파일> --max-lines 80` → `tslice <파일> 100:180`<br/>• `tsha <파일>` (SHA12 + UTF-8 no BOM + LF 1줄 증명)<br/>• `tcheck <파일.py> --autofix --promote` (**10-Layer 정적·동적·복잡도·퍼징 승격 게이트**) |
| **폴리글롯·보안 & OSK 커널 심 (5종)** | **`tpoly`** · **`vhub`** · **`truskill`** · **`tfastgrep`** · **`gscan`** | • `tpoly build-all --prune-debug` (Rust `%TEMP%\vault-rs-target` + Go 통합 빌드·정리)<br/>• `vhub query /health` · `vhub daemons` (Go `:17940` `<2ms` 조회·RAM 감사)<br/>• `truskill --json` · `tfastgrep "<패턴>"` · **`gscan <저장소> --deep`** (5-Layer Git Pre-Push 보안 게이트: Gitleaks + TruffleHog + `noreply` 강제) |

### 4대 실전 인터페이스 패턴
1. **옵시디언 내장 Read-Only 위키 챗봇 (`llm-wiki-chat` `v2.0.0` · `:18793`)**: `sys.addaudithook` 커널 Read-Only 감옥 위에서 **0-AI 아웃링크 RAG v3** + **무-VRAM `$0` 무료 API 캐스케이드**로 근거 각주(`[1]`, `[2]`)만 응답.
2. **브라우저 북마크 ↔ 볼트 동기화 (`Search-First` 사이드패널)**: 북마크 벡터 검색 + 백그라운드 본문 수집 + 옵시디언 폴더 트리 1:1 양방향 동기화.
3. **비동기 원격 작업 큐 브릿지 (`931.session/.../.remote/`)**: 외부 기기 작업 투입 → 6-패널 멀티 CLI 수행 → 검증된 최종 정본을 `400.Archive/480.Publish/`로 배출.
4. **에이전트 전용 격리 브라우저 (`:9210/mcp` · CDP `:9110`)**: 사용자 일상 브라우저와 프로필·프로세스 100% 물리 격리(`R-SAFE-14`, 포커스 스틸 0건).

---

## 9. 상시 운영 기본 시스템 구성 · 외부 인프라 느슨한 결합 · 4단계 구축 로드맵

### 9.1. 상시 운영 베이스라인 요약표 (상세: [`docs/01-baseline-system-configuration.md`](docs/01-baseline-system-configuration.md))

| 계층 구분 | 권장 구성 요소 (데몬 · 포트 · 도구) | 핵심 운영 원칙 |
|:---|:---|:---|
| **OS · 무창 데몬 · 스케줄러** | `VaultCli` 17+5종 · Windows `pythonw.exe` + `CREATE_NO_WINDOW (0x08000000)` + `.vbs` / POSIX `systemd`·`launchd` | 콘솔 깜빡임 `0건` · 커널 네임드 뮤텍스 싱글톤으로 중복 실행 및 Commit Charge 고갈 차단 |
| **0-AI RAG · 무료 API 캐스케이드 · Go 허브** | **0-AI 아웃링크 RAG v3**(`trag` / Go `vault-rag`) · **`$0` 무료 API 캐스케이드**(`Groq ZDR → Cerebras → OpenRouter → Gemini`) · **Go `vault-hub :17940`** · 선택형 Read-Only Jail `:18793` | VRAM `0GB` · API 비용 `$0` · `<50ms` 결정론적 검색 · Go `~4MB` 힙 `<2ms` 서빙 *(로컬 Ollama/LanceDB 기본 스택 퇴역)* |
| **멀티 CLI · 15편 헌법 · 훅** | 6-역할 패널(`Leader`~`Peon`) · `Alt+M` live steer · `.agents/hooks.json` 13-Rail `blunder-guard` · `sync.cli.py` | `921.skill` SSOT 단방향 동기화 · 실수 시 `921-300.corskill` + `921.skill` 이중 기록 `COMPLIANCE_BLOCKED` 강제 |
| **옵시디언 · 3-Tier 하드포크** | `500.Hub/` 5포털 (`vault-site-hub` + 무료 WeatherNext 3) · `vault-file-tree` v2 (+ 모바일 34KB `916.tools/mobile-plugins`) · `safe-startup-mediator` (`:27129`) | `R-PLUGIN-FORK-01` 업데이트 충돌 차단 · `R-UI-04` `backdrop-filter` 0건 · Electron `Partitions` 보존 |
| **동기화 · 보안 금고** | Git 싱글톤 데몬 + P2P/클라우드 미러(`_inbox` Copy-Only) + 볼트 외부 `zstd` 사전 스냅샷 + `<EXTERNAL_PRIVATE_VAULT>` AES-256 | 민감 키·인증서 메인 볼트 외부 물리 분리(`0%` Git·AI 노출) |

### 9.2. 외부 시스템·인프라와의 업무 경계 분리표 (Loose Coupling Matrix — 포트·코드 충돌 `0%`)

> **[🤝 연동 핵심 원칙: "코드·서버는 섞지 않고, 오직 깨끗한 마크다운/JSON 폴더(`000.Inbox` ↔ `400.Archive/480.Publish`)로만 대화한다"]**

| 경계 구분 항목 | [영역 A] 옵시디언 LLM-Wiki 자율 지식 볼트 | [영역 B] 기존 외부 인프라 · 프로덕션 시스템 | 충돌 방지 약속 |
|:---|:---|:---|:---|
| **설치 경로** | 독립 로컬 폴더 `<VAULT_ROOT>/` (`000.Inbox` ~ `500.Hub` ~ `900.maintenance`) | 기존 서버 디렉터리, Docker 컨테이너, NAS 볼륨 | **디렉터리 겹침 `0%`** |
| **네트워크 포트** | 루프백(`127.0.0.1`) 전용 고번호 포트만 선택 사용 (`:8000`, `:9110`, `:9210`, `:11434`, `:17940`, `:17945`, `:18793`, `:27129` — 전부 환경변수 변경 가능) | 기존 웹 서버·DB·프록시 포트 그대로 유지 | **외부 포트 개방 없음 · 포트 충돌 `0%`** |
| **데이터 교환 경계** | **수신**: `000.Inbox/` → `941.raw` 지식 흡수 / **발신**: **`400.Archive/480.Publish/`** (`481.Deliverables` · `482.Github`) 단일 정본 배출 | 지식화 대상만 `000.Inbox/` 드롭 · 검증된 최종 정본만 `480.Publish/`에서 소비 | API 강결합 없이 **순수 파일 드롭 느슨한 결합** |
| **장애 격리** | 옵시디언·로컬 AI·`vault-hub` 중단 시에도 외부 서버 영향 `0%` | 외부 서버 점검·재배포 중에도 로컬 지식 탐색·편집 100% 정상 | **상호 장애 전파 `0%`** |

### 9.3. 실패 없는 4단계 단계별 구축 체크리스트 (Step-by-Step Roadmap — v3.4.0)

- [ ] **Step 1 — 신규 볼트 클론 OR 기존 볼트 무손실 리패치 / `v2/v3.x → v3.4.0` 업그레이드 (소요: 즉시)**
  - **신규 볼트**: `v3.4.0`을 `<VAULT_ROOT>`로 클론해 `000.Inbox` ~ `500.Hub` ~ `900.maintenance` 표준 폴더 트리, 2계층 헌법(`VAULT.md` + 6종 CLI 오버레이 + 7개 L1 `*/AGENTS.md`), 입문 스킬 카드 7종, `.agents/hooks.json`을 확보합니다.
  - **기존 볼트**: `scripts/repatch_existing_vault.py --target <내_볼트> --mode repatch --tier starter --device-id main-pc --raw-mode hybrid_inplace --with-hooks --with-css --dry-run` → `--apply` (또는 `v2.0.x`/`v3.x`에서 `--mode upgrade`)로 기존 노트 삭제 `0건`·원자적 스냅샷 롤백을 보장하며 이식합니다 ([`docs/06`](docs/06-existing-vault-migration-and-repatch-guide.ko.md) · [`docs/09`](docs/09-safe-centralization-and-beginner-guard-guide.ko.md) · [`docs/11`](docs/11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md)).
- [ ] **Step 2 — `500.Hub/` Warm Obsidian Bento 홈페이지 · `vault-profile.json` · `gscan` 보안 게이트 활성화**
  - [`packages/homepage-hub/`](packages/homepage-hub/README.md)로 `500.Hub/` 5종 플랫 포털과 무료 WeatherNext 3 날씨 스트립을 가동하고, `912-008.json/vault-profile.json`, `921-500.utrskill`, `921-800.ruskill`, `folder-resolver.py`, `gscan`(`912-001.py/,.py.git.pre-push-guard.py`)을 연결합니다.
- [ ] **Step 3 — 0-AI 아웃링크 RAG v3 · 무-VRAM 무료 API 캐스케이드 · 10-Layer `tcheck` 장착**
  - [`packages/ai-stack/`](packages/ai-stack/README.md)의 `bootstrap-ai-stack.py --check-only`로 환경을 점검하고, **0-AI 아웃링크 RAG v3**(`912-001.py/,.py.rag.registry-engine.py build`, [`docs/10`](docs/10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md))를 빌드합니다. macOS/Linux에서는 `913-005.sh/bootstrap-unix.sh --install-shims`를 사용합니다.
- [ ] **Step 4 — 6-패널 멀티 CLI · Vault Mission Control v6.0 블루프린트(`:17945`) · Zero-Lag 하드포크 플러그인 확장 (선택 확장)**
  - [`packages/ai-stack/templates/cli-roles.yaml`](packages/ai-stack/templates/cli-roles.yaml) 기반 6-역할 멀티 CLI 워크스페이스, `llm-wiki-chat` (`:18793`), `safe-startup-mediator` (`:27129`), 격리 에이전트 브라우저(`:9210`), 그리고 `000.Inbox/` ↔ `400.Archive/480.Publish/` 외부 파일 교환 파이프라인을 연결합니다.
