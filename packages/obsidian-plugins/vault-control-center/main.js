'use strict';

const { Plugin, ItemView, Notice, Platform, setIcon } = require('obsidian');

const VIEW_TYPE = 'vault-control-center-view';

const MASTER_REL_PY = '900.maintenance/910.Codey/912.Vein/912-001.py/,.py.master.supervisor.py';
const FLEET_REL_PY = '900.maintenance/910.Codey/912.Vein/912-001.py/,.py.fleet.supervisor.py';
const MISSION_APP_REL_PY = '900.maintenance/910.Codey/912.Vein/912-001.py/,.py.app.vault-mission-control.py';
const UNIFIED_APP_REL_PY = '900.maintenance/910.Codey/912.Vein/912-001.py/,.py.app.unified-control-center.py';

const CACHE_PRIMARY = 'vault_mission_control_state.json';
const CACHE_FALLBACK_UNIFIED = 'vault_unified_systems_state.json';
const CACHE_FALLBACK_FLEET = 'vault_maint_fleet_state.json';
const WATCHED_CACHE_FILES = new Set([
  CACHE_PRIMARY,
  CACHE_FALLBACK_UNIFIED,
  CACHE_FALLBACK_FLEET,
]);

const MOBILE_BOARD_CANDIDATES = [
  '900.Maintenance/930.Agent/931.Session/931-001.multi-cli/,.multi-cli.mission-control-stat.md',
  '900.Maintenance/930.Agent/931.Session/931-001.multi-cli/,.multi-cli.unified-stat.md',
  '900.Maintenance/930.Agent/931.Session/931-001.multi-cli/,.multi-cli.fleet-stat.md',
  '900.maintenance/930.agent/931.Session/931-001.multi-cli/,.multi-cli.mission-control-stat.md',
  '900.maintenance/930.agent/931.Session/931-001.multi-cli/,.multi-cli.unified-stat.md',
  '900.maintenance/930.agent/931.Session/931-001.multi-cli/,.multi-cli.fleet-stat.md',
];

const GROUP_DEFS = [
  { id: 'all', label: '전체' },
  { id: 'command', label: '지휘' },
  { id: 'core_ops', label: '코어운영' },
  { id: 'ai_agents', label: 'AI·에이전트' },
  { id: 'knowledge', label: '지식·학업' },
  { id: 'life', label: '라이프·시장' },
];

const THEME_META = {
  overview: { short: '총괄', ko: '총괄 지휘 데크', icon: 'layout-dashboard', group: 'command' },
  sync: { short: '동기화', ko: '동기화 · 가디언', icon: 'refresh-cw', group: 'core_ops' },
  harden: { short: '유지보수', ko: '볼트 유지보수 · 면역', icon: 'shield-check', group: 'core_ops' },
  opt: { short: '최적화', ko: '업데이트 · 전역 최적화', icon: 'zap', group: 'core_ops' },
  host: { short: '호스트', ko: 'Windows 호스트 · 스케줄', icon: 'monitor', group: 'core_ops' },
  obsidian: { short: '옵시디언', ko: '옵시디언 · 시각 UI', icon: 'layers', group: 'core_ops' },
  multi_cli: { short: 'Multi-CLI', ko: '멀티 CLI 에이전트', icon: 'cpu', group: 'ai_agents' },
  image: { short: 'AI이미지', ko: 'AI 이미지 · 무료 GPU', icon: 'image', group: 'ai_agents' },
  exp: { short: '실험·평가', ko: '실험 · 하이브리드 검증', icon: 'flask-conical', group: 'ai_agents' },
  wiki: { short: 'LLM-Wiki', ko: '지식 · LLM-Wiki', icon: 'book-open', group: 'knowledge' },
  memory: { short: '기억·SR', ko: '장기기억 · MAMS · SR', icon: 'brain', group: 'knowledge' },
  university: { short: '학습·과제', ko: '학습 · 연구 · 과제', icon: 'graduation-cap', group: 'knowledge' },
  life_media: { short: '라이프', ko: '피드 · 미디어 · 공간', icon: 'radio', group: 'life' },
  market: { short: '마켓', ko: '마켓 · 퀀트', icon: 'trending-up', group: 'life' },
};

const LEGACY_DOMAIN_META = {
  tsync: { short: '동기화', ko: '동기화 (12엔진)', icon: 'refresh-cw', group: 'core_ops' },
  tmaint: { short: '유지보수', ko: '볼트 유지보수', icon: 'shield-check', group: 'core_ops' },
  tsched: { short: '스케줄', ko: '스케줄러 · 데몬', icon: 'monitor', group: 'core_ops' },
  tdoc: { short: '문서·스킬', ko: '문서 · YAML · 스킬', icon: 'book-open', group: 'knowledge' },
  tplugin: { short: '플러그인', ko: '플러그인 · CSS', icon: 'layers', group: 'core_ops' },
  tai: { short: '로컬AI', ko: 'LLM-Wiki · AI', icon: 'cpu', group: 'ai_agents' },
  tsec: { short: '보안·백업', ko: '보안 · 백업 · 복구', icon: 'shield-check', group: 'core_ops' },
  tdev: { short: '코드품질', ko: '코드품질 · 폴리글랏', icon: 'zap', group: 'ai_agents' },
};

const UNIFIED_GROUP_MAP = {
  maint: 'core_ops',
  ai: 'ai_agents',
  knowledge: 'knowledge',
  ops: 'life',
  command: 'command',
  core_ops: 'core_ops',
  ai_agents: 'ai_agents',
  life: 'life',
};

const DEFAULT_SETTINGS = {
  headerCollapsed: true,
  alertsOnly: false,
  planOpen: false,
  selectedTheme: 'overview',
  selectedGroup: 'all',
  searchQuery: '',
  mobileRawMode: false,
  mobileSelectedId: '',
};

function getNodeModules() {
  if (Platform.isMobileApp) return null;
  try {
    return { fs: require('fs'), path: require('path'), cp: require('child_process') };
  } catch (_err) {
    return null;
  }
}

function killChildTree(nm, child) {
  if (!child) return;
  const alreadyExited = (child.exitCode !== null && child.exitCode !== undefined)
    || (child.signalCode !== null && child.signalCode !== undefined);
  if (alreadyExited) return;
  const pid = Number(child.pid);
  if (process.platform === 'win32' && nm && nm.cp && Number.isInteger(pid) && pid > 0 && pid !== process.pid) {
    try {
      const killer = nm.cp.spawn('taskkill', ['/PID', String(pid), '/T', '/F'], {
        windowsHide: true,
        stdio: 'ignore',
      });
      if (killer && typeof killer.on === 'function') killer.on('error', () => {});
      if (killer && typeof killer.unref === 'function') killer.unref();
    } catch (_err) { /* fallback to child.kill */ }
  }
  try {
    if (typeof child.kill === 'function') child.kill();
  } catch (_err) { /* ignore */ }
}

function stateClass(st) {
  const s = String(st || '').toUpperCase();
  if (s === 'OK' || s === 'ACTIVE' || s === 'SYNCING' || s === 'HEALTHY' || s === 'NORMAL') return 'ok';
  if (s === 'DOWN' || s === 'ERROR' || s === 'FAIL' || s === 'CRITICAL') return 'down';
  return 'warn';
}

function clampPct(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return 0;
  return Math.max(0, Math.min(100, n));
}

function fmtNum(v) {
  const n = Number(v);
  return Number.isFinite(n) ? n.toLocaleString('en-US') : String(v ?? '-');
}

function shortKst(ts) {
  const s = String(ts || '').trim();
  if (!s) return '-';
  const m = s.match(/(\d{2}-\d{2})[T ](\d{2}:\d{2}(?::\d{2})?)/);
  return m ? `${m[1]} ${m[2]}` : s;
}

function shortUtrLabel(relPath) {
  const base = String(relPath || '').replace(/\\/g, '/').split('/').pop() || '';
  return base.replace(/^,\.utrskill\./i, '').replace(/\.md$/i, '') || base;
}

function safeSetIcon(el, iconName, fallbackName) {
  try {
    setIcon(el, iconName || fallbackName || 'circle');
  } catch (_err) {
    try { setIcon(el, fallbackName || 'circle'); } catch (_e2) { /* ignore */ }
  }
}

function runSafely(fn, label) {
  try {
    const res = fn();
    if (res && typeof res.then === 'function') {
      res.catch((err) => {
        if (label) new Notice(`${label} 오류: ${String(err && err.message ? err.message : err)}`);
      });
    }
  } catch (err) {
    if (label) new Notice(`${label} 오류: ${String(err && err.message ? err.message : err)}`);
  }
}

function copyText(text, label) {
  const txt = String(text || '');
  if (!txt) {
    new Notice('복사할 내용이 없습니다.');
    return;
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(txt).then(
      () => new Notice(`${label} 복사됨`),
      () => new Notice(`${label} 복사 실패`)
    );
  } else {
    new Notice('클립보드 API를 사용할 수 없습니다.');
  }
}

function themeShortLabel(theme) {
  const id = theme && theme.theme_id ? String(theme.theme_id) : '';
  if (THEME_META[id]) return THEME_META[id].short;
  if (LEGACY_DOMAIN_META[id]) return LEGACY_DOMAIN_META[id].short;
  if (theme && theme.short_label) return String(theme.short_label);
  return String((theme && theme.label) || id || '-');
}

function themeDisplayLabel(theme) {
  const id = theme && theme.theme_id ? String(theme.theme_id) : '';
  if (THEME_META[id]) return THEME_META[id].ko;
  if (LEGACY_DOMAIN_META[id]) return LEGACY_DOMAIN_META[id].ko;
  return String((theme && theme.label) || id || '-');
}

function themeIconName(theme) {
  const id = theme && theme.theme_id ? String(theme.theme_id) : '';
  if (theme && theme.icon) return String(theme.icon);
  if (THEME_META[id]) return THEME_META[id].icon;
  if (LEGACY_DOMAIN_META[id]) return LEGACY_DOMAIN_META[id].icon;
  return 'activity';
}

function normalizeUnit(raw, defaultCli) {
  const u = raw || {};
  const st = String(u.status || u.state || 'WARN').toUpperCase();
  let actions = [];
  if (Array.isArray(u.actions)) {
    actions = u.actions.map((a) => String(a).toLowerCase());
  } else {
    if (u.has_run || u.can_run) actions.push('run');
    if (u.has_heal || u.can_heal) actions.push('heal');
  }
  const issuesTxt = Array.isArray(u.issues) && u.issues.length ? u.issues.join(' | ') : '';
  const detail = String(u.detail || issuesTxt || u.summary || '').trim();
  return {
    id: String(u.id || u.unit_id || 'unit'),
    label: String(u.label || u.name || u.id || u.unit_id || ''),
    cli: String(u.cli || defaultCli || 'sys'),
    tier: String(u.tier || ''),
    status: st,
    metric: String(u.metric || (u.detail && u.summary ? u.summary : '') || '').trim(),
    detail,
    actions,
  };
}

function buildAlertsPlan(themes) {
  const plan = [];
  for (const t of themes) {
    for (const u of t.units || []) {
      const cls = stateClass(u.status);
      if (cls === 'ok') continue;
      const action = u.actions.includes('heal') ? 'heal' : (u.actions.includes('run') ? 'run' : '');
      plan.push({
        theme_id: t.theme_id,
        theme_short: themeShortLabel(t),
        priority: cls === 'down' ? 'P1' : 'P2',
        status: u.status,
        cli: u.cli,
        unit_id: u.id,
        label: u.label,
        action,
        detail: u.detail || u.metric || u.status,
        cmd: action ? `tmaster run-unit ${u.cli} ${action} ${u.id}` : `${u.cli} stat`,
      });
    }
  }
  plan.sort((a, b) => (a.priority === b.priority ? 0 : (a.priority === 'P1' ? -1 : 1)));
  return plan;
}

