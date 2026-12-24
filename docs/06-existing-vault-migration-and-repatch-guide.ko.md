# 06. 기존 옵시디언 볼트 마이그레이션 및 무파괴 리패치(Repatch) 가이드 (`v3.2.0`)

> **언어 / Language**: **한국어 (`06-existing-vault-migration-and-repatch-guide.ko.md`, 현재)** · **[English (`06-existing-vault-migration-and-repatch-guide.md`)](06-existing-vault-migration-and-repatch-guide.md)**
>
> 본 문서는 **PARA**, **제텔카스텐(Zettelkasten)**, **Johnny.Decimal**, **플랫 폴더**, 기존 **`v2.0.x` / `v3.0.0` / `v3.1.0` 볼트**, 또는 **사용자 정의 폴더 구조**로 이미 운영 중인 옵시디언 볼트(Windows · macOS · Linux)에 **Obsidian LLM-Wiki OS v3.2.0**을 **단 하나의 기존 노트도 이동·삭제하거나 플러그인을 끄지 않고 무파괴 접목("리패치") 및 업그레이드**하는 완전 실전 가이드입니다. (초보자용 `--tier starter`, 기기별 중앙집중화, 복사 우선 그림자 마이그레이션 `shadow_centralize.py`, 이중 가드 Rail 13은 **[`09. 안전 중앙집중화 & 초보자 이중 가드 가이드`](09-safe-centralization-and-beginner-guard-guide.ko.md)**를 함께 참고하세요.)

---

## 1. 핵심 설계 철학: 기존 볼트를 부수지 않고 커널만 접목한다

대부분의 볼트 템플릿은 수년간 쌓아 둔 노트를 포기하고 빈 볼트에서 새로 시작하도록 강요합니다. **Obsidian LLM-Wiki OS v3.2.0**은 순수 Python 3.10+ 표준 라이브러리(외부 패키지 의존성 `0개`)로 작성된 [`scripts/repatch_existing_vault.py`](../scripts/repatch_existing_vault.py)를 통해 정반대의 안전 계약을 보장합니다:

| 안전 불변 조건 | `repatch_existing_vault.py` 물리적 강제 방식 |
|:---|:---|
| **1. 기본값은 100% 무변경 드라이런 (`--dry-run`)** | `--apply` 없이 실행하면 디스크에 단 1바이트도 쓰지 않고 정확한 변경 계획(`create_file`, `update_file`, `merge_file`, `ensure_dir`, `skip_preserved`)만 출력합니다. |
| **2. 기존 노트 이동·리네임 `0건`** | `repatch` 및 `upgrade` 모드의 기본값인 **`--raw-mode hybrid_inplace`**는 사용자의 모든 기존 폴더와 마크다운 노트를 **원래 자리 그대로 보존**합니다. `941.raw/` 강제 이관을 요구하지 않습니다. |
| **3. 기존 플러그인 & 설정(`data.json`) 100% 보존** | `.obsidian/community-plugins.json`은 기존 목록을 유지한 채 추가 병합(additive merge)만 수행하며, 기존 `.obsidian/plugins/<id>/data.json` 설정 파일은 **절대 덮어쓰지 않습니다**. |
| **4. 사전 원자 스냅샷 & SHA-256 1-명령 롤백** | `--apply` 실행 직전 수정·병합 대상 파일 전부의 원본 바이트와 `sha256_before` 해시를 `900.maintenance/910.codey/919.logs/repatch-snapshots/<snapshot_id>/`에 자동 백업합니다. 원할 때 명령어 한 줄로 바이트 단위 원복이 가능합니다. |
| **5. 안전한 버전 업그레이드 (`v2.0.x / v3.0.0 / v3.1.0 -> v3.2.0`)** | `--mode upgrade`는 관리 대상 커널 코드와 플러그인 번들만 깔끔하게 갱신하며, 사용자 `vault-profile.json` 커스텀 매핑(신규 키는 딥 백필로 자동 보강), 기기 전용 `vault-profile.local.json`, `data.json`, 기존 v2 최상위 폴더(`000.inbox`~`500.hub`), 사용자 `921.skill/`, `941.raw/`, `942.wiki/`, 로컬 모델 및 개인 보정 데이터는 철저히 보존합니다. |

### 기존 볼트 리패치 · 업그레이드 · 롤백 전체 흐름

