# Obsidian LLM-Wiki OS v3.3.0 — 0-AI 아웃링크 RAG v3 · 18종 플러그인 · 13종 CSS 스니펫 · 무료 API 캐스케이드 & 9중 보안 게이트 가이드

> 🌐 **Language / 언어**: **[🇺🇸 English](10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.md)** · **🇰🇷 한국어 (`현재 문서`)**

---

### 1. `v3.3.0` (`2026-12-24`) 핵심 업그레이드 요약

`v3.3.0`은 실전 운영에서 검증된 핵심 코드 시스템·옵시디언 플러그인·CSS 스니펫·다층 보안 검사기를 개인정보 `0건` 상태로 정제해 누구나 즉시 가져다 쓸 수 있도록 공개 패키징한 릴리즈입니다.

1. **9중 다층 오픈소스 보안·개인정보 게이트 (`gscan --deep`)**:
   - `912-001.py/,.py.git.pre-push-guard.py`에 신규 오케스트레이터 **`git_multi_scanner_pkg.py`**를 통합했습니다.
   - 기존 5대 게이트(신원 잠금 · Engine A 24종 · Gitleaks v8 · TruffleHog v3 · `audit_public_release.py`)에 **서로 다른 알고리즘을 쓰는 5개 방어선**을 추가 중첩합니다:
     1. **MongoDB Kingfisher** (Rust Vectorscan 초고속 시크릿 스캐너)
     2. **Yelp `detect-secrets`** (Python 엔트로피 + 28종 플러그인 탐지)
     3. **Skyscanner `whispers`** (JSON/YAML/TOML/Python AST 구조적 설정 파일 자격증명 탐지)
     4. **Google `osv-scanner`** (의존성 공급망 취약점 점검)
     5. **CSS / SVG / 이미지 메타데이터 포렌식 스캔** (바이너리·CSS 내부 로컬 사용자 경로·사설 IP 유출 차단)
   - `scripts/audit_public_release.py`의 Salted SHA-256 PII 뱅크를 확장(저장소 내 평문 개인정보 `0건`)하고, `plugin.perf-compositor-guard.css`의 `backdrop-filter: none !important` 성능 방어 규칙은 허용하면서 실제 블러(`blur(...)`)는 계속 차단하도록 고도화했습니다.
2. **엄선 옵시디언 CSS 스니펫 13종 (`packages/obsidian-css/`)**:
   - GPU 컴포지터 프레임 드랍을 막는 `plugin.perf-compositor-guard.css`, Bento 홈 디자인 시스템 `style.home-bento.css`, Warm Amber 다크/라이트 팔레트 `theme.color-tone.preset.css`, 모드별 YAML 숨김 `style.hide-yaml.css` 등 13종을 스코프 격리·무블러 기준으로 정제해 수록했습니다.
   - `repatch_existing_vault.py --with-css --apply`로 기존 볼트 `.obsidian/snippets/`에 무손실 자동 설치됩니다.
3. **18종 제로-텔레메트리 옵시디언 플러그인 (`packages/obsidian-plugins/` + `packages/spe-chan-obsidian-plugin/`)**:
   - **신규 7종 추가**: `vault-file-tree`(`Side File Tree v3.0.0`), `vault-freedraw-pdf`(`InkPDF Studio v1.0.0`), `vault-chronology`(`Schedule Axis v2.0.0`), `vault-ui-core`(`UI Shield v1.1.0`), `theme-color-presets`(`v1.0.0`), `vault-upstream-patches`(`Safe Patch Guard v1.0.0`), `graph-tag-selector`(`Graph Tag Hub v1.0.0`).
   - **최신 업데이트 반영 5종**: `safe-startup-mediator`(`v1.3.5` Split-Brain 자동 복구), `maintenance-filter`, `plugin-usage-tracker`, `empty-save-guard`, `llm-wiki-chat`(`Spechan AI Chat v1.2.0` 영어 기본 UI).
   - 모든 로컬호스트 진단 브리지(`:27129`, `:27131`)는 기본 **OFF(명시적 opt-in)**로 잠그고, `data.json`·개인 이름·학번·로컬 경로·배너 이미지는 전부 제거했습니다.