function normalizeMissionState(raw, sourceFile) {
  if (!raw || typeof raw !== 'object') return null;

  // 1) Primary v2.0 14-theme schema
  if (String(raw.schema_version) === '2.0' && Array.isArray(raw.themes)) {
    const themes = raw.themes.map((t) => {
      const tid = String(t.theme_id || 'unknown');
      const meta = THEME_META[tid] || {};
      const clis = Array.isArray(t.clis) ? t.clis.map(String) : [];
      const units = (Array.isArray(t.units) ? t.units : []).map((u) => normalizeUnit(u, clis[0] || tid));
      const okC = Number.isFinite(Number(t.ok_count)) ? Number(t.ok_count) : units.filter((u) => stateClass(u.status) === 'ok').length;
      const downC = Number.isFinite(Number(t.down_count)) ? Number(t.down_count) : units.filter((u) => stateClass(u.status) === 'down').length;
      const warnC = Number.isFinite(Number(t.warn_count)) ? Number(t.warn_count) : Math.max(0, units.length - okC - downC);
      return {
        theme_id: tid,
        group: String(t.group || meta.group || 'core_ops'),
        label: String(t.label || meta.ko || tid),
        short_label: meta.short || String(t.label || tid),
        icon: String(t.icon || meta.icon || 'activity'),
        utrskill_ids: Array.isArray(t.utrskill_ids) ? t.utrskill_ids.map(String) : [],
        utrskill_paths: Array.isArray(t.utrskill_paths) ? t.utrskill_paths.map((p) => String(p).replace(/\\/g, '/')) : [],
        clis,
        stat_board_rel: t.stat_board_rel ? String(t.stat_board_rel).replace(/\\/g, '/') : '',
        status: String(t.status || (downC > 0 ? 'DOWN' : (warnC > 0 ? 'WARN' : 'OK'))).toUpperCase(),
        score: clampPct(t.score ?? 0),
        ok_count: okC,
        warn_count: warnC,
        down_count: downC,
        summary: String(t.summary || `${okC}/${units.length} healthy`),
        updated_kst: String(t.updated_kst || raw.updated_kst || ''),
        units,
        deep_payload: (t.deep_payload && typeof t.deep_payload === 'object') ? t.deep_payload : null,
      };
    });

    const ov = raw.overall || {};
    const totalUnits = Number.isFinite(Number(ov.total_units))
      ? Number(ov.total_units)
      : themes.reduce((acc, t) => acc + t.units.length, 0);
    const overall = {
      score: clampPct(ov.score ?? 0),
      ok: Number.isFinite(Number(ov.ok)) ? Number(ov.ok) : themes.filter((t) => stateClass(t.status) === 'ok').length,
      warn: Number.isFinite(Number(ov.warn)) ? Number(ov.warn) : themes.filter((t) => stateClass(t.status) === 'warn').length,
      down: Number.isFinite(Number(ov.down)) ? Number(ov.down) : themes.filter((t) => stateClass(t.status) === 'down').length,
      total_themes: Number.isFinite(Number(ov.total_themes)) ? Number(ov.total_themes) : themes.length,
      total_units: totalUnits,
    };

    return {
      schema_version: '2.0',
      source_file: sourceFile || CACHE_PRIMARY,
      updated_kst: String(raw.updated_kst || ''),
      overall,
      themes,
      remediation_plan: buildAlertsPlan(themes),
      ai_brief: raw.ai_brief ? String(raw.ai_brief) : null,
    };
  }

  // 2) Fallback 1: Unified systems state JSON (10 themes with nested domains)
  if (Array.isArray(raw.themes) && raw.themes.length > 0) {
    const themes = raw.themes.map((t) => {
      const tid = String(t.theme_id || 'theme');
      const doms = Array.isArray(t.domains) ? t.domains : [];
      const clis = doms.map((d) => String(d.cli || '')).filter(Boolean);
      const units = [];
      let boardRel = '';
      for (const d of doms) {
        if (!boardRel && d.board_rel) boardRel = String(d.board_rel).replace(/\\/g, '/');
        for (const u of (Array.isArray(d.units) ? d.units : [])) {
          units.push(normalizeUnit(u, d.cli));
        }
      }
      const utrPaths = [];
      const utrIds = [];
      if (t.utrskill && t.utrskill.primary) {
        if (t.utrskill.primary.rel_path) utrPaths.push(String(t.utrskill.primary.rel_path).replace(/\\/g, '/'));
        if (t.utrskill.primary.file_id) utrIds.push(String(t.utrskill.primary.file_id));
      }
      if (t.utrskill && Array.isArray(t.utrskill.secondary)) {
        for (const sec of t.utrskill.secondary) {
          if (sec && sec.rel_path) utrPaths.push(String(sec.rel_path).replace(/\\/g, '/'));
          if (sec && sec.file_id) utrIds.push(String(sec.file_id));
        }
      }
      const okC = Number.isFinite(Number(t.units_ok)) ? Number(t.units_ok) : units.filter((u) => stateClass(u.status) === 'ok').length;
      const downC = units.filter((u) => stateClass(u.status) === 'down').length;
      const warnC = Math.max(0, (Number(t.units_alert) || (units.length - okC)) - downC);
      return {
        theme_id: tid,
        group: UNIFIED_GROUP_MAP[String(t.group || '')] || 'core_ops',
        label: String(t.label || tid),
        short_label: String(t.short_label || t.label || tid),
        icon: String(t.icon || 'activity'),
        utrskill_ids: utrIds,
        utrskill_paths: utrPaths,
        clis,
        stat_board_rel: boardRel,
        status: String(t.state || t.status || 'OK').toUpperCase(),
        score: clampPct(t.health_score ?? t.score ?? 0),
        ok_count: okC,
        warn_count: warnC,
        down_count: downC,
        summary: `${okC}/${Number(t.units_total || units.length)} healthy`,
        updated_kst: String(raw.timestamp_kst || ''),
        units,
        deep_payload: null,
      };
    });

    const sum = raw.summary || {};
    const overall = {
      score: clampPct(raw.overall_health_score ?? 0),
      ok: themes.filter((t) => stateClass(t.status) === 'ok').length,
      warn: themes.filter((t) => stateClass(t.status) === 'warn').length,
      down: themes.filter((t) => stateClass(t.status) === 'down').length,
      total_themes: themes.length,
      total_units: Number(sum.units_total || themes.reduce((a, t) => a + t.units.length, 0)),
    };

    const rawPlan = Array.isArray(raw.global_remediation_plan)
      ? raw.global_remediation_plan.map((item) => ({
          theme_id: String(item.domain || ''),
          theme_short: String(item.domain || ''),
          priority: String(item.priority || 'P2'),
          status: item.priority === 'P1' ? 'DOWN' : 'WARN',
          cli: String(item.domain || ''),
          unit_id: String(item.unit_id || ''),
          label: String(item.unit_id || ''),
          action: String(item.action || ''),
          detail: String(item.reason || ''),
          cmd: String(item.cmd || ''),
        }))
      : buildAlertsPlan(themes);

    return {
      schema_version: 'unified',
      source_file: sourceFile || CACHE_FALLBACK_UNIFIED,
      updated_kst: String(raw.timestamp_kst || ''),
      overall,
      themes,
      remediation_plan: rawPlan,
      ai_brief: raw.global_ai_brief ? String(raw.global_ai_brief) : null,
    };
  }

  // 3) Fallback 2: Legacy fleet v1 state JSON (8 domains)
  if (Array.isArray(raw.domains)) {
    const themes = raw.domains.map((d) => {
      const cli = String(d.cli_name || 'sys');
      const meta = LEGACY_DOMAIN_META[cli] || {};
      const units = (Array.isArray(d.units) ? d.units : []).map((u) => normalizeUnit(u, cli));
      const okC = units.filter((u) => stateClass(u.status) === 'ok').length;
      const downC = units.filter((u) => stateClass(u.status) === 'down').length;
      const warnC = Math.max(0, units.length - okC - downC);
      return {
        theme_id: cli,
        group: meta.group || 'core_ops',
        label: meta.ko || String(d.short_name || d.title || cli),
        short_label: meta.short || String(d.short_name || cli),
        icon: meta.icon || 'shield-check',
        utrskill_ids: [],
        utrskill_paths: [],
        clis: [cli],
        stat_board_rel: '',
        status: String(d.state || 'WARN').toUpperCase(),
        score: clampPct(d.health_score ?? 0),
        ok_count: okC,
        warn_count: warnC,
        down_count: downC,
        summary: `${okC}/${units.length} healthy`,
        updated_kst: String(raw.timestamp_kst || ''),
        units,
        deep_payload: null,
      };
    });

    const sum = raw.summary || {};
    const overall = {
      score: clampPct(raw.health_score ?? 0),
      ok: Number.isFinite(Number(sum.domains_ok)) ? Number(sum.domains_ok) : themes.filter((t) => stateClass(t.status) === 'ok').length,
      warn: Number.isFinite(Number(sum.domains_warn)) ? Number(sum.domains_warn) : themes.filter((t) => stateClass(t.status) === 'warn').length,
      down: Number.isFinite(Number(sum.domains_down)) ? Number(sum.domains_down) : themes.filter((t) => stateClass(t.status) === 'down').length,
      total_themes: themes.length,
      total_units: Number(sum.units_total || themes.reduce((a, t) => a + t.units.length, 0)),
    };

    const rawPlan = Array.isArray(raw.remediation_plan)
      ? raw.remediation_plan.map((item) => ({
          theme_id: String(item.domain || ''),
          theme_short: String(item.domain || ''),
          priority: item.safety_tier === 'ELEVATED_MANUAL' ? 'P1' : 'P2',
          status: item.safety_tier || 'WARN',
          cli: String(item.domain || ''),
          unit_id: String(item.unit_id || ''),
          label: String(item.unit_id || ''),
          action: '',
          detail: Array.isArray(item.issues) ? item.issues.join(' | ') : '',
          cmd: String(item.cli_shortcut || ''),
        }))
      : buildAlertsPlan(themes);

    return {
      schema_version: 'fleet-v1',
      source_file: sourceFile || CACHE_FALLBACK_FLEET,
      updated_kst: String(raw.timestamp_kst || ''),
      overall,
      themes,
      remediation_plan: rawPlan,
      ai_brief: raw.ai_brief ? String(raw.ai_brief) : null,
    };
  }

  return null;
}

function buildLocalAiBrief(state, themeId) {
  if (!state) return '';
  const target = String(themeId || 'all');
  if (target !== 'all') {
    const t = (state.themes || []).find((x) => x.theme_id === target);
    if (t) {
      const lines = [
        `THEME [${t.theme_id}] ${t.label} score=${t.score}% status=${t.status} (${t.updated_kst || state.updated_kst || '-'})`,
        `UTRSKILLS: ${(t.utrskill_ids || []).join(', ') || '-'} | CLIS: ${(t.clis || []).join(', ') || '-'}`,
        `SUMMARY: ${t.summary || `${t.ok_count}/${t.units.length} healthy`}`,
      ];
      const alerts = (t.units || []).filter((u) => stateClass(u.status) !== 'ok');
      if (alerts.length > 0) {
        lines.push('ALERTS:');
        for (const u of alerts.slice(0, 8)) {
          lines.push(`- ${u.cli}.${u.id} [${u.status}]: ${u.detail || u.metric || u.status}`);
        }
      }
      return lines.join('\n');
    }
  }
  if (state.ai_brief && target === 'all') return state.ai_brief;
  const ov = state.overall || {};
  const healthy = (state.themes || []).filter((t) => stateClass(t.status) === 'ok').map((t) => t.theme_id);
  const alerts = (state.themes || []).filter((t) => stateClass(t.status) !== 'ok');
  const lines = [
    `VAULT_MISSION_CONTROL v${state.schema_version} [${state.updated_kst || '-'}] score=${ov.score || 0}% themes=${ov.total_themes || 0} (ok=${ov.ok || 0} warn=${ov.warn || 0} down=${ov.down || 0}) units=${ov.total_units || 0}`,
    `HEALTHY(${healthy.length}): ${healthy.join(', ') || 'none'}`,
  ];
  if (alerts.length > 0) {
    lines.push('ALERTS:');
    for (const t of alerts) {
      lines.push(`- ${t.theme_id} [${t.score}% ${t.status}]: ${t.summary}`);
    }
  }
  lines.push('CMDS: tmaster stat | tmaster theme <id> --json | tmaster ai-brief [--theme <id>] | tmaster run-unit <cli> <run|heal> <unit>');
  return lines.join('\n');
}