```mermaid
flowchart TD
    START["기존 옵시디언 볼트<br/>(PARA / Zettelkasten / Johnny.Decimal / Flat / 커스텀)"]
    CLONE["obsidian-llm-wiki-os 저장소를<br/>볼트 바깥의 별도 디렉터리에 클론"]
    DRY["Path A: 사전 점검 드라이런<br/>repatch_existing_vault.py --target &lt;YOUR_VAULT&gt; --mode repatch --dry-run"]
    REVIEW{"계획표 검수:<br/>보존 폴더 및 기존 플러그인 OK?"}
    APPLY["Path B: 무파괴 접목 (--apply)<br/>원자적 스냅샷 백업 + 900.maintenance 설치<br/>+ vault-profile.json 생성 (hybrid_inplace)"]
    MAP["필요 시 912-008.json/vault-profile.json에서<br/>기존 폴더 매핑·포트 커스터마이징"]
    BOOT["크로스플랫폼 부트스트랩<br/>Windows: ,.ps1.bootstrap-windows.ps1<br/>macOS/Linux: bootstrap-unix.sh + vaultcli.sh"]
    VERIFY["리패치 후 3종 검증<br/>test_public_smoke.py · audit_public_release.py · vault.agents-map.py"]
    LATER{"추후 운영 시나리오"}
    UPGRADE["Path C: 안전 버전 업그레이드 (--mode upgrade --apply)<br/>엔진·플러그인 갱신, 사용자 데이터·프로필 100% 유지"]
    ROLLBACK["Path D: 1-명령 롤백<br/>--rollback &lt;snapshot_id&gt;<br/>SHA-256 검증 후 바이트 단위 완전 복원"]

    START --> CLONE --> DRY --> REVIEW
    REVIEW -->|옵션 조정: --with-hub / --plugins / --with-hooks| DRY
    REVIEW -->|승인| APPLY --> MAP --> BOOT --> VERIFY --> LATER
    LATER -->|새 릴리스 출시| UPGRADE --> VERIFY
    LATER -->|원상 복구 필요| ROLLBACK
```

---

## 2. 사전 준비: 소스 저장소 분리 클론

`obsidian-llm-wiki-os` 소스 저장소는 반드시 기존 볼트 **바깥의 독립 폴더**에 클론하세요 (`repatch_existing_vault.py`는 `--target == --source` 충돌을 감지하면 종료 코드 `2`로 실행을 차단합니다).

### Windows (PowerShell 5.1+ / Windows Terminal)

```powershell
git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git "C:\Users\<USER>\src\obsidian-llm-wiki-os"
cd "C:\Users\<USER>\src\obsidian-llm-wiki-os"
python --version   # Python 3.10+ 필수 (3.12+ 권장)
```

### macOS / Linux (`bash` / `zsh`)

```bash
git clone https://github.com/BocchiChan1/obsidian-llm-wiki-os.git "$HOME/src/obsidian-llm-wiki-os"
cd "$HOME/src/obsidian-llm-wiki-os"
python3 --version  # Python 3.10+ 필수 (3.12+ 권장)
```

> **볼트 루트 환경변수**: `OBSIDIAN_VAULT_ROOT`(우선) 또는 `VAULT_ROOT` 환경변수를 지정하면 이후 명령에서 `--target`을 생략할 수 있습니다. 탐색 우선순위는 `--target` → `OBSIDIAN_VAULT_ROOT` → `VAULT_ROOT`입니다.

---

## 3. Path A — 사전 점검 & 드라이런 검사 (변경 `0건`)

실제 볼트에 적용하기 전 반드시 드라이런으로 변경 계획을 먼저 확인합니다. 이 단계에서는 어떤 파일도 생성·수정·이동되지 않습니다.

### Windows (PowerShell)

```powershell
$env:OBSIDIAN_VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"

python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "$env:OBSIDIAN_VAULT_ROOT" `
  --mode repatch `
  --dry-run
```

### macOS / Linux (`bash` / `zsh`)

```bash
export OBSIDIAN_VAULT_ROOT="$HOME/Documents/<YOUR_VAULT>"

python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode repatch \
  --dry-run
```

자동화 스크립트나 CI에서 전체 변경 목록을 JSON으로 검수하려면 `--json` 플래그를 추가합니다:

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode repatch \
  --dry-run \
  --json
