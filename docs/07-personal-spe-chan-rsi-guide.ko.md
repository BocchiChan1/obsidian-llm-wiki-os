# 07. 개인용 스페짱(Spe-chan) RSI(재귀적 자가개선) 엔진 구축 및 안전 운영 가이드 (`v3.1.0`)

> **언어 / Language**: **한국어 (`07-personal-spe-chan-rsi-guide.ko.md`, 현재)** · **[English (`07-personal-spe-chan-rsi-guide.md`)](07-personal-spe-chan-rsi-guide.md)**
>
> 본 문서는 누구나 **자신의 볼트, 자신의 언어, 자신의 관심 주제, 자신의 로컬 하드웨어에 100% 맞춤화된 개인용 스페짱(Spe-chan) RSI(Recursive Self-Improvement) 엔진**을 **사전 하드코딩된 타인 도메인 `0건` · 클라우드 API 비용 `$0` · 5대 물리 안전 불변 조건** 위에서 직접 구축·학습·검증·운영하는 완전 실전 가이드입니다.

---

## 1. 설계 철학: 제로 하드코딩 유기적 발견 (Zero-Hardcoding Organic Discovery)

다른 사람의 취미·전공·용어 사전을 하드코딩해 둔 AI 비서는 내 볼트에 가져오는 순간 오히려 검색 잡음과 오분류를 일으킵니다.

**개인용 스페짱 RSI**([`900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py`](../900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py))는 Python 3.12+ 표준 라이브러리 우선(외부 필수 패키지 `0개`)으로 설계된 **제로 하드코딩 유기적 발견** 엔진입니다:

- **완전한 백지 출발 (`organicSeeds` 100% 공백)**: 템플릿([`packages/ai-stack/spe_chan_rsi_profile.template.json`](../packages/ai-stack/spe_chan_rsi_profile.template.json))은 `domainSeeds: []`, `customAliases: {}`, `queryExpansions: {}`, `extraNegativeQueries: []`로 완전히 비어 있습니다. 원작자의 개인 도메인이나 고정 엔티티 목록은 단 한 줄도 들어 있지 않습니다.
- **오직 내 볼트에서 자라는 4대 로컬 신호**: 모든 자가개선 후보는 전적으로 **당신의 볼트 데이터**에서만 발굴됩니다:
  1. **내 노트 코퍼스 (`paths.notesRoots`)**: YAML 프론트매터(`title`, `aliases`, `tags`, `target`, `matter`), 마크다운 헤딩, 반복 등장하는 `[[위키링크]]` (`hybrid_inplace` PARA/제텔카스텐 폴더와 표준 `941.raw`/`100.Atlas`/`300.Field` 모두 지원).
  2. **내 검색 텔레메트리 (`paths.telemetryJsonl`)**: `twiki`, `tgrep`, `hsearch` 및 Read-Only 위키 챗 데몬(`127.0.0.1:18793`)에서 발생한 검색 미스·저점수 질의(`score < lowScoreTelemetryCutoff`, 기본 `0.62`).
  3. **내 실수·교정 원장 (`paths.blunderDirs`)**: `900.maintenance/920.prompt/921.skill/921-300.corskill/*-blunders.md`에 누적된 미해결·반복 실수 패턴.
  4. **내 로컬 스크립트·스킬 AST (`paths.scriptsDirs`, `paths.cskillDir`)**: 로컬 Python 스크립트 AST의 무음 예외 처리(`except: pass`), 누락된 `.cskill` 프로토콜 문서, 미등록 `file_id` 메타데이터 탐지.
- **100% 로컬 · 다국어 독립**: 한국어, 영어, 일본어, 혼합 언어 볼트 모두 동일하게 동작하며, GPU 없는 노트북(Tier 1, `--offline`)부터 16GB+ VRAM 워크스테이션(Tier 3)까지 클라우드 토큰 비용 `0원`으로 동작합니다.

---

## 2. 아키텍처 및 폐루프(Closed-Loop) RSI 파이프라인

