# `packages/ai-stack` — 스페짱(Spe-chan) 로컬 3-Model CoT · Turbo Hybrid (BM25s+PPR+3-Way RRF) · LanceDB · OpenDecider · 10-Layer `tcheck` · `gscan` 패키징 (`obsidian-llm-wiki-os` v3.0.0)

> **Obsidian LLM-Wiki OS (`https://github.com/BocchiChan1/obsidian-llm-wiki-os.git`)**에서 클라우드 API 비용 **`0원`**으로 동작하는 **스페짱(Spe-chan) 로컬 3-Model CoT 위키 매니저(`Qwen3.8-4B` → `ImaJev-2B` → `Spark-X2.6-1.7B`) + Turbo Hybrid Retrieval (`BM25s` + Personalized PageRank `PPR` + `3-Way RRF` + `Harrier-OSS-v1-0.6B` 1024d + `LanceDB` + `Jina-Reranker-v3.5`) + `OpenDecider-small` + 10-Layer `tcheck` 코드 검수 게이트 + `gscan` Pre-Push 보안 가드**를 원클릭으로 부트스트랩하기 위한 보편 패키징 키트입니다.

---

## 0. Windows 기준 하드웨어 권장사양 & OSK 4-Step 실측 최적화

| 티어 | Windows 하드웨어 사양 | 지원 범위 |
|:---|:---|:---|
| **Tier 1 (경량 · GPU 불필요)** | Windows 10/11 64-bit · 4코어 CPU · 8GB RAM · 2GB SSD · Python 3.12+ · Node 20+ · Obsidian 1.7+ | v3.0.0 볼트 골격(`100.Atlas`·`200.Docket`·`300.Field`·`400.Archive`·`500.Hub`) · 11종 플러그인 · 폴리글롯 |
| **Tier 2 (권장 표준)** | Windows 11 64-bit · 8코어 CPU(Ryzen 5 / i5+) · **16~32GB RAM** · **NVIDIA 8GB VRAM (RTX 3060/4060+ CUDA 12)** · 15GB NVMe SSD | **스페짱 로컬 AI + Harrier/Jina CUDA + LanceDB + OpenDecider** · **8GB VRAM에서 `airq` 프로파일(`ImaJev-2B` CPU `num_gpu=0` + `Qwen3.8-4B`/`Spark-X2.6-1.7B` `keep_alive=0` 교대 로드)로 3-Model CoT 구동 가능** (`ollama-models.json` `airqProfile`, `docker-compose.ai.yml`) |
| **Tier 3 (풀 프로덕션)** | Windows 11 64-bit · 12~16코어 CPU · **32~64GB RAM** · **NVIDIA 12~16GB+ VRAM (RTX 4070 Ti/4080+)** · 30GB NVMe SSD · Rust 1.88+ · Go 1.24+ (Windows x64 전용) · Ollama | **스페짱 3-Model CoT 동시 상주(교대 로드 불필요) + 6-패널 멀티 CLI + Rust/Go 고속 로컬 컴파일** |

### Turbo Hybrid Retrieval (`BM25s` + `PPR` + `3-Way RRF`) & OSK 4-Step 실측 최적화 · `gscan` Pre-Push 가드
- **Step 1 (NTFS WAL 동시성)**: Windows NTFS SQLite WAL 동시 읽기 **`14,034`회 오류 `0`건**
- **Step 2 (BM25s + SQLite 사이드카)**: 고속 어휘 인덱싱 + 외부 `%LOCALAPPDATA%` SQLite BM25 사이드카 콜드 **`1.11~3.52 ms` (`25×` 가속)** / 1파일 증분 **`8.39 ms`** — 롤백: `VAULT_NO_LEXICAL_SQLITE=1`
- **Step 3 (Turbo Hybrid `BM25s + PPR + 3-Way RRF` + Harrier 하한 `0.624`)**: 어휘(`BM25s`) · 아웃링크 그래프(`Personalized PageRank`) · 밀집 벡터(`Harrier-OSS-v1-0.6B` 1024d) **3-Way Reciprocal Rank Fusion** 결합으로 **`MRR +0.0347`** / 음성대조 기권 **`10/10`** — 롤백: `VAULT_NO_OSK_FUSION=1`
- **Step 4 (SHA-256 `recheck-tracker` + `921-500.utrskill` / `921-800.ruskill`)**: 초압축 유틸리티 스킬(`921-500.utrskill`)과 15편 분자 헌법(`921-800.ruskill`) 노후화 자동 추적 — 롤백: `VAULT_NO_STALENESS_LINT=1`
- **Step 5 (`gscan` Pre-Push 보안 가드)**: Git 푸시 직전 PII·비밀키·`data.json`·미승인 바이너리·GPU 블러(`backdrop-filter` 금지)·Windows 콘솔 깜빡임(`CREATE_NO_WINDOW`) 5계층 사전 차단 (`python -B -X utf8 scripts/audit_public_release.py --strict-layer5`)