4. **0-AI 품질 랭킹 아웃링크 RAG v3 (`trag` / `vault-rag` — Python + Go)**:
   - `912-001.py/,.py.rag.registry-engine.py` + `rag_registry_pkg/` 9개 모듈과 Go 고속 CLI `912-003.go/cmd/vault-rag/main.go`(단위 테스트 포함)를 보편화해 수록했습니다. AI 토큰 `$0` · VRAM `0GB`로 50ms 미만 한/영 검색, S/A/B/C 품질 랭킹, 1-hop 아웃링크 부스트, 유사 문서/중복 탐지, 1-shot `atlas` 지도를 제공합니다.
5. **무-VRAM 무료 API 캐스케이드 클라이언트 (`915.code-harness/,.code-harness.free-api-cascade.py`)**:
   - 순수 Python 표준 라이브러리 기반 멀티 프로바이더 자동 페일오버 라우터(`Groq ZDR → Cerebras → OpenRouter Free → Gemini`, `v3.4.0`에서 선택형 `CUSTOM_OPENAI_BASE_URL` 지원). 표준 환경변수만 사용하며 `--tier fast|balanced|deep`, `--status`, `--dry-run`, `--json-mode`를 지원합니다. *(`v3.4.0` 무료 API 전환 및 21종 플러그인 가이드는 [`docs/11`](11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md) 참조.)*
6. **비차단 1줄 자동 규칙 넛지 · 작업 단위 스레드 분리 훅 · 4-Ring 코어 블루프린트**:
   - `912-001.py/intent_trigger_pkg/{one_line_nudges.py,thread_split_nudge.py}`, `912-008.json/,.json.one-line-rule-nudges.template.json`, `912-008.json/,.json.system-core-rings.template.json`, `packages/ai-stack/policies/universal_code_guards.json`을 수록했습니다.

---

### 2. 빠른 실행 명령어 (`v3.3.0`)

```bash
# 1. 기존 볼트에 플러그인 + 13종 CSS 스니펫 무손실 적용 (항상 --dry-run 먼저 확인)
python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode repatch --plugins minimal --with-css --dry-run

# 2. 0-AI 아웃링크 RAG v3 인덱스 빌드 및 검색
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py build
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.rag.registry-engine.py search "보안 게이트" --min-grade A

# 3. 무료 API 캐스케이드 프로바이더 상태 점검 (키 값 미노출)
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --status

# 4. 공개 커밋·푸시 전 9중 보안·개인정보 전체 감사 실행
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py scan . --deep
```

---

### 3. 다층 오픈소스 스캐너 구성 (권장)

`gscan --deep`는 설치된 스캐너를 자동 감지해 병렬/순차 실행하므로, 공개 저장소를 관리하는 사용자는 아래 공식 오픈소스 스캐너를 함께 설치해 방어 심도를 높일 수 있습니다.

| 엔진 | 개발 기관 | 언어 / 탐지 방식 | 비고 |
|:---|:---|:---|:---|
| **Gitleaks v8** | Gitleaks | Go 정규식 + 외부 `~/.config/git/gitleaks.personal.toml` | 필수 기본 탑재 |
| **TruffleHog v3** | Truffle Security | Go 800+ 시크릿 탐지기 (Git 히스토리 + 파일시스템) | 필수 기본 탑재 |
| **Kingfisher** | MongoDB | Rust Vectorscan 초고속 패턴 엔진 | 공식 바이너리 (`kingfisher`) |
| **detect-secrets** | Yelp | Python 섀넌 엔트로피 + 28종 플러그인 | 격리 venv (`detect-secrets`) |
| **whispers** | Skyscanner | JSON/YAML/TOML/XML/Python AST 구조화 자격증명 탐지 | 격리 venv (`whispers`) |
| **osv-scanner** | Google | 의존성 락파일/매니페스트 취약점(CVE) 검사 | 공식 바이너리 (`osv-scanner`) |