function parseMobileBoard(text, boardRel) {
  const raw = String(text || '');
  const boardName = String(boardRel || '').split('/').pop() || 'board';
  const result = { boardName, headerLine: '', overallScore: null, items: [], normalized: null, rawText: raw };
  if (!raw.trim()) return result;

  // 1) Try embedded JSON block (mission-control-json or unified-stat-json)
  const jsonMatch = raw.match(/```(?:mission-control-json|unified-stat-json)\s*\n([\s\S]*?)\n```/i);
  if (jsonMatch && jsonMatch[1]) {
    try {
      const parsed = JSON.parse(jsonMatch[1].trim());
      const norm = normalizeMissionState(parsed, boardName);
      if (norm && norm.themes.length > 0) {
        result.normalized = norm;
        result.overallScore = norm.overall.score;
        result.headerLine = `${norm.updated_kst || ''} · ${norm.overall.score}%`;
        result.items = norm.themes.map((t) => ({
          id: t.theme_id,
          label: themeShortLabel(t),
          fullLabel: themeDisplayLabel(t),
          status: t.status,
          score: `${t.score}%`,
          counts: `${t.ok_count}/${t.units.length || (t.ok_count + t.warn_count + t.down_count)}`,
          clis: (t.clis || []).join(', '),
          detail: t.summary || '',
          utrskill_paths: t.utrskill_paths || [],
          units: t.units || [],
        }));
        return result;
      }
    } catch (_err) { /* fallback to line parser */ }
  }

  // 2) Extract markdown heading line
  const headingMatch = raw.match(/^###\s+(.+)$/m);
  if (headingMatch) result.headerLine = headingMatch[1].trim();
  const scoreMatch = raw.match(/\*\*(\d+)%\*\*|score=(\d+)%/);
  if (scoreMatch) result.overallScore = Number(scoreMatch[1] || scoreMatch[2]);

  // 3) Parse markdown pipe table rows
  const lines = raw.split(/\r?\n/);
  for (const line of lines) {
    const trimmed = line.trim();
    if (!trimmed.startsWith('|') || !trimmed.endsWith('|')) continue;
    const cols = trimmed.slice(1, -1).split('|').map((c) => c.trim().replace(/\*\*/g, ''));
    if (cols.length < 4) continue;
    if (/^:?-{2,}:?$/.test(cols[0]) || cols[0] === '테마' || cols[0].toLowerCase() === 'theme') continue;
    const st = cols[1].toUpperCase();
    if (!/(OK|WARN|DOWN|ACTIVE|ERROR)/.test(st)) continue;
    result.items.push({
      id: cols[0],
      label: cols[0],
      fullLabel: cols[0],
      status: st,
      score: cols[2] || '',
      counts: cols[3] || '',
      clis: cols[5] || cols[4] || '',
      detail: cols.slice(4).filter(Boolean).join(' · '),
      utrskill_paths: [],
      units: [],
    });
  }

  // 4) Fallback: parse compact bullet snapshot lines ("- tsync | T1-CORE | DOWN | ...")
  if (result.items.length === 0) {
    for (const line of lines) {
      const m = line.match(/^-\s+([a-zA-Z0-9_-]+)\s*\|\s*([^|]+)\|\s*(OK|WARN|DOWN|ACTIVE|ERROR)\s*\|(.*)$/i);
      if (!m) continue;
      const parts = m[4].split('|').map((s) => s.trim());
      result.items.push({
        id: m[1].trim(),
        label: m[1].trim(),
        fullLabel: m[1].trim(),
        status: m[3].toUpperCase(),
        score: parts[1] || '',
        counts: m[2].trim(),
        clis: m[1].trim(),
        detail: parts.slice(2).filter(Boolean).join(' · '),
        utrskill_paths: [],
        units: [],
      });
    }
  }
  return result;
}

class VaultControlCenterView extends ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.mainBodyEl = null;
    this.searchInputEl = null;
    this.searchSaveTimer = null;
  }

  getViewType() { return VIEW_TYPE; }
  getDisplayText() { return '미션 관제 센터'; }
  getIcon() { return 'shield-check'; }

  async onOpen() {
    this.render();
    if (!this.plugin.statePayload && !this.plugin.mobileBoardText) {
      try {
        await this.plugin.loadCachedState(true);
      } catch (_err) { /* ignore initial load failure */ }
    }
  }

  onClose() {
    if (this.searchSaveTimer) {
      clearTimeout(this.searchSaveTimer);
      this.searchSaveTimer = null;
    }
  }

  getActualThemeId(sel) {
    if (!sel || sel === 'overview') return 'overview';
    if (sel === 'overview_focus') return 'overview';
    return sel;
  }

  render() {
    const root = this.containerEl.children[1];
    if (!root) return;
    root.empty();
    root.addClass('vcc-root');

    if (Platform.isMobileApp) {
      this.renderMobile(root);
      return;
    }

    const state = this.plugin.statePayload;
    const s = this.plugin.settings;
    const ov = (state && state.overall) || {};
    const score = state ? Number(ov.score || 0) : 0;
    const overallCls = !state
      ? 'warn'
      : (ov.down > 0 ? 'down' : (ov.warn > 0 || score < 90 ? 'warn' : 'ok'));

    // 1) Compact collapsible 1-line top bar
    const topBar = root.createDiv({ cls: 'vcc-topbar' });
    const titleGrp = topBar.createDiv({ cls: 'vcc-title-grp' });
    titleGrp.createSpan({ cls: `vcc-score-pill vcc-st-${overallCls}`, text: state ? `${score}%` : '--%' });
    titleGrp.createSpan({ cls: 'vcc-title', text: '미션 관제' });
    if (state) {
      titleGrp.createSpan({
        cls: 'vcc-mini-counts',
        text: `${ov.ok || 0}/${ov.total_themes || 0} 정상 · ${ov.total_units || 0}유닛`,
      });
    }

    const qBtns = topBar.createDiv({ cls: 'vcc-quick-btns' });
    const isOverviewMode = s.selectedTheme === 'overview';
    const refreshTip = isOverviewMode
      ? '전체 14테마 새로고침 (tmaster stat --ai)'
      : `현재 테마 새로고침 (tmaster theme ${this.getActualThemeId(s.selectedTheme)})`;
    this.addIconBtn(
      qBtns,
      'refresh-cw',
      refreshTip,
      () => this.plugin.refreshActiveOrAll(),
      this.plugin.isBusy ? 'vcc-spin' : ''
    );
    this.addIconBtn(
      qBtns,
      'bot',
      isOverviewMode ? '전체 AI 브리핑 복사' : '현재 테마 AI 브리핑 복사',
      () => this.plugin.copyAiBrief(isOverviewMode ? 'all' : this.getActualThemeId(s.selectedTheme))
    );
    this.addIconBtn(
      qBtns,
      'external-link',
      '독립 데스크톱 앱 실행 (tmission desktop)',
      () => this.plugin.launchDesktopApp()
    );
    this.addIconBtn(
      qBtns,
      s.headerCollapsed ? 'chevron-down' : 'chevron-up',
      s.headerCollapsed ? '제어 도구 펼치기' : '제어 도구 접기',
      async () => {
        s.headerCollapsed = !s.headerCollapsed;
        await this.plugin.saveSettings();
        this.render();
      }
    );

    // 2) Collapsible toolbar drawer (progress, meta, buttons, search)
    if (!s.headerCollapsed) {
      this.renderToolbarDrawer(root, state, s, ov, score, overallCls);
    }

    // 3) Busy banner & command output box
    if (this.plugin.busyLabel) {
      root.createDiv({ cls: 'vcc-busy-banner', text: `실행 중: ${this.plugin.busyLabel} ...` });
    }
    if (this.plugin.lastActionOutput) {
      this.renderActionOutput(root, this.plugin.lastActionOutput);
    }

    if (!state || !Array.isArray(state.themes) || state.themes.length === 0) {
      const empty = root.createDiv({ cls: 'vcc-empty' });
      empty.createDiv({ text: '캐시된 미션 관제 상태 파일이 아직 없습니다.' });
      this.addTextBtn(empty, '지금 전체 14테마 스캔 (tmaster stat --ai)', 'vcc-btn-primary', () => this.plugin.runMasterRefreshAll());
      return;
    }

    // 4) Selectable 14-Theme Switcher (group filter + theme pills)
    this.renderThemeSwitcher(root, state, s);

    // 5) Dedicated content container (so live search updates without losing input focus)
    this.mainBodyEl = root.createDiv({ cls: 'vcc-main-body' });
    this.renderMainBody();
  }

  renderToolbarDrawer(root, state, s, ov, score, overallCls) {
    const drawer = root.createDiv({ cls: 'vcc-toolbar-drawer' });
    if (state) {
      const barFill = drawer.createDiv({ cls: 'vcc-meter-wrap' }).createDiv({ cls: `vcc-meter-fill vcc-st-${overallCls}` });
      barFill.style.width = `${clampPct(score)}%`;
      drawer.createDiv({
        cls: 'vcc-meta-line',
        text: `갱신 ${shortKst(state.updated_kst)} · 정상 ${ov.ok || 0} / 경고 ${ov.warn || 0} / 장애 ${ov.down || 0} · 유닛 ${ov.total_units || 0}개 · v${state.schema_version}`,
      });
    }

    const row = drawer.createDiv({ cls: 'vcc-action-row' });
    this.addTextBtn(row, s.alertsOnly ? '이상만: ON' : '이상만: OFF', s.alertsOnly ? 'vcc-btn-active' : '', async () => {
      s.alertsOnly = !s.alertsOnly;
      await this.plugin.saveSettings();
      this.render();
    });
    this.addTextBtn(row, '전체 14테마 스캔', '', () => this.plugin.runMasterRefreshAll());
    this.addTextBtn(row, '안전치유 미리보기 (tfleet)', '', () => this.plugin.runHealAll(true));
    this.addTextBtn(row, '메인 탭으로 열기', '', () => this.plugin.activateView('tab'));

    const searchWrap = drawer.createDiv({ cls: 'vcc-search-wrap' });
    safeSetIcon(searchWrap.createSpan({ cls: 'vcc-search-ico' }), 'search');
    const inp = searchWrap.createEl('input', {
      cls: 'vcc-search-input',
      type: 'text',
      placeholder: '테마 · 유닛 · CLI 검색...',
    });
    inp.value = s.searchQuery || '';
    this.searchInputEl = inp;
    inp.addEventListener('input', () => {
      s.searchQuery = inp.value;
      this.renderMainBody();
      if (this.searchSaveTimer) clearTimeout(this.searchSaveTimer);
      this.searchSaveTimer = setTimeout(() => {
        this.searchSaveTimer = null;
        runSafely(() => this.plugin.saveSettings());
      }, 400);
    });
    if (s.searchQuery) {
      this.addIconBtn(searchWrap, 'x', '검색 지우기', async () => {
        s.searchQuery = '';
        await this.plugin.saveSettings();
        this.render();
      }, 'vcc-search-clear');
    }
  }

  renderThemeSwitcher(root, state, s) {
    const switcher = root.createDiv({ cls: 'vcc-switcher' });

    // Group filter row
    const grpRow = switcher.createDiv({ cls: 'vcc-group-row' });
    for (const g of GROUP_DEFS) {
      const active = s.selectedGroup === g.id;
      const btn = grpRow.createEl('button', {
        cls: `vcc-group-pill ${active ? 'is-active' : ''}`.trim(),
        text: g.label,
      });
      btn.addEventListener('click', () => runSafely(async () => {
        s.selectedGroup = g.id;
        await this.plugin.saveSettings();
        this.render();
      }));
    }

    // Theme selector pills (all 14 or filtered by group, keeping overview pinned)
    const pillRow = switcher.createDiv({ cls: 'vcc-theme-pills' });
    const visibleThemes = state.themes.filter((t) => {
      if (s.selectedGroup === 'all') return true;
      return t.theme_id === 'overview' || t.group === s.selectedGroup;
    });

    for (const t of visibleThemes) {
      const cls = stateClass(t.status);
      const isSelected = (s.selectedTheme === t.theme_id)
        || (s.selectedTheme === 'overview_focus' && t.theme_id === 'overview');
      const pill = pillRow.createEl('button', {
        cls: `vcc-theme-pill vcc-tp-${cls} ${isSelected ? 'is-selected' : ''}`.trim(),
      });
      pill.setAttr('title', `${themeDisplayLabel(t)} (${t.label}) · ${t.score}% · ${t.status}`);
      pill.createSpan({ cls: `vcc-dot vcc-st-${cls}` });
      pill.createSpan({ cls: 'vcc-tp-label', text: themeShortLabel(t) });
      pill.createSpan({ cls: 'vcc-tp-score', text: `${t.score}%` });

      pill.addEventListener('click', () => runSafely(async () => {
        s.selectedTheme = t.theme_id;
        await this.plugin.saveSettings();
        this.render();
      }));
    }
  }

  renderMainBody() {
    if (!this.mainBodyEl) return;
    this.mainBodyEl.empty();

    const state = this.plugin.statePayload;
    const s = this.plugin.settings;
    if (!state || !Array.isArray(state.themes)) return;

    const query = String(s.searchQuery || '').trim().toLowerCase();

    if (s.selectedTheme === 'overview') {
      this.renderOverviewMode(this.mainBodyEl, state, s, query);
      return;
    }

    const actualId = this.getActualThemeId(s.selectedTheme);
    const theme = state.themes.find((t) => t.theme_id === actualId);
    if (!theme) {
      s.selectedTheme = 'overview';
      this.renderOverviewMode(this.mainBodyEl, state, s, query);
      return;
    }
    this.renderFocusedThemeMode(this.mainBodyEl, theme, s, query);
  }

  matchesQuery(theme, query) {
    if (!query) return true;
    const hay = [
      theme.theme_id,
      theme.label,
      themeShortLabel(theme),
      themeDisplayLabel(theme),
      theme.summary,
      ...(theme.clis || []),
      ...(theme.utrskill_ids || []),
      ...(theme.units || []).map((u) => `${u.id} ${u.label} ${u.cli} ${u.detail} ${u.metric}`),
    ].join(' ').toLowerCase();
    return hay.includes(query);
  }

  renderOverviewMode(parent, state, s, query) {
    const filtered = state.themes.filter((t) => {
      if (s.selectedGroup !== 'all' && t.group !== s.selectedGroup) return false;
      if (s.alertsOnly && stateClass(t.status) === 'ok') return false;
      if (query && !this.matchesQuery(t, query)) return false;
      return true;
    });

    const grid = parent.createDiv({ cls: 'vcc-grid' });
    if (filtered.length === 0) {
      grid.createDiv({
        cls: 'vcc-empty',
        text: s.alertsOnly
          ? '이상 테마 없음 — 선택한 범위의 모든 테마가 정상입니다.'
          : '검색 조건과 일치하는 테마가 없습니다.',
      });
    } else {
      for (const t of filtered) {
        this.renderThemeOverviewCard(grid, t);
      }
    }

    this.renderPlanDrawer(parent, Array.isArray(state.remediation_plan) ? state.remediation_plan : []);
  }

  renderThemeOverviewCard(grid, t) {
    const cls = stateClass(t.status);
    const units = Array.isArray(t.units) ? t.units : [];
    const totalUnits = units.length || (t.ok_count + t.warn_count + t.down_count);
    const alertUnits = units.filter((u) => stateClass(u.status) !== 'ok');

    const card = grid.createDiv({ cls: `vcc-card vcc-card-${cls} vcc-card-clickable` });
    card.addEventListener('click', () => runSafely(async () => {
      this.plugin.settings.selectedTheme = t.theme_id === 'overview' ? 'overview_focus' : t.theme_id;
      await this.plugin.saveSettings();
      this.render();
    }));

    const head = card.createDiv({ cls: 'vcc-card-head' });
    const left = head.createDiv({ cls: 'vcc-card-left' });
    left.createSpan({ cls: `vcc-dot vcc-st-${cls}` });
    safeSetIcon(left.createSpan({ cls: 'vcc-card-ico' }), themeIconName(t), 'activity');
    const nameWrap = left.createDiv({ cls: 'vcc-card-name-wrap' });
    nameWrap.createSpan({ cls: 'vcc-card-name', text: themeDisplayLabel(t) });

    const right = head.createDiv({ cls: 'vcc-card-right' });
    right.createSpan({ cls: `vcc-card-score vcc-st-${cls}`, text: `${t.score}%` });
    right.createSpan({ cls: 'vcc-card-metric', text: `${t.ok_count}/${totalUnits}` });

    if (t.utrskill_paths && t.utrskill_paths.length > 0) {
      this.addIconBtn(
        right,
        'book-open',
        `utrskill 열기: ${shortUtrLabel(t.utrskill_paths[0])}`,
        () => this.plugin.openVaultFile(t.utrskill_paths[0]),
        'vcc-utr-mini-btn'
      );
    }

    const subRow = card.createDiv({ cls: 'vcc-card-sub' });
    const cliWrap = subRow.createDiv({ cls: 'vcc-cli-tags' });
    for (const c of (t.clis || []).slice(0, 3)) {
      cliWrap.createSpan({ cls: 'vcc-cli-chip', text: c });
    }
    if ((t.clis || []).length > 3) {
      cliWrap.createSpan({ cls: 'vcc-cli-chip vcc-cli-more', text: `+${t.clis.length - 3}` });
    }
    safeSetIcon(subRow.createSpan({ cls: 'vcc-chev' }), 'chevron-right');

    if (alertUnits.length > 0) {
      const pills = card.createDiv({ cls: 'vcc-issue-pills' });
      for (const u of alertUnits.slice(0, 2)) {
        const msg = u.detail || u.metric || u.status;
        pills.createSpan({ cls: `vcc-pill vcc-st-${stateClass(u.status)}`, text: `${u.id}: ${msg}` });
      }
      if (alertUnits.length > 2) {
        pills.createSpan({ cls: 'vcc-pill-more', text: `+${alertUnits.length - 2}` });
      }
    }
  }

  renderFocusedThemeMode(parent, t, s, query) {
    const cls = stateClass(t.status);

    // A) Theme Banner
    const banner = parent.createDiv({ cls: `vcc-focus-banner vcc-card-${cls}` });
    const bTop = banner.createDiv({ cls: 'vcc-focus-top' });

    const backBtn = bTop.createEl('button', { cls: 'vcc-back-btn', text: '← 전체' });
    backBtn.setAttr('title', '14대 테마 전체 개요로 돌아가기');
    backBtn.addEventListener('click', () => runSafely(async () => {
      s.selectedTheme = 'overview';
      await this.plugin.saveSettings();
      this.render();
    }));

    const bTitle = bTop.createDiv({ cls: 'vcc-focus-title-grp' });
    safeSetIcon(bTitle.createSpan({ cls: 'vcc-focus-ico' }), themeIconName(t), 'activity');
    bTitle.createSpan({ cls: 'vcc-focus-title', text: themeDisplayLabel(t) });
    bTitle.createSpan({ cls: `vcc-score-pill vcc-st-${cls}`, text: `${t.score}%` });

    const bMeta = banner.createDiv({ cls: 'vcc-focus-summary' });
    bMeta.createSpan({ text: `${t.summary || ''} · 갱신 ${shortKst(t.updated_kst)}` });

    const bActions = banner.createDiv({ cls: 'vcc-action-row' });
    this.addTextBtn(bActions, '이 테마 갱신', 'vcc-btn-primary', () => this.plugin.runMasterRefreshTheme(t.theme_id));
    this.addTextBtn(bActions, '브리핑 복사', '', () => this.plugin.copyAiBrief(t.theme_id));

    // B) Utrskill & Board Link Strip
    const linkStrip = parent.createDiv({ cls: 'vcc-link-strip' });
    const hasLinks = (t.utrskill_paths && t.utrskill_paths.length > 0) || t.stat_board_rel || (t.clis && t.clis.length > 0);
    if (hasLinks) {
      for (const relPath of (t.utrskill_paths || [])) {
        const chip = linkStrip.createEl('button', { cls: 'vcc-link-chip vcc-link-utr' });
        chip.setAttr('title', relPath);
        safeSetIcon(chip.createSpan({ cls: 'vcc-chip-ico' }), 'book-open');
        chip.createSpan({ text: shortUtrLabel(relPath) });
        chip.addEventListener('click', () => runSafely(() => this.plugin.openVaultFile(relPath), 'utrskill 열기'));
      }
      if (t.stat_board_rel) {
        const bChip = linkStrip.createEl('button', { cls: 'vcc-link-chip vcc-link-board' });
        bChip.setAttr('title', t.stat_board_rel);
        safeSetIcon(bChip.createSpan({ cls: 'vcc-chip-ico' }), 'file-text');
        bChip.createSpan({ text: '상태판 열기' });
        bChip.addEventListener('click', () => runSafely(() => this.plugin.openVaultFile(t.stat_board_rel), '상태판 열기'));
      }
      for (const cli of (t.clis || [])) {
        linkStrip.createSpan({ cls: 'vcc-cli-chip', text: cli });
      }
    }

    // C) Deep-Payload Inspector Card
    if (t.deep_payload && typeof t.deep_payload === 'object' && Object.keys(t.deep_payload).length > 0) {
      this.renderDeepPayloadInspector(parent, t);
    }

    // D) Theme Units List
    const allUnits = Array.isArray(t.units) ? t.units : [];
    const shownUnits = allUnits.filter((u) => {
      if (s.alertsOnly && stateClass(u.status) === 'ok') return false;
      if (query) {
        const hay = `${u.id} ${u.label} ${u.cli} ${u.tier} ${u.status} ${u.metric} ${u.detail}`.toLowerCase();
        if (!hay.includes(query)) return false;
      }
      return true;
    });

    const unitSec = parent.createDiv({ cls: 'vcc-section' });
    const secHead = unitSec.createDiv({ cls: 'vcc-sec-head' });
    secHead.createSpan({ text: `유닛 상태 (${shownUnits.length}/${allUnits.length})` });
    secHead.createSpan({
      cls: 'vcc-meta-line',
      text: `정상 ${t.ok_count} · 경고 ${t.warn_count} · 장애 ${t.down_count}`,
    });

    if (shownUnits.length === 0) {
      unitSec.createDiv({
        cls: 'vcc-empty vcc-empty-sm',
        text: s.alertsOnly ? '이 테마에 이상 유닛이 없습니다.' : '표시할 유닛이 없습니다.',
      });
      return;
    }

    const list = unitSec.createDiv({ cls: 'vcc-unit-list' });
    for (const u of shownUnits) {
      this.renderUnitRow(list, u);
    }
  }

  renderUnitRow(parent, u) {
    const ucls = stateClass(u.status);
    const row = parent.createDiv({ cls: `vcc-unit-row vcc-unit-${ucls}` });
    const top = row.createDiv({ cls: 'vcc-unit-top' });
    top.createSpan({ cls: `vcc-badge vcc-st-${ucls}`, text: u.status });
    top.createSpan({ cls: 'vcc-cli-chip vcc-cli-sm', text: u.cli });
    top.createSpan({ cls: 'vcc-unit-id', text: u.id });
    if (u.label && u.label !== u.id) {
      top.createSpan({ cls: 'vcc-unit-label', text: u.label });
    }
    if (u.metric) {
      top.createSpan({ cls: 'vcc-unit-metric', text: u.metric });
    }

    const btns = top.createDiv({ cls: 'vcc-unit-btns' });
    const actions = Array.isArray(u.actions) ? u.actions : [];
    if (actions.includes('run')) {
      this.addMicroBtn(btns, '실행', `tmaster run-unit ${u.cli} run ${u.id}`, () => this.plugin.runMasterUnit(u.cli, 'run', u.id));
    }
    if (actions.includes('heal')) {
      this.addMicroBtn(btns, '치유', `tmaster run-unit ${u.cli} heal ${u.id}`, () => this.plugin.runMasterUnit(u.cli, 'heal', u.id));
    }
    const copyCmd = actions.includes('heal')
      ? `tmaster run-unit ${u.cli} heal ${u.id}`
      : (actions.includes('run') ? `tmaster run-unit ${u.cli} run ${u.id}` : `${u.cli} stat`);
    this.addMicroBtn(btns, '복사', copyCmd, () => copyText(copyCmd, `${u.cli}.${u.id} 명령`));

    if (u.detail) {
      row.createDiv({ cls: 'vcc-unit-summary', text: u.detail });
    }
  }

  // ---------- Deep-Payload Inspector Helpers ----------

  addKpiTile(grid, label, value, sub, tone) {
    const tile = grid.createDiv({ cls: `vcc-kpi-tile ${tone ? `vcc-kpi-${tone}` : ''}`.trim() });
    tile.createDiv({ cls: 'vcc-kpi-label', text: label });
    tile.createDiv({ cls: 'vcc-kpi-val', text: String(value ?? '-') });
    if (sub) tile.createDiv({ cls: 'vcc-kpi-sub', text: String(sub) });
    return tile;
  }

  addBarRow(parent, label, pct, rightText, tone) {
    const p = clampPct(pct);
    const t = tone || (p >= 90 ? 'down' : (p >= 75 ? 'warn' : 'ok'));
    const row = parent.createDiv({ cls: 'vcc-bar-row' });
    const head = row.createDiv({ cls: 'vcc-bar-head' });
    head.createSpan({ cls: 'vcc-bar-label', text: label });
    head.createSpan({ cls: 'vcc-bar-val', text: rightText || `${p.toFixed(1)}%` });
    const fill = row.createDiv({ cls: 'vcc-meter-wrap' }).createDiv({ cls: `vcc-meter-fill vcc-st-${t}` });
    fill.style.width = `${p}%`;
    return row;
  }

  addChipSection(parent, title, items, tone, maxShow) {
    if (!Array.isArray(items) || items.length === 0) return;
    const limit = maxShow || 10;
    const wrap = parent.createDiv({ cls: 'vcc-dp-sub' });
    if (title) wrap.createDiv({ cls: 'vcc-dp-subtitle', text: title });
    const chips = wrap.createDiv({ cls: 'vcc-dp-chips' });
    for (const item of items.slice(0, limit)) {
      chips.createSpan({ cls: `vcc-pill ${tone ? `vcc-st-${tone}` : 'vcc-pill-neutral'}`.trim(), text: String(item) });
    }
    if (items.length > limit) {
      chips.createSpan({ cls: 'vcc-pill-more', text: `+${items.length - limit}` });
    }
  }

  renderDeepPayloadInspector(parent, t) {
    const dp = t.deep_payload;
    const card = parent.createDiv({ cls: 'vcc-dp-card' });
    const head = card.createDiv({ cls: 'vcc-dp-head' });
    safeSetIcon(head.createSpan({ cls: 'vcc-chip-ico' }), 'activity');
    head.createSpan({ text: '실시간 텔레메트리 (Deep Payload)' });
    const body = card.createDiv({ cls: 'vcc-dp-body' });

    const id = t.theme_id;
    if (id === 'image' && dp.master_status) {
      this.renderDeepImage(body, dp.master_status);
    } else if (id === 'host') {
      this.renderDeepHost(body, dp);
    } else if (id === 'memory') {
      this.renderDeepMemory(body, dp);
    } else if (id === 'university') {
      this.renderDeepUniversity(body, dp);
    } else if (id === 'harden') {
      this.renderDeepHarden(body, dp);
    } else if (id === 'opt') {
      this.renderDeepOpt(body, dp);
    } else if (id === 'multi_cli') {
      this.renderDeepMultiCli(body, dp);
    } else if (id === 'exp') {
      this.renderDeepExp(body, dp);
    } else if (id === 'life_media') {
      this.renderDeepLifeMedia(body, dp);
    } else if (id === 'overview' && dp['vault-hub-http']) {
      this.renderDeepOverview(body, dp);
    } else {
      this.renderDeepGeneric(body, dp);
    }
  }

  renderDeepOverview(body, dp) {
    const hub = dp['vault-hub-http'] || {};
    const counts = hub.cached_counts || {};
    const watchers = hub.watchers || {};
    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, 'vault-hub', hub.ok ? `v${hub.version || '-'}` : 'DOWN', `Go ${hub.go_mem_mb ?? '-'}MB · ${hub.goroutines ?? '-'}gr`, hub.ok ? 'ok' : 'down');
    this.addKpiTile(kpi, '캐시 ID / Stem', fmtNum(counts.ids), `stems ${fmtNum(counts.stems)}`, 'ok');
    this.addKpiTile(kpi, 'Watchers', `${watchers.enabled_count ?? 0} 활성`, `Syncthing ${watchers.syncthing_online ? 'ON' : 'OFF'} · stray ${watchers.raw_guard_stray_count ?? 0}`, watchers.syncthing_online ? 'ok' : 'warn');
    this.addKpiTile(kpi, 'Power Breaches', fmtNum(watchers.power_budget_breaches ?? 0), `uptime ${Math.round(Number(hub.uptime_sec || 0) / 60)}m`, (watchers.power_budget_breaches || 0) > 0 ? 'warn' : 'ok');
  }

  renderDeepImage(body, ms) {
    const rt = ms.runtime || {};
    const gpu = rt.local_gpu || {};
    const comfy = rt.local_comfyui || {};
    const fleet = rt.rented_gpu_fleet || {};
    const fsum = fleet.fleet_summary || {};
    const cap = fleet.capacity_summary || {};
    const inv = ms.inventory || {};
    const ml = inv.models_and_loras || {};
    const ht = inv.harnesses_and_tools || {};
    const dbs = inv.crawled_databases || {};
    const tr = inv.tracks_and_curation || {};

    if (gpu.available) {
      const vramPct = Number(gpu.vram_pct || (gpu.vram_total_mb ? (gpu.vram_used_mb / gpu.vram_total_mb) * 100 : 0));
      this.addBarRow(
        body,
        `로컬 GPU (${String(gpu.name || 'RTX 4060').replace('NVIDIA GeForce ', '')})`,
        vramPct,
        `VRAM ${fmtNum(gpu.vram_used_mb)}/${fmtNum(gpu.vram_total_mb)}MB (${vramPct.toFixed(1)}%)`
      );
      const gpuMeta = body.createDiv({ cls: 'vcc-meta-line' });
      gpuMeta.setText(`사용률 ${gpu.util_pct ?? '-'}% · 온도 ${gpu.temp_c ?? '-'}°C · 전력 ${gpu.power_w ?? '-'}W`);
    }

    const kpi1 = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(
      kpi1,
      'ComfyUI',
      comfy.alive ? `v${comfy.comfyui_version || '-'}` : 'OFFLINE',
      `노드 ${fmtNum(comfy.installed_nodes)} · 실행 ${comfy.running ?? 0} / 대기 ${comfy.pending ?? 0}`,
      comfy.alive ? 'ok' : 'down'
    );
    this.addKpiTile(
      kpi1,
      '빌린 클라우드 GPU',
      `${fsum.cloud_total_ready ?? 0}대 대기`,
      `S0/S1:${fsum.cloud_ready_s0_s1 ?? 0} · S2:${fsum.cloud_ready_s2_optin ?? 0} · 활성 ${fsum.active_cloud_jobs ?? 0}`,
      (fsum.cloud_total_ready || 0) > 0 ? 'ok' : 'warn'
    );
    this.addKpiTile(
      kpi1,
      '모델 · LoRA',
      `${ml.local_checkpoints_count ?? 0} / ${ml.local_loras_count ?? 0}`,
      `승인하네스 ${(ht.approved_harnesses || []).length} · 스크립트 ${ht.image_py_scripts_count ?? 0}`,
      'ok'
    );
    this.addKpiTile(
      kpi1,
      'DB · 트랙 · 베스트',
      `${dbs.count ?? 0}DB · ${tr.tracks_count ?? 0}트랙`,
      `Best ${tr.ai_image_best_sfw_count ?? 0} · Banned ${tr.banned_sha12_total ?? 0}`,
      'ok'
    );

    const readyServers = (cap.safe_s0_s1_pool && cap.safe_s0_s1_pool.currently_ready_servers) || [];
    if (readyServers.length > 0) {
      this.addChipSection(body, `즉시 가용 풀 (${fleet.policy || 'CLOUD_FIRST'})`, readyServers, 'ok', 8);
    }
  }

  renderDeepHost(body, dp) {
    const hb = dp['host-budget'] || {};
    if (hb.cpu_pct !== undefined || hb.ram_pct !== undefined) {
      this.addBarRow(body, 'CPU', hb.cpu_pct, `${Number(hb.cpu_pct || 0).toFixed(1)}%`);
      this.addBarRow(body, 'RAM', hb.ram_pct, `${hb.ram_used_gb ?? '-'}/${hb.ram_total_gb ?? '-'} GB (${Number(hb.ram_pct || 0).toFixed(1)}%)`);
      this.addBarRow(body, 'Commit', hb.commit_pct, `${hb.commit_used_gb ?? '-'}/${hb.commit_limit_gb ?? '-'} GB (${Number(hb.commit_pct || 0).toFixed(1)}%)`);
    }

    const tasks = dp['vaultcli-tasks'] || {};
    const dups = dp['legacy-dups'] || {};
    const hub = dp['vault-hub-http'] || {};
    const failed = Array.isArray(tasks.failed) ? tasks.failed : [];
    const legacy = Array.isArray(dups.legacy_root_tasks) ? dups.legacy_root_tasks : [];

    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, 'VaultCli 태스크', `${tasks.total ?? 0}개`, `실패 ${failed.length}건`, failed.length > 0 ? 'warn' : 'ok');
    this.addKpiTile(kpi, '레거시 중복 작업', `${legacy.length}개`, legacy.length > 0 ? '루트 정리 필요' : '정상', legacy.length > 0 ? 'warn' : 'ok');
    if (hub.version) {
      this.addKpiTile(kpi, 'vault-hub', `v${hub.version}`, `Go ${hub.go_mem_mb ?? '-'}MB · ${(hub.watchers && hub.watchers.enabled_count) || 0} 감시`, hub.ok ? 'ok' : 'down');
    }

    if (failed.length > 0) this.addChipSection(body, '실패 스케줄 태스크', failed, 'down', 6);
    if (legacy.length > 0) this.addChipSection(body, `레거시 중복 (${legacy.length})`, legacy, 'warn', 5);
  }

  renderDeepMemory(body, dp) {
    const mams = (dp['mams-kpi'] && dp['mams-kpi'].kpi) || {};
    const notif = mams.notifications_by_status || {};
    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, '복습 대기 (Due)', fmtNum(mams.due_count ?? 0), `완료 ${fmtNum(mams.mastered_count ?? 0)}`, (mams.due_count || 0) > 0 ? 'warn' : 'ok');
    this.addKpiTile(kpi, '활성 기억', fmtNum(mams.active_count ?? 0), `대학 ${fmtNum(mams.university_active_count ?? 0)} · 웹챗 ${fmtNum(mams.webchat_active_count ?? 0)}`, 'ok');
    this.addKpiTile(kpi, '알림 큐', fmtNum(notif.queued ?? 0), `전달 ${fmtNum(notif.delivered ?? 0)} · 총 ${fmtNum(mams.notifications_total ?? 0)}`, 'ok');

    const courses = (dp['courses-slots'] && Array.isArray(dp['courses-slots'].courses_summary))
      ? dp['courses-slots'].courses_summary
      : [];
    const exams = courses.filter((c) => c.exam_d_day !== null && c.exam_d_day !== undefined && c.exam_date);
    if (exams.length > 0) {
      const pills = exams.map((c) => `${c.course_title} ${c.exam_label || '시험'} D-${c.exam_d_day} (${c.exam_date} · due ${c.due_count})`);
      this.addChipSection(body, '임박 시험 D-Day', pills, 'down', 6);
    }
    const activeDue = courses.filter((c) => Number(c.due_count || 0) > 0).map((c) => `${c.course_title} due ${c.due_count}/${c.active_count}`);
    if (activeDue.length > 0) {
      this.addChipSection(body, '과목별 복습 대기', activeDue, 'warn', 8);
    }
  }

  renderDeepUniversity(body, dp) {
    const lms = dp['canvas-lms'] || {};
    const locks = dp['tcond-locks'] || {};
    const total = Number(lms.total || 0);
    const sub = Number(lms.submitted || 0);
    const pct = total > 0 ? (sub / total) * 100 : 100;
    const overdue = Array.isArray(lms.overdue) ? lms.overdue : [];

    this.addBarRow(body, `Canvas LMS 제출률 (${lms.academic_week ? `${lms.academic_week}주차` : '-'})`, pct, `${sub}/${total} (${pct.toFixed(0)}%)`, overdue.length > 0 ? 'warn' : 'ok');

    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, '수강 과목', `${lms.courses ?? 0}과목`, `7일내 마감 ${(lms.upcoming_7d || []).length}건`, 'ok');
    this.addKpiTile(kpi, '지연 과제', `${overdue.length}건`, overdue.length > 0 ? '확인 필요' : '모두 제출', overdue.length > 0 ? 'down' : 'ok');
    this.addKpiTile(kpi, 'tcond 제출 락', `${locks.locks_count ?? 0}건`, `잠금 파일 ${fmtNum(locks.locked_files ?? 0)}개`, 'ok');

    if (overdue.length > 0) {
      const items = overdue.map((o) => `[${o.due || '-'}] ${o.course || ''}: ${o.name || ''}`);
      this.addChipSection(body, '미제출 / 지연 과제', items, 'down', 6);
    }
  }

  renderDeepHarden(body, dp) {
    const ledger = dp['problem-ledger'] || {};
    const ess = dp['mistake-essence'] || {};
    const rsi = dp['rsi-state'] || {};
    const alarms = dp['harness-alarms'] || {};
    const repeatIds = Array.isArray(ledger.repeat_unfixed) ? ledger.repeat_unfixed : [];

    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, 'Problem Ledger', `${ledger.guarded ?? 0}/${ledger.total ?? 0}`, `미해결 ${ledger.open ?? 0} · 반복 ${repeatIds.length}`, repeatIds.length > 0 ? 'warn' : 'ok');
    this.addKpiTile(kpi, 'Mistake Essence', `${ess.cards_count ?? 0}카드`, `하드가드 ${ess.hard_guards ?? 0} · 토큰 ${fmtNum(ess.tokens_indexed ?? 0)}`, 'ok');
    this.addKpiTile(kpi, 'RSI 자가개선', `${rsi.proposals ?? 0}제안`, `실패로그 ${(rsi.nonzero_signals && rsi.nonzero_signals.fail_logs_count) ?? 0}건`, 'warn');
    this.addKpiTile(kpi, '하네스 알람', `${alarms.active_count ?? 0}활성`, shortKst(alarms.updated_at), (alarms.active_count || 0) > 0 ? 'warn' : 'ok');

    if (repeatIds.length > 0) {
      this.addChipSection(body, '반복 미해결 원장 ID', repeatIds, 'down', 12);
    }
  }

  renderDeepOpt(body, dp) {
    const upd = dp['update-manifest'] || {};
    const sh = dp['opt-shield'] || {};
    const pb = dp['power-budget'] || {};
    const st = dp['storage-governor'] || {};

    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, '업데이트 매니페스트', `${upd.items_total ?? 0}항목`, `구버전 ${upd.outdated ?? 0} · 고위험 ${upd.high_risk ?? 0}`, (upd.outdated || 0) > 0 ? 'warn' : 'ok');
    this.addKpiTile(kpi, '스토리지 여유', `${st.disk_free_gib ?? '-'} GiB`, `압박 ${st.pressure_tier || '-'} · 회수 ${st.reclaimed_gib ?? 0} GiB`, st.pressure_tier === 'normal' ? 'ok' : 'warn');
    this.addKpiTile(kpi, 'Opt Shield', `${sh.guarded_rules ?? 0}규칙`, `차단/감지 ${sh.events ?? 0}건`, 'ok');
    this.addKpiTile(kpi, 'Power Budget', `${pb.apps_count ?? 0}앱`, `위반 로그 ${pb.breaches_logged ?? 0}건`, (pb.breaches_logged || 0) > 0 ? 'warn' : 'ok');
  }

  renderDeepMultiCli(body, dp) {
    const panes = dp['multi-cli-panes'] || {};
    const hs = dp['harness-state'] || {};
    const cd = dp['freeai-cooldowns'] || {};
    const usage = dp['agy-usage'] || {};
    const pids = Array.isArray(panes.cli_pids) ? panes.cli_pids : [];
    const breakers = Array.isArray(hs.breaker_keys) ? hs.breaker_keys : [];
    const cooldowns = Array.isArray(cd.active_cooldowns) ? cd.active_cooldowns : [];

    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, 'Multi-CLI PIDs', `${pids.length}개`, pids.join(', ') || '없음', pids.length > 0 ? 'ok' : 'warn');
    this.addKpiTile(kpi, '활성 턴', fmtNum(hs.active_turns_count ?? 0), `브레이커 ${breakers.length}건`, breakers.length > 0 ? 'down' : 'ok');
    this.addKpiTile(kpi, 'FreeAI 쿨다운', `${cooldowns.length}건`, cooldowns.length > 0 ? cooldowns.join(', ') : '정상 가용', cooldowns.length > 0 ? 'warn' : 'ok');
    if (Array.isArray(usage.models)) {
      this.addKpiTile(kpi, 'AGY 트래킹 모델', `${usage.models.length}종`, shortKst(usage.generated_at), 'ok');
    }
    if (breakers.length > 0) this.addChipSection(body, '트립된 브레이커', breakers, 'down', 8);
  }

  renderDeepExp(body, dp) {
    const kb = dp['failure-kb'] || {};
    const cal = dp['calibration'] || {};
    const sb = dp['test-sandbox'] || {};
    const rr = dp['rigorous-runs'] || {};

    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(kpi, 'Failure KB', `${kb.entries ?? 0}건`, `만성 패밀리 ${kb.chronic_families ?? 0}종`, 'ok');
    this.addKpiTile(kpi, '캘리브레이션', `${cal.goldset_after ?? '-'}`, `기권가드 ${cal.abstention_guard_ok ? 'OK' : 'WARN'}`, cal.abstention_guard_ok ? 'ok' : 'warn');
    this.addKpiTile(kpi, 'Pytest 샌드박스', `${sb.pytest_suites ?? 0}스위트`, `테스트 파일 ${sb.total_py ?? 0}개`, 'ok');
    this.addKpiTile(kpi, '엄격 실행 기록', `${rr.state_files ?? 0}개`, shortKst(kb.generated_kst), 'ok');
  }

  renderDeepLifeMedia(body, dp) {
    const media = dp['media-sessions'] || {};
    const hud = dp['feed-hud'] || {};
    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    this.addKpiTile(
      kpi,
      '미디어 · 연습 세션',
      `${media.sessions ?? 0}회`,
      `최근 ${media.latest_total ?? '-'} (${media.latest_date || '-'}) · 최고 ${media.peak_total ?? '-'} (+${media.net_delta ?? 0})`,
      'ok'
    );
    this.addKpiTile(
      kpi,
      '라이브 피드 HUD',
      `${hud.live_count ?? 0} 라이브`,
      `즐겨찾기 ${hud.favorite_count ?? 0} · ${shortKst(hud.updated)}`,
      'ok'
    );
  }

  renderDeepGeneric(body, dp) {
    const kpi = body.createDiv({ cls: 'vcc-kpi-grid' });
    for (const [k, v] of Object.entries(dp).slice(0, 8)) {
      const valTxt = (v && typeof v === 'object') ? `${Object.keys(v).length} fields` : String(v);
      this.addKpiTile(kpi, k, valTxt, '', 'ok');
    }
  }

  renderPlanDrawer(parent, plan) {
    const s = this.plugin.settings;
    const wrap = parent.createDiv({ cls: 'vcc-plan-wrap' });
    const head = wrap.createDiv({ cls: 'vcc-plan-head' });
    head.addEventListener('click', () => runSafely(async () => {
      s.planOpen = !s.planOpen;
      await this.plugin.saveSettings();
      this.renderMainBody();
    }));
    head.createSpan({ text: `이상 유닛 빠른 조치 (${plan.length}건)` });
    safeSetIcon(head.createSpan({ cls: 'vcc-chev' }), s.planOpen ? 'chevron-down' : 'chevron-right');
    if (!s.planOpen) return;

    const body = wrap.createDiv({ cls: 'vcc-plan-body' });
    if (plan.length === 0) {
      body.createDiv({ cls: 'vcc-meta-line', text: '조치 필요한 이상 유닛이 없습니다.' });
      return;
    }
    for (const item of plan) {
      const row = body.createDiv({ cls: 'vcc-plan-row' });
      const tcls = item.priority === 'P1' ? 'down' : 'warn';
      const line = row.createDiv({ cls: 'vcc-unit-top' });
      line.createSpan({ cls: `vcc-badge vcc-st-${tcls}`, text: item.priority || 'P2' });
      if (item.theme_short) line.createSpan({ cls: 'vcc-cli-chip vcc-cli-sm', text: item.theme_short });
      line.createSpan({ cls: 'vcc-unit-id', text: `${item.cli}.${item.unit_id}` });

      const btns = line.createDiv({ cls: 'vcc-unit-btns' });
      if (item.action === 'run' || item.action === 'heal') {
        this.addMicroBtn(
          btns,
          item.action === 'heal' ? '치유' : '실행',
          item.cmd,
          () => this.plugin.runMasterUnit(item.cli, item.action, item.unit_id)
        );
      }
      this.addMicroBtn(btns, '복사', item.cmd, () => copyText(item.cmd, '조치 명령'));
      if (item.detail) row.createDiv({ cls: 'vcc-unit-summary', text: item.detail });
    }
  }

  renderActionOutput(root, out) {
    const box = root.createDiv({ cls: 'vcc-output-box' });
    const head = box.createDiv({ cls: 'vcc-output-head' });
    head.createSpan({ text: out.title || '실행 결과' });
    const right = head.createDiv({ cls: 'vcc-quick-btns' });
    if (out.canConfirmHealAll) {
      this.addTextBtn(right, '안전치유 실제 실행', 'vcc-btn-primary', () => this.plugin.runHealAll(false));
    }
    this.addTextBtn(right, '닫기', '', () => {
      this.plugin.lastActionOutput = null;
      this.render();
    });
    box.createEl('pre', { cls: 'vcc-output-pre', text: out.text || '' });
  }

  renderMobile(root) {
    const s = this.plugin.settings;
    const parsed = parseMobileBoard(this.plugin.mobileBoardText, this.plugin.mobileBoardRel);

    const topBar = root.createDiv({ cls: 'vcc-topbar' });
    const titleGrp = topBar.createDiv({ cls: 'vcc-title-grp' });
    if (parsed.overallScore !== null) {
      const mcls = parsed.overallScore >= 90 ? 'ok' : (parsed.overallScore >= 70 ? 'warn' : 'down');
      titleGrp.createSpan({ cls: `vcc-score-pill vcc-st-${mcls}`, text: `${parsed.overallScore}%` });
    }
    titleGrp.createSpan({ cls: 'vcc-title', text: '미션 관제 (모바일)' });

    const btns = topBar.createDiv({ cls: 'vcc-quick-btns' });
    this.addIconBtn(btns, 'refresh-cw', '보드 다시 읽기', () => this.plugin.loadCachedState(true));
    this.addIconBtn(
      btns,
      s.mobileRawMode ? 'layout-dashboard' : 'file-text',
      s.mobileRawMode ? '카드 보기' : '원본 텍스트 보기',
      async () => {
        s.mobileRawMode = !s.mobileRawMode;
        await this.plugin.saveSettings();
        this.render();
      }
    );
    this.addIconBtn(btns, 'bot', '상태 텍스트 복사', () => copyText(this.plugin.mobileBoardText, '미션 관제 보드'));

    if (!this.plugin.mobileBoardText) {
      root.createDiv({
        cls: 'vcc-empty',
        text: 'PC에서 tmaster stat 실행 후 동기화되면 모바일 상태판이 표시됩니다.',
      });
      return;
    }

    root.createDiv({
      cls: 'vcc-meta-line',
      text: `소스: ${parsed.boardName}${parsed.headerLine ? ` · ${parsed.headerLine}` : ''}`,
    });

    if (s.mobileRawMode || parsed.items.length === 0) {
      root.createEl('pre', { cls: 'vcc-mobile-pre', text: this.plugin.mobileBoardText });
      return;
    }

    const grid = root.createDiv({ cls: 'vcc-grid' });
    for (const item of parsed.items) {
      const cls = stateClass(item.status);
      const selected = s.mobileSelectedId === item.id;
      const card = grid.createDiv({ cls: `vcc-card vcc-card-${cls} vcc-card-clickable ${selected ? 'is-selected' : ''}`.trim() });
      card.addEventListener('click', () => runSafely(async () => {
        s.mobileSelectedId = selected ? '' : item.id;
        await this.plugin.saveSettings();
        this.render();
      }));

      const head = card.createDiv({ cls: 'vcc-card-head' });
      const left = head.createDiv({ cls: 'vcc-card-left' });
      left.createSpan({ cls: `vcc-dot vcc-st-${cls}` });
      left.createSpan({ cls: 'vcc-card-name', text: item.label });
      const right = head.createDiv({ cls: 'vcc-card-right' });
      if (item.score) right.createSpan({ cls: `vcc-card-score vcc-st-${cls}`, text: item.score });
      if (item.counts) right.createSpan({ cls: 'vcc-card-metric', text: item.counts });

      if (selected) {
        const body = card.createDiv({ cls: 'vcc-card-body' });
        if (item.clis) body.createDiv({ cls: 'vcc-meta-line', text: `CLI: ${item.clis}` });
        if (item.detail) body.createDiv({ cls: 'vcc-unit-summary', text: item.detail });
        for (const u of (item.units || []).slice(0, 12)) {
          const urow = body.createDiv({ cls: 'vcc-unit-row' });
          const utop = urow.createDiv({ cls: 'vcc-unit-top' });
          utop.createSpan({ cls: `vcc-badge vcc-st-${stateClass(u.status)}`, text: u.status });
          utop.createSpan({ cls: 'vcc-unit-id', text: u.id });
          if (u.detail) urow.createDiv({ cls: 'vcc-unit-summary', text: u.detail });
        }
        if (item.utrskill_paths && item.utrskill_paths.length > 0) {
          this.addTextBtn(body, `utrskill 열기 (${shortUtrLabel(item.utrskill_paths[0])})`, '', () => this.plugin.openVaultFile(item.utrskill_paths[0]));
        }
      }
    }
  }

  addIconBtn(parent, icon, title, onClick, extraCls) {
    const btn = parent.createEl('button', { cls: `vcc-icon-btn ${extraCls || ''}`.trim() });
    btn.setAttr('aria-label', title);
    btn.setAttr('title', title);
    safeSetIcon(btn, icon);
    btn.addEventListener('click', (ev) => { ev.stopPropagation(); runSafely(onClick, title); });
    return btn;
  }

  addTextBtn(parent, label, extraCls, onClick) {
    const btn = parent.createEl('button', { cls: `vcc-btn ${extraCls || ''}`.trim(), text: label });
    btn.addEventListener('click', (ev) => { ev.stopPropagation(); runSafely(onClick, label); });
    return btn;
  }

  addMicroBtn(parent, label, title, onClick) {
    const btn = parent.createEl('button', { cls: 'vcc-micro-btn', text: label });
    btn.setAttr('title', title);
    btn.addEventListener('click', (ev) => { ev.stopPropagation(); runSafely(onClick, label); });
    return btn;
  }
}

