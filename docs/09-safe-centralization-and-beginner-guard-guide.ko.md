# 09. 안전 중앙집중화 · 초보자 이중 가드(Dual Guard) · 다중 기여자 협업 가이드 (`v3.2.0`)

> **언어 / Language**: **한국어 (`09-safe-centralization-and-beginner-guard-guide.ko.md`, 현재)** · **[English (`09-safe-centralization-and-beginner-guard-guide.md`)](09-safe-centralization-and-beginner-guard-guide.md)**
>
> 본 문서는 **컴퓨터·코딩이 처음인 비개발자**, **여러 기기(메인 PC · NAS · 클라우드)에 흩어진 자동화·문서를 안전하게 정리하려는 사용자**, 그리고 **여러 명의 전문가·AI 도구가 한 시스템을 함께 관리하는 팀**이 기존 업무를 단 1분도 중단하지 않고 **Obsidian LLM-Wiki OS `v3.2.0`**을 도입·운영하는 실전 안전 가이드입니다.

---

## 1. 3분 만에 이해하는 쉬운 폴더 지도 & 핵심 용어 사전

처음 볼트를 열었을 때 영어 폴더명과 기술 용어가 낯설 수 있습니다. 아래 표만 이해하면 전체 시스템의 90%가 한눈에 들어옵니다.

### 1.1. 폴더 역할 한눈에 보기 (일상 비유)

| 폴더 경로 | 일상 비유 (쉬운 이름) | 여기에 두는 것 | 초보자가 건드려도 되나요? |
|:---|:---|:---|:---|
| **`000.Inbox/`** | **현관 바구니 (임시 수집함)** | 방금 적은 메모, 웹 스크랩, 아직 정리 안 한 글 | 예 — 자유롭게 넣고 나중에 분류합니다. |
| **`100.Atlas/`** | **개인 백과사전 (지식 도서관)** | 두고두고 다시 볼 검증된 지식·학습·실무 노하우 | 예 — 새 지식 노트를 정리합니다. |
| **`200.Docket/`** | **내 책상 (진행 중 작업 & 일정)** | 지금 하는 업무 자료(`221.Mats`)·초안(`222.Drafts`)·완료본(`223.Deliverables`)·루틴·일정 | 예 — 매일 가장 많이 쓰는 작업 공간입니다. |
| **`300.Field/`** | **장기 프로젝트 & 취미 서랍** | 오래 키우는 프로젝트, 글쓰기, 취미·관심사 기록 | 예 — 자유롭게 가꿉니다. |
| **`400.Archive/`** | **원본 보관 창고 & 외부 제출함** | 건드리면 안 되는 원본 자료(`410.Library`), 제출 완료본(`470.Finals`), 외부 공개함(`480.Publish`) | 주의 — 원본은 **복사(Copy-Only)**해서 씁니다. |
| **`500.Hub/`** | **우리 집 대시보드 (홈 화면)** | 옵시디언을 열면 바로 보이는 요약 화면 (`home.md`, `today.md` 등) | 예 — 화면을 클릭해 이동합니다. |
| **`900.maintenance/`** | **기계실 (엔진 · 자동화 · AI 기억)** | 자동화 코드(`910.codey`), AI 설명서·규칙(`920.prompt`), AI 작업 기록(`930.agent`), 위키 원본(`940.llm-wiki`) | **주의 (`protected_zones`)** — 실험은 `911.test/` 안에서만 합니다. |

> **팁 (`display_aliases`)**: `912-008.json/vault-profile.json`의 `display_aliases` 항목에 내가 이해하기 쉬운 별칭(예: `"codey": "자동화-엔진"`, `"vein": "실전-스크립트"`)을 적어 두면 AI가 설명할 때 기술 용어 대신 쉬운 이름을 함께 안내합니다.

### 1.2. 자주 나오는 용어 1줄 번역