개인용 스페짱 RSI는 관찰부터 롤백까지 추적·검증 가능한 **7단계 폐루프**(및 `dashboard` 보고서, 일괄 `cycle` 오케스트레이터)로 동작합니다:

```mermaid
flowchart TD
    INIT["1. init<br/>spe_chan_rsi_profile.template.json에서<br/>,.json.spe-chan-rsi-profile.json 및 빈 보정 파일 초기화"]
    OBS["2. observe<br/>notesRoots + telemetryJsonl +<br/>blunderDirs + scriptsDirs AST 스캔 -&gt; stateJson"]
    MINE["3. mine-gaps<br/>누락 별칭, 저점수 질의(&lt;0.62),<br/>블런더 갭 및 AST 갭 유기적 발굴"]
    PROP["4. propose [--use-llm]<br/>상한 제어된 무손실 후보 순위화 -&gt; proposalsJson<br/>(오프라인 결정론 + 선택적 OpenDecider/Ollama 비평가)"]
    EVAL["5. evaluate<br/>전/후 양성 골드셋 Recall 비교 +<br/>음성대조 0-FP + 과적합 + GUARDIAN 검증"]
    GATE{"Verdict == PASS_PROMOTABLE<br/>및 5대 불변 조건 PASS?"}
    REJECT["보류 / 거부 (NO_NET_GAIN 또는 REJECTED)<br/>판정 사유를 dashboardMd에 기록<br/>(기존 보정 파일 무변경)"]
    PROM["6. promote --auto-apply<br/>사전 스냅샷 -&gt; calibrationJson 갱신 -&gt;<br/>SHA-256 원장 기록 -&gt; 선택적 :18793/reload"]
    DASH["dashboard<br/>옵시디언 열람용 상태판 렌더링<br/>911.test/,.test.personal-rsi-status.md"]
    ROLL["7. rollback --cycle-id &lt;id&gt; | --latest<br/>919.logs/rsi-backups/에서<br/>SHA-256 검증 1-명령 원복"]

    INIT --> OBS --> MINE --> PROP --> EVAL --> GATE
    GATE -->|FAIL, NO_NET_GAIN, 또는 dry-run| REJECT --> DASH
    GATE -->|PASS_PROMOTABLE + 명시적 --auto-apply| PROM --> DASH
    PROM -.->|예기치 않은 회귀 발견 시| ROLL --> DASH
```

### 엔진 산출물 및 상태 파일 맵 (엄격한 범위 격리)

모든 RSI 설정·상태·백업·상태판 파일은 오직 `900.maintenance/` 내부 경로에만 격리 저장됩니다:

| 파일 / 프로필 키 (`paths.*`) | `<YOUR_VAULT>` 기준 기본 상대 경로 | 역할 |
|:---|:---|:---|
| 개인 프로필 (`--profile`) | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-profile.json` | `spe_chan_rsi_profile.template.json`에서 생성되는 사용자 소유 RSI 프로필 |
| `telemetryJsonl` | `900.maintenance/910.codey/919.logs/,.jsonl.spe-chan-rsi-telemetry.jsonl` | 로컬 검색 질의·점수 텔레메트리(추가 전용 JSONL) |
| `stateJson` | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-state.json` | 최근 볼트 관찰 스냅샷(노트 코퍼스, 텔레메트리, 블런더, AST 기회 목록) |
| `proposalsJson` | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-proposals.json` | 검토·평가 대기 중인 순위화 후보 목록 |
| `calibrationJson` | `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-calibration.json` | 실제 승격되어 로컬 검색과 스페짱이 참조하는 개인 보정 파일 (`aliases`, `query_expansions`) |
| `ledgerJsonl` | `900.maintenance/910.codey/919.logs/,.jsonl.spe-chan-rsi-ledger.jsonl` | 불변 SHA-256 승격·롤백 감사 원장 |
| `backupsDir` | `900.maintenance/910.codey/919.logs/rsi-backups` | `<cycle_id>`별 승격 직전 보정 백업 스냅샷 |
| `dashboardMd` | `900.maintenance/910.codey/911.test/,.test.personal-rsi-status.md` | 옵시디언에서 바로 열어 검토할 수 있는 마크다운 RSI 상태판 |

---

## 3. 프로필 및 하드웨어 티어별 커스터마이징

개인용 스페짱 RSI는 `900.maintenance/910.codey/912.vein/912-008.json/,.json.spe-chan-rsi-profile.json`(원본 템플릿: [`packages/ai-stack/spe_chan_rsi_profile.template.json`](../packages/ai-stack/spe_chan_rsi_profile.template.json))과 [`packages/ai-stack/ollama-models.json`](../packages/ai-stack/ollama-models.json)을 조합해 GPU 없는 노트북부터 16GB+ VRAM 워크스테이션까지 매끄럽게 확장됩니다.

### 3.1. 3단계 하드웨어 티어 구성표

| 티어 | 하드웨어 사양 | 로컬 LLM 슬롯 설정 (`ollamaSlots` · CLI 옵션) | 지원 범위 및 특징 |
|:---|:---|:---|:---|
| **Tier 1 — CPU 전용 / 오프라인 결정론 모드** | Windows / macOS / Linux 노트북 · 4코어 CPU · 8GB RAM · **GPU 불필요 · Ollama 불필요** | `"useLocalLlmOptional": false` (또는 전역 `--offline` 옵션 지정) | Ollama 및 네트워크 호출 없이 순수 결정론적 엔티티·별칭 발굴, 텔레메트리 갭 분석, 전/후 골드셋 평가, 음성대조 `0`-FP 게이트, SHA-256 원장·롤백을 수 초 만에 100% 오프라인 실행합니다. |
| **Tier 2 — 8GB VRAM (`airq` 교대 로드 프로파일)** *(권장 표준)* | 8코어 CPU · 16~32GB RAM · **NVIDIA 8GB VRAM (RTX 3060/4060+)** 또는 Apple Silicon 16GB 통합 메모리 | `"plannerModel": "qwen3.8-4b:latest"` (또는 `qwen2.5:3b` / `llama3.2:3b`)<br/>`"criticModel": "imajev-2b-gguf-cpu:latest"` (`"criticNumGpu": 0`)<br/>`"synthesisModel": "spark-x2.6-1.7b:latest"`<br/>`"plannerKeepAlive": 0`, `"synthesisKeepAlive": 0` | 8GB VRAM에서도 3-Model CoT + 선택적 `--use-llm` 비평가 채점 구동! Step 2 비평가(`criticModel`)를 시스템 RAM(`num_gpu=0`, VRAM `0 MiB`)에 고정하고 Step 1/3만 `keep_alive=0`으로 GPU 교대 로드합니다. |
| **Tier 3 — 12~16GB+ VRAM 풀 프로덕션** | 12~16코어 CPU · 32~64GB RAM · **NVIDIA 12~16GB+ VRAM (RTX 4070 Ti/4080+)** 또는 Apple Silicon 32GB+ | 동일 3-Model CoT + `"plannerKeepAlive": -1`, `"synthesisKeepAlive": -1` + `OpenDecider-small` (`127.0.0.1:8000/v1/systemone`, `opendeciderSharpThreshold: 0.85`) | 모델 스왑 지연 `0ms` 동시 상주 + `Harrier-OSS-v1-0.6B`(1024d ONNX) + `Jina-Reranker-v3.5` + 캘리브레이션된 `OpenDecider-small` System-1 라우팅 (`--use-llm`). |

### 3.2. 실전 프로필 커스터마이징 예시

#### A. Tier 1 (순수 CPU 오프라인 · 기존 PARA 볼트 연동 · 민감 폴더 영구 제외)

```json
{
  "schemaVersion": "2.0.1",
  "profileId": "personal-cpu-para",
  "ollamaSlots": {
    "useLocalLlmOptional": false
  },
  "paths": {
    "notesRoots": [
      "1_Projects",
      "2_Areas",
      "3_Resources"
    ]
  },
  "safetyGuards": {
    "defaultDryRun": true,
    "guardianLosslessInvariant": true,
    "requireZeroNegativeRegression": true,
    "requireSnapshotBeforePromote": true,
    "requireSha256Ledger": true,
    "triggerWarmDaemonReload": false,
    "forbidDomains": [
      "4_Archives/Private-Journal",
      "2_Areas/Tax-And-Banking"
    ]
  }
}
```

#### B. Tier 2 (8GB VRAM에서 공개 Ollama 공식 모델로 바로 시작하기)

별도 GGUF 임포트 대신 공식 Ollama 레지스트리 경량 모델을 쓰고 싶다면 `,.json.spe-chan-rsi-profile.json`의 슬롯 이름만 교체하면 됩니다:

```json
{
  "ollamaSlots": {
    "plannerModel": "qwen2.5:3b",
    "criticModel": "llama3.2:3b",
    "synthesisModel": "qwen2.5:1.5b",
    "criticNumGpu": 0,
    "plannerKeepAlive": 0,
    "synthesisKeepAlive": 0,
    "criticTemperature": 1.646,
    "useLocalLlmOptional": true,
    "httpTimeoutSec": 8
  }
}
```

Windows, macOS, Linux 어디서나 아래 명령으로 즉시 모델을 내려받을 수 있습니다:

```bash
ollama pull qwen2.5:3b
ollama pull llama3.2:3b
ollama pull qwen2.5:1.5b
ollama pull nomic-embed-text
```

---

## 4. 5대 물리 안전 불변 조건 (5 Hard Safety Invariants)

자가개선 루프는 "AI에게 조심하라고 부탁하는 프롬프트"가 아니라 **Python 코드 수준의 물리적 불변 계약**으로 제어될 때만 신뢰할 수 있습니다:

| # | 안전 불변 조건 | 프로필 제어 키 | 물리적 강제 내용 |
|:-:|:---|:---|:---|
| **1** | **기본값 `--dry-run` (사람 승인 게이트)** | `safetyGuards.defaultDryRun: true` | `promote`와 `cycle`은 **기본적으로 드라이런으로 동작**합니다. 사용자가 명시적으로 `--auto-apply`를 전달하지 않으면 `calibrationJson`에 단 1바이트도 쓰지 않습니다. |
| **2** | **`GUARDIAN` 무손실 불변 계약** | `safetyGuards.guardianLosslessInvariant: true`<br/>`maxAliasesPerCycle: 30` · `maxExpansionsPerCycle: 20` · `maxAliasFanoutPerEntity: 8` | 기존 보정 항목의 **삭제 `0건`**(`lost_aliases == []`, `lost_expansions == []`)을 보장하며 손실성 마커(`delete_existing_aliases`, `truncate_calibration`, `disable_readonly_jail`, `drop_user_notes` 등)를 물리 차단합니다. |
| **3** | **과적합 방지 & 음성대조(Negative Control) `0`-회귀 게이트** | `minNoteSupportForExpansion: 2` · `minAliasLength: 2`<br/>`minRecallGainForPromotion: 0.0`<br/>`maxNegativeFalsePositives: 0`<br/>`requireZeroNegativeRegression: true` | 1글자 노이즈와 근거 부족 용어(`support < 2`)를 차단하고, 양성 골드셋 전/후 Recall(`recall_before` → `recall_after`, `recall_gain >= minRecallGainForPromotion`)과 합성 볼트외 음성대조 질의 + `extraNegativeQueries`를 검증해 **오탐 단 1건(`negative_fp_after > 0`)만 나와도 `verdict: "REJECTED"`로 승격을 거부**합니다. |
| **4** | **승격 전 스냅샷 + SHA-256 원장 + 1-명령 롤백** | `requireSnapshotBeforePromote: true`<br/>`requireSha256Ledger: true`<br/>`backupsDir` · `ledgerJsonl` | `calibrationJson` 갱신 직전 원본을 `919.logs/rsi-backups/<cycle_id>/`에 원자 백업하고 전/후 SHA-256 해시와 평가 점수를 `ledgerJsonl`에 기록해 `rollback --cycle-id <id>` 또는 `rollback --latest` 한 줄로 즉시 복원합니다. |
| **5** | **엄격한 쓰기 범위 격리 (사용자 노트 본문 불간섭)** | `paths.*` 허용 목록 + `safetyGuards.forbidDomains` | RSI 엔진은 오직 구조화된 개인 보정·상태·제안 JSON(`912-008.json/`), 로그·백업(`919.logs/`), 읽기용 마크다운 상태판(`911.test/,.test.personal-rsi-status.md`)만 갱신합니다. **사용자의 일반 마크다운 본문 노트는 단 한 글자도 임의 수정·리네임·삭제하지 않습니다.** |

---

## 5. 9대 서브커맨드 완전 CLI 레시피 (Windows · macOS · Linux)

모든 9개 서브커맨드는 `900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py` 단일 진입점으로 실행됩니다.

> **핵심 CLI 문법 규칙**: 전역 옵션(`--vault <경로>`, `--profile <경로>`, `--offline`)은 반드시 **서브커맨드 이름 앞**에 위치해야 합니다. 모든 서브커맨드는 표준 출력(stdout)으로 UTF-8 JSON 결과를 자동 반환합니다.

### 셸 변수 준비

**Windows (PowerShell 5.1+):**

```powershell
$env:VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"
$RSI = "$env:VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.spe-chan.personal-rsi.py"
```

**macOS / Linux (`bash` / `zsh`):**

```bash
export VAULT_ROOT="$HOME/Documents/<YOUR_VAULT>"
RSI="$VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py"
```

### 5.1. 9대 서브커맨드 한눈에 보기

| # | 서브커맨드 및 옵션 | `calibrationJson` 변경 | 핵심 역할 |
|:-:|:---|:---:|:---|
| 1 | `init [--force]` | 초기 빈 파일 생성 | `,.json.spe-chan-rsi-profile.json`, 빈 보정 파일 및 필수 디렉터리 스캐폴딩 |
| 2 | `observe` | 미변경 (`stateJson` 기록) | OS/엔드포인트 상태, `notesRoots`, `telemetryJsonl`, `blunderDirs`, 스크립트 AST 관찰 |
| 3 | `mine-gaps` | 미변경 (stdout JSON) | 근거 있는 별칭·질의확장·블런더·AST 갭 유기적 발굴 |
| 4 | `propose [--use-llm]` | 미변경 (`proposalsJson` 기록) | 무손실 후보 순위화 (오프라인 결정론 + 선택적 로컬 OpenDecider/Ollama 비평가) |
| 5 | `evaluate` | 미변경 (메모리 벤치마크) | 전/후 골드셋 Recall, 음성대조 `0`-FP, 과적합 및 `GUARDIAN` 검증 |
| 6 | `promote [--auto-apply]` | `--auto-apply` 지정 시에만 | 기본 드라이런; `--auto-apply` 시 스냅샷 → `calibrationJson` 갱신 → SHA-256 원장 기록 |
| 7 | `rollback [--cycle-id <id>] [--latest]` | 이전 스냅샷으로 원복 | `PROMOTED` 사이클의 SHA-256 검증 1-명령 복원 (미지정 시 `--latest` 기본) |
| 8 | `dashboard` | 미변경 (`dashboardMd` 기록) | 옵시디언 열람용 상태판(`911.test/,.test.personal-rsi-status.md`) 렌더링 |
| 9 | `cycle [--auto-apply] [--use-llm]` | `--auto-apply` 지정 시에만 | `init -> observe -> mine-gaps -> propose -> evaluate -> promote -> dashboard` 일괄 완주 |

### 5.2. 서브커맨드별 실전 실행 명령

*(아래 예시는 bash/zsh 기준이며, Windows PowerShell에서는 `python3` 대신 `python`, `"$VAULT_ROOT"` 대신 `"$env:VAULT_ROOT"`를 사용하세요.)*

#### 1) `init` — 제로 하드코딩 개인 RSI 프로필 초기화

```powershell
# Windows (PowerShell)
python -B -X utf8 "$RSI" --vault "$env:VAULT_ROOT" init
```

```bash
# macOS / Linux
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" init