```

### 드라이런이 사전 점검하는 4대 항목

1. **기존 최상위 폴더 트리 스캔**: `<YOUR_VAULT>` 내부의 모든 사용자 폴더(예: `1_Projects`, `2_Areas`, `3_Resources`, `4_Archives`, `Slipbox`, `Daily Notes`, `Attachments`)를 `preserved_user_dirs`로 분류하고 단 하나도 건드리지 않음을 확인합니다.
2. **설치된 커뮤니티 플러그인 목록**: `.obsidian/community-plugins.json`(UTF-8 및 UTF-8 BOM 호환)을 읽어 `existing_plugins`를 확인하고 기존 플러그인이 단 하나도 비활성화되지 않음을 보장합니다.
3. **OS 및 경로 안전 검증**: 현재 플랫폼(`windows`, `darwin`, `linux`)을 감지하고 `--target != --source` 및 대상 볼트 존재 여부를 검사합니다.
4. **충돌 분석 및 5단계 계획 분류**:
   - `create_file`: 대상 볼트에 아직 없는 커널·스크립트·플러그인·프로필 신규 생성.
   - `merge_file`: 기존 사용자 설정을 보존하는 무파괴 추가 병합(`.obsidian/community-plugins.json`, `.gitignore`, `.agents/hooks.json`, `vault-profile.json`).
   - `update_file`: `--mode upgrade`에서 관리 대상 커널 코드·플러그인 코드 파일만 갱신.
   - `ensure_dir`: 필수 런타임 디렉터리 생성 보장.
   - `skip_preserved`: 기존 파일 유지(이미 존재하는 `VAULT.md`, `CLAUDE.md`, `GEMINI.md`, `CURSOR.md`, `CODEX.md`, `OPENCODE.md`, `GROK.md`, 플러그인 `data.json`, 기존 `500.Hub/`·`500.hub/` 페이지 등).

---

## 4. Path B — 무파괴 접목 (`--apply`) 및 사용자 폴더 매핑 (`vault-profile.json`)

드라이런 결과에 이상이 없다면 `--apply`로 접목을 실행합니다.

### 4.1. `--raw-mode` 선택 기준: `hybrid_inplace` vs `strict_941_raw`

| Raw 모드 | 기본 적용 모드 | 마크다운 노트 저장 위치 | 권장 대상 |
|:---|:---|:---|:---|
| **`hybrid_inplace`** *(기본 · 강력 권장)* | `--mode repatch`, `--mode upgrade` | **기존 볼트의 원래 위치 그대로 유지** (PARA, 제텔카스텐, Johnny.Decimal, 플랫 폴더 등). `941.raw/`는 사용자가 원할 때 새로 라우팅하는 자동화 노트에만 선택적으로 사용됩니다. | **이미 사용 중인 모든 기존 볼트.** 기존 경로, 위키링크, Obsidian Sync 이력, Dataview 쿼리를 100% 유지합니다. |
| **`strict_941_raw`** | `--mode fresh` | 표면 폴더(`000.Inbox`–`400.Archive`)는 맵·뷰 전용으로 두고 모든 일반 마크다운 본문을 `900.maintenance/940.llm-wiki/941.raw/<도메인>/`에 격리 보관 (`RAW_EXEMPT_PREFIXES`: `220.Work/{221.Mats,222.Drafts,223.Deliverables}`, `410.Library/411.Crawls/`, `480.Publish/482.Github/`, `500.Hub/`). | 백지 상태에서 풀 자동화 LLM-Wiki OS 볼트를 새로 구축하는 경우. |

### 4.2. 실전 `--apply` 실행 레시피

#### ① 최소 안전 리패치 (커널 + 핵심 안전 플러그인 4종 + `hybrid_inplace`)

**Windows (PowerShell):**

```powershell
python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode repatch `
  --raw-mode hybrid_inplace `
  --plugins minimal `
  --apply
```

**macOS / Linux:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$HOME/Documents/<YOUR_VAULT>" \
  --mode repatch \
  --raw-mode hybrid_inplace \
  --plugins minimal \
  --apply
```

#### ② 풀 기능 리패치 (`500.Hub/` 5종 Bento 포털 홈페이지 + 11종 전체 플러그인 + `.agents/hooks.json` 포함)

**Windows (PowerShell):**

```powershell
python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode repatch `
  --raw-mode hybrid_inplace `
  --with-hub `
  --plugins all `
  --with-hooks `
  --apply
```

**macOS / Linux:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$HOME/Documents/<YOUR_VAULT>" \
  --mode repatch \
  --raw-mode hybrid_inplace \
  --with-hub \
  --plugins all \
  --with-hooks \
  --apply
