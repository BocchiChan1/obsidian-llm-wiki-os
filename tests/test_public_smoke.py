#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Clean Mock-Vault E2E Smoke Suite for `obsidian-llm-wiki-os` (v3.2.0).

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
SHADOW_SCRIPT = REPO_ROOT / "scripts" / "shadow_centralize.py"
BLUNDER_GUARD_SCRIPT = (
    REPO_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-001.py" / ",.py.agy.hook.blunder-guard.py"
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
        expected_version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
        assert prof["os_version"] == expected_version, f"Expected os_version {expected_version}, got {prof['os_version']}"
        assert prof["raw_mode"] == "hybrid_inplace"
        assert prof["vault"]["root"] == "", f"Shared vault-profile.json leaked machine-local root: {prof['vault']['root']}"
        assert "1_Projects" in prof["vault"]["preserved_user_dirs"]
        local_profile_path = user_vault / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.local.json"
        assert local_profile_path.is_file(), "vault-profile.local.json not written!"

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

        # Assert v3.2 root constitutions, starter skills, gitleaks template, agents-map YAML, and all 7 L1 */AGENTS.md are installed
        for root_doc in ("VAULT.md", "CLAUDE.md", "GEMINI.md", "CURSOR.md", "CODEX.md", "OPENCODE.md", "GROK.md"):
            assert (legacy_v2 / root_doc).is_file(), f"v2 upgrade did not install {root_doc}"
        assert (
            legacy_v2 / "packages" / "ai-stack" / "templates" / "gitleaks.vault-secrets-only.toml"
        ).is_file(), "v2 upgrade did not install gitleaks.vault-secrets-only.toml"
        for starter_skill in (
            "900.maintenance/920.prompt/921.skill/921-000.cskill/,.cskill.shadow-centralize.md",
            "900.maintenance/920.prompt/921.skill/921-200.taskill/,.taskill.safe-centralization-and-critical-loop.md",
            "900.maintenance/920.prompt/921.skill/921-800.ruskill/,.ruskill.beginner-safe-dual-guard.md",
        ):
            assert (legacy_v2 / starter_skill).is_file(), f"v2 upgrade did not install {starter_skill}"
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
    """Verify retired Personal Spe-chan RSI, legacy LanceDB auto-sync, and unused daemon wrappers stay removed (v3.3.1)."""
    retired_files = (
        "900.maintenance/910.codey/912.vein/912-001.py/,.py.spe-chan.personal-rsi.py",
        "900.maintenance/910.codey/912.vein/912-001.py/,.py.embedding.auto-sync.py",
        "900.maintenance/910.codey/913.shell/913-001.bat/,.bat.start.spe-chan-daemon.bat",
        "docs/07-personal-spe-chan-rsi-guide.md",
        "docs/07-personal-spe-chan-rsi-guide.ko.md",
        "packages/ai-stack/spe_chan_rsi_profile.template.json",
    )
    for rel in retired_files:
        assert not (REPO_ROOT / rel).exists(), f"Retired v3.3.1 artifact unexpectedly present: {rel}"

    version_txt = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert version_txt == "3.4.0", f"Expected VERSION 3.4.0, got {version_txt!r}"
    changelog_txt = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [3.4.0]" in changelog_txt
    assert "## [3.3.1]" in changelog_txt
    assert "](docs/07-personal-spe-chan-rsi-guide" not in changelog_txt

    vcli_sh = (REPO_ROOT / "900.maintenance" / "910.codey" / "913.shell" / "913-005.sh" / "vaultcli.sh").read_text(encoding="utf-8")
    assert ",.py.spe-chan.personal-rsi.py" not in vcli_sh, "vaultcli.sh still references retired personal-rsi.py"
    assert ",.py.rag.registry-engine.py" in vcli_sh, "vaultcli.sh missing 0-AI RAG v3 command"
    assert "rag)" in vcli_sh

    readme_en = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    readme_ko = (REPO_ROOT / "README.ko.md").read_text(encoding="utf-8")
    ai_readme = (REPO_ROOT / "packages" / "ai-stack" / "README.md").read_text(encoding="utf-8")
    scripts_readme = (REPO_ROOT / "scripts" / "README.md").read_text(encoding="utf-8")
    assert "07-personal-spe-chan-rsi-guide" not in readme_en
    assert "07-personal-spe-chan-rsi-guide" not in readme_ko
    assert ",.py.spe-chan.personal-rsi.py" not in readme_en
    assert ",.py.spe-chan.personal-rsi.py" not in readme_ko
    assert "spe_chan_rsi_profile.template.json" not in readme_en
    assert "spe_chan_rsi_profile.template.json" not in readme_ko
    assert "](spe_chan_rsi_profile.template.json)" not in ai_readme
    assert ",.py.spe-chan.personal-rsi.py" not in scripts_readme
    assert ",.py.embedding.auto-sync.py" not in readme_en
    assert ",.py.embedding.auto-sync.py" not in readme_ko
    assert ",.py.rag.registry-engine.py" in ai_readme
    assert ",.py.rag.registry-engine.py" in scripts_readme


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


def test_10_shadow_centralize_copy_first_and_cutover_e2e() -> None:
    """Verify Copy-First shadow_centralize.py (discover, stage, verify-cutover) and --tier starter end-to-end."""
    assert SHADOW_SCRIPT.is_file(), f"Missing {SHADOW_SCRIPT}"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def _run_shadow(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(SHADOW_SCRIPT), *args],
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

    with tempfile.TemporaryDirectory(prefix="pub_shadow_e2e_") as td:
        root = Path(td)
        vault = root / "starter_vault"
        (vault / "1_Notes").mkdir(parents=True)
        (vault / "1_Notes" / "hello.md").write_text("### Hello\n", encoding="utf-8", newline="\n")

        # 10A: Starter tier repatch auto-enables Dual Guard hooks, skips Rust/Go, writes local profile, preserves starter on upgrade
        p_rep = subprocess.run(
            [
                sys.executable, "-B", "-X", "utf8", str(REPATCH_SCRIPT),
                "--target", str(vault), "--mode", "repatch", "--tier", "starter",
                "--device-id", "main-pc", "--plugins", "none", "--apply", "--json",
            ],
            cwd=str(REPO_ROOT), env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60, creationflags=CREATE_NO_WINDOW, check=False,
        )
        assert p_rep.returncode == 0, f"starter repatch failed: {p_rep.stderr}\n{p_rep.stdout}"
        assert (vault / ".agents" / "hooks.json").is_file(), "--tier starter must auto-enable .agents/hooks.json!"
        assert not (vault / "900.maintenance" / "910.codey" / "912.vein" / "912-002.rs").exists(), "--tier starter copied Rust tree!"
        assert (vault / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.local.json").is_file()
        p_upg = subprocess.run(
            [
                sys.executable, "-B", "-X", "utf8", str(REPATCH_SCRIPT),
                "--target", str(vault), "--mode", "upgrade", "--plugins", "none", "--apply", "--json",
            ],
            cwd=str(REPO_ROOT), env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=60, creationflags=CREATE_NO_WINDOW, check=False,
        )
        assert p_upg.returncode == 0, f"starter upgrade failed: {p_upg.stderr}\n{p_upg.stdout}"
        assert not (vault / "900.maintenance" / "910.codey" / "912.vein" / "912-002.rs").exists(), "upgrade broke starter tier!"
        assert not (vault / "000.Inbox").exists(), "starter upgrade created 000.Inbox in user PARA vault!"

        # Rollback traversal attack must be blocked
        p_trav = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(REPATCH_SCRIPT), "--target", str(vault), "--rollback", "../../evil"],
            cwd=str(REPO_ROOT), env=env, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=20, creationflags=CREATE_NO_WINDOW, check=False,
        )
        assert p_trav.returncode != 0, "Rollback traversal was not blocked!"

        # 10B: Populate scattered legacy external directory with UTF-16LE paths, secret files, conflict config, prod-risk keywords
        legacy = root / "legacy_scripts"
        legacy.mkdir()
        utf16_cfg = legacy / "paths.ini"
        utf16_cfg.write_bytes(
            "root=D:\\LegacyProd\\sync.bat\nuri=file:///D:/Backups/prod.ps1\nref=C:\\Work\\examples\\prod.ps1\n".encode("utf-16")
        )
        orig_py = legacy / "job.py"
        orig_py_text = "# schtasks /delete /tn old\nPATH_REF = r'D:\\LegacyProd\\run.ps1'\n"
        orig_py.write_text(orig_py_text, encoding="utf-8", newline="\n")
        (legacy / ".env").write_text("SECRET=1\n", encoding="utf-8", newline="\n")
        (legacy / ".env.example.prod").write_text("PROD=1\n", encoding="utf-8", newline="\n")
        (legacy / "example.com.pfx").write_bytes(b"\x00\x01\x02pfx")
        (legacy / ".env.example").write_text("API_KEY=your_api_key_here\n", encoding="utf-8", newline="\n")
        (legacy / "CLAUDE.md").write_text("# Old conflicting config\n", encoding="utf-8", newline="\n")

        # 10C: discover works via both --roots and --source alias, detects UTF-16/file:///examples/secrets cleanly
        p_disc = _run_shadow("discover", "--roots", str(legacy), "--json")
        assert p_disc.returncode == 0, f"discover --roots failed: {p_disc.stderr}"
        disc = json.loads(p_disc.stdout)
        rec_map = {r["rel_path"]: r for r in disc["files"]}
        assert len(rec_map["paths.ini"]["hardcoded_paths"]) >= 3, f"Missed UTF-16/URI/examples paths: {rec_map['paths.ini']}"
        assert rec_map[".env"]["secret_file_excluded"] is True
        assert rec_map[".env.example.prod"]["secret_file_excluded"] is True
        assert rec_map["example.com.pfx"]["secret_file_excluded"] is True
        assert ".env.example" not in rec_map or rec_map[".env.example"]["secret_file_excluded"] is False
        assert "schtasks" in rec_map["job.py"]["prod_risk_keywords"]

        p_disc_alias = _run_shadow("discover", "--source", str(legacy), "--json")
        assert p_disc_alias.returncode == 0, f"discover --source alias failed: {p_disc_alias.stderr}"

        # 10D: stage --dry-run (0 writes) -> stage --apply (Copy-First, source untouched, secrets excluded, skill card w/ file_id)
        p_dry = _run_shadow("stage", "--source", str(legacy), "--vault", str(vault), "--name", "legacy-scripts", "--dry-run", "--json")
        assert p_dry.returncode == 0, f"stage --dry-run failed: {p_dry.stderr}"
        staged_dir = vault / "900.maintenance" / "910.codey" / "911.test" / "shadow-staging" / "main-pc" / "legacy-scripts"
        assert not staged_dir.exists(), "stage --dry-run mutated disk!"

        p_stg = _run_shadow("stage", "--source", str(legacy), "--vault", str(vault), "--zone", "legacy-scripts", "--apply", "--json")
        assert p_stg.returncode == 0, f"stage --apply failed: {p_stg.stderr}"
        stg = json.loads(p_stg.stdout)
        assert stg["source_untouched_verified"] is True
        assert orig_py.read_text(encoding="utf-8") == orig_py_text, "Source file modified during stage!"
        files_dir = staged_dir / "files"
        assert not (files_dir / ".env").exists()
        assert not (files_dir / ".env.example.prod").exists()
        assert not (files_dir / "example.com.pfx").exists()
        assert (files_dir / ".env.example").is_file()
        skill_card = vault / stg["paired_skill_rel"]
        assert skill_card.is_file()
        assert 'file_id: "' in skill_card.read_text(encoding="utf-8"), "Drafted skill card missing file_id!"

        # 10E: verify-cutover blocks on hardcoded paths, conflict config, sync-conflict, self-referential backup & backup-in-source
        (files_dir / "dup.sync-conflict-20261220-120000-ABCDEFG.txt").write_text("conflict\n", encoding="utf-8", newline="\n")
        p_v_bad = _run_shadow("verify-cutover", "--staging", str(staged_dir), "--require-backup", str(staged_dir / "shadow-manifest.json"), "--json")
        assert p_v_bad.returncode == 1
        v_bad = json.loads(p_v_bad.stdout)
        assert v_bad["hardcoded_remaining"] and v_bad["conflict_configs_remaining"] and v_bad["sync_conflicts_remaining"]
        assert v_bad["backup_receipt_ok"] is False

        # Clean staging files & test backup-inside-source rejection, then real external backup -> READY (exit 0)
        (files_dir / "paths.ini").write_text("root=<YOUR_VAULT>\n", encoding="utf-8", newline="\n")
        (files_dir / "job.py").write_text("PATH_REF = 'relative/run.ps1'\n", encoding="utf-8", newline="\n")
        (files_dir / "CLAUDE.md").unlink()
        (files_dir / "dup.sync-conflict-20261220-120000-ABCDEFG.txt").unlink()
        # Update manifest entries to reflect removed conflict CLAUDE.md
        mf_path = staged_dir / "shadow-manifest.json"
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        mf["entries"] = [e for e in mf["entries"] if e["rel_path"] != "CLAUDE.md"]
        mf_path.write_text(json.dumps(mf, indent=2) + "\n", encoding="utf-8", newline="\n")

        p_v_src_bak = _run_shadow("verify-cutover", "--staging", str(staged_dir), "--require-backup", str(orig_py), "--json")
        assert p_v_src_bak.returncode == 1 and json.loads(p_v_src_bak.stdout)["backup_receipt_ok"] is False

        real_backup = root / "legacy-scripts-backup.zip"
        real_backup.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
        p_v_ok = _run_shadow("verify-cutover", "--staging", str(staged_dir), "--require-backup", str(real_backup), "--json")
        assert p_v_ok.returncode == 0, f"verify-cutover failed after cleanup: {p_v_ok.stdout}\n{p_v_ok.stderr}"
        assert json.loads(p_v_ok.stdout)["ready_for_cutover"] is True


