#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Clean Mock-Vault E2E Smoke Suite for `obsidian-llm-wiki-os` (v3.1.0).

Run either with pytest or standalone Python:
  python -B -X utf8 -m pytest tests/test_public_smoke.py -v
  python -B -X utf8 tests/test_public_smoke.py
"""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = REPO_ROOT / "scripts" / "audit_public_release.py"
REPATCH_SCRIPT = REPO_ROOT / "scripts" / "repatch_existing_vault.py"
PERSONAL_RSI_SCRIPT = (
    REPO_ROOT
    / "900.maintenance"
    / "910.codey"
    / "912.vein"
    / "912-001.py"
    / ",.py.spe-chan.personal-rsi.py"
)
BOOTSTRAP_SCRIPT = REPO_ROOT / "packages" / "ai-stack" / "bootstrap-ai-stack.py"
WN3_CLIENT = REPO_ROOT / "packages" / "homepage-hub" / "weathernext3-client.mjs"
HARNESS_DIR = REPO_ROOT / "900.maintenance" / "910.codey" / "915.code-harness"
AGENTS_MAP_SCRIPT = (
    REPO_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-001.py" / ",.py.vault.agents-map.py"
)
GIT_GUARD_SCRIPT = (
    REPO_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-001.py" / ",.py.git.pre-push-guard.py"
)
CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def _load_audit_module():
    mod_name = "obsidian_public_release_auditor"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, AUDIT_SCRIPT)
    assert spec is not None and spec.loader is not None, f"Cannot load {AUDIT_SCRIPT}"
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _build_mock_vault(base: Path) -> Path:
    vault = base / "mock_vault"
    dirs = [
        "000.Inbox",
        "100.Atlas/110.Science",
        "100.Atlas/150.Practice",
        "200.Docket/220.Work/221.Mats",
        "200.Docket/220.Work/222.Drafts",
        "200.Docket/220.Work/223.Deliverables",
        "200.Docket/230.Timeline",
        "300.Field/310.Focus",
        "300.Field/320.Lounge",
        "400.Archive/410.Library/411.Crawls",
        "400.Archive/420.Visuals",
        "400.Archive/470.Finals/471.Submissions",
        "400.Archive/480.Publish/481.Deliverables",
        "400.Archive/480.Publish/482.Github",
        "400.Archive/490.logs",
        "500.Hub",
        "900.maintenance/910.codey/911.test",
        "900.maintenance/910.codey/912.vein/912-001.py",
        "900.maintenance/910.codey/912.vein/912-008.json",
        "900.maintenance/910.codey/915.code-harness",
        "900.maintenance/910.codey/916.tools/mobile-plugins",
        "900.maintenance/920.prompt/921.skill/921-500.utrskill",
        "900.maintenance/920.prompt/921.skill/921-800.ruskill",
        "900.maintenance/930.agent/931.session/931-001.multi-cli",
        "900.maintenance/940.llm-wiki/941.raw",
        "900.maintenance/940.llm-wiki/942.wiki/942-500.deep-atlas",
        ".agents",
    ]
    for rel in dirs:
        (vault / rel).mkdir(parents=True, exist_ok=True)

    for page in ("home.md", "today.md", "projects.md", "spaces.md", "knowledge.md"):
        (vault / "500.Hub" / page).write_text(f"### {page.removesuffix('.md').title()}\n", encoding="utf-8", newline="\n")

    (vault / "VAULT.md").write_text(
        "### 0. Load map\n"
        "- `000.Inbox/AGENTS.md`\n"
        "- `100.Atlas/AGENTS.md`\n"
        "- `200.Docket/AGENTS.md`\n"
        "- `300.Field/AGENTS.md`\n"
        "- `400.Archive/AGENTS.md`\n"
        "- `400.Archive/480.Publish/AGENTS.md`\n"
        "- `900.maintenance/AGENTS.md`\n"
        "- Gate: `,.py.vault.agents-map.py` (never install `letitloop`).\n",
        encoding="utf-8",
        newline="\n",
    )
    for overlay in ("CLAUDE.md", "GEMINI.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md"):
        (vault / overlay).write_text(
            f"### {overlay.removesuffix('.md')} Overlay\nInherits `VAULT.md`.\n",
            encoding="utf-8",
            newline="\n",
        )

    l1_bodies = {
        "000.Inbox": "### 1. Do\n- digest & GUARDIAN.\n### 2. Don't\n- No subfolders.\n",
        "100.Atlas": "### 1. Do\n- ATLAS-WORTHINESS-GATE-01.\n### 2. Don't\n- 기본 로드 금지.\n",
        "200.Docket": "### 1. Do\n- 220.Work and 230.Timeline.\n### 2. Don't\n- No clutter.\n",
        "300.Field": "### 1. Do\n- 310.Focus and 320.Lounge.\n### 2. Don't\n- No ops logs.\n",
        "400.Archive": "### 1. Do\n- Copy-Only _inbox and 411.Crawls.\n### 2. Don't\n- No mutation.\n",
        "400.Archive/480.Publish": "### 1. Do\n- 223.Deliverables -> 482.Github.\n### 2. Don't\n- No 230.output.\n",
        "900.maintenance": "### 1. Do\n- verify-loop and 912-001.\n### 2. Don't\n- No letitloop.\n",
    }
    for l1, body in l1_bodies.items():
        (vault / l1 / "AGENTS.md").write_text(body, encoding="utf-8", newline="\n")

    (vault / "900.maintenance/940.llm-wiki/941.raw/sample.note.md").write_text(
        "---\ntitle: \"Sample Note\"\nfile_id: \"smpl000001\"\ntype:\n  - \"note\"\n---\n### Sample\nHello mock vault.\n",
        encoding="utf-8",
        newline="\n",
    )
    return vault


def test_01_mock_vault_skeleton_invariants() -> None:
    with tempfile.TemporaryDirectory(prefix="pub_smoke_vault_") as td:
        vault = _build_mock_vault(Path(td))
        # Tier-1 + 6 Tier-2 CLI overlays
        for root_doc in ("VAULT.md", "CLAUDE.md", "GEMINI.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md"):
            assert (vault / root_doc).is_file(), f"Missing root constitution: {root_doc}"
        # 7 L1 domain AGENTS.md
        for l1 in (
            "000.Inbox",
            "100.Atlas",
            "200.Docket",
            "300.Field",
            "400.Archive",
            "400.Archive/480.Publish",
            "900.maintenance",
        ):
            assert (vault / l1 / "AGENTS.md").is_file(), f"Missing L1 AGENTS.md: {l1}"
        # Retired root/hub/skills/160 paths must NOT exist
        for retired in (
            "AGENTS.md",
            ".agents/AGENTS.md",
            ".agents/skills",
            "500.Hub/AGENTS.md",
            "100.Atlas/160.Calendar",
            "900.maintenance/930.agent/931.session/931-001.herdr",
            "900.maintenance/910.codey/914.data/mobile-plugins",
        ):
            assert not (vault / retired).exists(), f"Retired path unexpectedly exists in mock vault: {retired}"

        for stage in ("221.Mats", "222.Drafts", "223.Deliverables"):
            assert (vault / "200.Docket" / "220.Work" / stage).is_dir()
        assert (vault / "200.Docket" / "230.Timeline").is_dir()
        assert (vault / "400.Archive" / "470.Finals" / "471.Submissions").is_dir()
        assert (vault / "400.Archive" / "480.Publish" / "481.Deliverables").is_dir()
        assert (vault / "400.Archive" / "480.Publish" / "482.Github").is_dir()
        assert (vault / "900.maintenance" / "910.codey" / "916.tools" / "mobile-plugins").is_dir()
        assert (vault / "900.maintenance" / "920.prompt" / "921.skill" / "921-500.utrskill").is_dir()
        assert (vault / "900.maintenance" / "920.prompt" / "921.skill" / "921-800.ruskill").is_dir()
        assert (vault / "900.maintenance" / "930.agent" / "931.session" / "931-001.multi-cli").is_dir()
        assert (vault / "900.maintenance" / "940.llm-wiki" / "941.raw" / "sample.note.md").is_file()
        assert (vault / "900.maintenance" / "940.llm-wiki" / "942.wiki" / "942-500.deep-atlas").is_dir()

        hub_dir = vault / "500.Hub"
        hub_subdirs = [p for p in hub_dir.iterdir() if p.is_dir()]
        hub_pages = sorted(p.name for p in hub_dir.glob("*.md"))
        assert hub_subdirs == [], f"500.Hub must be flat: {hub_subdirs}"
        assert hub_pages == ["home.md", "knowledge.md", "projects.md", "spaces.md", "today.md"], (
            f"Expected exactly 5 canonical hub portal pages (no AGENTS.md), got {hub_pages}"
        )


def test_02_weathernext3_client_mock_wn3_node_smoke() -> None:
    assert WN3_CLIENT.is_file(), f"Missing {WN3_CLIENT}"
    node_bin = shutil.which("node")
    assert node_bin is not None, "node binary required for WeatherNext 3 smoke test"

    wn3_uri = WN3_CLIENT.resolve().as_uri()
    js_probe = f"""