class VaultControlCenterPlugin extends Plugin {
  async onload() {
    this._unloaded = false;
    this._activeChildren = new Set();
    this._activeTimers = new Set();
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
    this.statePayload = null;
    this.mobileBoardText = '';
    this.mobileBoardRel = '';
    this.isBusy = false;
    this.busyLabel = '';
    this.lastActionOutput = null;
    this.fsWatcher = null;
    this.watchTimer = null;

    this.registerView(VIEW_TYPE, (leaf) => new VaultControlCenterView(leaf, this));
    this.addRibbonIcon('shield-check', 'System Control 열기', () => runSafely(() => this.activateView('right'), '관제 열기'));

    this.statusBarEl = this.addStatusBarItem();
    this.statusBarEl.addClass('vcc-statusbar');
    this.statusBarEl.setAttr('title', '14대 테마 통합 미션 관제 열기');
    this.registerDomEvent(this.statusBarEl, 'click', () => runSafely(() => this.activateView('right'), '관제 열기'));

    // Preserve all existing command IDs + add v2.0 commands
    this.addCommand({
      id: 'open-sidebar',
      name: '미션 관제 센터 열기 (사이드바)',
      callback: () => runSafely(() => this.activateView('right'), '사이드바 열기'),
    });
    this.addCommand({
      id: 'open-tab',
      name: '미션 관제 센터 열기 (메인 탭)',
      callback: () => runSafely(() => this.activateView('tab'), '메인 탭 열기'),
    });
    this.addCommand({
      id: 'refresh-fleet',
      name: '전체 14테마 새로고침 (tmaster stat --ai)',
      callback: () => runSafely(() => this.runMasterRefreshAll(), '전체 새로고침'),
    });
    this.addCommand({
      id: 'refresh-active-theme',
      name: '현재 선택 테마 새로고침 (tmaster theme)',
      callback: () => runSafely(() => this.refreshActiveOrAll(), '테마 새로고침'),
    });
    this.addCommand({
      id: 'copy-ai-brief',
      name: 'AI 미션 브리핑 복사 (tmaster ai-brief)',
      callback: () => runSafely(() => {
        const sel = this.settings.selectedTheme;
        const scope = !sel || sel === 'overview' ? 'all' : (sel === 'overview_focus' ? 'overview' : sel);
        return this.copyAiBrief(scope);
      }, '브리핑 복사'),
    });
    this.addCommand({
      id: 'launch-desktop-app',
      name: '독립 데스크톱 앱 실행 (tmission desktop)',
      callback: () => runSafely(() => this.launchDesktopApp(), '독립 앱 실행'),
    });

    await this.loadCachedState(false);
    this.startDesktopWatcher();
  }