---

## 1. 패키지 구성 파일

| 파일명 | 역할 | 핵심 포함 구성 |
|:---|:---|:---|
| [`pyproject.toml`](pyproject.toml) | Python 3.12+ 프로젝트 및 선택적 의존성(`ai`, `gate`, `dev`, `math`) 정의 | `lancedb`, `onnxruntime`, `pyarrow`, `numpy`, `httpx`, `pydantic`, `pyyaml`, 10-Layer `tcheck` 정적분석 도구군 |
| [`requirements-ai.txt`](requirements-ai.txt) | `pip install -r` 즉시 설치용 플랫 의존성 목록 | 로컬 RAG/벡터 DB + 10-Layer `tcheck` (`ruff`, `pyflakes`, `mypy`, `bandit`, `vulture`, `pytest`, `radon`, `hypothesis`) |
| [`ollama-models.json`](ollama-models.json) | 로컬 모델 스택 매니페스트 (Ollama + ONNX/HuggingFace) | 3-Model CoT (`Qwen3.8-4B` / `ImaJev-2B` / `Spark-X2.6-1.7B`), `opendecider-small`, `nomic-embed-text-v1.5`, `Harrier-OSS-v1-0.6B`, `Jina-Reranker-v3.5` |
| [`spe_chan_rsi_profile.template.json`](spe_chan_rsi_profile.template.json) | **Personal Spe-chan RSI 사용자 프로파일 템플릿** | Ollama 모델 슬롯·임계치·오버피팅 방지·GUARDIAN 무손실 가드 (`domainSeeds: []` 무하드코딩 백지 시작) |
| [`docker-compose.ai.yml`](docker-compose.ai.yml) | 선택형 로컬 컨테이너 재현 스택 | 루프백(`127.0.0.1`) 전용 Ollama(`:11434`) + OpenDecider(`:8000`) 컨테이너 |
| [`bootstrap-ai-stack.py`](bootstrap-ai-stack.py) | Windows x64 기준 원클릭 환경 진단·부트스트랩 스크립트 (읽기 전용, v3.0.0) | Python 버전, 핵심 패키지, `Ollama` (`:11434`), `OpenDecider` (`:8000`), `vault-hub` (`:17940`), v3.0.0 표준 도메인(`100.Atlas`~`500.Hub`), `921-500.utrskill`/`921-800.ruskill`, `941.raw`/`914-010.lance`, `gscan` 가드 일괄 점검 |
| [`templates/hooks.json`](templates/hooks.json) | 네이티브 `PreToolUse` / `PostToolUse` 훅 템플릿 | 13-Rail `blunder-guard`, 서브에이전트 모델 라우팅 강제, `intent.constraint-gate` |
| [`templates/cli-roles.yaml`](templates/cli-roles.yaml) | 6-역할 멀티 CLI 편제 & `Alt+M` live steer 템플릿 | `Leader` · `Builder` · `Worker` · `Drone` · `Minion` · `Peon` 역할 경계 및 `CLAIM`/`COORD` 규약 |

---

## 2. 3단계 빠른 시작 (Quickstart)

### Step 1 — Python 가상환경 & 의존성 설치
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS / Linux:      source .venv/bin/activate

pip install -r packages/ai-stack/requirements-ai.txt
```

### Step 2 — 로컬 모델 서버 기동 (네이티브 Ollama 또는 Docker Compose)
```bash
# 방법 A: 로컬 네이티브 Ollama 사용 (권장)
ollama serve