import {{
  buildWeatherNextUrls,
  classifyAirQuality,
  createWeatherNextClient,
  sliceLocalHourlyForecast,
}} from {json.dumps(wn3_uri)};

const urls = buildWeatherNextUrls(37.5665, 126.9780);
if (urls.length !== 3 || urls[0].tag !== "WN3" || urls[1].tag !== "WN2" || urls[2].tag !== "OM") {{
  throw new Error("Unexpected fallback chain: " + JSON.stringify(urls));
}}

const baseHours = Array.from({{ length: 24 }}, (_, i) => `2026-12-04T${{String(i).padStart(2, "0")}}:00`);
const mockWn3 = {{
  utc_offset_seconds: 32400,
  hourly: {{
    time: baseHours,
    temperature_2m: baseHours.map((_, i) => 5 + i * 0.5),
    precipitation_probability: baseHours.map(() => 10),
    precipitation: baseHours.map(() => 0.0),
    weather_code: baseHours.map(() => 1),
    wind_speed_10m: baseHours.map(() => 8.2),
  }},
  daily: {{
    time: ["2026-12-04"],
    weather_code: [1],
    temperature_2m_max: [12.0],
    temperature_2m_min: [2.0],
    precipitation_sum: [0.0],
  }},
}};
const mockAq = {{ current: {{ pm2_5: 11.4, pm10: 24.0 }} }};
const mockGeo = {{ results: [{{ name: "Seoul", country_code: "KR", admin1: "Seoul", latitude: 37.5665, longitude: 126.978 }}] }};

let calls = 0;
const client = createWeatherNextClient({{
  requestJson: async (url) => {{
    calls++;
    if (url.includes("air-quality")) return mockAq;
    if (url.includes("geocoding-api")) return mockGeo;
    return mockWn3;
  }},
}});

const w1 = await client.getCityWeather("seoul");
const w2 = await client.getCityWeather("seoul");
if (w1.modelTag !== "WN3" || w1.cacheHit !== false) throw new Error("Expected live WN3 on first call");
if (w2.cacheHit !== true) throw new Error("Expected SWR cache hit on second call");
if (w1.airQuality.label !== "Good") throw new Error("Unexpected AQI: " + JSON.stringify(w1.airQuality));
if (!Array.isArray(w1.hourly) || w1.hourly.length === 0) throw new Error("Missing hourly slices");

let failFirst = true;
const fallbackClient = createWeatherNextClient({{
  requestJson: async (url) => {{
    if (url.includes("air-quality")) return mockAq;
    if (failFirst && url.includes("weathernext3")) {{
      failFirst = false;
      throw new Error("Simulated WN3 outage");
    }}
    return mockWn3;
  }},
}});
const wf = await fallbackClient.getCityWeather("tokyo");
if (wf.modelTag !== "WN2") throw new Error("Expected WN2 fallback, got " + wf.modelTag);

const sliced = sliceLocalHourlyForecast(mockWn3.hourly, 32400, Date.UTC(2026, 11, 4, 3, 0, 0), 6);
if (sliced.localIsoHour !== "2026-12-04T12:00" || sliced.slices.length !== 6) {{
  throw new Error("Unexpected slice: " + JSON.stringify(sliced));
}}
const aqBad = classifyAirQuality(82, 160);
if (aqBad.level !== 4 || aqBad.label !== "Very Unhealthy") throw new Error("Unexpected AQI grade 4");

const geo = await client.searchCities("Seoul");
if (geo.length !== 1 || geo[0].id !== "seoul-kr") throw new Error("Unexpected geocoding: " + JSON.stringify(geo));

console.log(JSON.stringify({{ ok: true, model: w1.modelTag, fallback: wf.modelTag, calls, geoId: geo[0].id }}));
"""
    proc = subprocess.run(
        [node_bin, "--input-type=module", "-e", js_probe],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )
    assert proc.returncode == 0, f"WN3 smoke failed: stderr={proc.stderr} stdout={proc.stdout}"
    data = json.loads(proc.stdout.strip().splitlines()[-1])
    assert data["ok"] is True
    assert data["model"] == "WN3"
    assert data["fallback"] == "WN2"


def test_03_bootstrap_ai_stack_check() -> None:
    assert BOOTSTRAP_SCRIPT.is_file(), f"Missing {BOOTSTRAP_SCRIPT}"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(BOOTSTRAP_SCRIPT), "--check", "--json"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )
    assert proc.returncode == 0, f"bootstrap-ai-stack --check failed: {proc.stderr}\n{proc.stdout}"
    parsed = json.loads(proc.stdout)
    assert isinstance(parsed, dict)
    assert parsed.get("python_ok") is True or parsed.get("ok") is True or "vault_root" in parsed


def test_04_core_harness_and_agents_map_in_mock_vault() -> None:
    with tempfile.TemporaryDirectory(prefix="pub_smoke_hrn_") as td:
        mock_vault = _build_mock_vault(Path(td))
        env = dict(os.environ)
        env["VAULT_ROOT"] = str(mock_vault)
        env["PYTHONDONTWRITEBYTECODE"] = "1"

        candidates = [
            HARNESS_DIR / ",.code-harness.folder-resolver.py",
            HARNESS_DIR / ",.code-harness.variable.py",
            HARNESS_DIR / ",.code-harness.helper.py",
        ]
        existing = [str(p) for p in candidates if p.is_file()]
        assert existing, f"Expected core harness modules under {HARNESS_DIR}"

        probe = """