```

### 4.3. 주요 옵션 세부 동작 명세

| 옵션 | 허용 값 | 상세 동작 |
|:---|:---|:---|
| `--tier` | `starter` · `standard`(기본) · `full` | 초보자·단일 기기 첫 도입 시 `--tier starter`로 최소 안전 표면(`minimal` 플러그인 + Dual Guard + 입문 스킬 3종)만 가볍게 설치한 뒤 필요할 때 `standard`/`full`로 확장할 수 있습니다. |
| `--device-id` | 기기 식별 문자열 (예: `main-pc`, `nas`) | 기기 전용 로컬 설정을 `912-008.json/vault-profile.local.json`(Git/Syncthing 동기화 제외)에 분리 기록해 다기기 동기화 시 드라이브 경로·포트 충돌을 방지합니다. |
| `--with-hub` | 불리언 플래그 (`repatch`는 선택, `fresh`는 자동 활성) | 최상위 플랫 5종 포털(`500.Hub/{home,today,projects,spaces,knowledge}.md` — `500.Hub/AGENTS.md` 퇴역)을 설치합니다. 기존 `500.Hub` 또는 구버전 `500.hub` 폴더를 대소문자 무관 자동 감지하여 기존 파일을 절대 덮어쓰지 않으며, `--plugins minimal`과 함께 지정하면 `vault-site-hub` 플러그인을 자동 포함합니다. |
| `--plugins` | `minimal`(기본) · `all` · `none` · `<csv>` · `installed`(`upgrade` 전용) | • **`minimal`**: `empty-save-guard`, `maintenance-filter`, `safe-startup-mediator`, `status-bar-collapse` (+ `--with-hub` 시 `vault-site-hub`).<br/>• **`all`**: 동봉된 무텔레메트리 플러그인 11종 전체(`packages/obsidian-plugins/*` + `llm-wiki-chat`).<br/>• **`<csv>`**: 원하는 ID만 지정 (예: `--plugins empty-save-guard,pdf-power-enhancer,vault-site-hub`).<br/>• **`none`**: 플러그인 미설치.<br/>기존 `.obsidian/community-plugins.json` 목록을 절대 지우지 않고 합집합 병합하며, `data.json`은 일절 건드리지 않습니다. |
| `--with-hooks` | 불리언 플래그 (선택 opt-in) | `.agents/{agents,plugins}` 청사진을 기존 파일 보존 방식으로 설치하고(`VAULT-SKILL-921-ONLY-01`: `.agents/skills/`·`.agents/AGENTS.md`는 절대 생성하지 않음), `.agents/hooks.json`을 정규 JSON 중복 제거 방식으로 무파괴 병합합니다(기존 사용자 훅 유지). |
| `.gitignore` 멱등 병합 | `--apply` 시 자동 수행 | `# >>> obsidian-llm-wiki-os managed block >>>` ~ `# <<< obsidian-llm-wiki-os managed block <<<` 마커 블록만 추가·갱신합니다. 마커 밖의 사용자 규칙은 100% 원본 유지됩니다. |

> **Syncthing 사용자(`.stignore`) 안내**: `.gitignore`는 리패치 엔진이 자동 병합하지만, 기기별 동기화 정책이 다른 `.stignore`는 사용자가 직접 제어하도록 건드리지 않습니다. Syncthing 공존용 권장 `.stignore` 패턴은 [7.2절](#72-동기화-도구-공존-obsidian-sync-syncthing-icloud-onedrive-git)을 참고하세요.

### 4.4. `vault-profile.json`으로 내 기존 폴더 체계 매핑하기

`--apply`가 완료되면 볼트별 이식성 프로필 파일이 아래 경로에 자동 생성됩니다:

```text
<YOUR_VAULT>/900.maintenance/910.codey/912.vein/912-008.json/vault-profile.json
```

(템플릿 원본: [`900.maintenance/910.codey/912.vein/912-008.json/,.json.vault-profile.template.json`](../900.maintenance/910.codey/912.vein/912-008.json/,.json.vault-profile.template.json). 기존 볼트 규칙상 `,.json.vault-profile.json` 별칭을 함께 두더라도 `repatch_existing_vault.py`가 업그레이드 시 읽고 보존하는 정본 경로는 `vault-profile.json`입니다.)

폴더 이름을 바꿀 필요 없이 `domains` 및 `ports` 항목만 내 볼트 구조에 맞게 편집하면 됩니다:

#### 예시: PARA 볼트를 `vault-profile.json`에 매핑한 설정

```json
{
  "schema_version": "1.1.0",
  "os_version": "3.2.0",
  "mode": "repatch",
  "raw_mode": "hybrid_inplace",
  "vault": {
    "root": "C:\\Users\\<USER>\\Documents\\<YOUR_VAULT>",
    "name": "<YOUR_VAULT>",
    "platform": "windows",
    "existing_top_level_dirs": ["0_Inbox", "1_Projects", "2_Areas", "3_Resources", "4_Archives"],
    "preserved_user_dirs": ["0_Inbox", "1_Projects", "2_Areas", "3_Resources", "4_Archives"]
  },
  "domains": {
    "inbox": "0_Inbox",
    "atlas": "3_Resources/Permanent-Notes",
    "vault": "3_Resources/Permanent-Notes",
    "docket": "1_Projects",
    "plan": "1_Projects",
    "field": "2_Areas",
    "areas": "2_Areas",
    "archive": "3_Resources",
    "resource": "3_Resources",
    "publish": "4_Archives/Exports",
    "outbox": "4_Archives/Exports",
    "hub": "500.Hub",
    "maintenance": "900.maintenance",
    "raw": "900.maintenance/940.llm-wiki/941.raw",
    "wiki": "900.maintenance/940.llm-wiki/942.wiki"
  },
  "ports": {
    "ollama": 11434,
    "opendecider": 8000,
    "vault_hub": 17940,
    "mission_control": 17945,
    "llm_wiki_chat": 18793,
    "ghost_bridge": 27129
  }
}
```

#### 대표적인 노트 정리법별 `domains` 매핑 치트시트

| 기존 볼트 체계 | `domains.inbox` | `domains.vault` | `domains.plan` | `domains.areas` | `domains.resource` |
|:---|:---|:---|:---|:---|:---|
| **PARA** | `0_Inbox` | `3_Resources/Notes` | `1_Projects` | `2_Areas` | `3_Resources` |
| **제텔카스텐 (Zettelkasten)** | `00-Fleeting` | `20-Permanent` | `30-Projects` | `40-MOCs` | `10-Literature` |
| **Johnny.Decimal** | `00-09 Meta/01 Inbox` | `10-19 Knowledge` | `20-29 Projects` | `30-39 Operations` | `40-49 Reference` |
| **플랫(Flat) 볼트** | `Inbox` | `.` (볼트 루트) | `Daily` | `Topics` | `Attachments` |

### 4.5. 크로스플랫폼 부트스트랩 & CLI 단축 심(Shim) 설치

리패치 완료 후 운영체제에 맞는 부트스트랩 스크립트를 실행해 런타임 도구를 점검하고 선택적으로 Rust 네이티브 가속기 및 단축 명령을 설치합니다.

#### Windows (PowerShell 5.1+)

스크립트: [`900.maintenance/910.codey/913.shell/913-004.ps1/,.ps1.bootstrap-windows.ps1`](../900.maintenance/910.codey/913.shell/913-004.ps1/,.ps1.bootstrap-windows.ps1)

```powershell
# 1) 툴체인 점검만 수행 (Python, Rust, Go, Node.js, Ollama)
powershell -ExecutionPolicy Bypass -File `
  "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\913.shell\913-004.ps1\,.ps1.bootstrap-windows.ps1" `
  -VaultRoot "C:\Users\<USER>\Documents\<YOUR_VAULT>"

# 2) %LOCALAPPDATA%\VaultCli\bin 에 tcheck · token-tools 심 설치 및 사용자 PATH 등록
powershell -ExecutionPolicy Bypass -File `
  "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\913.shell\913-004.ps1\,.ps1.bootstrap-windows.ps1" `
  -VaultRoot "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  -InstallShims

# 3) (선택 Tier 3) Rust vault-rs.exe(외부 %TEMP% 빌드) 및 Go vault-hub.exe까지 함께 컴파일
powershell -ExecutionPolicy Bypass -File `
  "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\913.shell\913-004.ps1\,.ps1.bootstrap-windows.ps1" `
  -VaultRoot "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  -BuildNative -InstallShims
```

#### macOS / Linux (`bash` / `zsh`)

스크립트: [`900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh`](../900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh) · [`900.maintenance/910.codey/913.shell/913-005.sh/vaultcli.sh`](../900.maintenance/910.codey/913.shell/913-005.sh/vaultcli.sh)

```bash
chmod +x "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
         "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/vaultcli.sh"

# 1) 툴체인 점검 + 로컬 AI 스택 읽기 전용 진단
"$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
  --vault "$OBSIDIAN_VAULT_ROOT" \
  --check-ai

# 2) ${XDG_BIN_HOME:-$HOME/.local/bin} 에 단축 명령(vaultcli, tcheck, token-tools, tsha, tskeleton, tslice, tid, tlinks) 설치
"$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
  --vault "$OBSIDIAN_VAULT_ROOT" \
  --install-shims

# 3) (선택) 네이티브 Rust vault-rs 바이너리 빌드(외부 ${TMPDIR:-/tmp}/pub-vault-rs-target) + 심 설치
"$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/913.shell/913-005.sh/bootstrap-unix.sh" \
  --vault "$OBSIDIAN_VAULT_ROOT" \
  --build-native \
  --install-shims

# Unix 디스패처 동작 확인:
vaultcli list
```

> **크로스플랫폼 참고 사항**: macOS와 Linux에서는 Rust `vault-rs`가 네이티브로 빌드되어 `tsha`, `tid`, `tlinks`, `tskeleton`, `tslice`를 즉시 가속합니다(`VAULT_NO_RUST=1`로 언제든 순수 Python 폴백 가능). 반면 Go `vault-hub`(`912-003.go`)는 Windows Win32 CIM API에 의존하는 Windows x64 전용 모듈이므로 `bootstrap-unix.sh`가 오류 없이 자동으로 건너뜁니다.

---

## 5. Path C — 안전한 버전 업그레이드 (`v2.0.x / v3.0.0 / v3.1.0 -> v3.2.0`)

향후 새 버전이 출시되면 클론해 둔 소스 저장소를 `git pull`한 뒤 `--mode upgrade`로 안전하게 엔진만 갱신합니다.

### Step 1 — 소스 저장소 최신화 및 업그레이드 드라이런

```bash
# 별도로 클론해 둔 obsidian-llm-wiki-os 저장소에서 실행:
git pull --ff-only

python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode upgrade \
  --dry-run
```

*(Windows PowerShell에서는 `python -B -X utf8`과 `"C:\Users\<USER>\Documents\<YOUR_VAULT>"`를 사용합니다.)*

### Step 2 — 스냅샷 기반 안전 업그레이드 적용

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --mode upgrade \
  --plugins installed \
  --apply
```

### `--mode upgrade` 갱신 대상 vs. 절대 보존 대상

| 깔끔하게 갱신 (`update_file`) / 누락 시 설치 (`create_file`) | 절대 덮어쓰지 않고 보존되는 사용자 영역 (`skip_preserved` / 병합) |
|:---|:---|
| `912-001.py/` (24종) · `912-002.rs/` · `912-003.go/` · `912-004.mjs/` | **`vault-profile.json`**(사용자 매핑 보존 + 신규 키 백필) · **`vault-profile.local.json`** |
| `913.shell/` · `915.code-harness/` (18종 코어) · `916.tools/mobile-plugins/` | **`.obsidian/plugins/<id>/data.json`** (모든 플러그인 사용자 설정) |
| `,.json.vault-profile.template.json` · `912-005.yaml/,.yaml.vault.agents-map.yaml` · `scripts/repatch_existing_vault.py` · `scripts/audit_public_release.py` | **모든 사용자 노트·기존 폴더**, **`941.raw/`**, **`942.wiki/`**, 기존 사용자 수정 루트/L1 헌법 파일 |
| 누락된 `VAULT.md` · 6종 CLI 오버레이(`CLAUDE`~`GROK`) · 7개 정규 L1 `*/AGENTS.md` (`allow_overwrite=False` 비파괴 설치) + 번들 플러그인 코드 파일 (`manifest.json`, `main.js`, `styles.css`, `data.example.json`) | 사용자 정의 **`921.skill/`**, **`914-009.onnx/` & `onnx/`**, **`914-010.lance/` & `lance/`** (이중 경로 자동 감지), **`912-011.npz/`**, 개인 RSI 보정 JSON(`912-008.json/,.json.spe-chan-rsi-*.json`) |

> **퇴역 레거시 아티팩트 경고 (자동 삭제 `0건`)**: `--mode upgrade` 실행 시 볼트 내에 퇴역한 `v2/v3.0` 아티팩트(`AGENTS.md`, `.agents/AGENTS.md`, `500.Hub/AGENTS.md`, `500.hub/AGENTS.md`, `.agents/skills`, `100.vault/160.calendar`, `100.Atlas/160.Calendar`, `931-001.herdr`, `914.data/mobile-plugins`)가 남아 있으면 **절대 자동 삭제하지 않고**, 안전한 수동 정리 방법을 담은 `warnings` 항목을 출력합니다.

---

## 6. Path D — 1-명령 스냅샷 백업 · 롤백 & 리패치 후 검증 체크리스트

### 6.1. 스냅샷 조회 및 원클릭 롤백

모든 `--apply` 작업은 실행 직전 아래 경로에 타임스탬프 스냅샷을 자동 기록합니다:

```text
<YOUR_VAULT>/900.maintenance/910.codey/919.logs/repatch-snapshots/<snapshot_id>/
├─ manifest.json   # mode, os_version, overwritten_files(+ sha256_before), created_files, created_dirs
└─ files/          # 수정·병합 직전의 정확한 원본 파일 바이트
```

**저장된 스냅샷 목록 확인:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --list-snapshots
```