def test_11_dual_guard_rail13_and_vault_secret_precommit_e2e() -> None:
    """Verify Rail 9/13 cross-CLI Dual Guard + Engine A private-vault pre-commit (renames, UTF-16LE, keystores, audit-tracked)."""
    assert BLUNDER_GUARD_SCRIPT.is_file(), f"Missing {BLUNDER_GUARD_SCRIPT}"
    assert GIT_GUARD_SCRIPT.is_file(), f"Missing {GIT_GUARD_SCRIPT}"
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    # Build synthetic high-entropy test tokens dynamically so Layer-2 scanners never self-trigger on test source
    synth_openai = "sk" + "-proj-" + "Qa9xK2mN7vR4pT8wZ3yB6cF5hJ2L9qW1"
    synth_xai = "xai" + "-9Kp2Rm4Tn7Vx8Zq1Wc3Yf5Hb6Jd0Le2"

    with tempfile.TemporaryDirectory(prefix="pub_dual_guard_e2e_") as td:
        vault = Path(td) / "mock_private_vault"
        for d in (
            "100.Atlas",
            "200.Docket/zone-a",
            "200.Docket/zone-b",
            "900.maintenance/910.codey/911.test/shadow-staging/main-pc/z/files",
            "900.maintenance/910.codey/912.vein/912-008.json",
            "900.maintenance/910.codey/913.shell",
            "900.maintenance/910.codey/919.logs",
            ".agents",
            ".obsidian/plugins/my-plug",
        ):
            (vault / d).mkdir(parents=True, exist_ok=True)
        (vault / "VAULT.md").write_text("### Mock Private Vault\n", encoding="utf-8", newline="\n")
        profile_path = vault / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / "vault-profile.json"
        profile_path.write_text(
            json.dumps({
                "safety": {"beginner_safe_mode": True},
                "zones": {
                    "active_zone": "",
                    "contributor_zones": {
                        "zone_a": ["200.Docket/zone-a"],
                        "zone_b": ["200.Docket/zone-b"],
                    },
                    "protected_zones": [
                        "900.maintenance/910.codey/912.vein/",
                        "900.maintenance/910.codey/913.shell/",
                        ".agents/hooks.json",
                    ],
                },
            }, indent=2) + "\n",
            encoding="utf-8",
            newline="\n",
        )

        # 11A: Probe blunder-guard.py via stdin JSON subprocess against mock private vault
        def _hook_eval(payload: dict[str, Any], extra_env: dict[str, str] | None = None) -> tuple[int, str, dict[str, Any]]:
            henv = dict(env)
            henv["VAULT_ROOT"] = str(vault)
            henv["OBSIDIAN_VAULT_ROOT"] = str(vault)
            if extra_env:
                henv.update(extra_env)
            proc = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(BLUNDER_GUARD_SCRIPT)],
                input=json.dumps(payload),
                cwd=str(vault),
                env=henv,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=20,
                creationflags=CREATE_NO_WINDOW,
                check=False,
            )
            data: dict[str, Any] = {}
            if proc.stdout.strip().startswith("{"):
                try:
                    data = json.loads(proc.stdout.strip())
                except json.JSONDecodeError:
                    pass
            return proc.returncode, proc.stderr, data

        def _assert_denied(payload: dict[str, Any], label: str, extra_env: dict[str, str] | None = None) -> None:
            rc, err, data = _hook_eval(payload, extra_env=extra_env)
            assert rc == 2 or data.get("decision") == "deny", f"{label} was NOT denied! rc={rc} data={data} err={err}"

        # Rail 9 cross-CLI attacks
        _assert_denied({"tool_name": "Bash", "tool_input": {"command": "git commit --no-verify -m x"}}, "Bash --no-verify")
        _assert_denied({"tool_name": "Shell", "tool_input": {"command": ["git", "commit", "-n", "-m", "x"]}}, "Codex Shell -n")
        _assert_denied(
            {"tool_name": "MultiEdit", "tool_input": {"file_path": str(vault / ".agents" / "hooks.json"), "edits": [{"new_string": '"agy-blunder-guard", "enabled": false'}]}},
            "MultiEdit hook disable",
        )
        _assert_denied(
            {"tool_name": "StrReplace", "tool_input": {"path": str(vault / ".agents" / "hooks.json"), "new_str": '"agy-blunder-guard", "enabled": false'}},
            "Cursor StrReplace hook disable",
        )
        # Audit log redaction when Rail 9 fires on command containing a secret
        _assert_denied(
            {"tool_name": "Bash", "tool_input": {"command": f"git push --no-verify https://{synth_openai}@github.com/a/b"}},
            "Rail 9 secret redaction",
        )
        audit_jsonl = vault / "900.maintenance" / "910.codey" / "919.logs" / ",.jsonl.blunder-guard-audit.jsonl"
        assert audit_jsonl.is_file()
        assert synth_openai not in audit_jsonl.read_text(encoding="utf-8"), "Raw secret leaked into audit JSONL!"

        # Rail 13 self-disable, protected zone, contributor zone, destructive shell & plugin main.js secret
        _assert_denied(
            {"tool_name": "Edit", "tool_input": {"file_path": str(profile_path), "new_string": '"beginner_safe_mode": false'}},
            "Self-disable beginner_safe_mode",
        )
        _assert_denied({"tool_name": "Bash", "tool_input": {"command": "Move-Item 900.maintenance/910.codey/913.shell C:\\Temp\\x"}}, "Shell Move-Item protected zone")
        _assert_denied({"tool_name": "Bash", "tool_input": {"command": "Remove-Item -r -fo C:\\Temp\\data"}}, "PowerShell Remove-Item -r -fo")
        _assert_denied({"tool_name": "Bash", "tool_input": {"command": "rm -r /tmp/important"}}, "rm -r without -f")
        _assert_denied({"tool_name": "Bash", "tool_input": {"command": "schtasks /Create /TN Backup /TR evil.bat /F"}}, "schtasks /Create /F")
        _assert_denied({"tool_name": "Bash", "tool_input": {"command": "robocopy C:\\src C:\\dst /mov"}}, "robocopy /mov")
        _assert_denied({"tool_name": "Bash", "tool_input": {"command": "rclone purge remote:bucket"}}, "rclone purge")
        _assert_denied(
            {"tool_name": "Write", "tool_input": {"file_path": str(vault / ".obsidian" / "plugins" / "my-plug" / "main.js"), "content": f"const k = '{synth_openai}';\n"}},
            "Plugin main.js secret write",
        )
        _assert_denied(
            {"tool_name": "Edit", "tool_input": {"file_path": str(vault / "200.Docket" / "zone-b" / "doc.md"), "new_string": "### Hijack\n"}},
            "Cross-contributor zone Edit",
            extra_env={"VAULT_ACTIVE_ZONE": "zone_a"},
        )
        _assert_denied(
            {"tool_name": "Bash", "tool_input": {"command": "Move-Item 200.Docket/zone-b/doc.md 200.Docket/zone-a/doc.md"}},
            "Cross-contributor zone Shell",
            extra_env={"VAULT_ACTIVE_ZONE": "zone_a"},
        )
        _assert_denied(
            {"tool_name": "Write", "tool_input": {"file_path": str(vault / "docs" / ".." / "100.Atlas" / "note.md"), "content": "# Illegal H1\n"}},
            "Rail 1 traversal bypass",
        )

        # Shadow staging write must be allowed
        rc_ok, err_ok, data_ok = _hook_eval(
            {"tool_name": "Write", "tool_input": {"file_path": str(vault / "900.maintenance" / "910.codey" / "911.test" / "shadow-staging" / "main-pc" / "z" / "files" / "ok.py"), "content": "print('ok')\n"}}
        )
        assert rc_ok == 0 and data_ok.get("decision") == "allow", f"Shadow staging blocked unexpectedly: rc={rc_ok} data={data_ok} err={err_ok}"

        # 11B: Real Git repo private-vault pre-commit & Engine A anti-bypass checks
        def _git(*gargs: str) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                ["git", *gargs], cwd=str(vault), env=env, capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=20, creationflags=CREATE_NO_WINDOW, check=False,
            )

        assert _git("init").returncode == 0
        # Isolate temp test repo from any host workstation global core.hooksPath
        local_empty_hooks = vault / ".git" / "empty-hooks"
        local_empty_hooks.mkdir(parents=True, exist_ok=True)
        _git("config", "--local", "core.hooksPath", str(local_empty_hooks))
        _git("config", "user.name", "VaultOwner")
        _git("config", "user.email", "123456+VaultOwner@users.noreply.github.com")
        (vault / ".env.example").write_text("KEY=your_key_here\n", encoding="utf-8", newline="\n")
        (vault / "note.md").write_text("### Clean Vault Note\nLocal path: D:\\Backups\\notes\n", encoding="utf-8", newline="\n")
        assert _git("add", ".env.example", "note.md").returncode == 0

        genv = dict(env)
        genv["OBSIDIAN_VAULT_ROOT"] = str(vault)
        genv["VAULT_ROOT"] = str(vault)

        def _run_guard(*gargs: str, cwd_dir: Path = vault, custom_env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(GIT_GUARD_SCRIPT), *gargs],
                cwd=str(cwd_dir), env=custom_env if custom_env is not None else genv,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=30, creationflags=CREATE_NO_WINDOW, check=False,
            )

        # Clean private-vault note (with local Windows path) must PASS pre-commit
        p_clean = _run_guard("pre-commit", "--repo", str(vault))
        assert p_clean.returncode == 0, f"Clean private-vault pre-commit failed: {p_clean.stderr}\n{p_clean.stdout}"
        assert _git("commit", "-m", "init").returncode == 0

        # Attack 1: git mv .env.example .env (R100 rename bypass) -> BLOCKED
        assert _git("mv", ".env.example", ".env").returncode == 0
        assert _run_guard("pre-commit", "--repo", str(vault)).returncode == 1, "git mv .env.example .env bypassed Engine A!"
        assert _git("mv", ".env", ".env.example").returncode == 0

        # Attack 2: git mv note.md note2.md + append live key (R093 rename bypass) -> BLOCKED
        assert _git("mv", "note.md", "note2.md").returncode == 0
        (vault / "note2.md").write_text(f"### Renamed\nTOKEN={synth_openai}\n", encoding="utf-8", newline="\n")
        assert _git("add", "note2.md").returncode == 0
        assert _run_guard("pre-commit", "--repo", str(vault)).returncode == 1, "git mv + secret bypassed Engine A!"
        (vault / "note2.md").write_text("### Clean Vault Note\nLocal path: D:\\Backups\\notes\n", encoding="utf-8", newline="\n")
        assert _git("mv", "-f", "note2.md", "note.md").returncode == 0
        assert _git("add", "note.md").returncode == 0

        # Attack 3: UTF-16LE staged file with secret -> BLOCKED
        (vault / "ps_out.txt").write_bytes(f"XAI_KEY={synth_xai}\n".encode("utf-16"))
        assert _git("add", "ps_out.txt").returncode == 0
        assert _run_guard("pre-commit", "--repo", str(vault)).returncode == 1, "UTF-16LE staged secret bypassed Engine A!"
        assert _git("rm", "--cached", "-f", "ps_out.txt").returncode == 0
        (vault / "ps_out.txt").unlink(missing_ok=True)

        # Attack 4: example.com.pfx keystore bypass -> BLOCKED
        (vault / "example.com.pfx").write_bytes(b"\x00\x01\x02cert")
        assert _git("add", "example.com.pfx").returncode == 0
        assert _run_guard("pre-commit", "--repo", str(vault)).returncode == 1, "example.com.pfx bypassed Engine A!"
        assert _git("rm", "--cached", "-f", "example.com.pfx").returncode == 0
        (vault / "example.com.pfx").unlink(missing_ok=True)

        # Positional audit-tracked . must pass on clean repo
        p_at = _run_guard("audit-tracked", ".")
        assert p_at.returncode == 0, f"audit-tracked . failed: {p_at.stderr}\n{p_at.stdout}"

        # Public blueprint repo must NOT be misclassified as a private vault
        mod = sys.modules.get("obsidian_git_pre_push_guard")
        if mod is None:
            spec = importlib.util.spec_from_file_location("obsidian_git_pre_push_guard", GIT_GUARD_SCRIPT)
            assert spec is not None and spec.loader is not None
            mod = importlib.util.module_from_spec(spec)
            sys.modules["obsidian_git_pre_push_guard"] = mod
            spec.loader.exec_module(mod)
        assert mod._is_public_blueprint_repo(REPO_ROOT) is True, "REPO_ROOT not recognized as public blueprint repo!"