import importlib.util, json, os, sys
from pathlib import Path
sys.dont_write_bytecode = True
loaded = []
for raw_p in sys.argv[1:]:
    p = Path(raw_p)
    name = "smoke_" + p.stem.replace(",", "").replace(".", "_").replace("-", "_")
    spec = importlib.util.spec_from_file_location(name, p)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    loaded.append(p.name)
print(json.dumps({"ok": True, "loaded": loaded, "vault_root": os.environ.get("VAULT_ROOT")}))
"""
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", "-c", probe, *existing],
            cwd=str(mock_vault),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        assert proc.returncode == 0, f"Harness import failed: {proc.stderr}\n{proc.stdout}"
        out_json = json.loads(proc.stdout.strip().splitlines()[-1])
        assert out_json["ok"] is True
        assert len(out_json["loaded"]) == len(existing)

        if AGENTS_MAP_SCRIPT.is_file():
            # Synthetic mock vault without ,.yaml.vault.agents-map.yaml passes with explicit --mock
            ap_mock = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(AGENTS_MAP_SCRIPT), "--mock"],
                cwd=str(REPO_ROOT),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
            assert ap_mock.returncode == 0, f"agents-map --mock failed: {ap_mock.stderr}\n{ap_mock.stdout}"
            # Real repository root passes strict config-backed agents-map gate (no --mock)
            repo_env = dict(os.environ)
            repo_env["VAULT_ROOT"] = str(REPO_ROOT)
            repo_env["OBSIDIAN_VAULT_ROOT"] = str(REPO_ROOT)
            repo_env["PYTHONDONTWRITEBYTECODE"] = "1"
            ap_real = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(AGENTS_MAP_SCRIPT)],
                cwd=str(REPO_ROOT),
                env=repo_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
            assert ap_real.returncode == 0, f"agents-map on REPO_ROOT failed: {ap_real.stderr}\n{ap_real.stdout}"


def test_05_audit_public_release_self_test_all_5_layers() -> None:
    mod = _load_audit_module()
    with tempfile.TemporaryDirectory(prefix="pub_smoke_audit_") as td:
        base = Path(td)

        # 5A: Pristine synthetic v3.1.0 repo must pass with 0 blocking and 0 warnings
        clean = base / "clean_repo"
        (clean / "docs").mkdir(parents=True)
        (clean / "scripts").mkdir(parents=True)
        (clean / "VERSION").write_text("3.1.0\n", encoding="utf-8", newline="\n")
        for root_doc in ("VAULT.md", "CLAUDE.md", "GEMINI.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md"):
            (clean / root_doc).write_text(f"### {root_doc}\nClean tier doc.\n", encoding="utf-8", newline="\n")
        for l1 in (
            "000.Inbox",
            "100.Atlas",
            "200.Docket",
            "300.Field",
            "400.Archive",
            "400.Archive/480.Publish",
            "900.maintenance",
        ):
            (clean / l1).mkdir(parents=True, exist_ok=True)
            (clean / l1 / "AGENTS.md").write_text(
                f"### 1. Do\n- {l1}\n### 2. Don't\n- None.\n",
                encoding="utf-8",
                newline="\n",
            )
        (clean / "docs" / "guide.md").write_text("### Guide\nUse `C:\\Users\\<USER>\\vault`.\n", encoding="utf-8", newline="\n")
        (clean / "README.md").write_text(
            "### Demo\nSee [Guide](docs/guide.md) and `C:/Users/<USERNAME>/vault`.\n",
            encoding="utf-8",
            newline="\n",
        )
        (clean / "scripts" / "ok.py").write_text(
            "import subprocess, sys\n"
            "CREATE_NO_WINDOW = 0x08000000 if sys.platform == 'win32' else 0\n"
            "def run_ok() -> None:\n"
            "    subprocess.run([sys.executable, '--version'], creationflags=CREATE_NO_WINDOW, check=False)\n",
            encoding="utf-8",
            newline="\n",
        )
        (clean / "scripts" / "ok.mjs").write_text("export const answer = 42;\n", encoding="utf-8", newline="\n")
        (clean / "scripts" / "ok.css").write_text(
            "/* R-UI-04: Zero backdrop-filter */\n.card { background: #1e1e1e; }\n",
            encoding="utf-8",
            newline="\n",
        )
        (clean / "scripts" / "ok.json").write_text('{"ok": true}\n', encoding="utf-8", newline="\n")
        (clean / "scripts" / "ok.yaml").write_text("ok: true\n", encoding="utf-8", newline="\n")
        (clean / "scripts" / "ok.toml").write_text('name = "demo"\n', encoding="utf-8", newline="\n")
        (clean / "scripts" / "ok.bat").write_bytes(b"@echo off\r\necho OK\r\n")

        res_clean: dict[str, Any] = mod.audit_repository(clean, strict_layer5=True)
        assert res_clean["ok"] is True, f"Clean repo unexpectedly failed: {res_clean['findings']}"
        assert res_clean["blocking_count"] == 0
        assert res_clean["warning_count"] == 0

        # 5B: Hostile synthetic repo with deliberate faults across all 5 layers + v3.1.0 Layer-4 traps
        dirty = base / "dirty_repo"
        (dirty / "scripts").mkdir(parents=True)
        (dirty / "VERSION").write_text("3.1.0\n", encoding="utf-8", newline="\n")
        # Plant retired v3.1.0 paths: root AGENTS.md, .agents/AGENTS.md, 500.Hub/AGENTS.md, .agents/skills/, 160.Calendar, 931-001.herdr
        (dirty / "AGENTS.md").write_text("### Retired Root\n", encoding="utf-8", newline="\n")
        (dirty / ".agents").mkdir(parents=True)
        (dirty / ".agents" / "AGENTS.md").write_text("### Retired Agents\n", encoding="utf-8", newline="\n")
        (dirty / ".agents" / "skills" / "demo").mkdir(parents=True)
        (dirty / ".agents" / "skills" / "demo" / "SKILL.md").write_text("### Retired Skill Mirror\n", encoding="utf-8", newline="\n")
        (dirty / "500.Hub").mkdir(parents=True)
        (dirty / "500.Hub" / "AGENTS.md").write_text("### Retired Hub Agents\n", encoding="utf-8", newline="\n")
        (dirty / "100.Atlas" / "160.Calendar").mkdir(parents=True)
        (dirty / "900.maintenance" / "930.agent" / "931.session" / "931-001.herdr").mkdir(parents=True)
        (dirty / "900.maintenance" / "950.UI").mkdir(parents=True)
        (dirty / "100.vault").mkdir(parents=True)
        (dirty / "900.maintenance" / "920.prompt" / "921.skill" / "921-700.ruskill").mkdir(parents=True)
        (dirty / "scripts" / "__pycache__").mkdir(parents=True)
        (dirty / "scripts" / "__pycache__" / "leaked.cpython-312.pyc").write_bytes(b"\xcb\r\r\n" + b"\x00" * 16)
        (dirty / "scripts" / "stray.pyc").write_bytes(b"\xcb\r\r\n" + b"\x00" * 16)
        (dirty / "desktop.ini").write_text("[.ShellClassInfo]\n", encoding="utf-8", newline="\n")
        # Plant active code regression (160-calendar, wikisub160, root AGENTS.md assert, 931-001.herdr, .agents/skills/loop, pane ID, private token)
        (dirty / "scripts" / "stale_regression.py").write_text(
            "from pathlib import Path\n"
            "VAULT = Path('.')\n"
            + 'LEGACY_A = "100.Atlas/' + '160.Calendar"\n'
            + 'LEGACY_B = "160-' + 'calendar"\n'
            + 'LEGACY_C = "wikisub' + '160"\n'
            + 'LEGACY_D = "900.maintenance/930.agent/931.session/931-001.' + 'herdr"\n'
            + 'LEGACY_E = ".agents/skills/' + 'loop/SKILL.md"\n'
            + 'LEGACY_F = "pane w3:' + 'p7P"\n'
            + 'LEGACY_G = "private_' + ' ' + 'open' + 'claw' + ' token"\n'
            + "def check_old() -> None:\n"
            + '    assert (VAULT / "' + 'AGENTS.md").is_file()\n',
            encoding="utf-8",
            newline="\n",
        )

        # Synthetic Layer 1 (real user path + custom extra blocklist) + Layer 2 (secrets + personal email)
        extra_bl = base / "extra_blocklist.txt"
        extra_bl.write_text("secret_project_codename_99\n", encoding="utf-8", newline="\n")

        fake_user_path = "C:\\" + "Users\\" + "real_account_name\\vault"
        fake_pat = "gh" + "p_" + ("A" * 24)
        fake_sk = "sk" + "-" + ("B" * 24)
        fake_gkey = "AI" + "za" + ("C" * 32)
        fake_aws = "AK" + "IA" + "1234567890ABCDEF"
        fake_priv = "-----BEGIN RSA PRIVATE " + "KEY-----"
        fake_bearer = "Bearer " + ("X" * 28)
        fake_mail = "real.person@" + "gmail.com"
        (dirty / "README.md").write_text(
            "### Dirty\n"
            f"Path: {fake_user_path}\n"
            "Term: secret_project_codename_99\n"
            f"Secrets: {fake_pat} {fake_sk} {fake_gkey} {fake_aws}\n"
            f"{fake_priv}\n"
            f"Auth: {fake_bearer}\n"
            f"Mail: {fake_mail}\n"
            "Broken: [missing](docs/no-such-file.md)\n",
            encoding="utf-8",
            newline="\n",
        )
        # Layer 3 + Layer 5 faults
        (dirty / "scripts" / "bad.css").write_text(".x { backdrop-filter: blur(4px); }\n", encoding="utf-8", newline="\n")
        (dirty / "scripts" / "bad.json").write_text("{broken json\n", encoding="utf-8", newline="\n")
        (dirty / "scripts" / "bad.bat").write_bytes("echo 한글\n".encode("utf-8"))
        (dirty / "scripts" / "bad_flash.py").write_text(
            "import subprocess\n"
            "def flash() -> None:\n"
            "    subprocess.run(['cmd', '/c', 'echo', 'hi'], check=False)\n",
            encoding="utf-8",
            newline="\n",
        )
        (dirty / "scripts" / "bad_syntax.py").write_text("def broken(:\n    pass\n", encoding="utf-8", newline="\n")

        res_dirty = mod.audit_repository(dirty, strict_layer5=False, extra_blocklist=extra_bl)
        assert res_dirty["ok"] is False
        rules = {f["rule"] for f in res_dirty["findings"]}
        layers = {f["layer"] for f in res_dirty["findings"]}
        assert {"L1_PII", "L2_SECRET", "L3_SYNTAX", "L4_STRUCTURE", "L5_NO_CONSOLE_FLASH"}.issubset(layers)
        expected_rules = {
            "PII_WIN_USER_PATH",
            "PII_EXTRA_01",
            "SEC_GH_PAT",
            "SEC_OPENAI_KEY",
            "SEC_GOOGLE_KEY",
            "SEC_AWS_KEY",
            "SEC_PRIV_KEY",
            "SEC_BEARER",
            "SEC_PERSONAL_EMAIL",
            "MD_BROKEN_REL_LINK",
            "CSS_BACKDROP_FILTER",
            "JSON_PARSE_ERROR",
            "BAT_NON_ASCII",
            "BAT_NOT_CRLF",
            "PY_COMPILE_ERROR",
            "RETIRED_PATH_EXISTS",
            "MISSING_REQUIRED_ROOT_FILE",
            "MISSING_REQUIRED_L1_AGENTS",
            "L4_STALE_160_CALENDAR_PATH",
            "L4_STALE_160_CALENDAR_SLUG",
            "L4_STALE_WIKISUB160",
            "L4_STALE_ROOT_AGENTS_ASSERT",
            "L4_STALE_HERDR_SESSION_PATH",
            "L4_STALE_AGENTS_SKILLS_LOOP",
            "L4_HARDCODED_PANE_ID",
            "L4_PRIVATE_OPENCLAW_TOKEN",
            "BUILD_ARTIFACT_DIR",
            "FORBIDDEN_PYC_BINARY",
            "FORBIDDEN_ARTIFACT_FILE",
            "MISSING_CREATE_NO_WINDOW",
        }
        missing_rules = expected_rules - rules
        assert not missing_rules, f"Auditor missed rules: {missing_rules}"

        retired_hits = {f["file"] for f in res_dirty["findings"] if f["rule"] == "RETIRED_PATH_EXISTS"}
        for must_block in (
            "AGENTS.md",
            ".agents/AGENTS.md",
            "500.Hub/AGENTS.md",
            ".agents/skills",
            "100.Atlas/160.Calendar",
            "900.maintenance/930.agent/931.session/931-001.herdr",
            "100.vault",
            "900.maintenance/920.prompt/921.skill/921-700.ruskill",
        ):
            assert must_block in retired_hits, f"Auditor missed retired path {must_block}: {retired_hits}"

        # Strict Layer 5 must upgrade warning to blocking failure
        res_strict = mod.audit_repository(dirty, strict_layer5=True, extra_blocklist=extra_bl)
        assert res_strict["layers"]["L5_NO_CONSOLE_FLASH"]["fail"] >= 1


def test_06_layer1b_plugin_media_privacy_and_dump_urls() -> None:
    mod = _load_audit_module()
    with tempfile.TemporaryDirectory(prefix="pub_smoke_l1b_") as td:
        base = Path(td)

        # 6A: Clean plugin layout (manifest.json + data.example.json + docs/assets/diagram.png allowed)
        clean = base / "clean_plugins"
        (clean / "packages" / "obsidian-plugins" / "demo").mkdir(parents=True)
        (clean / "packages" / "spe-chan-obsidian-plugin").mkdir(parents=True)
        (clean / "docs" / "assets").mkdir(parents=True)
        (clean / "packages" / "obsidian-plugins" / "demo" / "manifest.json").write_text('{"id":"demo"}\n', encoding="utf-8", newline="\n")
        (clean / "packages" / "obsidian-plugins" / "demo" / "data.example.json").write_text('{"theme":"warm"}\n', encoding="utf-8", newline="\n")
        (clean / "packages" / "spe-chan-obsidian-plugin" / "manifest.json").write_text('{"id":"spe-chan"}\n', encoding="utf-8", newline="\n")
        (clean / "docs" / "assets" / "arch.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
        (clean / "README.md").write_text(
            "### Links\nSee https://example.org/docs and https://github.com/BocchiChan1/obsidian-llm-wiki-os.git.\n"
            "Duplicate: https://example.org/docs\n",
            encoding="utf-8",
            newline="\n",
        )
        rep_clean = mod.audit_repository(clean, strict_layer5=True)
        assert rep_clean["ok"] is True, f"Clean plugin repo failed: {rep_clean['findings']}"

        # Verify --dump-urls CLI (plain & JSON modes)
        env = dict(os.environ)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        p_txt = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(AUDIT_SCRIPT), "--root", str(clean), "--dump-urls"],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        assert p_txt.returncode == 0, f"--dump-urls failed: {p_txt.stderr}"
        urls_lines = [ln.strip() for ln in p_txt.stdout.splitlines() if ln.strip()]
        assert urls_lines == [
            "https://example.org/docs",
            "https://github.com/BocchiChan1/obsidian-llm-wiki-os.git",
        ], f"Unexpected --dump-urls output: {urls_lines}"

        p_json = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(AUDIT_SCRIPT), "--root", str(clean), "--dump-urls", "--json"],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        assert p_json.returncode == 0
        url_obj = json.loads(p_json.stdout)
        assert url_obj["url_count"] == 2

        # 6B: Hostile Layer 1B plugin data.json, binary images, YouTube/stream IDs & personal launch URI
        dirty = base / "dirty_plugins"
        (dirty / "packages" / "obsidian-plugins" / "demo").mkdir(parents=True)
        (dirty / "packages" / "spe-chan-obsidian-plugin").mkdir(parents=True)
        (dirty / "packages" / "obsidian-plugins" / "demo" / "data.json").write_text('{"private":true}\n', encoding="utf-8", newline="\n")
        (dirty / "packages" / "spe-chan-obsidian-plugin" / "data.json").write_text('{"history":[]}\n', encoding="utf-8", newline="\n")
        (dirty / "packages" / "obsidian-plugins" / "demo" / "avatar.webp").write_bytes(b"RIFF\x00\x00\x00\x00WEBP")
        (dirty / "packages" / "spe-chan-obsidian-plugin" / "shot.png").write_bytes(b"\x89PNG\r\n\x1a\n\x00")
        (dirty / "personal_bg.jpg").write_bytes(b"\xff\xd8\xff\xe0\x00\x10JFIF")

        fake_yt_ch = "UC" + "AbCdEfGhIjKlMnOpQrStUv"
        fake_yt_pl = "PL" + "1234567890abcdef123456"
        fake_stream_hex = "0123456789abcdef0123456789abcdef"
        fake_launch = "obsidian://" + "space-" + "media-launch?target=demo"
        (dirty / "README.md").write_text(
            f"### Leak\nYT: {fake_yt_ch} {fake_yt_pl}\n"
            f'channel_id: "{fake_stream_hex}"\n'
            f"Launch: {fake_launch}\n",
            encoding="utf-8",
            newline="\n",
        )
        rep_dirty = mod.audit_repository(dirty)
        assert rep_dirty["ok"] is False
        rules = {f["rule"] for f in rep_dirty["findings"]}
        expected_1b = {
            "PRIV_PLUGIN_DATA_JSON",
            "PRIV_PLUGIN_IMAGE",
            "PRIV_PERSONAL_IMAGE",
            "PRIV_YT_CHANNEL_ID",
            "PRIV_YT_PLAYLIST_ID",
            "PRIV_STREAM_CHANNEL_HASH",
            "PRIV_SPACE_MEDIA_LAUNCH",
        }
        missing_1b = expected_1b - rules
        assert not missing_1b, f"Layer 1B missed rules: {missing_1b}"


def test_07_repatch_existing_vault_e2e() -> None:
    assert REPATCH_SCRIPT.is_file(), f"Missing {REPATCH_SCRIPT}"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def _run_repatch(*extra_args: str) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(REPATCH_SCRIPT), *extra_args, "--json"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        assert proc.returncode == 0, (
            f"repatch_existing_vault.py {extra_args} failed (rc={proc.returncode}): "
            f"stderr={proc.stderr}\nstdout={proc.stdout}"
        )
        return json.loads(proc.stdout)

    with tempfile.TemporaryDirectory(prefix="pub_smoke_repatch_") as td:
        user_vault = Path(td) / "my_existing_para_vault"
        (user_vault / "1_Projects").mkdir(parents=True)
        (user_vault / "2_Areas").mkdir(parents=True)
        (user_vault / ".obsidian" / "plugins" / "empty-save-guard").mkdir(parents=True)
        (user_vault / ".obsidian" / "plugins" / "my-custom-plugin").mkdir(parents=True)

        user_note = user_vault / "1_Projects" / "quantum_notes.md"
        user_note_body = "# My Existing Project Note\nDo not move or overwrite me!\n"
        user_note.write_text(user_note_body, encoding="utf-8", newline="\n")

        user_plugins_path = user_vault / ".obsidian" / "community-plugins.json"
        user_plugins_path.write_text(json.dumps(["my-custom-plugin", "dataview"], indent=2) + "\n", encoding="utf-8", newline="\n")

        user_plugin_data = user_vault / ".obsidian" / "plugins" / "empty-save-guard" / "data.json"
        user_plugin_data_body = '{"userCustomSetting": true}\n'
        user_plugin_data.write_text(user_plugin_data_body, encoding="utf-8", newline="\n")

        user_gitignore = user_vault / ".gitignore"
        user_gitignore.write_text("# My existing gitignore\n*.tmp\n", encoding="utf-8", newline="\n")

        # 7A: Dry-run must perform ZERO disk mutations
        dry = _run_repatch(
            "--target", str(user_vault),
            "--mode", "repatch",
            "--raw-mode", "hybrid_inplace",
            "--with-hub",
            "--plugins", "minimal",
            "--dry-run",
        )
        assert dry["mode"] == "repatch"
        assert dry["raw_mode"] == "hybrid_inplace"
        assert not (user_vault / "900.maintenance").exists(), "Dry-run mutated target vault!"
        assert not (user_vault / "500.Hub").exists(), "Dry-run created 500.Hub!"

        # 7B: Apply non-destructive repatch (including --with-hooks to verify VAULT-SKILL-921-ONLY-01)
        applied = _run_repatch(
            "--target", str(user_vault),
            "--mode", "repatch",
            "--raw-mode", "hybrid_inplace",
            "--with-hub",
            "--with-hooks",
            "--plugins", "minimal",
            "--apply",
        )
        snap_id = applied["snapshot_id"]
        assert snap_id, "Missing snapshot_id from --apply"
        assert user_note.read_text(encoding="utf-8") == user_note_body, "User note was altered!"
        assert user_plugin_data.read_text(encoding="utf-8") == user_plugin_data_body, "Plugin data.json was overwritten!"
        merged_plugins = json.loads(user_plugins_path.read_text(encoding="utf-8"))
        assert "my-custom-plugin" in merged_plugins and "dataview" in merged_plugins, "Existing plugins dropped!"
        assert "empty-save-guard" in merged_plugins and "safe-startup-mediator" in merged_plugins, "Minimal plugins not merged!"
        gi_text = user_gitignore.read_text(encoding="utf-8")
        assert "*.tmp" in gi_text and "obsidian-llm-wiki-os managed block" in gi_text, ".gitignore merge failed!"
        assert (user_vault / "500.Hub" / "home.md").is_file(), "500.Hub not installed with --with-hub"
        for root_doc in ("VAULT.md", "CLAUDE.md", "GEMINI.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md"):
            assert (user_vault / root_doc).is_file(), f"Repatch did not install {root_doc}"
        assert not (user_vault / "AGENTS.md").exists(), "Repatch created retired root AGENTS.md!"
        assert not (user_vault / ".agents" / "AGENTS.md").exists(), "Repatch created retired .agents/AGENTS.md!"
        assert not (user_vault / ".agents" / "skills").exists(), "Repatch created retired .agents/skills!"
        assert not (user_vault / "500.Hub" / "AGENTS.md").exists(), "Repatch created retired 500.Hub/AGENTS.md!"
        profile_path = user_vault / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json"
        assert profile_path.is_file(), "vault-profile.json not written!"
        prof = json.loads(profile_path.read_text(encoding="utf-8"))
        assert prof["os_version"] == "3.1.0", f"Expected os_version 3.1.0, got {prof['os_version']}"
        assert prof["raw_mode"] == "hybrid_inplace"
        assert "1_Projects" in prof["vault"]["preserved_user_dirs"]

        # 7C: Upgrade mode must preserve custom user vault-profile.json overrides & 941.raw notes
        prof["ports"]["vault_hub"] = 18940
        profile_path.write_text(json.dumps(prof, indent=2) + "\n", encoding="utf-8", newline="\n")
        raw_user_note = user_vault / "900.maintenance" / "940.llm-wiki" / "941.raw" / "custom_raw.note.md"
        raw_user_note.parent.mkdir(parents=True, exist_ok=True)
        raw_user_note.write_text("### User Raw\nKeep intact during upgrade.\n", encoding="utf-8", newline="\n")

        upgraded = _run_repatch(
            "--target", str(user_vault),
            "--mode", "upgrade",
            "--plugins", "minimal",
            "--apply",
        )
        assert upgraded["mode"] == "upgrade"
        prof_after_upg = json.loads(profile_path.read_text(encoding="utf-8"))
        assert prof_after_upg["ports"]["vault_hub"] == 18940, "Upgrade clobbered user vault-profile.json port!"
        assert raw_user_note.is_file(), "Upgrade touched 941.raw user note!"

        # 7D: List snapshots and rollback initial repatch cleanly
        snaps_out = _run_repatch("--target", str(user_vault), "--list-snapshots")
        snap_ids = [s["snapshot_id"] for s in snaps_out["snapshots"]]
        assert snap_id in snap_ids and upgraded["snapshot_id"] in snap_ids

        # Roll back upgrade first, then roll back initial repatch
        _run_repatch("--target", str(user_vault), "--rollback", upgraded["snapshot_id"])
        rb = _run_repatch("--target", str(user_vault), "--rollback", snap_id)
        assert rb["snapshot_id"] == snap_id
        assert user_note.read_text(encoding="utf-8") == user_note_body
        assert json.loads(user_plugins_path.read_text(encoding="utf-8")) == ["my-custom-plugin", "dataview"]
        assert user_gitignore.read_text(encoding="utf-8") == "# My existing gitignore\n*.tmp\n"
        assert not (user_vault / "500.Hub" / "home.md").exists(), "Rollback did not remove newly created 500.Hub/home.md!"

        # 7E: Legacy v2.0.x vault upgrade E2E (--dry-run + --apply + retired warnings + agents-map gate)
        legacy_v2 = Path(td) / "legacy_v2_vault"
        for v2_dir in ("000.inbox", "100.vault", "200.plan", "300.areas", "400.resource", "500.hub", "CustomNotes"):
            (legacy_v2 / v2_dir).mkdir(parents=True)
        (legacy_v2 / "500.hub" / "home.md").write_text("### Custom v2 Home\n", encoding="utf-8", newline="\n")
        # Plant retired v2 artifacts & unnumbered 914.data/{onnx,lance} user model files
        (legacy_v2 / "AGENTS.md").write_text("### Legacy v2 Root AGENTS\n", encoding="utf-8", newline="\n")
        (legacy_v2 / ".agents" / "skills" / "old-demo").mkdir(parents=True)
        (legacy_v2 / ".agents" / "skills" / "old-demo" / "SKILL.md").write_text("### Old Skill\n", encoding="utf-8", newline="\n")
        (legacy_v2 / "100.vault" / "160.calendar").mkdir(parents=True)
        (legacy_v2 / "100.vault" / "160.calendar" / "cal.md").write_text("### Old Cal\n", encoding="utf-8", newline="\n")
        onnx_user = legacy_v2 / "900.maintenance" / "910.codey" / "914.data" / "onnx" / "user_model.txt"
        lance_user = legacy_v2 / "900.maintenance" / "910.codey" / "914.data" / "lance" / "user_index.txt"
        onnx_user.parent.mkdir(parents=True, exist_ok=True)
        lance_user.parent.mkdir(parents=True, exist_ok=True)
        onnx_user.write_text("keep-onnx\n", encoding="utf-8", newline="\n")
        lance_user.write_text("keep-lance\n", encoding="utf-8", newline="\n")

        v2_plan = _run_repatch(
            "--target", str(legacy_v2),
            "--mode", "upgrade",
            "--with-hub",
            "--plugins", "none",
            "--dry-run",
        )
        assert v2_plan["preserved_user_dirs"] == ["CustomNotes"], (
            f"Legacy v2 dirs were misclassified: {v2_plan['preserved_user_dirs']}"
        )
        hub_home_actions = [
            a for a in v2_plan["actions"]
            if a["rel_path"].lower() == "500.hub/home.md"
        ]
        assert hub_home_actions and hub_home_actions[0]["kind"] == "skip_preserved", (
            f"Existing v2 500.hub/home.md was not preserved: {hub_home_actions}"
        )
        v2_warn_blob = "\n".join(v2_plan.get("warnings") or [])
        for expected_retired in ("AGENTS.md", ".agents/skills", "100.vault/160.calendar"):
            assert expected_retired in v2_warn_blob, (
                f"Upgrade dry-run warnings missed retired artifact {expected_retired}: {v2_plan.get('warnings')}"
            )

        # Apply --mode upgrade on simulated v2 vault and verify full v3.1 contract
        v2_applied = _run_repatch(
            "--target", str(legacy_v2),
            "--mode", "upgrade",
            "--with-hub",
            "--plugins", "none",
            "--apply",
        )
        assert v2_applied["ok"] is True
        v2_apply_warn_blob = "\n".join(v2_applied.get("warnings") or [])
        for expected_retired in ("AGENTS.md", ".agents/skills", "100.vault/160.calendar"):
            assert expected_retired in v2_apply_warn_blob, (
                f"Upgrade apply warnings missed retired artifact {expected_retired}: {v2_applied.get('warnings')}"
            )
        # Never auto-delete user files, preserve 500.hub/home.md and unnumbered 914.data/{onnx,lance}
        assert (legacy_v2 / "AGENTS.md").is_file(), "Upgrade deleted legacy AGENTS.md without user consent!"
        assert (legacy_v2 / "100.vault" / "160.calendar" / "cal.md").is_file(), "Upgrade deleted user calendar note!"
        assert (legacy_v2 / "500.hub" / "home.md").read_text(encoding="utf-8") == "### Custom v2 Home\n"
        assert onnx_user.read_text(encoding="utf-8") == "keep-onnx\n"
        assert lance_user.read_text(encoding="utf-8") == "keep-lance\n"

        # Assert v3.1 root constitutions, agents-map YAML, and all 7 L1 */AGENTS.md are installed
        for root_doc in ("VAULT.md", "CLAUDE.md", "GEMINI.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md"):
            assert (legacy_v2 / root_doc).is_file(), f"v2 upgrade did not install {root_doc}"
        assert (
            legacy_v2 / "900.maintenance" / "910.codey" / "912.vein" / "912-005.yaml" / ",.yaml.vault.agents-map.yaml"
        ).is_file(), "v2 upgrade did not install ,.yaml.vault.agents-map.yaml"
        expected_l1_domains = (
            "000.Inbox",
            "100.Atlas",
            "200.Docket",
            "300.Field",
            "400.Archive",
            "400.Archive/480.Publish",
            "900.maintenance",
        )
        for l1_dom in expected_l1_domains:
            assert (legacy_v2 / l1_dom / "AGENTS.md").is_file(), f"v2 upgrade did not install {l1_dom}/AGENTS.md"

        # Run ,.py.vault.agents-map.py on the upgraded vault -> must exit 0 with all 7 L1 domains
        upg_env = dict(env)
        upg_env["VAULT_ROOT"] = str(legacy_v2)
        upg_env["OBSIDIAN_VAULT_ROOT"] = str(legacy_v2)
        upg_agents_script = (
            legacy_v2 / "900.maintenance" / "910.codey" / "912.vein" / "912-001.py" / ",.py.vault.agents-map.py"
        )
        ap_v2 = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(upg_agents_script), "json"],
            cwd=str(legacy_v2),
            env=upg_env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        assert ap_v2.returncode == 0, f"agents-map failed on upgraded v2 vault: stderr={ap_v2.stderr}\nstdout={ap_v2.stdout}"
        ap_data = json.loads(ap_v2.stdout)
        assert ap_data["ok"] is True and ap_data["errors"] == [], f"Unexpected agents-map errors: {ap_data}"
        assert set(expected_l1_domains).issubset(set(ap_data["l1"])), f"Missing L1 domains: {ap_data['l1']}"


def test_08_personal_spe_chan_rsi_closed_loop() -> None:
    assert PERSONAL_RSI_SCRIPT.is_file(), f"Missing {PERSONAL_RSI_SCRIPT}"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def _run_rsi(vault: Path, *cmd_args: str) -> dict[str, Any]:
        proc = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(PERSONAL_RSI_SCRIPT), "--vault", str(vault), "--offline", *cmd_args],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            creationflags=CREATE_NO_WINDOW,
            check=False,
        )
        assert proc.returncode == 0, (
            f"personal-rsi {cmd_args} failed (rc={proc.returncode}): "
            f"stderr={proc.stderr}\nstdout={proc.stdout}"
        )
        return json.loads(proc.stdout)

    # Verify top-level --help works cleanly (catches unescaped % argparse regressions)
    p_help = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(PERSONAL_RSI_SCRIPT), "--help"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )
    assert p_help.returncode == 0, f"personal-rsi --help failed: {p_help.stderr}"

    with tempfile.TemporaryDirectory(prefix="pub_smoke_rsi_") as td:
        vault = _build_mock_vault(Path(td))
        # Seed domain-neutral user notes (zero author domains — pure synthetic botany/robotics notes)
        raw_dir = vault / "900.maintenance" / "940.llm-wiki" / "941.raw"
        notes = [
            (
                "hydroponics_guide.note.md",
                "---\n"
                'title: "Hydroponics Nutrient Solution"\n'
                "aliases:\n"
                '  - "hydroponic_mix"\n'
                '  - "soilless_growth"\n'
                "tags:\n"
                '  - "botany/hydroponics"\n'
                '  - "matter/nutrients"\n'
                "---\n"
                "### Hydroponics Nutrient Solution\n"
                "Balances nitrogen, phosphorus, and potassium for indoor crops.\n",
            ),
            (
                "hydroponics_lighting.note.md",
                "---\n"
                'title: "Hydroponics LED Photoperiod"\n'
                "aliases:\n"
                '  - "grow_light_schedule"\n'
                "tags:\n"
                '  - "botany/hydroponics"\n'
                '  - "matter/lighting"\n'
                "---\n"
                "### Hydroponics LED Photoperiod\n"
                "Controls full-spectrum LED timers for indoor crops.\n",
            ),
            (
                "robotics_kinematics.note.md",
                "---\n"
                'title: "Inverse Kinematics Solver"\n'
                "aliases:\n"
                '  - "ik_solver"\n'
                '  - "arm_kinematics"\n'
                "tags:\n"
                '  - "robotics/control"\n'
                '  - "matter/kinematics"\n'
                "---\n"
                "### Inverse Kinematics Solver\n"
                "Computes joint angles for a 6-DOF manipulator.\n",
            ),
        ]
        for fname, body in notes:
            (raw_dir / fname).write_text(body, encoding="utf-8", newline="\n")

        # Copy template profile into mock vault
        tmpl_src = REPO_ROOT / "packages" / "ai-stack" / "spe_chan_rsi_profile.template.json"
        tmpl_dst = vault / "packages" / "ai-stack" / "spe_chan_rsi_profile.template.json"
        tmpl_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(tmpl_src, tmpl_dst)

        # 8A: Init + Dry-run cycle (zero calibration mutation)
        init_out = _run_rsi(vault, "init")
        assert init_out["ok"] is True
        calib_path = Path(init_out["calibration_path"])
        initial_calib = calib_path.read_text(encoding="utf-8")

        dry_cyc = _run_rsi(vault, "cycle")
        assert dry_cyc["ok"] is True
        assert dry_cyc["observe_summary"]["notes_count"] >= 3
        assert dry_cyc["gaps_summary"]["candidate_aliases"] >= 1
        assert dry_cyc["promotion"]["status"] == "DRY_RUN"
        assert calib_path.read_text(encoding="utf-8") == initial_calib, "Dry-run mutated calibration!"

        # 8B: Auto-apply cycle (must pass 0-FP negative control + write SHA-256 ledger + render dashboard)
        live_cyc = _run_rsi(vault, "cycle", "--auto-apply")
        assert live_cyc["ok"] is True
        prom = live_cyc["promotion"]
        assert prom["status"] == "PROMOTED", f"Expected PROMOTED, got {prom}"
        ev = prom["evaluation"]
        assert ev["negative_fp_after"] == 0 and ev["negative_abstention_ok"] is True
        assert ev["guardian_lossless_ok"] is True and ev["overfitting_guard_ok"] is True
        assert ev["recall_after"] >= ev["recall_before"]
        assert Path(live_cyc["dashboard_path"]).is_file()
        updated_calib = json.loads(calib_path.read_text(encoding="utf-8"))
        assert updated_calib["aliases"], "Expected organically discovered aliases after promotion!"

        # 8C: 1-command rollback must restore exact pre-promotion calibration byte-for-byte
        rb = _run_rsi(vault, "rollback", "--latest")
        assert rb["ok"] is True
        assert calib_path.read_text(encoding="utf-8") == initial_calib, "RSI rollback did not restore exact calibration!"


def test_09_git_pre_push_guard_identity_and_cli() -> None:
    assert GIT_GUARD_SCRIPT.is_file(), f"Missing {GIT_GUARD_SCRIPT}"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    p_help = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(GIT_GUARD_SCRIPT), "--help"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        creationflags=CREATE_NO_WINDOW,
        check=False,
    )
    assert p_help.returncode == 0, f"git.pre-push-guard --help failed: {p_help.stderr}\n{p_help.stdout}"
    assert "pre-push" in p_help.stdout and "scan" in p_help.stdout

    mod_name = "obsidian_git_pre_push_guard"
    if mod_name in sys.modules:
        guard_mod = sys.modules[mod_name]
    else:
        spec = importlib.util.spec_from_file_location(mod_name, GIT_GUARD_SCRIPT)
        assert spec is not None and spec.loader is not None, f"Cannot load {GIT_GUARD_SCRIPT}"
        guard_mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = guard_mod
        spec.loader.exec_module(guard_mod)

    loaded_policy = guard_mod._load_identity_policy()
    assert loaded_policy.allowed_email_re is not None
    assert loaded_policy.banned_domains

    # Deterministic synthetic policy independent of host ~/.config/git/identity-policy.json
    test_policy = guard_mod.IdentityPolicy(
        require_noreply_email=True,
        allowed_email_re=loaded_policy.allowed_email_re,
        allowed_names=frozenset(),
        banned_names=frozenset({"forbidden_demo_name"}),
        banned_domains=frozenset(loaded_policy.banned_domains) | frozenset({"example-banned.test"}),
        policy_path=loaded_policy.policy_path,
        loaded_from_file=False,
    )

    ok_full = guard_mod._validate_identity_pair(
        "PublicContributor",
        "123456+PublicContributor@users.noreply.github.com",
        "test-noreply-full",
        test_policy,
    )
    assert ok_full == [], f"Valid GitHub noreply identity rejected: {ok_full}"

    ok_short = guard_mod._validate_identity_pair(
        "PublicContributor",
        "PublicContributor@users.noreply.github.com",
        "test-noreply-short",
        test_policy,
    )
    assert ok_short == [], f"Valid short GitHub noreply identity rejected: {ok_short}"

    # Construct synthetic consumer-domain string dynamically to satisfy SEC_PERSONAL_EMAIL scanner
    synthetic_consumer_email = "demo.user@" + "gmail" + ".com"
    rej_consumer = guard_mod._validate_identity_pair(
        "PublicContributor",
        synthetic_consumer_email,
        "test-consumer-domain",
        test_policy,
    )
    assert rej_consumer, "Consumer email domain was not rejected!"

    rej_banned_dom = guard_mod._validate_identity_pair(
        "PublicContributor",
        "demo.user@example-banned.test",
        "test-banned-domain",
        test_policy,
    )
    assert rej_banned_dom, "Custom banned email domain was not rejected!"

    rej_non_noreply = guard_mod._validate_identity_pair(
        "PublicContributor",
        "demo.user@corp.example.org",
        "test-non-noreply",
        test_policy,
    )
    assert rej_non_noreply, "Non-noreply email was not rejected!"

    rej_banned_name = guard_mod._validate_identity_pair(
        "forbidden_demo_name",
        "123456+PublicContributor@users.noreply.github.com",
        "test-banned-name",
        test_policy,
    )
    assert rej_banned_name, "Banned author name was not rejected!"


def main() -> int:
    tests = [
        test_01_mock_vault_skeleton_invariants,
        test_02_weathernext3_client_mock_wn3_node_smoke,
        test_03_bootstrap_ai_stack_check,
        test_04_core_harness_and_agents_map_in_mock_vault,
        test_05_audit_public_release_self_test_all_5_layers,
        test_06_layer1b_plugin_media_privacy_and_dump_urls,
        test_07_repatch_existing_vault_e2e,
        test_08_personal_spe_chan_rsi_closed_loop,
        test_09_git_pre_push_guard_identity_and_cli,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"[PASS] {fn.__name__}")
        except Exception as exc:
            failed += 1
            print(f"[FAIL] {fn.__name__}: {exc}")
    print(f"\nSmoke Suite Summary: {len(tests) - failed}/{len(tests)} PASSED")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