**롤백 사전 미리보기 (`--dry-run`):**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --rollback repatch-20261204T090000Z-a1b2c3 \
  --dry-run
```

**1-명령 바이트 단위 롤백 실행:**

```bash
python3 -B -X utf8 scripts/repatch_existing_vault.py \
  --target "$OBSIDIAN_VAULT_ROOT" \
  --rollback repatch-20261204T090000Z-a1b2c3
```

롤백 안전 계약:
1. 백업된 모든 파일의 `sha256_before` 해시 무결성을 먼저 검증한 뒤 원본을 복원합니다.
2. 해당 스냅샷의 `created_files`에 기록된 신규 파일만 삭제합니다.
3. `created_dirs`에 기록된 디렉터리 중 **완전히 비어 있는 폴더만** 정리합니다(리패치 이후 사용자가 새 노트를 넣은 폴더는 건드리지 않고 `skipped_nonempty_dirs`로 보고합니다).

### 6.2. 리패치 후 필수 3종 검증 체크리스트

리패치 또는 업그레이드 완료 후 아래 3개 검증 명령으로 정상 동작을 확인하세요:

```powershell
# 1) 소스 저장소 모의 볼트 E2E 스모크 테스트 (클론한 obsidian-llm-wiki-os 루트에서 실행)
python -B -X utf8 tests/test_public_smoke.py