| 용어 | 1줄 쉬운 뜻 |
|:---|:---|
| **`.md` (마크다운)** | 메모장에서도 열리는 가벼운 텍스트 문서 형식. 옵시디언의 모든 노트가 `.md` 파일입니다. |
| **`codey` (`910.codey`)** | 볼트 안의 모든 자동화 프로그램과 테스트 공간이 들어 있는 기계실 폴더입니다. |
| **`vein` (`912.vein`)** | 테스트를 통과해 실제 업무에 투입된 "실전 코드 혈관" 폴더입니다. |
| **`911.test/` (샌드박스)** | 실전 코드를 망가뜨리지 않고 마음껏 복사·실험·테스트해 보는 안전한 연습장입니다. |
| **`skill` (`921.skill/`)** | AI에게 "이 도구가 어디 있고, 언제·어떻게 안전하게 쓰는지" 알려 주는 한글/영문 설명서 카드입니다. |
| **`hook` (`.agents/hooks.json`)** | AI가 파일 삭제·수정·명령 실행을 누르기 **직전**에 위험 여부를 자동 검사해 막아 주는 안전 차단기입니다. |
| **`outlink` / `file_id`** | 문서끼리 이어 주는 연결선(`[[링크]]`)과, 파일/폴더 이름을 바꿔도 끊어지지 않는 고유 주민번호(10자리 ID)입니다. |
| **`941.raw/`** | 표면 폴더를 깔끔하게 유지하기 위해 일반 마크다운 원본을 모아 두는 내부 저장소입니다 (`hybrid_inplace` 모드에서는 기존 폴더를 그대로 둡니다). |

---

## 2. 단계별 도입: 처음에는 `--tier starter`로 가볍게 시작하기

처음부터 4언어 커널·로컬 GPU AI·플러그인 11종을 한꺼번에 켤 필요는 없습니다. `v3.2.0`은 **`--tier starter | standard | full`** 3단계 도입 모드를 지원합니다:

| 도입 단계 (`--tier`) | 설치 범위 | 추천 대상 |
|:---|:---|:---|
| **`starter`** *(초보자·단일 기기 권장)* | 필수 커널·안전 가드(`blunder-guard` + `gscan` + `shadow_centralize`), 네이티브 훅 자동 활성화, `vault-profile.json`, 최소 안전 플러그인(`minimal`), 입문 스킬 카드 3종 (기존 PARA 폴더 보존 · Rust/Go 미설치) | 컴퓨터·CLI가 처음이거나, 기존 볼트를 **가장 안전하게** 정리부터 시작하고 싶은 사용자 |
| **`standard`** *(기본값)* | `starter` + `500.Hub/` 대시보드 + 리패치/업그레이드 풀 하네스 + 개인 RSI 오프라인 지원 | 일상 지식 관리 + AI CLI(Claude/Gemini/Codex/Cursor 등)를 함께 쓰는 사용자 |
| **`full`** | `standard` + 21종 전체 플러그인 + 13종 CSS 스니펫 + 네이티브 훅 + 0-AI RAG v3 / `$0` 무료 API 캐스케이드 / Rust·Go 가속 | 파워 유저·엔지니어·멀티 CLI 상시 자동화 환경 |

```powershell
# 초보자 권장 첫 실행: 드라이런으로 먼저 확인(변경 0건) 후 --apply 적용
python -B -X utf8 scripts/repatch_existing_vault.py `
  --target "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --mode repatch `
  --tier starter `
  --device-id "main-pc" `
  --with-hooks `
  --dry-run
```

---

## 3. 기기별 중앙집중화 & 다중 기여자 구역 분리 (Zone A / B / C)

여러 대의 장비(메인 PC, NAS, 클라우드)와 여러 명의 작업자(설치 담당자 A·B·C 또는 여러 AI 에이전트)가 섞여 있을 때 가장 흔한 실패는 **"모든 기기를 한 번에 합치려다 설정이 꼬이거나, 서로 상대방이 만든 자동화를 덮어써 버리는 것"**입니다.

`v3.2.0`은 다음 3가지 원칙으로 이 문제를 원천 차단합니다:

```mermaid
flowchart TD
    subgraph DEV1["기기 1: main-pc (우선 가동 장치)"]
        P1["공유 vault-profile.json<br/>(도메인 · 구역 · 안전 정책)"]
        L1["기기 전용 vault-profile.local.json<br/>(Git/Syncthing 동기화 제외)"]
        S1["921.skill/ (공유 스킬·규칙 정본)"]
    end

    subgraph DEV2["기기 2: nas / secondary-pc"]
        P2["공유 vault-profile.json"]
        L2["기기 전용 vault-profile.local.json<br/>(로컬 경로·포트 독립 유지)"]
        S2["921.skill/ (동기화 수신)"]
    end

    subgraph ZONES["다중 기여자 구역 분리 (zones)"]
        ZA["Zone A: 백업 · 인프라 담당"]
        ZB["Zone B: 자동화 · 문서 파이프라인 담당"]
        ZC["Zone C: UI · 지식 위키 담당"]
        ZP["Protected Zones (잠금 구역)<br/>912.vein · 921-800.ruskill · .agents/hooks.json"]
    end

    S1 <-->|"마크다운 · 스킬만 동기화"| S2
    DEV1 --> ZONES
```