def test_12_v33_css_plugins_rag_cascade_nudges_and_multiscanner() -> None:
    # 12A: Curated CSS pack (13 snippets, UTF-8 LF, zero active backdrop-filter blur)
    css_dir = REPO_ROOT / "packages" / "obsidian-css"
    css_files = sorted(css_dir.glob("*.css"))
    assert len(css_files) == 13, f"Expected 13 curated CSS snippets, found {len(css_files)}"
    assert (css_dir / "README.md").is_file()
    for cf in css_files:
        raw = cf.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw, f"Non-UTF8-LF CSS: {cf.name}"

    # 12B: All 21 universal plugins (manifest JSON, node --check, zero data.json, bridges OFF by default)
    plugins_dir = REPO_ROOT / "packages" / "obsidian-plugins"
    spe_dir = REPO_ROOT / "packages" / "spe-chan-obsidian-plugin"
    plugin_dirs = sorted(p for p in plugins_dir.iterdir() if p.is_dir()) + [spe_dir]
    assert len(plugin_dirs) == 21, f"Expected 21 public plugins, found {len(plugin_dirs)}"
    node_bin = shutil.which("node")
    assert node_bin is not None, "node required for plugin syntax check"
    for pdir in plugin_dirs:
        assert not (pdir / "data.json").exists(), f"Forbidden data.json in {pdir.name}"
        mf = json.loads((pdir / "manifest.json").read_text(encoding="utf-8"))
        assert mf.get("id") and mf.get("version"), f"Invalid manifest in {pdir.name}"
        r_js = subprocess.run(
            [node_bin, "--check", str(pdir / "main.js")],
            capture_output=True, text=True, timeout=20, creationflags=CREATE_NO_WINDOW, check=False,
        )
        assert r_js.returncode == 0, f"node --check failed for {pdir.name}: {r_js.stderr}"
    ssm_js = (plugins_dir / "safe-startup-mediator" / "main.js").read_text(encoding="utf-8")
    assert "enableGhostBridge: false" in ssm_js and "disableCoreFileExplorer: false" in ssm_js
    tcp_js = (plugins_dir / "theme-color-presets" / "main.js").read_text(encoding="utf-8")
    assert "enableLocalBridge: raw.enableLocalBridge === true" in tcp_js

    # 12C: Free-API Cascade CLI (--status & --dry-run, 0 network calls)
    cascade_py = HARNESS_DIR / ",.code-harness.free-api-cascade.py"
    assert cascade_py.is_file()
    p_st = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(cascade_py), "--status"],
        capture_output=True, text=True, encoding="utf-8", timeout=20, creationflags=CREATE_NO_WINDOW, check=False,
    )
    assert p_st.returncode == 0 and json.loads(p_st.stdout).get("ok") is True
    p_dr = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(cascade_py), "--ask", "smoke test", "--dry-run"],
        capture_output=True, text=True, encoding="utf-8", timeout=20, creationflags=CREATE_NO_WINDOW, check=False,
    )
    dr_doc = json.loads(p_dr.stdout)
    assert p_dr.returncode == 0 and dr_doc.get("dry_run") is True and len(dr_doc.get("cascade_plan", [])) >= 4

    # 12D: Non-blocking 1-line auto-rule nudges + task-unit thread-split nudge
    vein_py = REPO_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-001.py"
    sys.path.insert(0, str(vein_py))
    try:
        from intent_trigger_pkg import evaluate_thread_split_nudge, match_one_line_nudge
        import git_multi_scanner_pkg as ms_pkg

        nudge = match_one_line_nudge("github public release push check", test_mode=True)
        assert nudge is not None and nudge["id"] == "M02-SEC"
        with tempfile.TemporaryDirectory(prefix="pub_tsplit_") as td:
            st_p = Path(td) / "state.json"
            assert evaluate_thread_split_nudge({"conversationId": "c1", "initialNumSteps": 5}, topic_id="obsidian_ui", state_path=st_p, now_ts=5000.0) is None
            sp = evaluate_thread_split_nudge({"conversationId": "c1", "initialNumSteps": 45}, topic_id="maint_security", state_path=st_p, now_ts=5050.0)
            assert sp is not None and sp["reason"] == "topic_shift", f"Expected topic_shift nudge, got {sp}"
        ok_meta, msg_meta, _ = ms_pkg.run_binary_and_css_metadata_scan(REPO_ROOT)
        assert ok_meta is True, f"Metadata scan failed on repo: {msg_meta}"
    finally:
        if str(vein_py) in sys.path:
            sys.path.remove(str(vein_py))

    # 12E: 0-AI Outlink RAG v3 build + search on isolated temp mock vault + repatch --with-css dry-run
    rag_cli = vein_py / ",.py.rag.registry-engine.py"
    assert rag_cli.is_file()
    with tempfile.TemporaryDirectory(prefix="pub_rag_css_") as td:
        mv = _build_mock_vault(Path(td))
        env = dict(os.environ)
        env["OBSIDIAN_VAULT_ROOT"] = str(mv)
        env["VAULT_ROOT"] = str(mv)
        p_b = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(rag_cli), "build"],
            cwd=str(mv), env=env, capture_output=True, text=True, encoding="utf-8",
            timeout=30, creationflags=CREATE_NO_WINDOW, check=False,
        )
        assert p_b.returncode == 0, f"RAG build failed: {p_b.stderr}\n{p_b.stdout}"
        p_q = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(rag_cli), "search", "Sample Note", "--json"],
            cwd=str(mv), env=env, capture_output=True, text=True, encoding="utf-8",
            timeout=30, creationflags=CREATE_NO_WINDOW, check=False,
        )
        assert p_q.returncode == 0 and json.loads(p_q.stdout).get("ok") is True

        p_css = subprocess.run(
            [sys.executable, "-B", "-X", "utf8", str(REPATCH_SCRIPT), "--target", str(mv), "--mode", "repatch", "--with-css", "--dry-run", "--json"],
            capture_output=True, text=True, encoding="utf-8", timeout=30, creationflags=CREATE_NO_WINDOW, check=False,
        )
        assert p_css.returncode == 0, f"repatch --with-css failed: {p_css.stderr}"
        css_actions = [a for a in json.loads(p_css.stdout).get("actions", []) if a["rel_path"].startswith(".obsidian/snippets/")]
        assert len(css_actions) == 13, f"Expected 13 snippet actions, got {len(css_actions)}"