# 기존 프로필과 보정 파일을 깨끗한 템플릿으로 초기화(명시적 opt-in):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" init --force
```

#### 2) `observe` — 내 볼트 어휘·텔레메트리·블런더·AST 관찰

```bash
# 표준 관찰 (로컬 엔드포인트 응답 시 함께 점검):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" observe

# Tier 1 완전 오프라인 모드 (모든 루프백 HTTP 점검 생략):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline observe
```

#### 3) `mine-gaps` — 검색 사각지대 및 커버리지 갭 발굴

```bash
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline mine-gaps
```

관찰된 프론트매터·태그·헤딩을 활성 `calibrationJson` 및 저점수 텔레메트리(`0.62` 미만)와 교차 대조하여 근거 있는 `candidate_aliases`, `candidate_expansions`, `blunder_gaps`, `ast_gaps`를 출력합니다.

#### 4) `propose` — 상한 제어된 무손실 개선 후보 스테이징

```bash
# 순수 결정론적 오프라인 후보 생성 (Tier 1):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline propose

# 선택적 로컬 OpenDecider / Ollama 비평가 채점 활성화 (Tier 2 / Tier 3):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" propose --use-llm
```

모든 후보는 `FORBIDDEN_LOSSY_MARKERS` 및 `GUARDIAN` 불변 조건(`invariant_ok: true`)을 통과한 뒤 `proposalsJson`에 스테이징됩니다.

#### 5) `evaluate` — 전/후 골드셋 Recall 및 음성대조 `0`-FP 검증

```bash
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline evaluate
```

디스크 수정 없이 메모리에서 후보를 적용 시뮬레이션하고 아래 검증 JSON을 반환합니다:
- `verdict`: `"PASS_PROMOTABLE"` · `"NO_NET_GAIN"` · `"REJECTED"` (`"REJECTED"` 시 종료 코드 `1`, 그 외 `0`)
- `recall_before`, `recall_after`, `recall_gain`
- `negative_probes_total`, `negative_fp_before`, `negative_fp_after`, `negative_abstention_ok`
- `overfitting_guard_ok`, `guardian_lossless_ok`, `lost_aliases`, `lost_expansions`

#### 6) `promote` — 드라이런 검토 후 명시적 `--auto-apply` 승격

```bash
# 기본 안전 미리보기 (calibrationJson 무변경):
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline promote