1. **기기별 우선 중앙집중화 (Per-Device First)**: 메인 PC, NAS, 클라우드를 한 번에 합치지 말고 **가장 중요한 기기(예: `main-pc`) 1대 안에서 먼저 한 폴더로 모으고 정상 동작을 검증**한 뒤 다음 기기로 확장합니다.
2. **공유 프로필 vs 기기 전용 로컬 프로필 분리**:
   - `912-008.json/vault-profile.json`: 폴더 역할, 구역(Zone) 규칙, 안전 정책을 담는 **공유 가능** 설정.
   - `912-008.json/vault-profile.local.json`: 이 PC만의 드라이브 경로·`device_id`·로컬 포트를 담는 **기기 전용** 파일 (`.gitignore` 및 권장 `.stignore`에 자동 제외되어 다른 PC 설정을 절대 덮어쓰지 않음).
   - **동기화 경계 (`device.sync_boundary`)**: `921.skill/`(스킬·규칙)과 지식 노트만 기기 간 동기화하고, 로컬 캐시·로그·`911.test/shadow-staging/`·`vault-profile.local.json`은 동기화에서 제외합니다.
3. **다중 기여자 구역(Zone A / B / C) 사전 합의**:
   - 여러 작업자나 AI에게 맡길 때는 **"나중에 통합할 예정이므로 담당 구역(Zone) 안에서만 작업하고, 다른 구역이나 `protected_zones`는 건드리지 않는다"**는 경계를 `vault-profile.json`의 `zones` 섹션에 명시합니다:

```json
"zones": {
  "active_zone": "",
  "contributor_zones": {
    "zone_a": ["200.Docket/220.Work/222.Drafts/zone-a", "900.maintenance/910.codey/911.test/zone-a"],
    "zone_b": ["200.Docket/220.Work/222.Drafts/zone-b", "900.maintenance/910.codey/911.test/zone-b"],
    "zone_c": ["200.Docket/220.Work/222.Drafts/zone-c", "900.maintenance/910.codey/911.test/zone-c"]
  },
  "protected_zones": [
    "900.maintenance/910.codey/912.vein/",
    "900.maintenance/910.codey/913.shell/",
    "900.maintenance/910.codey/915.code-harness/",
    "900.maintenance/920.prompt/921.skill/921-800.ruskill/",
    ".agents/hooks.json"
  ]
}
```

- 특정 작업자(또는 AI 세션)가 `zone_a` 작업을 시작할 때 환경변수 `VAULT_ACTIVE_ZONE=zone_a`(또는 `vault-profile.json`의 `zones.active_zone`)를 설정하면, **Rail 13 훅이 다른 기여자 구역(`zone_b`, `zone_c`)에 대한 쓰기를 자동으로 차단**합니다.

---

## 4. 복사 우선(Copy-First) 그림자 중앙집중화 (`scripts/shadow_centralize.py`)

흩어진 기존 폴더·스크립트·자동화를 중앙 폴더로 옮길 때 **"잘라내기(Move)"를 바로 실행하면 기존 스케줄러·경로·백업이 한순간에 멈춥니다.**
`v3.2.0`은 원본을 단 1바이트도 건드리지 않는 **5단계 복사 우선(Copy-First) 그림자 중앙집중화** 도구 [`scripts/shadow_centralize.py`](../scripts/shadow_centralize.py)를 제공합니다.

```mermaid
flowchart LR
    S1["1단계: discover<br/>(읽기 전용 스캔)<br/>하드코딩 경로 · 시크릿 · 위험 예약작업 탐지"]
    S2["2단계: stage --apply<br/>(복사 전용 스테이징)<br/>911.test/shadow-staging/&lt;device&gt;/&lt;zone&gt;/<br/>+ 원본 SHA-256 불변 증명 + 스킬 카드 초안"]
    S3["3단계: 격리 수정 &amp; 시험<br/>(원본 시스템 무중단)<br/>하드코딩 경로 교체 · 테스트 반복"]
    S4["4단계: verify-cutover<br/>(전환 합격 게이트)<br/>경로 0건 · 시크릿 0건 · 충돌 0건 · 백업 검증"]
    S5["5단계: 백업 후 안전 전환<br/>원본 아카이브 백업 확인 뒤<br/>구 폴더 폐기"]

    S1 --> S2 --> S3 --> S4 --> S5
    S4 -.->|"미통과 (exit 1)"| S3
```

