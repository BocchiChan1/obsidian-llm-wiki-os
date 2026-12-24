#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
1-Shot 7-Plane System Architecture Atlas & 4-Ring Core Protection renderer (`trag atlas` + `000-index.md` §3).
# NEW_TOOL_JUSTIFIED: Package submodule exposing single-screen live architecture map and 4-Ring protection contract.
"""
from __future__ import annotations

import json
import socket
from pathlib import Path
from typing import Any

from .schema import JSON_DIR_REL, META_JSON_PATH, VAULT_ROOT

RINGS_JSON_PATH: Path = (
    VAULT_ROOT / JSON_DIR_REL / ",.json.system-core-rings.json"
    if (VAULT_ROOT / JSON_DIR_REL / ",.json.system-core-rings.json").is_file()
    else VAULT_ROOT / JSON_DIR_REL / ",.json.system-core-rings.template.json"
)
ROUTER_CATALOG_PATH: Path = VAULT_ROOT / JSON_DIR_REL / ",.json.tool-router-catalog.json"


def load_system_rings() -> dict[str, Any]:
    if not RINGS_JSON_PATH.is_file():
        return {}
    try:
        data = json.loads(RINGS_JSON_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_router_catalog() -> list[dict[str, Any]]:
    if not ROUTER_CATALOG_PATH.is_file():
        return []
    try:
        data = json.loads(ROUTER_CATALOG_PATH.read_text(encoding="utf-8"))
        routes = data.get("routes") if isinstance(data, dict) else []
        if not isinstance(routes, list):
            return []
        return [r for r in routes if isinstance(r, dict)]
    except (OSError, ValueError):
        return []


def _probe_port(port: int, timeout: float = 0.25) -> bool:
    s = socket.socket()
    s.settimeout(timeout)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    except OSError:
        return False
    finally:
        s.close()


def get_atlas_payload(*, check_ports: bool = True) -> dict[str, Any]:
    cfg = load_system_rings()
    routes = load_router_catalog()
    meta: dict[str, Any] = {}
    if META_JSON_PATH.is_file():
        try:
            meta = json.loads(META_JSON_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}

    live_ports: dict[str, str] = {}
    if check_ports:
        for name, port in (
            ("vault_hub_17940", 17940),
            ("syncthing_8384", 8384),
            ("browseros_neo_9210", 9210),
            ("obsidian_ghost_27129", 27129),
            ("notebooklm_8766", 8766),
            ("comfyui_8188", 8188),
        ):
            live_ports[name] = "UP" if _probe_port(port) else "DOWN"

    return {
        "ok": bool(cfg),
        "updated_at": cfg.get("updated_at", ""),
        "principle": cfg.get("principle", ""),
        "rag_summary": {
            "total_docs": meta.get("total_docs", 0),
            "concept_keys": meta.get("concept_keys", 0),
            "grade_counts": meta.get("grade_counts", {}),
            "built_at_kst": meta.get("built_at_kst", ""),
        },
        "live_ports": live_ports,
        "planes": cfg.get("planes") or [],
        "rings": cfg.get("rings") or {},
        "data_lifecycle_domains": cfg.get("data_lifecycle_domains") or [],
        "extension_slots": cfg.get("extension_slots") or [],
        "essential_habits": cfg.get("essential_habits") or [],
        "mcp_servers": cfg.get("mcp_servers") or [],
        "runtime_status": cfg.get("runtime_status") or {},
        "routes": [
            {
                "id": r.get("id", ""),
                "plane_id": r.get("plane_id", ""),
                "shim": r.get("shim", ""),
                "aliases": r.get("aliases") or [],
                "utrskill_fid": r.get("utrskill_fid", ""),
                "mcp_servers": r.get("mcp_servers") or [],
            }
            for r in routes
        ],
        "ssot_path": f"{JSON_DIR_REL}/,.json.system-core-rings.json",
    }


def render_atlas_markdown() -> list[str]:
    """Render compact §3..§7 sections embedded directly inside `,.md.rag.registry.000-index.md`."""
    cfg = load_system_rings()
    if not cfg:
        return []
    lines: list[str] = [
        "",
        "### 3. 1-Shot 전체 시스템 아키텍처 지도 (7대 플레인 · `trag atlas --compact`)",
        "",
        f"- **원칙**: {cfg.get('principle', '')}",
        f"- **정본 JSON**: `{JSON_DIR_REL}/,.json.system-core-rings.json` · `{JSON_DIR_REL}/,.json.tool-router-catalog.json`",
        "",
        "| 플레인 | 헌법 | 역할 요약 | 대표 CLI | 상시/온디맨드 데몬 | 진단 명령 |",
        "|:---|:---|:---|:---|:---|:---|",
    ]
    for pl in cfg.get("planes") or []:
        clis = " · ".join(f"`{c}`" for c in (pl.get("clis") or [])) or "-"
        daemons = ", ".join(pl.get("live_daemons") or []) or "0-Daemon (CLI)"
        crefs = ", ".join(pl.get("constitution_refs") or []) or "-"
        lines.append(f"| **{pl['name']}** | {crefs} | {pl['role']} | {clis} | {daemons} | `{pl.get('doctor_cmd', '-')}` |")

    lines.extend([
        "",
        "### 4. 4-Ring 코어 보호 등급 & 개방형 혁신 경계 (Iron Core vs. Open Frontier)",
        "",
        "| 등급 | 보호 수준 | 최대 축소 | 자동 백업 | 대상 영역 |",
        "|:---|:---|---:|:---:|:---|",
    ])
    rings = cfg.get("rings") or {}
    for rk in ("RING0A_IMMUTABLE", "RING0B_KERNEL", "RING1_CONSERVATIVE", "RING2_STANDARD", "RING3_SANDBOX"):
        rv = rings.get(rk)
        if not isinstance(rv, dict):
            continue
        shr = "잠금(0%)" if rk == "RING0A_IMMUTABLE" else (
            "제한 없음(자유)" if rk == "RING3_SANDBOX" else f"-{int(float(rv.get('max_shrink_ratio', 0.65)) * 100)}%"
        )
        snap = "ON" if rv.get("auto_snapshot") else "-"
        pats = ", ".join(f"`{p}`" for p in (rv.get("patterns") or [])[:6])
        if len(rv.get("patterns") or []) > 6:
            pats += f" 외 {len(rv['patterns']) - 6}건"
        lines.append(f"| **{rv.get('label', rk)}** | {rv.get('policy', '')} | `{shr}` | `{snap}` | {pats} |")

    domains = cfg.get("data_lifecycle_domains") or []
    if domains:
        lines.extend([
            "",
            "#### 가변 도메인 데이터 수명주기 경계 (Ring 2 + `safety-governor.py` 런타임 게이트 · Ring 0A/3 분리)",
            "",
            "| 도메인 폴더 | 수명주기 계층 | Ring | 런타임 삭제·조건 보호 (`safety-governor.py`) |",
            "|:---|:---|:---|:---|",
        ])
        for dom in domains:
            guards = " · ".join(str(g) for g in (dom.get("runtime_guards") or [])[:2])
            lines.append(
                f"| `{dom.get('folder', '')}` | {dom.get('tier', '')} | `{dom.get('ring', 'RING2_STANDARD')}` | {guards} |"
            )

    lines.extend([
        "",
        "### 5. 코어 무수정 확장 슬롯 (Open-Closed 확장 포인트)",
        "",
        "| 강화 목표 | 건드리지 말아야 할 코어 | 대신 꽂아야 할 확장 슬롯 |",
        "|:---|:---|:---|",
    ])
    for sl in cfg.get("extension_slots") or []:
        lines.append(f"| {sl['goal']} | `{sl['avoid_mutating']}` | `{sl['plug_into']}` |")

    habits = cfg.get("essential_habits") or []
    if habits:
        lines.extend([
            "",
            "### 6. 상시 필수 행동 규율 (12대 핵심 불변식 · `trag atlas --habits`)",
            "",
            "| ID | 필수 행동 | 핵심 불변 규칙 | 대표 명령/앵커 | SSOT |",
            "|:---|:---|:---|:---|:---|",
        ])
        for hb in habits:
            lines.append(f"| `{hb['id']}` | **{hb['title']}** | {hb['rule']} | `{hb['anchor']}` | `{hb['ssot']}` |")

    mcps = cfg.get("mcp_servers") or []
    if mcps:
        lines.extend([
            "",
            "### 7. 통합 MCP 서버 브리지 (`trag atlas --mcp`)",
            "",
            "| MCP | 비용 | 도구 수 | agy 장착 / 클라이언트 | CLI 폴백 | 역할 |",
            "|:---|:---:|---:|:---|:---|:---|",
        ])
        for mc in mcps:
            clients = [str(c) for c in (mc.get("clients") or [])]
            agy_tag = "agy:MOUNTED" if "agy" in clients else "agy:CLI-fallback"
            cli_str = f"{agy_tag} ({','.join(clients)})" if clients else agy_tag
            fb = mc.get("cli_fallback") or mc.get("endpoint") or "-"
            lines.append(f"| `{mc['id']}` | `{mc['cost']}` | {mc['tools']} | {cli_str} | `{fb}` | {mc['role']} |")
    return lines


def _match_plane(pl: dict[str, Any], needle: str) -> bool:
    n = needle.strip().upper()
    pid = str(pl.get("id") or "").upper()
    if n.isdigit():
        return pid.startswith(f"P{n}_")
    if len(n) == 2 and n.startswith("P") and n[1].isdigit():
        return pid.startswith(f"{n}_")
    return n in pid or n in str(pl.get("name") or "").upper()


def _print_compact_atlas(data: dict[str, Any]) -> int:
    rs = data["rag_summary"]
    routes = data.get("routes") or []
    mcps = data.get("mcp_servers") or []
    habits = data.get("essential_habits") or []
    ports = " ".join(f"{k.split('_')[0]}:{k.split('_')[-1]}={v}" for k, v in (data.get("live_ports") or {}).items())
    print(f"=== VAULT 1-SHOT ATLAS ({rs.get('total_docs', 0)} docs | {rs.get('concept_keys', 0)} concepts | {len(routes)} routes | {len(mcps)} MCPs) ===")
    if ports:
        print(f"Ports: {ports}")
    print("[7 Planes -> CLIs | Routes]")
    for pl in data.get("planes") or []:
        pcode = str(pl.get("id") or "")[:2]
        crefs = ",".join(r.replace("Art. ", "A") for r in (pl.get("constitution_refs") or []))
        clis = ",".join(pl.get("clis") or [])
        pl_routes = [r["id"] for r in routes if r.get("plane_id") == pl.get("id")]
        rt_txt = f" | {','.join(pl_routes)}" if pl_routes else ""
        print(f"  {pcode}({crefs}) [{clis}]{rt_txt}")
    print("[12 Essential Habits]")
    for i in range(0, len(habits), 2):
        pair = habits[i : i + 2]
        parts = [f"{hb['id'].split('_')[0]}:{hb['title']}({hb['anchor'].split('·')[0].strip()})" for hb in pair]
        print("  " + " | ".join(parts))
    agy_mounted = [m for m in mcps if "agy" in (m.get("clients") or [])]
    other_mcps = [m for m in mcps if "agy" not in (m.get("clients") or [])]
    if agy_mounted:
        m_txt = ",".join(f"{m['id']}({m['cost']})" for m in agy_mounted)
        o_txt = ",".join(f"{m['id']}({m['cost']})" for m in other_mcps)
        print(f"[MCPs agy:MOUNTED({len(agy_mounted)})] {m_txt}")
        if o_txt:
            print(f"[MCPs CLI-Fallback/Other({len(other_mcps)})] {o_txt}")
    else:
        mcp_txt = ",".join(f"{m['id']}({m['cost']})" for m in mcps)
        print(f"[MCPs] {mcp_txt}")
    print("[Retired] Ollama, OpenDecider:8000, Harrier/LanceDB, stt-gpu, robocopy")
    print('[Zoom] tgovern route "<kw>" --compact | trag atlas --plane P1..P7|--habits|--mcp|--rings | trag "<q>" -g A')
    return 0


def print_atlas_cli(
    *,
    as_json: bool = False,
    compact: bool = False,
    plane: str = "",
    habits: bool = False,
    mcp: bool = False,
    rings: bool = False,
    no_ports: bool = False,
) -> int:
    data = get_atlas_payload(check_ports=not no_ports)
    if as_json:
        if plane:
            data["planes"] = [pl for pl in data["planes"] if _match_plane(pl, plane)]
            p_ids = {pl["id"] for pl in data["planes"]}
            data["routes"] = [r for r in data.get("routes") or [] if r.get("plane_id") in p_ids]
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0 if data.get("ok") else 1

    if compact:
        return _print_compact_atlas(data)

    if plane:
        matched = [pl for pl in data.get("planes") or [] if _match_plane(pl, plane)]
        if not matched:
            print(f"[ERROR] Unknown plane: {plane} (expected P1..P7)")
            return 1
        for pl in matched:
            print(f"=== {pl['name']} [{pl['id']}] ===")
            print(f"Role: {pl['role']}")
            print(f"Constitutions: {', '.join(pl.get('constitution_refs') or [])} | CLIs: {', '.join(pl.get('clis') or [])}")
            print(f"MCPs: {', '.join(pl.get('mcps') or []) or 'none'} | Daemons: {', '.join(pl.get('live_daemons') or []) or 'CLI-only'}")
            print(f"Doctor: {pl.get('doctor_cmd', '-')}")
            print("Core Paths:")
            for cp in pl.get("core_paths") or []:
                print(f"  - {cp}")
            pl_routes = [r for r in (data.get("routes") or []) if r.get("plane_id") == pl.get("id")]
            if pl_routes:
                print("Bound Routes (`tgovern route`):")
                for r in pl_routes:
                    al = f" ({','.join(r['aliases'][:5])})" if r.get("aliases") else ""
                    print(f"  - {r['id']}: `{r['shim']}`{al} [ssot:{r.get('utrskill_fid', '')}]")
        return 0

    if habits:
        print("=== ALWAYS-KNOWN ESSENTIAL BEHAVIORAL INVARIANTS (12 CORE HABITS) ===")
        for hb in data.get("essential_habits") or []:
            print(f"  - [{hb['id']}] {hb['title']} (SSOT: {hb['ssot']})")
            print(f"      Rule: {hb['rule']}")
            print(f"      Anchor: {hb['anchor']}")
        return 0

    if mcp:
        print("=== INTEGRATED MCP SERVERS & BRIDGES (agy Mounted vs CLI Fallback) ===")
        for mc in data.get("mcp_servers") or []:
            clients = [str(c) for c in (mc.get("clients") or [])]
            mount_tag = "agy:MOUNTED" if "agy" in clients else "agy:NOT_MOUNTED(CLI-fallback)"
            c_txt = ",".join(clients) if clients else "none"
            print(f"  - {mc['id']} [{mount_tag} | clients:{c_txt} | {mc['cost']} | {mc['tools']} tools | {mc['plane']}] -> {mc['endpoint']}")
            print(f"      {mc['role']}")
            if mc.get("cli_fallback"):
                print(f"      CLI fallback: {mc['cli_fallback']}")
        return 0

    if rings:
        print("=== 4-RING CORE PROTECTION & EXTENSION SLOTS ===")
        for rk in ("RING0A_IMMUTABLE", "RING0B_KERNEL", "RING1_CONSERVATIVE", "RING2_STANDARD", "RING3_SANDBOX"):
            rv = data["rings"].get(rk)
            if rv:
                print(f"  - {rv['label']}: {rv['policy']}")
        for dom in data.get("data_lifecycle_domains") or []:
            print(f"  - [Mutable] {dom.get('folder', '')} [{dom.get('tier', '')}] -> {dom.get('ring', 'RING2_STANDARD')}")
        print("\n[Extension Slots]")
        for sl in data.get("extension_slots") or []:
            print(f"  - {sl['goal']} -> {sl['plug_into']} (avoid: {sl['avoid_mutating']})")
        return 0

    rs = data["rag_summary"]
    print(f"=== VAULT 1-SHOT SYSTEM ATLAS ({rs.get('total_docs', 0)} docs | {rs.get('concept_keys', 0)} concepts | built {rs.get('built_at_kst', '')}) ===")
    if data.get("live_ports"):
        ports_str = " · ".join(f"{k}={v}" for k, v in data["live_ports"].items())
        print(f"Live Services: {ports_str}\n")
    print("[7 System Planes]")
    for pl in data["planes"]:
        clis = ", ".join(pl.get("clis") or [])
        print(f"  - {pl['name']}: {pl['role']}  [CLI: {clis}]")
    print("\n[4-Ring Core Protection]")
    for rk in ("RING0A_IMMUTABLE", "RING0B_KERNEL", "RING1_CONSERVATIVE", "RING2_STANDARD", "RING3_SANDBOX"):
        rv = data["rings"].get(rk)
        if rv:
            print(f"  - {rv['label']}: {rv['policy']}")
    domains = data.get("data_lifecycle_domains") or []
    if domains:
        print("\n[Mutable Data Lifecycle Domains (Ring 2 + safety-governor.py, NOT Ring 0A/3)]")
        for dom in domains:
            print(f"  - {dom.get('folder', '')} [{dom.get('tier', '')}] -> {dom.get('ring', 'RING2_STANDARD')}")
    print("\n[Extension Slots (Upgrade Without Breaking Core)]")
    for sl in data["extension_slots"]:
        print(f"  - {sl['goal']} -> {sl['plug_into']} (avoid: {sl['avoid_mutating']})")
    print("\n[Progressive Disclosure Flags] --compact (<=2.5KB 1-shot) | --plane P1..P7 | --habits | --mcp | --rings | --no-ports")
    return 0