# 평가 게이트 및 diff 확인 후 실제 승격 적용:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" promote --auto-apply
```

`--auto-apply` 실행 시 `verdict == "PASS_PROMOTABLE"`을 통과하면 순서대로:
1. 기존 `calibrationJson`을 `900.maintenance/910.codey/919.logs/rsi-backups/<cycle_id>/`에 백업합니다.
2. 갱신된 `calibrationJson`을 원자적으로 기록합니다(UTF-8 no BOM, LF, `fsync` + `os.replace`).
3. `cycle_id`, `sha256_before`, `sha256_after`, 평가 점수를 `,.jsonl.spe-chan-rsi-ledger.jsonl`에 추가합니다.
4. `triggerWarmDaemonReload: true`이고 `127.0.0.1:18793`이 응답하면(`--offline` 미지정 시) `POST /reload`를 호출해 옵시디언 재시작 없이 즉시 반영합니다.

#### 7) `rollback` — 1-명령 이전 승격 사이클 완전 복원

```bash
# 가장 최근 PROMOTED 사이클 즉시 롤백:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" rollback --latest

# 또는 ,.jsonl.spe-chan-rsi-ledger.jsonl에 기록된 특정 cycle_id 지정 복원:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" rollback --cycle-id rsi-personal-20261204-090000-a1b2c3
```

백업 스냅샷의 승격 전 SHA-256 체크섬을 검증한 뒤 `calibrationJson`을 원자 복원하고, 원장에 `ROLLED_BACK` 이벤트를 기록하며 실행 중인 `:18793` 데몬을 핫리로드합니다.

#### 8) `dashboard` — 옵시디언용 마크다운 감사 상태판 렌더링

```bash
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline dashboard
```

볼트 커버리지, 발굴 엔티티, 순위화 후보, 전/후 Recall·음성대조 점수, SHA-256 원장 이력을 `900.maintenance/910.codey/911.test/,.test.personal-rsi-status.md`(UTF-8 no BOM, LF)로 렌더링합니다.

#### 9) `cycle` — 폐루프 원클릭 실행 (기본값: 안전 드라이런)

```powershell
# Windows (PowerShell) — 권장 주간 사람 검토 워크플로 (기본 드라이런):
python -B -X utf8 "$RSI" --vault "$env:VAULT_ROOT" --offline cycle