### 실전 5단계 명령어 (Windows / macOS / Linux 공용)

```powershell
# 1단계) 흩어진 기존 폴더 읽기 전용 점검 (디스크 변경 0건, --roots 또는 --source 모두 지원)
python -B -X utf8 scripts/shadow_centralize.py discover `
  --roots "C:\Users\<USER>\Documents\legacy-scripts" `
  --json

# 2단계) 복사 전용(Copy-Only) 스테이징 미리보기 -> 적용 (--zone 또는 --name 모두 지원)
python -B -X utf8 scripts/shadow_centralize.py stage `
  --source "C:\Users\<USER>\Documents\legacy-scripts" `
  --vault "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --device "main-pc" `
  --zone "legacy-scripts" `
  --dry-run

python -B -X utf8 scripts/shadow_centralize.py stage `
  --source "C:\Users\<USER>\Documents\legacy-scripts" `
  --vault "C:\Users\<USER>\Documents\<YOUR_VAULT>" `
  --device "main-pc" `
  --zone "legacy-scripts" `
  --apply
```

`stage --apply`가 자동으로 보장하는 4가지 안전장치:
- **원본 무변경 SHA-256 증명**: 복사 직전·직후 원본 해시를 대조해 원본이 1바이트도 바뀌지 않았음을 `shadow-manifest.json`에 기록합니다.
- **시크릿 파일 자동 제외**: `.env`, `.env.*`, `*.pem`, `*.key`, `credentials.json`, `id_rsa` 같은 비밀 파일은 스테이징으로 복사하지 않고 `excluded_secret_files`에 경고 기록합니다.
- **심볼릭 링크·정션 루프 차단**: 외부 경로로 빠져나가는 심볼릭 링크·정션은 건너뛰어 무한 루프나 의도치 않은 외부 파일 복사를 막습니다.
- **스킬 카드 자동 초안 생성**: `900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.zone.<device>.<zone>.md` 초안을 자동 생성해 "코드를 만들었는데 아무도 사용법을 모르는 상태"를 방지합니다.

```powershell
# 3단계) 911.test/shadow-staging/main-pc/legacy-scripts/files/ 안에서 하드코딩 경로를 고치고 테스트합니다.
#        (이 동안 원본 legacy-scripts 폴더는 그대로 정상 작동합니다.)

# 4단계) 전환(Cutover) 합격 판정 + 백업 아카이브 실재 검증 (--staging 또는 --vault + --zone 모두 지원)
python -B -X utf8 scripts/shadow_centralize.py verify-cutover `
  --staging "C:\Users\<USER>\Documents\<YOUR_VAULT>\900.maintenance\910.codey\911.test\shadow-staging\main-pc\legacy-scripts" `
  --require-backup "C:\Users\<USER>\Backups\legacy-scripts-20261220.zip"