# 방법 B: Docker Compose 선택형 스택 사용 (루프백 127.0.0.1 바인딩)
docker compose -f packages/ai-stack/docker-compose.ai.yml up -d
```

### Step 3 — 원클릭 스택 헬스 체크 실행
```bash
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only
# JSON 리포트 출력:
python -B -X utf8 packages/ai-stack/bootstrap-ai-stack.py --check-only --json
```

---

## 3. 로컬 TCP 루프백(`127.0.0.1`) 포트 규약

| 포트 | 서비스 | 역할 |
|:---|:---|:---|
| `127.0.0.1:8000` | `opendecider serve` | Calibrated SLM 확률 라우터 (`p >= 0.85` `sharp` 코드 직행 vs `split` 세션 분기) |
| `127.0.0.1:11434` | `Ollama` | 3-Model CoT (`Qwen3.8-4B` → `ImaJev-2B` → `Spark-X2.6-1.7B`), `opendecider-small`, `nomic-embed-text-v1.5` |
| `127.0.0.1:17940` | `vault-hub` (Go) | 무의존성 상주 캐시 & 데몬 관제 허브 (`<2ms` 조회) |
| `127.0.0.1:18793` | `llm-wiki-readonly-chat` | `sys.addaudithook` 커널 Read-Only 감옥 위키 어시스턴트 데몬 |
| `127.0.0.1:27129` | `safe-startup-mediator` Ghost Bridge | 무간섭 플러그인 리로드 & DOM 시각 QA 브릿지 |

> **Windows 무창 표준 (`No-Console-Flash`)**: `bootstrap-ai-stack.py` 및 모든 서브프로세스 호출은 Windows 환경에서 `CREATE_NO_WINDOW (0x08000000)`을 적용하여 콘솔 창 깜빡임을 원천 차단합니다.

---

## 4. Personal Spe-chan RSI (각자만의 재귀적 자기 개선 엔진)

`900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py`는 **하드코딩된 개인 도메인 시드 `0건`(`domainSeeds: []`)**으로 시작하여, 각 사용자의 볼트 노트(YAML 프론트매터·태그·별칭)·질의 텔레메트리·블런더 로그·유지보수 스크립트 AST에서 **유기적으로 개선점을 발굴·검증·승격**하는 크로스플랫폼(Windows/macOS/Linux) `stdlib` 기반 + 선택적 로컬 Ollama/OpenDecider 연동 폐루프 RSI 엔진입니다.

### 4.1 5단계 폐루프 및 안전 불변식

1. **`init`**: [`spe_chan_rsi_profile.template.json`](spe_chan_rsi_profile.template.json)을 바탕으로 사용자 전용 RSI 프로파일과 빈 캘리브레이션 파일·원장·백업 디렉터리를 초기화합니다.
2. **`observe`**: OS/메모리/디스크/로컬 포트(`:11434`, `:8000`, `:18793`) 헬스, 볼트 노트·태그, 질의 텔레메트리(`zero-hit`/`low-conf`), `921-300.corskill` 미해결 블런더, 스크립트 AST(`timeout`/`CREATE_NO_WINDOW`/`except: pass`/`.cskill` 누락)를 수집합니다.
3. **`mine-gaps` → `propose`**: 다중 엔티티 충돌 별칭은 자동 거부하고, `minNoteSupportForExpansion >= 2` 노트 공동출현 및 실제 텔레메트리 갭에 근거한 확장 후보만 채굴합니다. 오프라인 결정론적 스코어링이 기본이며 `--use-llm` 시 로컬 OpenDecider(`:8000`) / Ollama(`imajev-2b-gguf-cpu:latest`) 비평기를 선택 호출합니다.
4. **`evaluate` (0-회귀 · 오버피팅 방지 · GUARDIAN 무손실)**:
   - 동적 볼트 골드셋 **Before → After 리콜 비회귀(`recall_after >= recall_before`)**
   - 볼트 외부 합성 **네거티브 컨트롤 오탐 `0건` (`maxNegativeFalsePositives = 0`)**
   - 사이클당 상한(`maxAliasesPerCycle`, `maxExpansionsPerCycle`, `maxAliasFanoutPerEntity`) 오버피팅 차단
   - 기존 사용자 별칭·확장 삭제 금지(**GUARDIAN 무손실 불변식**)
5. **`promote` / `rollback` / `dashboard`**:
   - **기본값은 `dry-run`**(실제 파일 무변경). `--auto-apply` 지정 + 모든 평가 게이트 PASS 시에만 **사전 스냅샷 백업 → 원자적 캘리브레이션 갱신 → 불변 SHA-256 원장 기록 → `:18793/reload` 선택 핫리로드**를 수행합니다.
   - `rollback --latest` (또는 `--cycle-id <id>`) 1명령으로 스냅샷 SHA-256 일치 검증 후 즉시 원복합니다.

### 4.2 주요 CLI 실행 예시

```bash
# 1) 최초 1회 개인 RSI 환경 초기화 (백지 프로파일 생성)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py init

# 2) 단계별 실행 (완전 오프라인 결정론적 모드: --offline 선택 가능)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py observe
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py mine-gaps
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py propose
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py evaluate

# 3) 안전한 기본 Dry-Run 사이클 실행 (캘리브레이션 미수정 + 대시보드 갱신)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py cycle

# 4) 게이트 통과 시 스냅샷 백업 + SHA-256 원장 기록 + 자동 승격 적용
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py cycle --auto-apply

# 5) 1명령 무손실 롤백 (직전 승격 스냅샷 SHA-256 검증 복원)
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py rollback --latest
```