# Windows (PowerShell) — 5대 불변 조건과 0-FP 게이트 통과 시에만 자동 승격:
python -B -X utf8 "$RSI" --vault "$env:VAULT_ROOT" cycle --use-llm --auto-apply
```

```bash
# macOS / Linux — 오프라인 드라이런 리뷰:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline cycle

# macOS / Linux — Tier 2/3 로컬 LLM 비평가 + 게이트 승격 풀 사이클:
python3 -B -X utf8 "$RSI" --vault "$VAULT_ROOT" cycle --use-llm --auto-apply
```

---

## 6. 권장 운영 루틴 및 정밀 튜닝 팁

1. **첫 주 (관찰 전용)**: `init` 실행 후 `,.json.spe-chan-rsi-profile.json`에서 `paths.notesRoots`(기존 PARA 등 `hybrid_inplace` 볼트 폴더)와 `safetyGuards.forbidDomains`(비공개 폴더)를 설정합니다. 이어서 `--offline cycle`(드라이런)을 실행하고 `900.maintenance/910.codey/911.test/,.test.personal-rsi-status.md`를 옵시디언에서 열어 확인하세요.
2. **주간 사람 승인 루프 (Human-in-the-Loop)**:
   - 상태판에서 새로 발굴된 별칭·질의확장을 1분간 검토합니다.
   - 우선 반영할 나만의 한영 약어는 `organicSeeds.customAliases`에, 오탐을 막고 싶은 헷갈리는 질의는 `organicSeeds.extraNegativeQueries`에 추가해 음성대조 게이트를 강화합니다.
   - 변경분이 만족스러우면 `promote --auto-apply`로 승격합니다.
3. **1초 환경변수 긴급 롤백 스위치**: 디버깅 중 OSK·RSI 가속 없이 순수 기본 검색과 결과를 대조하고 싶다면 파일 수정 없이 환경변수 1개만 켜면 됩니다:
   - `VAULT_NO_TURBO_HYBRID=1` — v3.1.0 Turbo Hybrid (`bm25s` + Hub-Damped PPR + 3-Way RRF) 우회
   - `VAULT_NO_OSK_FUSION=1` — OSK 퓨전 점수 계산 비활성화
   - `VAULT_NO_LEXICAL_SQLITE=1` — 외부 SQLite BM25 사이드카 우회
   - `VAULT_NO_STALENESS_LINT=1` — SHA-256 노후화 추적 비활성화
   - `VAULT_NO_RUST=1` — `vault-rs` 대신 순수 Python 경로 강제

---

## 7. 트러블슈팅

| 증상 | 추정 원인 | 해결 방법 |
|:---|:---|:---|
| `unrecognized arguments: --vault` 오류 | `--vault` / `--profile` / `--offline`을 서브커맨드 *뒤*에 입력함. | 전역 옵션은 반드시 서브커맨드 **앞**에 배치하세요: `python -B -X utf8 "$RSI" --vault "$VAULT_ROOT" --offline cycle`. |
| `propose --use-llm`에서 Ollama / OpenDecider 연결 불가 | 로컬 모델 서버가 꺼져 있거나 Tier 1 CPU 전용 환경임. | 전역 `--offline` 옵션을 주거나 `,.json.spe-chan-rsi-profile.json`에 `"useLocalLlmOptional": false`를 지정하면 100% 결정론 모드로 동작합니다. |
| `evaluate`가 `negative_fp_after > 0`으로 `verdict: "REJECTED"` 반환 | 제안된 별칭이 너무 짧거나 범용적이어서 음성대조 프로브와 충돌함. | `thresholds.minAliasLength`(`2 -> 3`) 또는 `minNoteSupportForExpansion`(`2 -> 3`)을 상향하거나 `organicSeeds.customAliases`에서 과도하게 넓은 단어를 제거한 뒤 `evaluate`를 재실행하세요. |
| 리패치한 기존 볼트에서 `observe` 노트 수가 `0`으로 나옴 | 노트가 기본 `paths.notesRoots`가 아닌 기존 폴더(예: `1_Projects`, `Slipbox`)에 있음. | `912-008.json/,.json.spe-chan-rsi-profile.json`의 `paths.notesRoots`에 기존 최상위 노트 폴더 경로를 추가하세요. |
| 일기장이나 금융·비공개 폴더를 RSI 관찰에서 영구 제외하고 싶음 | 해당 폴더가 `paths.notesRoots` 하위에 포함됨. | `safetyGuards.forbidDomains`에 해당 상대 경로 접두어(예: `["Journal/Private"]`)를 추가하고 `observe`를 재실행하세요. |
| 승격 후 특정 검색어의 순위가 마음에 들지 않음 | 확장된 동의어가 특정 개인 질의의 순위에 미세한 편향을 줌. | `rollback --latest` (또는 `--cycle-id <cycle_id>`)로 즉시 원복한 뒤, 해당 질의를 `organicSeeds.extraNegativeQueries`에 추가해 동일 회귀를 영구 차단하세요. |

---

## 8. 연계 문서

- **[`08. v3.1.0 아키텍처 & 보안 게이트 가이드`](08-v3-architecture-and-security-gate-guide.ko.md)** — 2계층 `VAULT.md` 헌법, `v2.0.x → v3.1.0` 폴더 분류 체계, 아틀라스 게이트, `gscan` 5-Layer Git Pre-Push 게이트, Turbo Hybrid 검색 및 Vault Mission Control v6.0 블루프린트.
- **[`06. 기존 옵시디언 볼트 마이그레이션 및 무파괴 리패치 가이드`](06-existing-vault-migration-and-repatch-guide.ko.md)** — 개인용 스페짱 RSI 초기화 전 기존 볼트에 OS를 무파괴 접목하는 절차.
- **[`packages/ai-stack/README.md`](../packages/ai-stack/README.md)** — 로컬 AI 스택 전체 설치 (`requirements-ai.txt`, `docker-compose.ai.yml`, `bootstrap-ai-stack.py`).
- **[`packages/ai-stack/spe_chan_rsi_profile.template.json`](../packages/ai-stack/spe_chan_rsi_profile.template.json)** · **[`packages/ai-stack/ollama-models.json`](../packages/ai-stack/ollama-models.json)** — 정본 스키마 템플릿.
- **[`packages/spe-chan-obsidian-plugin/README.md`](../packages/spe-chan-obsidian-plugin/README.md)** — 스페짱 Read-Only 위키 챗 옵시디언 플러그인 (`127.0.0.1:18793`).