  onunload() {
    this._unloaded = true;
    this.isBusy = false;
    this.busyLabel = '';
    if (this.watchTimer) {
      clearTimeout(this.watchTimer);
      this.watchTimer = null;
    }
    if (this._activeTimers) {
      for (const t of this._activeTimers) clearTimeout(t);
      this._activeTimers.clear();
    }
    if (this._activeChildren) {
      const nm = getNodeModules();
      for (const ch of this._activeChildren) {
        killChildTree(nm, ch);
      }
      this._activeChildren.clear();
    }
    if (this.fsWatcher) {
      try { this.fsWatcher.close(); } catch (_err) { /* ignore */ }
      this.fsWatcher = null;
    }
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  getCachePaths() {
    const nm = getNodeModules();
    if (!nm) return null;
    const base = process.env.LOCALAPPDATA || nm.path.join(process.env.USERPROFILE || '', 'AppData', 'Local');
    const dir = nm.path.join(base, 'VaultCli', 'cache');
    return {
      dir,
      primary: nm.path.join(dir, CACHE_PRIMARY),
      unified: nm.path.join(dir, CACHE_FALLBACK_UNIFIED),
      fleet: nm.path.join(dir, CACHE_FALLBACK_FLEET),
    };
  }

  resolveVaultScript(relPath) {
    const nm = getNodeModules();
    const basePath = this.app.vault && this.app.vault.adapter && this.app.vault.adapter.basePath;
    if (!nm || !basePath) return null;
    return { basePath, script: nm.path.join(basePath, relPath) };
  }

  async openVaultFile(relPath) {
    const clean = String(relPath || '').replace(/\\/g, '/').trim();
    if (!clean) return;
    let target = clean;
    if (this.app.vault && typeof this.app.vault.getAbstractFileByPath === 'function') {
      let found = this.app.vault.getAbstractFileByPath(clean);
      if (!found && typeof this.app.vault.getFiles === 'function') {
        const low = clean.toLowerCase();
        found = this.app.vault.getFiles().find((f) => String(f.path || '').toLowerCase() === low) || null;
      }
      if (found) {
        target = found.path;
      } else {
        new Notice(`볼트 파일이 아직 없습니다: ${clean.split('/').pop()}`);
        return;
      }
    }
    try {
      await this.app.workspace.openLinkText(target, '', false);
    } catch (_err) {
      new Notice(`열기 실패: ${clean.split('/').pop()}`);
    }
  }

  async loadCachedState(renderNow) {
    if (Platform.isMobileApp) {
      this.mobileBoardText = '';
      this.mobileBoardRel = '';
      for (const rel of MOBILE_BOARD_CANDIDATES) {
        try {
          if (await this.app.vault.adapter.exists(rel)) {
            this.mobileBoardText = await this.app.vault.adapter.read(rel);
            this.mobileBoardRel = rel;
            break;
          }
        } catch (_err) { /* try next candidate */ }
      }
      this.updateStatusBar();
      if (renderNow) this.refreshAllViews();
      return;
    }

    const nm = getNodeModules();
    const cp = this.getCachePaths();
    if (!nm || !cp) return;

    const candidates = [
      { file: cp.primary, name: CACHE_PRIMARY },
      { file: cp.unified, name: CACHE_FALLBACK_UNIFIED },
      { file: cp.fleet, name: CACHE_FALLBACK_FLEET },
    ];
    for (const c of candidates) {
      try {
        const txt = await nm.fs.promises.readFile(c.file, 'utf-8');
        const norm = normalizeMissionState(JSON.parse(txt), c.name);
        if (norm) {
          this.statePayload = norm;
          break;
        }
      } catch (_err) { /* try next fallback */ }
    }

    this.updateStatusBar();
    if (renderNow) this.refreshAllViews();
  }

  startDesktopWatcher() {
    if (this._unloaded) return;
    const nm = getNodeModules();
    const cp = this.getCachePaths();
    if (!nm || !cp) return;
    try {
      nm.fs.mkdirSync(cp.dir, { recursive: true });
      this.fsWatcher = nm.fs.watch(cp.dir, (_ev, fname) => {
        if (this._unloaded) return;
        if (fname && !WATCHED_CACHE_FILES.has(String(fname))) return;
        if (this.watchTimer) clearTimeout(this.watchTimer);
        this.watchTimer = setTimeout(() => {
          this.watchTimer = null;
          if (!this._unloaded) runSafely(() => this.loadCachedState(true));
        }, 650);
      });
      if (this.fsWatcher && typeof this.fsWatcher.on === 'function') {
        this.fsWatcher.on('error', () => {});
      }
    } catch (_err) { /* ignore watch failure */ }
  }

  updateStatusBar() {
    if (this._unloaded || !this.statusBarEl) return;
    this.statusBarEl.removeClass('vcc-st-ok', 'vcc-st-warn', 'vcc-st-down');
    if (Platform.isMobileApp) {
      this.statusBarEl.setText('관제');
      return;
    }
    const st = this.statePayload;
    if (!st || !st.overall) {
      this.statusBarEl.addClass('vcc-st-warn');
      this.statusBarEl.setText('관제 --%');
      return;
    }
    const ov = st.overall;
    const score = Number(ov.score || 0);
    const down = Number(ov.down || 0);
    const warn = Number(ov.warn || 0);
    const ok = Number(ov.ok || 0);
    const total = Number(ov.total_themes || 0);
    const cls = down > 0 ? 'down' : (warn > 0 || score < 90 ? 'warn' : 'ok');
    this.statusBarEl.addClass(`vcc-st-${cls}`);
    this.statusBarEl.setText(down > 0 ? `관제 ${score}% · !${down}` : `관제 ${score}% · ${ok}/${total}`);
    this.statusBarEl.setAttr(
      'title',
      `미션 관제 ${score}% · 정상 ${ok}/${total} · 경고 ${warn} · 장애 ${down} · ${ov.total_units || 0}유닛`
    );
  }

  refreshAllViews() {
    if (this._unloaded || !this.app || !this.app.workspace) return;
    for (const leaf of this.app.workspace.getLeavesOfType(VIEW_TYPE)) {
      if (leaf.view instanceof VaultControlCenterView) leaf.view.render();
    }
  }

  async activateView(mode) {
    if (this._unloaded || !this.app || !this.app.workspace) return;
    const { workspace } = this.app;
    let leaf = workspace.getLeavesOfType(VIEW_TYPE)[0];
    if (!leaf || mode === 'tab') {
      leaf = mode === 'tab'
        ? (workspace.getLeaf('tab') || workspace.getLeaf(true))
        : (workspace.getRightLeaf(false) || workspace.getRightLeaf(true) || workspace.getLeaf(true));
      if (!leaf) return;
      await leaf.setViewState({ type: VIEW_TYPE, active: true });
    }
    if (!leaf) return;
    workspace.revealLeaf(leaf);
  }

  spawnPythonScript(relPath, args, label, opts) {
    const options = opts || {};
    const MAX_BUF = 2 * 1024 * 1024;
    return new Promise((resolve) => {
      if (this._unloaded) {
        return resolve({ ok: false, rc: 1, stdout: '', stderr: '플러그인이 언로드되었습니다.' });
      }
      const nm = getNodeModules();
      const sp = this.resolveVaultScript(relPath);
      if (!nm || !sp || !nm.fs.existsSync(sp.script)) {
        return resolve({ ok: false, rc: 127, stdout: '', stderr: `스크립트를 찾을 수 없습니다: ${relPath}` });
      }
      if (!options.silent) {
        this.isBusy = true;
        this.busyLabel = label;
        if (!this._unloaded) this.refreshAllViews();
      }
      if (!this._activeChildren) this._activeChildren = new Set();
      if (!this._activeTimers) this._activeTimers = new Set();

      let child = null;
      try {
        child = nm.cp.spawn('python', ['-B', '-X', 'utf8', sp.script, ...args], {
          cwd: sp.basePath,
          windowsHide: true,
          env: Object.assign({}, process.env, {
            PYTHONUTF8: '1',
            CUDA_VISIBLE_DEVICES: '-1',
          }),
        });
      } catch (err) {
        if (!options.silent) {
          this.isBusy = false;
          this.busyLabel = '';
          if (!this._unloaded) this.refreshAllViews();
        }
        return resolve({ ok: false, rc: 127, stdout: '', stderr: String(err) });
      }

      this._activeChildren.add(child);
      let stdout = '';
      let stderr = '';
      let stdoutCapped = false;
      let stderrCapped = false;
      let settled = false;
      let timedOut = false;
      let timer = null;
      const timeoutMs = Math.max(1000, Number(options.timeoutMs) || 90000);

      const finish = (ok, rc, errExtra) => {
        if (settled) return;
        settled = true;
        if (timer !== null) {
          clearTimeout(timer);
          this._activeTimers.delete(timer);
          timer = null;
        }
        this._activeChildren.delete(child);
        if (!options.silent) {
          this.isBusy = false;
          this.busyLabel = '';
          if (!this._unloaded) this.refreshAllViews();
        }
        resolve({ ok, rc, stdout: stdout.trim(), stderr: (errExtra || stderr).trim() });
      };

      timer = setTimeout(() => {
        timedOut = true;
        killChildTree(nm, child);
        const msg = `실행 시간 초과 (${Math.round(timeoutMs / 1000)}s): ${label}`;
        if (!options.silent && !this._unloaded) new Notice(msg);
        finish(false, 124, msg);
      }, timeoutMs);
      this._activeTimers.add(timer);

      if (child.stdout) {
        child.stdout.on('data', (d) => {
          if (stdoutCapped) return;
          const chunk = d.toString('utf-8');
          if (stdout.length + chunk.length > MAX_BUF) {
            stdout += `${chunk.slice(0, Math.max(0, MAX_BUF - stdout.length))}\n...[output truncated at 2MB]`;
            stdoutCapped = true;
          } else {
            stdout += chunk;
          }
        });
      }
      if (child.stderr) {
        child.stderr.on('data', (d) => {
          if (stderrCapped) return;
          const chunk = d.toString('utf-8');
          if (stderr.length + chunk.length > MAX_BUF) {
            stderr += `${chunk.slice(0, Math.max(0, MAX_BUF - stderr.length))}\n...[stderr truncated at 2MB]`;
            stderrCapped = true;
          } else {
            stderr += chunk;
          }
        });
      }
      child.on('error', (err) => finish(false, 127, String(err)));
      child.on('close', (code) => {
        if (timedOut) return;
        finish(code === 0, code ?? 1, '');
      });
    });
  }

  async refreshActiveOrAll() {
    if (Platform.isMobileApp) {
      await this.loadCachedState(true);
      new Notice('모바일 상태판을 다시 읽었습니다.');
      return;
    }
    const sel = this.settings.selectedTheme;
    if (!sel || sel === 'overview') {
      await this.runMasterRefreshAll();
      return;
    }
    const targetId = sel === 'overview_focus' ? 'overview' : sel;
    await this.runMasterRefreshTheme(targetId);
  }

  async runMasterRefreshAll() {
    if (Platform.isMobileApp) {
      await this.loadCachedState(true);
      new Notice('모바일 상태판을 다시 읽었습니다.');
      return;
    }
    if (this.isBusy) {
      new Notice('이미 관제 작업이 실행 중입니다.');
      return;
    }
    const nm = getNodeModules();
    const mp = this.resolveVaultScript(MASTER_REL_PY);
    const hasMaster = Boolean(nm && mp && nm.fs.existsSync(mp.script));
    const res = hasMaster
      ? await this.spawnPythonScript(MASTER_REL_PY, ['stat', '--ai'], '전체 14테마 스캔 (tmaster)')
      : await this.spawnPythonScript(FLEET_REL_PY, ['stat', '--ai'], '유지보수 8시스템 스캔 (tfleet)');
    if (this._unloaded) return;
    await this.loadCachedState(true);
    new Notice(res.ok ? '14대 테마 전체 갱신 완료' : `스캔 완료 (이상 감지 rc=${res.rc})`);
  }

  async runMasterRefreshTheme(themeId) {
    if (Platform.isMobileApp) {
      await this.loadCachedState(true);
      return;
    }
    if (this.isBusy) {
      new Notice('이미 관제 작업이 실행 중입니다.');
      return;
    }
    const tid = String(themeId || 'overview');
    const res = await this.spawnPythonScript(MASTER_REL_PY, ['theme', tid], `테마 갱신 (${tid})`);
    if (this._unloaded) return;
    await this.loadCachedState(true);
    if (!res.ok && res.stderr) {
      this.lastActionOutput = {
        title: `tmaster theme ${tid} (rc=${res.rc})`,
        text: res.stderr || res.stdout,
        canConfirmHealAll: false,
      };
      this.refreshAllViews();
    }
    new Notice(res.ok ? `테마 [${tid}] 갱신 완료` : `테마 [${tid}] 갱신 완료 (rc=${res.rc})`);
  }

  async copyAiBrief(themeScope) {
    const scope = String(themeScope || 'all');
    if (Platform.isMobileApp) {
      copyText(this.mobileBoardText, '미션 관제 보드');
      return;
    }
    const nm = getNodeModules();
    const mp = this.resolveVaultScript(MASTER_REL_PY);
    if (nm && mp && nm.fs.existsSync(mp.script)) {
      const res = await this.spawnPythonScript(
        MASTER_REL_PY,
        ['ai-brief', '--cached', '--theme', scope],
        `AI 브리핑 생성 (${scope})`,
        { silent: true, timeoutMs: 15000 }
      );
      if (res.stdout) {
        copyText(res.stdout, scope === 'all' ? '전체 AI 브리핑' : `${scope} AI 브리핑`);
        return;
      }
    }
    const fallback = buildLocalAiBrief(this.statePayload, scope);
    copyText(fallback, scope === 'all' ? '전체 AI 브리핑' : `${scope} AI 브리핑`);
  }

  async runMasterUnit(cliName, action, unitId) {
    if (Platform.isMobileApp || this.isBusy) return;
    const nm = getNodeModules();
    const mp = this.resolveVaultScript(MASTER_REL_PY);
    const scriptRel = (nm && mp && nm.fs.existsSync(mp.script)) ? MASTER_REL_PY : FLEET_REL_PY;
    const res = await this.spawnPythonScript(
      scriptRel,
      ['run-unit', cliName, action, unitId],
      `${cliName} ${action} ${unitId}`
    );
    if (this._unloaded) return;
    await this.loadCachedState(true);
    this.lastActionOutput = {
      title: `${cliName} ${action} ${unitId} (rc=${res.rc})`,
      text: res.stdout || res.stderr || `(exit ${res.rc})`,
      canConfirmHealAll: false,
    };
    this.refreshAllViews();
    new Notice(`${cliName}.${unitId} ${action} ${res.ok ? '성공' : '실패'}`);
  }

  async runHealAll(dryRun) {
    if (Platform.isMobileApp || this.isBusy) return;
    const args = dryRun ? ['heal-all', '--dry-run'] : ['heal-all'];
    const label = dryRun ? '안전치유 미리보기 (tfleet)' : '안전치유 일괄 실행 (tfleet)';
    const res = await this.spawnPythonScript(FLEET_REL_PY, args, label);
    if (this._unloaded) return;
    await this.loadCachedState(true);
    this.lastActionOutput = {
      title: dryRun ? '안전치유 미리보기 (SAFE_AUTO 대상)' : '안전치유 실행 결과',
      text: res.stdout || res.stderr || `(exit ${res.rc})`,
      canConfirmHealAll: dryRun && res.stdout.includes('"executed":') && !res.stdout.includes('"executed": 0'),
    };
    this.refreshAllViews();
    new Notice(dryRun ? '안전치유 미리보기 완료' : `안전치유 완료 (rc=${res.rc})`);
  }

  launchDesktopApp() {
    if (Platform.isMobileApp) {
      new Notice('데스크톱 전용 기능입니다.');
      return;
    }
    const nm = getNodeModules();
    if (!nm) return;
    let target = this.resolveVaultScript(MISSION_APP_REL_PY);
    if (!target || !nm.fs.existsSync(target.script)) {
      target = this.resolveVaultScript(UNIFIED_APP_REL_PY);
    }
    if (!target || !nm.fs.existsSync(target.script)) {
      new Notice('독립 데스크톱 앱 스크립트를 찾을 수 없습니다.');
      return;
    }
    const candidates = process.platform === 'win32' ? ['pythonw.exe', 'pythonw', 'python'] : ['python3', 'python'];
    const spawnArgs = ['-B', '-X', 'utf8', target.script, 'desktop'];
    const spawnOpts = {
      cwd: target.basePath,
      detached: true,
      stdio: 'ignore',
      windowsHide: true,
      env: Object.assign({}, process.env, {
        PYTHONUTF8: '1',
        CUDA_VISIBLE_DEVICES: '-1',
      }),
    };
    const tryLaunch = (idx) => {
      if (this._unloaded) return;
      if (idx >= candidates.length) {
        new Notice('독립 앱 실행 실패: Python 실행 파일을 찾을 수 없습니다.');
        return;
      }
      const bin = candidates[idx];
      let child = null;
      try {
        child = nm.cp.spawn(bin, spawnArgs, spawnOpts);
      } catch (err) {
        if (err && err.code === 'ENOENT' && idx + 1 < candidates.length) {
          tryLaunch(idx + 1);
        } else if (!this._unloaded) {
          new Notice(`독립 앱 실행 실패 (${bin}): ${String(err && err.message ? err.message : err)}`);
        }
        return;
      }
      if (!child) {
        if (idx + 1 < candidates.length) tryLaunch(idx + 1);
        else if (!this._unloaded) new Notice('독립 앱 실행 실패: Python 프로세스를 시작하지 못했습니다.');
        return;
      }
      let handled = false;
      const onError = (err) => {
        if (handled) return;
        handled = true;
        if (err && err.code === 'ENOENT') {
          if (idx + 1 < candidates.length) {
            tryLaunch(idx + 1);
          } else if (!this._unloaded) {
            new Notice('독립 앱 실행 실패: Python 실행 파일을 찾을 수 없습니다.');
          }
        } else if (!this._unloaded) {
          new Notice(`독립 앱 실행 실패 (${bin}): ${String(err && err.message ? err.message : err)}`);
        }
      };
      const onSpawn = () => {
        if (handled) return;
        handled = true;
        try {
          if (typeof child.unref === 'function') child.unref();
        } catch (_err) { /* ignore unref error on closed handle */ }
        if (!this._unloaded) {
          new Notice('Vault Mission Control 독립 앱을 실행했습니다.');
        }
      };
      if (typeof child.on === 'function') {
        child.on('error', onError);
        if (typeof child.once === 'function') child.once('spawn', onSpawn);
        else child.on('spawn', onSpawn);
      }
    };
    tryLaunch(0);
  }
}

VaultControlCenterPlugin.VIEW_TYPE = VIEW_TYPE;
VaultControlCenterPlugin.normalizeMissionState = normalizeMissionState;
VaultControlCenterPlugin.buildLocalAiBrief = buildLocalAiBrief;
VaultControlCenterPlugin.parseMobileBoard = parseMobileBoard;

module.exports = VaultControlCenterPlugin;