def test_13_v34_free_api_zero_ollama_21plugins_and_yaml_gates() -> None:
    # 13A: Retired local-model manifests stay absent; Free-API manifests present & valid
    ai_dir = REPO_ROOT / "packages" / "ai-stack"
    assert not (ai_dir / "ollama-models.json").exists(), "Retired ollama-models.json still present!"
    assert not (ai_dir / "docker-compose.ai.yml").exists(), "Retired docker-compose.ai.yml still present!"
    fa_manifest = json.loads((ai_dir / "free-api-providers.json").read_text(encoding="utf-8"))
    assert fa_manifest.get("localModelsRetired") is True
    assert [p["id"] for p in fa_manifest.get("providers", [])] == ["groq", "cerebras", "openrouter", "gemini"]
    assert (ai_dir / "env.free-api.example").is_file()

    # 13B: bootstrap-ai-stack.py reports v3.4.0 Zero-VRAM Free-API mode
    p_boot = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(BOOTSTRAP_SCRIPT), "--check", "--json"],
        cwd=str(REPO_ROOT), capture_output=True, text=True, encoding="utf-8",
        timeout=30, creationflags=CREATE_NO_WINDOW, check=False,
    )
    assert p_boot.returncode == 0, f"bootstrap v3.4 failed: {p_boot.stderr}"
    boot_doc = json.loads(p_boot.stdout)
    assert boot_doc.get("version") == "3.4.0" and boot_doc.get("gpu_required") is False
    assert boot_doc.get("architecture") == "zero-vram-free-api-cascade"

    # 13C: Free-API Cascade v3.4 (zero ollama-local in default cascade, 3-tier routing, think-strip & JSON extract)
    cascade_py = HARNESS_DIR / ",.code-harness.free-api-cascade.py"
    p_fast = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(cascade_py), "--ask", "tier check", "--tier", "fast", "--dry-run"],
        capture_output=True, text=True, encoding="utf-8", timeout=20, creationflags=CREATE_NO_WINDOW, check=False,
    )
    assert p_fast.returncode == 0, f"cascade --tier fast failed: {p_fast.stderr}"
    fast_doc = json.loads(p_fast.stdout)
    prov_names = [p["provider"] for p in fast_doc.get("cascade_plan", [])]
    assert prov_names[:4] == ["groq", "cerebras", "openrouter", "gemini"]
    assert "ollama-local" not in prov_names
    assert fast_doc["cascade_plan"][0]["model"] == "openai/gpt-oss-20b"

    spec_c = importlib.util.spec_from_file_location("v34_cascade_mod", cascade_py)
    assert spec_c is not None and spec_c.loader is not None
    cmod = importlib.util.module_from_spec(spec_c)
    sys.modules["v34_cascade_mod"] = cmod
    spec_c.loader.exec_module(cmod)
    assert cmod.strip_think_tags("<think>secret</think>{\"ok\": true}") == '{"ok": true}'
    assert cmod.extract_json_object("<think>r</think>```json\n{\"a\": 1}\n```") == {"a": 1}

    # 13D: Portable vault profile template defaults to free_api and omits retired ollama/opendecider ports
    tpl_p = REPO_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / ",.json.vault-profile.template.json"
    tpl = json.loads(tpl_p.read_text(encoding="utf-8"))
    assert tpl["os_version"] == "3.4.0" and tpl["llm"]["mode"] == "free_api"
    assert "ollama" not in tpl["ports"] and "opendecider" not in tpl["ports"]

    # 13E: Newly added plugins & upgraded versions present
    plugins_dir = REPO_ROOT / "packages" / "obsidian-plugins"
    for pid, min_ver in (
        ("core-perf-engine", "1.2.0"),
        ("custom-plugin-manager", "1.0.0"),
        ("vault-control-center", "2.0.0"),
        ("safe-startup-mediator", "1.5.0"),
        ("vault-freedraw-pdf", "1.1.1"),
        ("plugin-usage-tracker", "1.2.0"),
    ):
        mf = json.loads((plugins_dir / pid / "manifest.json").read_text(encoding="utf-8"))
        assert mf["version"] == min_ver, f"Expected {pid}=={min_ver}, got {mf['version']}"

    # 13F: Newly added YAML/PMEST quality gates & grammar SSOT execute cleanly
    vein_py = REPO_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-001.py"
    ssot_p = REPO_ROOT / "900.maintenance" / "910.codey" / "912.vein" / "912-008.json" / ",.json.pmest.grammar-ssot.json"
    assert json.loads(ssot_p.read_text(encoding="utf-8")).get("schema_id") == "pmest-v2.1-grammar-ssot"
    assert (HARNESS_DIR / ",.code-harness.yaml-frontmatter-layout.py").is_file()

    env = dict(os.environ)
    env["VAULT_ROOT"] = str(REPO_ROOT)
    env["OBSIDIAN_VAULT_ROOT"] = str(REPO_ROOT)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    p_yv = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(vein_py / ",.py.yaml.strict-validator.py"), "--path", "VAULT.md", "--json"],
        cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
        timeout=30, creationflags=CREATE_NO_WINDOW, check=False,
    )
    assert p_yv.returncode == 0, f"yaml.strict-validator failed: {p_yv.stderr}\n{p_yv.stdout}"
    p_pm = subprocess.run(
        [sys.executable, "-B", "-X", "utf8", str(vein_py / ",.py.yaml.pmest-master-gate.py"), "check"],
        cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, encoding="utf-8",
        timeout=60, creationflags=CREATE_NO_WINDOW, check=False,
    )
    assert p_pm.returncode == 0 and json.loads(p_pm.stdout).get("ok") is True, (
        f"pmest-master-gate check failed: {p_pm.stderr}\n{p_pm.stdout}"
    )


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
        test_10_shadow_centralize_copy_first_and_cutover_e2e,
        test_11_dual_guard_rail13_and_vault_secret_precommit_e2e,
        test_12_v33_css_plugins_rag_cascade_nudges_and_multiscanner,
        test_13_v34_free_api_zero_ollama_21plugins_and_yaml_gates,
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