```

`verify-cutover`가 **하드코딩 경로 `0건`, 인라인 시크릿 `0건`, 충돌 AI 설정/동기화 충돌(`sync-conflict`) `0건`, 심볼릭 링크 `0건`, 원본 드리프트 확인, 스테이징·원본 바깥의 0바이트 아닌 백업 파일 존재**를 모두 확인하고 `exit 0`을 돌려줄 때만 5단계(원본 백업 완료 후 구 폴더 은퇴)를 진행합니다.

---

## 5. 운영 전략 선택: Plan A (보수적 유지·전문가 위임) vs Plan B (격리 샌드박스 학습)

초보자가 AI에게 "이거 한 번에 정리해 줘"라고 지시했다가 잘 돌아가던 기존 시스템까지 망가지는 일을 막기 위해, 모든 작업은 **Plan A**와 **Plan B** 중 하나를 의식적으로 고릅니다:

| 구분 | **Plan A — 보수적 운영 & 전문가 위임** | **Plan B — 안전한 샌드박스 학습 (`911.test/`)** |
|:---|:---|:---|
| **핵심 원칙** | 잘 돌아가는 기존 시스템은 **크게 건드리지 않는다**. 도구 위치와 역할만 이해하고, 실제 시스템 변경·복구·통합은 담당 전문가(또는 검증된 체크리스트)에게 맡긴다. | 취미·호기심·학습용 작은 자동화는 **`900.maintenance/910.codey/911.test/` 안에서 새로 만들어** 자유롭게 시행착오(Try-Error)하며 AI 도구 사용법을 익힌다. |
| **적합한 작업** | 백업·동기화·예약 작업·NAS 연동·운영 중인 업무 자동화 수정 | 간단한 문서 요약 스크립트, 취미 데이터 정리, AI 프롬프트 연습, UI 스타일 실험 |
| **안전 경계** | `protected_zones` 잠금 + 변경 전 스냅샷 + 복사 우선(`shadow_centralize`) | `911.test/` 바깥의 실전 폴더·원본 파일에는 쓰기 금지 |
| **실패 시 피해** | 사전 스냅샷(`--rollback`)으로 즉시 원복 | 연습장 폴더만 지우면 끝 — **실전 시스템 피해 `0%`** |

---

## 6. 이중 가드(Dual Guard: 코드 + 규칙) & 5-Layer Git 시크릿 게이트 (`Engine A`)

"규칙 문서에 적혀 있으니까 AI가 안 건드리겠지"만 믿어서는 안 됩니다. 대화가 길어지면 AI도 규칙을 잊을 수 있습니다. 반대로 "코드가 말없이 막기만 하면" 초보자는 왜 막혔는지 몰라 답답해집니다.

`v3.2.0`은 **코드 차단(물리 강제) + 규칙 설명(인지 교정)**을 결합한 **이중 가드(Dual Guard)**를 기본 탑재합니다:

1. **1중 물리 방어 — `blunder-guard.py` Rail 13 (`PreToolUse` 훅)**:
   - Claude Code, Gemini CLI, Antigravity, Cursor, Codex, OpenCode의 파일 편집(`Write`/`Edit`/`MultiEdit`/`StrReplace`) 및 셸 명령(`Bash`/`Shell`/`run_command`)을 실행 **직전**에 가로챕니다.
   - 아래 4가지를 물리 차단(`exit 2`)하고 **한글+영문으로 차단 이유와 Plan A / Plan B 대안**을 즉시 안내합니다:
     1. `vault-profile.json`의 **`protected_zones`** 직접 수정·삭제 시도 (`VAULT_ALLOW_PROTECTED_EDIT=1` 운영자 명시 승인 없이 금지; AI가 `vault-profile.json`에서 보호 모드를 스스로 끄는 시도도 차단)
     2. **`contributor_zones` 교차 침범** (`VAULT_ACTIVE_ZONE` 또는 `active_zone`으로 배정된 구역 외 다른 기여자 구역 쓰기 차단)
     3. **고위험 파괴 명령**: 재귀 삭제(`rm -rf`, `Remove-Item -Recurse`, `rd /s`), 예약 작업 삭제/변경(`schtasks /delete`, `schtasks /change`), 미러 덮어쓰기·이동(`robocopy /MIR`, `robocopy /MOVE`, `rsync --delete`, `rclone sync`)
     4. **평문 시크릿·API 키 기록**: 파일 본문(`MultiEdit` 포함)이나 셸 명령에 API 키·토큰·개인키를 평문으로 넣으려는 시도 차단 (감사 로그 JSONL에도 시크릿 문자열은 자동 마스킹 기록)
2. **2중 규칙 방어 — `VAULT.md` `CONSERVATIVE-GUARD-01` & `921-800.ruskill/,.ruskill.beginner-safe-dual-guard.md`**:
   - AI 에이전트가 시작할 때부터 **"모호하거나 위험한 프롬프트가 들어오면 실행하지 말고 멈춘 뒤 Plan A / Plan B 중 안전한 경로를 먼저 제안하라"**는 행동 원칙을 상시 로드합니다.
3. **3중 Git 커밋·푸시 방어 — `git_secret_guard_pkg.py` (Engine A · 24종 탐지기) + `gscan`**:
   - `v3.2.0`은 공개 저장소(`pre-push`)뿐 아니라 **개인 볼트(`pre-commit`)에서도** 24종 시크릿 패턴 + `.env`/`.pem`/`.key`/`vault-profile.local.json` 금지 파일명 검사를 fail-closed로 강제합니다 (개인 볼트 안의 일반 메모·로컬 경로는 막지 않으면서, 오직 실제 API 키·토큰·비밀 파일만 `packages/ai-stack/templates/gitleaks.vault-secrets-only.toml`과 함께 차단).
   - 이미 추적 중인 파일 전체를 감사하려면 아래 명령 1줄로 점검할 수 있습니다:

```powershell
python -B -X utf8 900.maintenance/910.codey/912.vein/912-001.py/,.py.git.pre-push-guard.py audit-tracked .
```

---

## 7. 필수 코드-스킬 짝짓기(`R-CODE-SKILL-PAIR-01`) & 3~5회 비판적 루프(Critical Loop)

1. **코드 1개 = 설명 스킬 카드 1개 (`R-CODE-SKILL-PAIR-01`)**:
   - 자동화 스크립트를 `912.vein/`에 올릴 때마다 반드시 `921.skill/921-000.cskill/`에 짝이 되는 사용 설명서 카드를 함께 남깁니다.
   - 이렇게 하면 3개월 뒤 사용자나 새로운 AI 방(세션)이 열려도 "이게 무슨 코드인지" 추측하지 않고 스킬 카드 1장만 읽어 즉시 안전하게 재사용할 수 있습니다.
   - 기본 제공 입문 스킬 카드 3종:
     - [`900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.shadow-centralize.md`](../900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.shadow-centralize.md)
     - [`900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.safe-centralization-and-critical-loop.md`](../900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.safe-centralization-and-critical-loop.md)
     - [`900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.beginner-safe-dual-guard.md`](../900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.beginner-safe-dual-guard.md)
2. **복잡한 시스템 변경은 3~5회 비판적 루프(Critical Loop)로 고도화**:
   - 한 번 만들고 끝내지 않고 **설계 → 독립 비평가(Critic) 결함 지적 → 수정 → 실제 테스트 검증** 사이클을 최소 3회(복잡한 보안·마이그레이션은 5회) 반복하면 초안 단계의 숨은 버그와 예외 케이스가 대부분 제거됩니다.

---

## 8. 무-VRAM 무료 클라우드 API vs 선택형 게이트웨이 가이드 (`vault-profile.json` `llm.mode` — `v3.4.0`)

AI 기능을 쓰기 위해 비싼 GPU PC가 전혀 필요하지 않습니다. `v3.4.0`부터 **0-AI 아웃링크 RAG v3 + `$0` 무료 API 캐스케이드**가 전 티어 기본값입니다 (로컬 Ollama/LanceDB는 기본 스택에서 퇴역):

| `llm.mode` | 하드웨어 조건 | 장단점 | 추천 상황 |
|:---|:---|:---|:---|
| **`free_api`** *(기본값, `v3.4.0`)* | **GPU 불필요 (0GB VRAM)** (일반 노트북 · 8GB RAM) | 하드웨어 투자 `0원`, 로컬 `<50ms` 0-AI RAG v3 검색 + Groq ZDR(`fast`/`balanced`/`deep`) → Cerebras → OpenRouter `:free` → Gemini 자동 페일오버. 단, 비밀키·자격증명은 외부 전송 금지. | 전 사용자 기본 권장 — 연구·학습·코딩·일상 지식 관리 |
| **`custom_openai`** *(선택 opt-in)* | 사용자 자체 게이트웨이/서버 사양 | `CUSTOM_OPENAI_BASE_URL`을 설정해 사내 프라이빗 게이트웨이나 자가 호스팅 OpenAI 호환 서버로 라우팅. | 완전 폐쇄망·사내 전용 게이트웨이가 필요한 환경 |

---

## 9. 관련 문서 바로가기

- **기존 볼트 무손실 리패치 & `.stignore` 가이드**: [`06. 기존 옵시디언 볼트 마이그레이션 및 무파괴 리패치 가이드`](06-existing-vault-migration-and-repatch-guide.ko.md)
- **v3 아키텍처 & `gscan` 5-Layer 보안 게이트**: [`08. v3 아키텍처 & 보안 게이트 가이드`](08-v3-architecture-and-security-gate-guide.ko.md)
- **0-AI RAG v3 · CSS · 9중 보안 (`v3.3.x`)**: [`10. v3.3 0-AI RAG · CSS · 플러그인 · 9중 보안 가이드`](10-v33-zero-ai-rag-css-plugins-and-9layer-security-guide.ko.md)
- **무-VRAM 무료 API · 21종 플러그인 · YAML/PMEST 게이트 (`v3.4.0`)**: [`11. v3.4 무료 API·21종 플러그인·YAML/PMEST 가이드`](11-v34-free-api-architecture-21plugins-and-yaml-gates.ko.md)
- **스크립트 실행 치트시트**: [`scripts/README.md`](../scripts/README.md)
