# Obsidian LLM-Wiki OS v3.4.0 — 무-VRAM 무료 API 아키텍처 · 21종 플러그인 · 최신 CSS · YAML/PMEST 품질 게이트 가이드

> 🌐 **Language / 언어**: **[🇺🇸 English](11-v34-free-api-architecture-21plugins-and-yaml-gates.md)** · **🇰🇷 한국어 (`현재 문서`)**

---

### 1. 왜 `v3.4.0`에서 로컬 모델을 기본 구조에서 퇴역했는가? (`2026-12-29`)

구버전(`v2.0`~`v3.2`)은 일상 AI 기능을 돌리기 위해 8~16GB NVIDIA GPU, 로컬 Ollama 모델 가중치(`Qwen3.8-4B` / `ImaJev-2B` / `Spark-X2.6-1.7B`), `OpenDecider :8000`, `LanceDB` 벡터 DB를 전제했습니다. 하지만 실제 운영 결과:
- **결정론적 CPU 0-AI 아웃링크 RAG v3**(`trag` / Go `vault-rag`)가 **VRAM `0GB` · 토큰 `$0`으로 `50ms` 미만**에 노트·스킬·1-hop 연관 문서를 정확히 찾아주므로 무거운 벡터 DB 상시 동기화가 불필요합니다.
- **무-VRAM `$0` 무료 API 캐스케이드**(`915.code-harness/,.code-harness.free-api-cascade.py`)가 **Groq Zero-Data-Retention(`fast`/`balanced`/`deep`) → Cerebras → OpenRouter `:free` → Google Gemini** 무료 티어를 자동 페일오버하여, 일반 노트북에서도 GPU 점유 없이 훨씬 빠르고 높은 추론 품질을 제공합니다.

이에 따라 **`v3.4.0`은 `Ollama`, `LanceDB`, `3-Model CoT`, `OpenDecider :8000`, `packages/ai-stack/ollama-models.json`, `packages/ai-stack/docker-compose.ai.yml`을 기본 아키텍처에서 공식 퇴역**했습니다. 직접 호스팅하는 OpenAI 호환 엔드포인트가 필요한 사용자는 언제든 `CUSTOM_OPENAI_BASE_URL` 환경변수로 선택 연동할 수 있습니다.

---

### 2. `v3.4.0` 핵심 업그레이드 내역

1. **무-VRAM `$0` 무료 API 스택 전면 전환 (`packages/ai-stack/` · `915.code-harness/`)**:
   - `ollama-models.json`·`docker-compose.ai.yml`을 제거하고 [`packages/ai-stack/free-api-providers.json`](../packages/ai-stack/free-api-providers.json) 및 [`packages/ai-stack/env.free-api.example`](../packages/ai-stack/env.free-api.example)을 신규 도입했습니다.
   - `packages/ai-stack/pyproject.toml`과 `requirements-ai.txt`에서 무거운 `lancedb`/`onnxruntime`/`pyarrow` 필수 의존성을 제거했습니다.
   - `915.code-harness/,.code-harness.free-api-cascade.py`에 **3단계 티어 라우팅(`--tier fast|balanced|deep`)**, `strip_think_tags()`, `extract_json_object()`, `decide_systemone_free()`(퇴역한 OpenDecider `:8000` 대체), 서킷브레이커 쿨다운, 선택형 `CUSTOM_OPENAI_BASE_URL`을 추가하고 기본 캐스케이드에서 `ollama-local`을 제거했습니다.
   - `912-008.json/,.json.vault-profile.template.json`(`os_version: "3.4.0"`, `llm.mode: "free_api"`) 및 `packages/ai-stack/bootstrap-ai-stack.py`(`v3.4.0`)를 무-GPU 기준으로 정비했습니다.
2. **21종 제로-텔레메트리 옵시디언 플러그인 (`18 → 21`, 신규 3종 + 업그레이드 4종)**:
   - **신규 추가 3종**:
     - `core-perf-engine` (**Core Performance Engine `v1.2.0`**): 유휴 프레임 거버너·레이아웃 스래싱 방지·워크스페이스 성능 최적화 엔진.
     - `custom-plugin-manager` (**Custom Plugin Manager `v1.0.0`**): 프리셋 단위 플러그인 일괄 전환 및 기동 진단 관리기.
     - `vault-control-center` (**System Control Center `v2.0.0`**): 볼트 거버넌스 명령·헬스체크·멀티 CLI 상태를 통합 관제하는 사이드바 허브.
   - **업그레이드 4종**:
     - `safe-startup-mediator` (`v1.3.5 → v1.5.0`): 기동 방화벽·이벤트 병합 강화 및 개인 참조 0건 정제 (`enableGhostBridge: false`·`disableCoreFileExplorer: false` 안전 기본값 유지).
     - `vault-freedraw-pdf` (`v1.0.0 → v1.1.1`): InkPDF 주석 워크플로우 개선 및 동적 `process.env.LOCALAPPDATA` 파이썬 경로 해석 적용 (로컬 사용자 경로 하드코딩 0건).
     - `plugin-usage-tracker` (`v1.1.0 → v1.2.0`): 실제 플러그인 사용 빈도 계측 정확도 및 리포트 개선.
     - `llm-wiki-chat` (`v1.2.0 → v2.0.0`): 0-AI 아웃링크 RAG v3 + `$0` 무료 API 캐스케이드 기준으로 매니페스트·문서 갱신.
3. **무블러 CSS 스니펫 7종 최신화 (`packages/obsidian-css/`, 총 13종)**:
   - `image.alignment.css`, `plugin.tabs.css`, `style.hide-title-bar.css`, `style.hide-yaml.css`, `style.home-bento.css`, `plugin.perf-compositor-guard.css`, `theme.color-tone.preset.css`를 최신 개선본으로 반영하고 개인 식별자 및 활성 블러 `0건`을 검증했습니다.
4. **신규 결정론적 YAML · PMEST 품질 게이트 3종 (`915.code-harness/` · `912-001.py/`)**:
   - `915.code-harness/,.code-harness.yaml-frontmatter-layout.py`: 표준 YAML 키 순서·쌍따옴표 정규화·무손실 포매팅 단일 정본 모듈.
   - `912-001.py/,.py.yaml.strict-validator.py`: 볼트 전역 YAML 프론트매터 스키마·따옴표·무결성 검사기 (`--check` / `--json`).
   - `912-001.py/,.py.yaml.pmest-master-gate.py`: PMEST v2 파일명-YAML 패싯 정합성 및 `file_id` 일관성 검증 게이트.

---

### 3. 빠른 실행 명령어 (`v3.4.0`)

```bash
# 1. 무-VRAM 무료 API & 0-AI RAG 환경 진단
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only

# 2. 무료 API 캐스케이드 티어·라우팅 점검 (네트워크 호출 0건 · 키 노출 0건)
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --status --tier fast
python -B -X utf8 900.maintenance/910.codey/915.code-harness/,.code-harness.free-api-cascade.py --ask "요약 테스트" --tier balanced --dry-run

# 3. YAML 프론트매터 & PMEST 정합성 검사기 확인
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.yaml.strict-validator.py --help
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.yaml.pmest-master-gate.py --help

# 4. 기존 볼트에 21종 플러그인 + 13종 CSS 스니펫 무손실 업그레이드 (먼저 --dry-run 확인)
python -B -X utf8 scripts/repatch_existing_vault.py --target "/path/to/your-vault" --mode upgrade --plugins all --with-css --dry-run
```
