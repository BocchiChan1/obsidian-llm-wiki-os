#!/usr/bin/env python3
"""
Auto-mined bilingual concept thesaurus, Korean particle/ending stemmer, and phrase-trigger expander.
# NEW_TOOL_JUSTIFIED: Package submodule closing semantic/paraphrase recall gaps in 0-AI outlink RAG registry without embeddings.
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict

from .schema import (
    CONCEPTS_JSON_PATH,
    JSON_DIR_REL,
    SYNONYM_MAP,
    VAULT_ROOT,
    Entry,
    win_long_path,
)

# Curated bilingual conceptual bridges for natural Korean/English paraphrased queries (0-AI semantic layer)
CURATED_CONCEPTS: dict[str, tuple[str, ...]] = {
    # Astronomy / Space / Physics / Science
    "우주": ("astronomy", "space", "cosmos", "astrophysics", "dyson", "megastructure", "천문학", "행성"),
    "태양": ("solar", "sun", "star", "dyson", "dyson-swarm", "fusion", "항성", "다이슨"),
    "항성": ("star", "stellar", "dyson", "dyson-swarm", "solar", "astronomy", "천문학"),
    "에너지": ("energy", "power", "solar", "dyson", "dyson-swarm", "fusion", "열역학", "전력"),
    "다이슨": ("dyson", "dyson-swarm", "megastructure", "solar", "kardashev", "천문학"),
    "천문학": ("astronomy", "astrophysics", "space", "dyson", "cosmos", "exoplanet"),
    "양자": ("quantum", "physics", "entanglement", "computing", "물리"),
    "물리": ("physics", "mechanics", "thermodynamics", "quantum", "electromagnetism"),
    "수학": ("math", "mathematics", "calculus", "linear-algebra", "probability", "statistics"),
    "통계": ("statistics", "probability", "distribution", "regression", "analytics"),
    "알고리즘": ("algorithm", "data-structure", "complexity", "graph", "optimization"),
    "생물": ("biology", "neuroscience", "genetics", "evolution", "cell"),
    "뇌과학": ("neuroscience", "brain", "dopamine", "prefrontal", "synapse", "neuroplasticity"),
    # Psychology / Dopamine / Focus / Habit / Learning
    "도파민": ("dopamine", "reward", "addiction", "motivation", "focus", "attention", "detox", "habit", "집중"),
    "집중": ("focus", "attention", "concentration", "adhd", "dopamine", "flow", "pomodoro", "몰입"),
    "집중력": ("focus", "attention", "concentration", "dopamine", "flow", "working-memory"),
    "보상": ("reward", "dopamine", "reinforcement", "habit", "motivation", "gamification"),
    "중독": ("addiction", "dopamine", "compulsion", "detox", "habit", "craving"),
    "습관": ("habit", "routine", "cue", "reward", "dopamine", "behavior", "루틴"),
    "몰입": ("flow", "focus", "deep-work", "attention", "concentration"),
    "심리": ("psychology", "cognitive", "cbt", "emotion", "metacognition", "behavior"),
    "메타인지": ("metacognition", "learning", "self-monitoring", "study", "cognition", "reflection"),
    "기억": ("memory", "spaced-repetition", "anki", "mnemonic", "palace", "recall", "activation", "복습"),
    "암기": ("memory", "mnemonic", "spaced-repetition", "anki", "palace", "recall", "기억"),
    "복습": ("spaced-repetition", "review", "anki", "memory", "fsrs", "retention", "기억"),
    "망각": ("forgetting", "ebbinghaus", "spaced-repetition", "memory", "retention", "anki"),
    "학습": ("learning", "study", "metacognition", "tstudy", "notebooklm", "spaced-repetition", "anki"),
    "공부": ("study", "learning", "university", "exam", "tstudy", "anki", "notebooklm"),
    # Vocal / Music / Audio / Culture
    "밴드": ("band", "rock", "jpop", "guitar", "music", "king-gnu", "hige-dandism"),
    "화성": ("harmony", "chord", "progression", "music-theory", "scale"),
    "코드": ("code", "chord", "python", "vein", "harness"),
    # AI / LLM / Free API / Harness / RAG / Obsidian
    "무료api": ("free-us-ai", "freeai", "groq", "free-ai-harness", "openrouter", "gemini"),
    "무료모델": ("free-us-ai", "groq", "tcloud", "free-ai-harness"),
    "그록": ("groq", "free-us-ai", "s0", "zdr", "gpt-oss", "qwen3.8-27b"),
    "프롬프트": ("prompt", "system-prompt", "ideation", "danbooru", "baking"),
    "옵시디언": ("obsidian", "plugin", "vault", "bases", "canvas", "graph", "mobile", "wikilink"),
    "위키": ("wiki", "llm-wiki", "rag", "registry", "outlink"),
    "정리": ("cleanup", "organize", "refactor", "storage", "tstorage", "rename", "dedup"),
    "중복": ("duplicate", "dupes", "dedup", "similar", "merge", "cleanup"),
    "유사": ("similar", "similarity", "related", "outlink", "cluster"),
    "자동화": ("automation", "scheduler", "wfskill", "pipeline", "hook", "daemon", "task"),
    "스케줄러": ("scheduler", "schtasks", "routine", "cron", "baking", "task"),
    "예약작업": ("scheduler", "schtasks", "task", "windows", "cron"),
    "알림": ("notify", "notification", "toast", "discord", "alarm", "schedule"),
    "보안": ("security", "policy", "pii", "zdr", "guardian", "s0", "trust", "vetting"),
    "오픈소스": ("oss", "opensource", "vetting", "github", "supply-chain", "license"),
    "화풍": ("artist", "style", "danbooru", "wai", "lora", "illustrious", "image", "ai-illustration-mastery"),
    "그림": ("ai-illustration-mastery", "utrimgai01", "preflight", "illustration", "image", "wai", "comfyui", "lora", "illustrious", "tcloud"),
    "일러스트": ("ai-illustration-mastery", "utrimgai01", "preflight", "illustration", "image", "wai", "comfyui", "lora", "illustrious", "tcloud"),
    "이미지생성": ("ai-illustration-mastery", "utrimgai01", "preflight", "illustration", "image", "comfyui", "wai", "tcloud", "lora", "illustrious"),
    "그림생성": ("ai-illustration-mastery", "utrimgai01", "preflight", "illustration", "image", "comfyui", "wai", "tcloud", "lora", "illustrious"),
    "일러스트생성": ("ai-illustration-mastery", "utrimgai01", "preflight", "illustration", "image", "comfyui", "wai", "tcloud", "lora", "illustrious"),
    "프리플라이트": ("preflight", "agy-preflight-01", "preflight-gate", "ai-illustration-mastery", "utrimgai01", "checklist", "gate"),
    "preflight": ("agy-preflight-01", "ai-illustration-mastery", "utrimgai01", "preflight-gate", "프리플라이트"),
    "로라": ("lora", "wai", "comfyui", "character-lora", "image", "checkpoint", "ai-illustration-mastery"),
    "만화": ("anime", "manga", "illustration", "video", "2d", "wan"),
    "오류": ("error", "bug", "blunder", "fix", "troubleshoot", "mistake", "doctor"),
    "에러": ("error", "bug", "blunder", "fix", "troubleshoot", "mistake", "doctor"),
    "실수": ("mistake", "blunder", "blunder-guard", "antigravity-blunders", "rail"),
    "고장": ("broken", "fix", "repair", "doctor", "audit", "recovery"),
    "복구": ("recovery", "restore", "backup", "kopia", "heal", "fix"),
    "느림": ("slow", "lag", "performance", "latency", "optimize", "0-ai", "go", "rust"),
    "속도": ("speed", "fast", "performance", "latency", "benchmark", "go", "rust"),
    "최적화": ("optimize", "optimization", "performance", "tuning", "cache", "tier"),
    "메모리": ("memory", "ram", "vram", "commit", "leak", "gc", "spaced-repetition"),
    "디스크": ("disk", "storage", "tstorage", "tdisk", "cleanup", "tier"),
    "클라우드스토리지": ("gdrive", "storage", "tstorage", "tier", "cold-cache"),
    "싱크띵": ("syncthing", "tsync", "sync", "mobile", "stignore", "doctor"),
    "코피아": ("kopia", "backup", "snapshot", "tsync", "restore"),
    # University / Career / Work
    "시험": ("exam", "midterm", "final", "university", "tstudy", "anki", "course"),
    "과제": ("assignment", "deliverable", "university", "lms", "tstudy", "rubric", "report"),
    "강의": ("lecture", "course", "university", "tstudy", "notebooklm", "note"),
    "교수": ("professor", "advisor", "counseling", "university", "email"),
    "상담": ("counseling", "advisor", "professor", "university"),
    "학사": ("academic", "university", "works", "notice", "schedule"),
    "시간표": ("schedule", "timetable", "everytime", "university", "routine"),
    "취업": ("career", "portfolio", "resume", "interview"),
    "주식": ("stock", "investing", "finance", "market", "virtual-practice"),
    "게임": ("game", "unity", "stellar-blade", "lane-governor", "mod"),
    "웹챗": ("webchat", "digest", "crawl", "cross-merge", "enrich"),
    "북마크": ("bookmark", "browser", "chrome", "obsidian-sync"),
    "스크린샷": ("screenshot", "bg-screenshot", "printwindow", "agent-desktop", "ghost", "ruskcst019"),
    "고스트": ("ghost", "agent-desktop", "bg-screenshot", "printwindow", "27129", "4-shield", "ruskcst019"),
    "마우스": ("ghost", "agent-desktop", "postmessage", "bg-screenshot", "4-shield", "ruskcst019"),
    "백그라운드": ("bg-screenshot", "printwindow", "ghost", "agent-desktop", "daemon", "27129", "ruskcst019"),
    "포커스": ("focus", "ghost", "agent-desktop", "printwindow", "bg-screenshot", "4-shield", "ruskcst019"),
    "브라우저오에스": ("browseros", "browseros-neo", "9210", "cdp-lock", "mcp", "ruskcst019"),
    "악성코드": ("tsec", "binary_vetter", "yara", "capa", "floss", "sigcheck", "ruskcst020"),
    "바이너리": ("tsec", "binary_vetter", "yara", "osv-scanner", "ruskcst020"),
    "시크릿": ("gscan", "pre-push-guard", "gitleaks", "trufflehog", "pii", "ruskcst020"),
    "업데이터": ("update-engine", "tupdate", "utrharden01", "soak", "official-update"),
    "연결망": ("code-fix-mesh", "tgovern", "utrharden01", "jsncfmesh1", "meta-analyze"),
    "메타분석": ("code-fix-mesh", "meta-analyze", "tgovern", "utrharden01", "jsncfmesh1"),
    "볼트허브": ("vault-hub", "vhub", "17940", "watcher", "daemon"),
    "갓즈아이뷰": ("gods-eye-view", "gev", "osint", "cesium", "4173"),
    "노래방": ("vocal", "coaching-analysis", "lombard", "karaoke", "312"),
    "사레": ("vocal-choke-cut", "vocal", "coaching-analysis", "312"),
    "논문": ("research-mcp", "zotero", "bibtex", "paper", "tocr", "university"),
}

# Multi-token phrase triggers: if ALL trigger stems appear in query, inject boosted concepts
PHRASE_TRIGGERS: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (("우주", "태양"), ("dyson-swarm", "dyson", "megastructure", "solar", "astronomy")),
    (("태양", "에너지"), ("dyson-swarm", "dyson", "megastructure", "solar")),
    (("우주", "에너지"), ("dyson-swarm", "dyson", "megastructure", "kardashev")),
    (("별", "에너지"), ("dyson-swarm", "dyson", "megastructure", "kardashev")),
    (("도파민", "집중"), ("dopamine", "attention", "focus", "reward", "metacognition", "adhd")),
    (("집중", "안됨"), ("dopamine", "attention", "focus", "adhd", "metacognition")),
    (("파일", "이름"), ("naming", "pmest", "rename", "txskill", "ruskcst003")),
    (("규칙", "위반"), ("blunder-guard", "audit", "strict-validator", "ruskill", "tcheck")),
    (("무료", "api"), ("free-us-ai", "groq", "free-ai-harness")),
    (("무료", "gpu"), ("tcloud", "tgpu", "colab", "modal", "vserver", "cloud-gpu")),
    (("로컬", "llm"), ("free-us-ai", "groq", "llm-wiki")),
    (("기억", "복습"), ("spaced-repetition", "memory-activation", "anki", "fsrs")),
    (("용량", "부족"), ("tstorage", "tdisk", "tier", "cleanup")),
    (("이미지", "생성"), ("ai-illustration-mastery", "preflight", "illustration")),
    (("이미지", "프리플라이트"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "preflight-gate")),
    (("일러스트", "프리플라이트"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "preflight-gate")),
    (("그림", "프리플라이트"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "preflight-gate")),
    (("이미지", "규칙"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "utrskill")),
    (("그림", "규칙"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "utrskill")),
    (("일러스트", "규칙"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "utrskill")),
    (("ai", "이미지"), ("ai-illustration-mastery", "illustration", "comfyui", "wai", "tcloud")),
    (("image", "preflight"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "preflight-gate")),
    (("illustration", "preflight"), ("ai-illustration-mastery", "utrimgai01", "agy-preflight-01", "preflight", "preflight-gate")),
    (("고스트", "마우스"), ("agent-desktop", "bg-screenshot", "printwindow", "27129", "4-shield", "ruskcst019", "cskbgscr01")),
    (("백그라운드", "스크린샷"), ("bg-screenshot", "printwindow", "agent-desktop", "27129", "smoke-verifier", "ruskcst019")),
    (("고스트", "스크린샷"), ("bg-screenshot", "printwindow", "agent-desktop", "27129", "ruskcst019")),
    (("옵시디언", "플러그인"), ("utrobsplg1", "plugin-and-visual-engineering", "safe-startup-mediator", "27129", "ruskcst019")),
    (("바이너리", "검증"), ("tsec", "sec.supervisor", "binary_vetter", "yara", "ruskcst020")),
    (("공급망", "검증"), ("tsec", "oss-trust", "ruskcst020", "utrharden01")),
    (("유튜브", "인박스"), ("youtube", "inbox-router", "wfytinbox1", "browseros-neo")),
    (("업데이트", "엔진"), ("update.engine", "utrharden01", "official-update", "soak")),
    (("코드", "연결망"), ("code-fix-mesh", "tgovern", "utrharden01", "jsncfmesh1", "jsn1lnudg1")),
)

# Longest-first Korean particles & common verbal endings
_KO_SUFFIXES: tuple[str, ...] = (
    "에서는", "으로는", "에게는", "한테서", "에서도", "으로도", "부터는", "까지는",
    "이라면", "이라고", "이라는", "하면서", "하는데", "하려면", "모으는", "만드는",
    "고치는", "바꾸는", "안되는", "에서", "으로", "에게", "한테", "까지", "부터",
    "처럼", "보다", "하고", "이나", "라도", "이랑", "하며", "해서", "되면", "하는",
    "되는", "있는", "없는", "찾는", "쓰는", "보는", "안됨", "안돼",
    "은", "는", "이", "가", "을", "를", "의", "에", "도", "만", "와", "과", "로", "며", "고",
)

_STOP_MINED: frozenset[str] = frozenset({
    "폴더", "문서", "노트", "파일", "정리", "목록", "개요", "요약", "분석", "연구",
    "비교", "설정", "관리", "시스템", "가이드", "기록", "로그", "테스트", "결과",
    "note", "file", "folder", "docs", "test", "guide", "spec", "index", "list", "main",
    "daily", "auto", "sync", "tool", "core", "base", "meta", "data", "item", "info",
})

_CONCEPTS_CACHE: dict[str, list[str]] | None = None


def stem_ko_token(tok: str) -> str:
    """Strip common Korean postpositions / verbal endings while preserving >=2-char Hangul stems."""
    t = (tok or "").strip().lower()
    if len(t) < 3 or not re.search(r"[가-힣]", t):
        return t
    for sfx in _KO_SUFFIXES:
        if t.endswith(sfx):
            cand = t[: -len(sfx)]
            if len(cand) >= 2 and re.search(r"[가-힣]", cand):
                return cand
    return t


def split_ko_compounds(tok: str) -> list[str]:
    """Extract known curated concept keys embedded inside a Korean compound word (e.g. 태양에너지 -> 태양, 에너지)."""
    t = (tok or "").strip().lower()
    if len(t) < 4 or not re.search(r"[가-힣]", t):
        return []
    parts: list[str] = []
    for k in CURATED_CONCEPTS:
        if len(k) >= 2 and k != t and k in t and re.search(r"[가-힣]", k):
            parts.append(k)
    return parts[:4]


def _add_pair(graph: dict[str, set[str]], a: str, b: str) -> None:
    a_c = a.strip().lower()
    b_c = b.strip().lower()
    if not a_c or not b_c or a_c == b_c or len(a_c) < 2 or len(b_c) < 2:
        return
    if a_c in _STOP_MINED or b_c in _STOP_MINED:
        return
    graph[a_c].add(b_c)


def _mine_entity_canonical_dict(graph: dict[str, set[str]]) -> int:
    p = VAULT_ROOT / JSON_DIR_REL / ",.json.entity-canonical-dict.json"
    if not p.is_file():
        return 0
    try:
        raw = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, ValueError):
        return 0
    if not isinstance(raw, dict):
        return 0
    count = 0
    for section_val in raw.values():
        if not isinstance(section_val, dict):
            continue
        for ent_key, info in section_val.items():
            if not isinstance(info, dict):
                continue
            canon = str(info.get("canonical") or ent_key).strip().lower()
            ko_als = [str(x).strip().lower() for x in (info.get("ko_aliases") or []) if str(x).strip()]
            en_als = [str(x).strip().lower() for x in (info.get("en_aliases") or []) if str(x).strip()]
            space_hint = str(info.get("default_space") or "").strip().lower()
            targets = [canon] + [x for x in en_als[:3] if x != canon]
            if space_hint:
                targets.append(space_hint)
            for ko in ko_als:
                compact = ko.replace(" ", "")
                for k_var in ({ko, compact} | set(re.findall(r"[가-힣]{2,}", ko))):
                    for tgt in targets[:4]:
                        _add_pair(graph, k_var, tgt)
                        _add_pair(graph, tgt, k_var)
                        count += 1
            for en in en_als[:4]:
                if en != canon:
                    _add_pair(graph, en, canon)
                    _add_pair(graph, canon, en)
    return count


def _mine_entry_aliases(shard_entries: dict[str, list[Entry]], graph: dict[str, set[str]]) -> int:
    """Auto-mine Korean alias <-> English PMEST stem/tag bridges from high-quality vault entries."""
    count = 0
    for sid in ("100", "200", "300", "500", "921-core", "916", "940"):
        for e in shard_entries.get(sid, ()):
            if not e.alias or "폴더 folder-note" in e.alias:
                continue
            ko_toks = [stem_ko_token(t) for t in re.findall(r"[가-힣]{2,12}", e.alias)]
            ko_toks = [t for t in dict.fromkeys(ko_toks) if len(t) >= 2 and t not in _STOP_MINED][:4]
            en_src = f"{e.stem} {e.headings_tags}"
            en_toks = [t.lower() for t in re.findall(r"[a-zA-Z][a-zA-Z0-9-]{2,24}", en_src)]
            en_toks = [t for t in dict.fromkeys(en_toks) if t not in _STOP_MINED and not t.startswith("file-")][:4]
            if not ko_toks or not en_toks:
                continue
            if len(ko_toks) <= 3:
                for kt in ko_toks:
                    for et in en_toks[:2]:
                        if len(graph[kt]) < 12:
                            _add_pair(graph, kt, et)
                            count += 1
    return count


def _mine_tool_router_catalog(graph: dict[str, set[str]]) -> int:
    """Auto-mine route keywords, shims, aliases, and SSOT file_ids from ,.json.tool-router-catalog.json."""
    p = VAULT_ROOT / JSON_DIR_REL / ",.json.tool-router-catalog.json"
    if not p.is_file():
        return 0
    try:
        raw = json.loads(p.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, ValueError):
        return 0
    routes = raw.get("routes") if isinstance(raw, dict) else []
    if not isinstance(routes, list):
        return 0
    count = 0
    for rt in routes:
        if not isinstance(rt, dict):
            continue
        anchors = [
            str(rt.get("shim") or "").strip().lower(),
            str(rt.get("utrskill_fid") or "").strip().lower(),
            str(rt.get("cskill_fid") or "").strip().lower(),
            *[str(a).strip().lower() for a in (rt.get("aliases") or [])[:4]],
            *[str(m).strip().lower() for m in (rt.get("mcp_servers") or [])[:2]],
        ]
        anchors = [a for a in dict.fromkeys(anchors) if len(a) >= 2 and a not in _STOP_MINED][:6]
        if not anchors:
            continue
        for kw in (rt.get("keywords") or []):
            k = str(kw).strip().lower()
            if not k or len(k) < 2 or " " in k:
                continue
            k_stem = stem_ko_token(k)
            for tgt in anchors[:4]:
                if len(graph[k_stem]) < 12:
                    _add_pair(graph, k_stem, tgt)
                    count += 1
    return count


def build_concept_thesaurus(shard_entries: dict[str, list[Entry]]) -> dict[str, list[str]]:
    """Build and write `,.json.rag-registry-concepts.json` combining curated + entity-dict + tool-router + alias bridges."""
    graph: dict[str, set[str]] = defaultdict(set)
    for k, vals in SYNONYM_MAP.items():
        for v in vals:
            _add_pair(graph, k, v)
    for k, vals in CURATED_CONCEPTS.items():
        for v in vals:
            _add_pair(graph, k, v)
            if re.fullmatch(r"[a-z][a-z0-9-]{3,}", v.lower()) and len(graph[v.lower()]) < 6:
                _add_pair(graph, v, k)

    _mine_entity_canonical_dict(graph)
    _mine_tool_router_catalog(graph)
    _mine_entry_aliases(shard_entries, graph)

    compact: dict[str, list[str]] = {}
    for k, g_vals in sorted(graph.items()):
        if not g_vals:
            continue
        prio_rank: dict[str, int] = {}
        for idx, item in enumerate((*SYNONYM_MAP.get(k, ()), *CURATED_CONCEPTS.get(k, ()))):
            it = item.strip().lower()
            if it and it not in prio_rank:
                prio_rank[it] = idx
        ordered = sorted(
            g_vals,
            key=lambda x: (0 if x in prio_rank else 1, prio_rank.get(x, 9999), len(x), x),
        )
        compact[k] = ordered[:12]

    payload = {
        "schema_version": 3,
        "key_count": len(compact),
        "concepts": compact,
        "phrase_triggers": [
            {"all": list(req), "boost": list(boost)} for req, boost in PHRASE_TRIGGERS
        ],
    }
    tmp = CONCEPTS_JSON_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8", newline="\n")
    os.replace(win_long_path(tmp), win_long_path(CONCEPTS_JSON_PATH))

    global _CONCEPTS_CACHE
    _CONCEPTS_CACHE = compact
    return compact


def load_concept_map() -> dict[str, list[str]]:
    global _CONCEPTS_CACHE
    if _CONCEPTS_CACHE is not None:
        return _CONCEPTS_CACHE
    merged: dict[str, list[str]] = {}
    if CONCEPTS_JSON_PATH.is_file():
        try:
            d = json.loads(CONCEPTS_JSON_PATH.read_text(encoding="utf-8"))
            c = d.get("concepts") if isinstance(d, dict) else None
            if isinstance(c, dict):
                merged = {str(k): [str(x) for x in v] for k, v in c.items() if isinstance(v, list)}
        except (OSError, ValueError):
            merged = {}
    if not merged:
        for k, vals in {**SYNONYM_MAP, **CURATED_CONCEPTS}.items():
            merged[k] = list(vals)
    _CONCEPTS_CACHE = merged
    return merged


def match_phrase_triggers(tokens: list[str]) -> list[str]:
    tok_set = set(tokens)
    stemmed = {stem_ko_token(t) for t in tokens}
    all_t = tok_set | stemmed
    boosted: list[str] = []
    seen: set[str] = set()
    for req, targets in PHRASE_TRIGGERS:
        if all(any(r in t for t in all_t) for r in req):
            for tgt in targets:
                if tgt not in seen:
                    boosted.append(tgt)
                    seen.add(tgt)
    return boosted