# 2) 소스 저장소 5-Layer 구문·인코딩·링크 무결성 게이트 (클론한 저장소 루트에서 실행)
python -B -X utf8 scripts/audit_public_release.py

# 3) 대상 볼트 VAULT.md & 7 L1 */AGENTS.md 계약 검증 (--tier standard / full 7-도메인 볼트 기준)
$env:VAULT_ROOT = "C:\Users\<USER>\Documents\<YOUR_VAULT>"
python -B -X utf8 "$env:VAULT_ROOT\900.maintenance\910.codey\912.vein\912-001.py\,.py.vault.agents-map.py"
```

```bash
# macOS / Linux 동일 검증:
python3 -B -X utf8 tests/test_public_smoke.py
python3 -B -X utf8 scripts/audit_public_release.py
VAULT_ROOT="$OBSIDIAN_VAULT_ROOT" python3 -B -X utf8 \
  "$OBSIDIAN_VAULT_ROOT/900.maintenance/910.codey/912.vein/912-001.py/,.py.vault.agents-map.py"
```

마지막으로 옵시디언을 재시작(또는 **설정 → 커뮤니티 플러그인 → 플러그인 새로고침**)하여 기존 플러그인이 그대로 켜져 있는지 확인하고, **Maintenance Filter**가 활성화되어 일상 검색·빠른 탐색기에서 `900.maintenance` 노이즈가 깔끔히 가려지는지 확인합니다.

---

## 7. 플랫폼 비교 · 동기화 공존 · 트러블슈팅

### 7.1. Windows vs. macOS / Linux 기능 지원표

| 구성 요소 | Windows 10/11 x64 | macOS / Linux |
|:---|:---|:---|
| `repatch_existing_vault.py` | 완전 지원 (`python -B -X utf8`) | 완전 지원 (`python3 -B -X utf8`) |
| 부트스트랩 및 CLI 심 | `913-004.ps1/,.ps1.bootstrap-windows.ps1` → `%LOCALAPPDATA%\VaultCli\bin` | `913-005.sh/bootstrap-unix.sh` + `vaultcli.sh` → `~/.local/bin` |
| Rust `vault-rs` 네이티브 가속기 | 지원 (`%TEMP%\pub-vault-rs-target`) | 지원 (`${TMPDIR:-/tmp}/pub-vault-rs-target`) |
| Go `vault-hub` (`:17940`) | 지원 (`CGO_ENABLED=0`) | 자동 건너뜀 (Win32 CIM API 전용 — Windows x64) |
| `native-os-file-drag` 플러그인 | Windows `CF_HDROP` 네이티브 드래그 완전 지원 | Windows 전용 플러그인이므로 macOS/Linux에서는 `--plugins minimal` 또는 CSV 지정 권장 |
| 나머지 10종 옵시디언 플러그인 | 완전 지원 | 완전 지원 (`vault-site-hub`, `media-studio`, `empty-save-guard`, `maintenance-filter`, `pdf-power-enhancer`, `safe-startup-mediator` 등) |

### 7.2. 동기화 도구 공존 (Obsidian Sync, Syncthing, iCloud, OneDrive, Git)

용량이 큰 ONNX 모델, LanceDB 벡터 인덱스, 로그 파일은 모바일·클라우드 동기화에서 제외해야 충돌과 대역폭 낭비를 막을 수 있습니다:

- **Git**: `repatch_existing_vault.py`가 주입하는 `.gitignore` 관리 블록으로 자동 제외됩니다.
- **Syncthing (`.stignore`)**: `<YOUR_VAULT>/.stignore`에 아래 규칙을 추가해 마크다운 노트·프로필·경량 플러그인만 동기화하세요:
  ```gitignore
  (?d)__pycache__
  (?d).venv
  (?d)*.pyc
  (?d)900.maintenance/910.codey/914.data/914-009.onnx
  (?d)900.maintenance/910.codey/914.data/914-010.lance
  (?d)900.maintenance/910.codey/914.data/onnx
  (?d)900.maintenance/910.codey/914.data/lance
  (?d)900.maintenance/910.codey/914.data/_runtime
  (?d)900.maintenance/910.codey/919.logs
  (?d)900.maintenance/910.codey/911.test/shadow-staging
  (?d)900.maintenance/910.codey/912.vein/912-008.json/vault-profile.local.json
  (?d).obsidian/workspace*.json
  ```
- **Obsidian Sync**: **설정 → Sync → 제외 폴더(Excluded folders)**에 `900.maintenance/910.codey/914.data/914-009.onnx`, `900.maintenance/910.codey/914.data/914-010.lance` (비번호형 `914.data/onnx`, `914.data/lance` 사용 시 함께 포함), `900.maintenance/910.codey/914.data/_runtime`, `900.maintenance/910.codey/919.logs`를 등록합니다.
- **iCloud Drive / OneDrive**: 벡터 인덱스 갱신 중 파일 잠금 충돌을 피하기 위해 ONNX 모델과 `914-010.lance/`는 클라우드 동기화 제외 또는 로컬 전용으로 유지하세요.

### 7.3. 문제 해결 (Troubleshooting)

| 증상 | 원인 | 해결 방법 |
|:---|:---|:---|
| `[ERROR] --target must not be the same directory as --source repository.` | `--target`에 클론한 `obsidian-llm-wiki-os` 저장소 자체를 지정함. | 소스 저장소를 볼트 바깥 폴더(예: `~/src/obsidian-llm-wiki-os`)에 두고 `--target`에 실제 볼트 경로를 전달하세요. |
| 빠른 탐색기·그래프에 `900.maintenance` 파일이 많이 보임 | `maintenance-filter` 플러그인이 설치되었으나 아직 활성화되지 않음. | **설정 → 커뮤니티 플러그인**에서 플러그인 새로고침 후 **Maintenance Filter**를 활성화하세요(`900.maintenance`, `941.raw` 기본 숨김). |
| 리패치 후 기존 서드파티 플러그인 동작이 어색함 | 기존 성능 플러그인과 시작 타이밍 또는 CSS가 겹침. | **설정 → 커뮤니티 플러그인**에서 `safe-startup-mediator` 등 해당 플러그인만 끄면 됩니다(기존 플러그인의 `data.json`은 무손상). 완전 복구가 필요하면 `--rollback <snapshot_id>`를 실행하세요. |
| `500.Hub/home.md`가 대시보드 대신 일반 `site-hub` 코드 블록으로 보임 | `--with-hub`를 `--plugins none`과 함께 실행했거나 플러그인 새로고침 전임. | `--plugins vault-site-hub --apply`를 실행(또는 `packages/obsidian-plugins/vault-site-hub/` 복사)한 뒤 옵시디언에서 **Vault Site Hub**를 활성화하세요. |
| 부트스트랩 후 `tcheck` / `vaultcli` 명령을 찾을 수 없음 | 터미널 셸 `PATH`가 아직 갱신되지 않음. | 새 터미널을 열거나(Windows: `%LOCALAPPDATA%\VaultCli\bin`), macOS/Linux의 `~/.zshrc`·`~/.bashrc`에 `export PATH="$HOME/.local/bin:$PATH"`를 추가하세요. |
| Rust 바이너리를 즉시 우회하고 순수 Python으로 실행하고 싶음 | 네이티브 바이너리 디버깅 또는 일시적 호환성 확인 필요. | 환경변수 `VAULT_NO_RUST=1` (PowerShell: `$env:VAULT_NO_RUST="1"`)을 설정하면 1초 만에 순수 Python 경로로 폴백합니다. |

---

## 8. 다음 단계

- **초보자 안전 중앙집중화 & 이중 가드 (`v3.2.0` 신규)**: **[`09. 안전 중앙집중화 · 초보자 이중 가드 · 다중 기여자 협업 가이드`](09-safe-centralization-and-beginner-guard-guide.ko.md)**에서 `--tier starter`, `shadow_centralize.py` 복사 우선 마이그레이션, Plan A/B, Rail 13 이중 가드, 무료 API vs 로컬 LLM 선택법을 확인하세요.
- **`v3.2.0` 구조 개편 & `gscan` 보안 게이트**: **[`08. v3.2.0 아키텍처 & 보안 게이트 가이드`](08-v3-architecture-and-security-gate-guide.ko.md)**에서 2계층 `VAULT.md` 헌법, `v2.0.x → v3.2.0` 폴더 분류 체계, 아틀라스 게이트, `gscan` 5-Layer Git 보안 게이트(Engine A 포함), Turbo Hybrid 검색 및 Vault Mission Control v6.0 블루프린트를 확인하세요.
- **0-AI RAG v3 · 18종 플러그인 · 13종 CSS · 9중 보안 게이트 (`v3.3.x`)**: **[`10. v3.3 아키텍처 가이드`](10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md)**로 이동해 최신 무-VRAM 스택과 보안 게이트를 확인하세요.
- **11종 동봉 플러그인 상세 보기**: [`packages/obsidian-plugins/README.md`](../packages/obsidian-plugins/README.md) · [`packages/homepage-hub/README.md`](../packages/homepage-hub/README.md)
- **PMEST v2 파일 명명법 선택 도입**: [`04. PMEST v2 명명법 & 부트스트랩 가이드`](04-pmest-v2-naming-and-bootstrap-guide.md) (`hybrid_inplace` 모드에서는 완전 선택 사항)
