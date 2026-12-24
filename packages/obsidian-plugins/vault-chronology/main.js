"use strict";

/*
 * Chronology — Daily Activity Domain Summary & Calendar Plugin
 * Zero-dependency Obsidian Native DOM implementation.
 * Preserves VIEW_TYPE="chronology-calendar-view", command "show-chronology-view",
 * all 10 original settings keys, Keymap.isModEvent Ctrl+Click / Middle-Click,
 * and Obsidian hover-link page previews.
 */

let obsidian = null;
try {
  obsidian = require("obsidian");
} catch (_err) {
  obsidian = createFallbackObsidian();
}

function createFallbackObsidian() {
  class StubPlugin {
    constructor(app, manifest) {
      this.app = app;
      this.manifest = manifest;
    }
    registerView() {}
    addCommand() {}
    addSettingTab() {}
    addRibbonIcon() {
      return { addClass() {}, remove() {} };
    }
    async loadData() {
      return {};
    }
    async saveData() {}
  }
  class StubItemView {
    constructor(leaf) {
      this.leaf = leaf;
      this.app = leaf && leaf.app ? leaf.app : null;
      this.contentEl = null;
    }
  }
  class StubSettingTab {
    constructor(app, plugin) {
      this.app = app;
      this.plugin = plugin;
    }
  }
  class StubSetting {
    setName() { return this; }
    setDesc() { return this; }
    setHeading() { return this; }
    addToggle() { return this; }
    addText() { return this; }
    addDropdown() { return this; }
  }
  class StubNotice {
    constructor(message) {
      this.message = message;
    }
  }
  return {
    Plugin: StubPlugin,
    ItemView: StubItemView,
    PluginSettingTab: StubSettingTab,
    Setting: StubSetting,
    Notice: StubNotice,
    Keymap: { isModEvent: (evt) => Boolean(evt && (evt.ctrlKey || evt.metaKey)) },
    setIcon: () => {},
    debounce: (fn) => fn,
    moment: null,
  };
}

/* file-id-folder-resolver (R-FID-PATH-01) */
let _vaultFolderFidCache = null;
let _vaultFolderFidApp = null;
const _vaultFolderFidHealed = Object.create(null);
const _vaultFolderFidHealTs = Object.create(null);
function _bindVaultFolderFidApp(app) {
  if (app) _vaultFolderFidApp = app;
}
function _loadVaultFolderFidMap(app) {
  if (_vaultFolderFidCache) return _vaultFolderFidCache;
  const activeApp = app || _vaultFolderFidApp;
  try {
    const _fs = typeof require === "function" ? require("fs") : null;
    const _path = typeof require === "function" ? require("path") : null;
    if (_fs && _path) {
      const bases = [];
      const adapter = activeApp && activeApp.vault && activeApp.vault.adapter;
      const adapterBase = adapter ? (typeof adapter.getBasePath === "function" ? adapter.getBasePath() : (adapter.basePath || "")) : "";
      if (adapterBase) bases.push(adapterBase);
      if (typeof __dirname === "string" && __dirname) bases.push(_path.resolve(__dirname, "..", "..", ".."));
      for (let i = 0; i < bases.length; i++) {
        const mapPath = _path.join(bases[i], "900.maintenance", "910.codey", "912.vein", "912-008.json", ",.json.folder-file-id-map.json"); // file-id-bootstrap
        if (_fs.existsSync(mapPath)) {
          const parsed = JSON.parse(_fs.readFileSync(mapPath, "utf8"));
          if (parsed && parsed.id_to_path) {
            _vaultFolderFidCache = parsed.id_to_path;
            return _vaultFolderFidCache;
          }
        }
      }
    }
  } catch (_e) {}
  return null;
}
function _selfHealFolderRelFromCache(fid, app) {
  const activeApp = app || _vaultFolderFidApp;
  if (!activeApp || !activeApp.vault || !activeApp.metadataCache || typeof activeApp.vault.getMarkdownFiles !== "function") return "";
  try {
    const files = activeApp.vault.getMarkdownFiles();
    if (!files || !files.length) return "";
    for (let i = 0; i < files.length; i++) {
      const f = files[i];
      const parent = f && f.parent;
      if (!parent || !parent.path || f.basename !== parent.name) continue;
      const cache = activeApp.metadataCache.getFileCache(f);
      const fm = cache && cache.frontmatter;
      if (fm && (String(fm.file_id || "") === fid || String(fm.raw_source_id || "") === fid)) {
        _vaultFolderFidHealed[fid] = parent.path;
        return parent.path;
      }
    }
  } catch (_e) {}
  return "";
}
function resolveFolderById(fid, fallback, nameOnlyOrApp) {
  const nameOnly = nameOnlyOrApp === true;
  const app = nameOnlyOrApp && typeof nameOnlyOrApp === "object" ? nameOnlyOrApp : _vaultFolderFidApp;
  const m = _loadVaultFolderFidMap(app);
  let rel = _vaultFolderFidHealed[fid] || (m && typeof m[fid] === "string" && m[fid] ? m[fid] : "");
  if (app && app.vault && typeof app.vault.getAbstractFileByPath === "function") {
    const missing = !rel || !app.vault.getAbstractFileByPath(rel);
    if (missing) {
      const now = Date.now();
      if (!_vaultFolderFidHealTs[fid] || now - _vaultFolderFidHealTs[fid] > 30000) {
        _vaultFolderFidHealTs[fid] = now;
        const healed = _selfHealFolderRelFromCache(fid, app);
        if (healed) rel = healed;
      }
    }
  }
  const out = rel || fallback;
  return nameOnly && out ? out.split("/").pop() : out;
}

const VIEW_TYPE = "chronology-calendar-view";
const RAW_PREFIX = resolveFolderById("llmwikiraw", "900.Maintenance/940.Llm-wiki/941.Raw") + "/";
const BURST_BUCKET_MS = 10000;
const BURST_THRESHOLD = 10;
const MICRO_BURST_BUCKET_MS = 5000;
const MICRO_BURST_THRESHOLD = 4;
const BULK_SUBFOLD_THRESHOLD = 5;

const DEFAULT_TASKNOTES_DIR = resolveFolderById("llmwikiraw", "900.Maintenance/940.Llm-wiki/941.Raw") + "/" + resolveFolderById("0zt7zez7qr", "200.Docket/230.Timeline");
const DEFAULT_ROUTINE_DIR = resolveFolderById("llmwikiraw", "900.Maintenance/940.Llm-wiki/941.Raw") + "/" + resolveFolderById("ejncel2gzg", "200.Docket/210.Routine");
const DEFAULT_TASKNOTES_SUMMARY_CACHE = resolveFolderById("poqfus22ai", "900.Maintenance/910.Codey/912.Vein/912-008.json") + "/,.json.tasknotes-timeline-summaries.json";
const VERIFY_SUBMISSIONS_BRIDGE_REL = resolveFolderById("jykjezukut", "900.Maintenance/910.Codey/912.Vein/912-001.py") + "/,.py.timeline.tasknotes-bridge.py";
const AUTO_VERIFY_OVERDUE_COOLDOWN_MS = 10 * 60 * 1000;

const ELAPSED_EVENT_TAGS = new Set(["#시험", "#수업", "#보강"]);
const ELAPSED_EVENT_CONTEXTS = new Set(["exam", "makeup", "class", "midterm", "final"]);
const DELIVERABLE_CONTEXTS = new Set([
  "assignment",
  "homework",
  "project-milestone",
  "milestone",
  "deliverable",
  "submission",
]);

const DEFAULT_SETTINGS = {
  // 10 Original Chronology Settings Keys (100% preserved)
  addRibbonIcon: true,
  launchOnStartup: true,
  use24Hours: true,
  avgDailyNotes: 3,
  useSimpleList: false,
  groupItemsInSameSlot: false,
  firstDayOfWeek: -1,
  creationDateAttribute: "",
  modifiedDateAttribute: "",
  computeHeat: true,
  // Daily Activity Domain Summary Settings
  viewMode: "domains",
  calendarIndicator: "domain-dots",
  useFrontmatterDates: true,
  suppressBatchBursts: true,
  hideMaintenanceNoise: true,
  collapseAutoFeeds: true,
  useSpeChanSummaryCache: true,
  summaryCachePath: "900.Maintenance/910.Codey/912.Vein/912-008.json/,.json.chronology.daily-summary.json",
  // Unified Schedule & Routine Pillar Settings
  activePillar: "schedule",
  taskNotesDir: DEFAULT_TASKNOTES_DIR,
  routineDir: DEFAULT_ROUTINE_DIR,
  taskNotesSummaryCachePath: DEFAULT_TASKNOTES_SUMMARY_CACHE,
  showCompletedTasks: false,
  consolidateRightSidebar: true,
  autoVerifyOverdueOnLoad: true,
};

const SCHEDULE_TAG_META = {
  "#시험": { tag: "#시험", label: "시험", color: "#ff5b73", dotGroup: "red", rank: 0 },
  "#발표": { tag: "#발표", label: "발표", color: "#ff5b73", dotGroup: "red", rank: 1 },
  "#마감": { tag: "#마감", label: "마감", color: "#f5a623", dotGroup: "amber", rank: 2 },
  "#목표": { tag: "#목표", label: "목표", color: "#a78bfa", dotGroup: "purple", rank: 3 },
  "#보강": { tag: "#보강", label: "보강", color: "#5ea9f8", dotGroup: "sky", rank: 4 },
  "#수업": { tag: "#수업", label: "수업", color: "#5ea9f8", dotGroup: "sky", rank: 5 },
  "#온라인": { tag: "#온라인", label: "온라인", color: "#00dfa0", dotGroup: "mint", rank: 6 },
};

const COURSE_DISPLAY = [
  ["course-01", "Course 01"],
  ["course-02", "Course 02"],
];

const WEEKDAY_ROUTINE_META = [
  { dow: 0, num: "07", slug: "sun", ko: "일요일" },
  { dow: 1, num: "01", slug: "mon", ko: "월요일" },
  { dow: 2, num: "02", slug: "tue", ko: "화요일" },
  { dow: 3, num: "03", slug: "wed", ko: "수요일" },
  { dow: 4, num: "04", slug: "thu", ko: "목요일" },
  { dow: 5, num: "05", slug: "fri", ko: "금요일" },
  { dow: 6, num: "06", slug: "sat", ko: "토요일" },
];

const DOMAINS = [
  { id: "university", label: "대학·학업", icon: "graduation-cap", color: "#4c8bf5" },
  { id: "plan", label: "일정·루틴", icon: "calendar-check", color: "#10b981" },
  { id: "vocal-hobby", label: "오디오·취미", icon: "mic", color: "#ec4899" },
  { id: "game", label: "게임·스팀", icon: "gamepad-2", color: "#8b5cf6" },
  { id: "media-vtuber", label: "미디어·스트림", icon: "tv", color: "#f59e0b" },
  { id: "knowledge", label: "지식·볼트", icon: "book-open", color: "#06b6d4" },
  { id: "spaces", label: "일상·스페이스", icon: "compass", color: "#14b8a6" },
  { id: "resource", label: "리소스·자료", icon: "folder-archive", color: "#64748b" },
];

const DOMAIN_MAP = Object.fromEntries(DOMAINS.map((d) => [d.id, d]));

const ROOT_CLI_FILES = new Set([
  "AGENTS.md",
  "CLAUDE.md",
  "CODEX.md",
  "CURSOR.md",
  "GEMINI.md",
  "GROK.md",
  "OPENCODE.md",
  "README.md",
]);

const NOISE_PATH_PREFIXES = [
  "900.maintenance/",
  ".agents/",
  ".cursor/",
  ".obsidian/",
  ".trash/",
  ".git/",
  ".stversions/",
  "500.hub/",
  "400.archive/490.logs/",
  "400.archive/420.visuals/422.ui-assets/_plugin/",
];

const NOISE_FILE_PREFIXES = [
  ",.map.",
  ",.wiki.",
  ",.raw.",
  ",.base.",
  ",.ui.",
  ",.cskill.",
  ",.ruskill.",
  ",.taskill.",
  ",.corskill.",
  ",.wfskill.",
  ",.txskill.",
  ",.maskill.",
  ",.baking.",
  ",.memory.",
  ",.test.",
  ",.md.registry.",
  ",.json.",
];

const NOISE_FM_TYPES = new Set([
  "folder",
  "map",
  "moc",
  "wiki",
  "raw-manifest",
  "ui",
  "cli",
  "cskill",
  "ruskill",
  "taskill",
  "corskill",
  "wfskill",
  "txskill",
  "rule",
  "skill",
  "baking",
  "log",
  "session",
  "mistake",
  "registry",
]);

const FEED_PATH_TOKENS = [
  "/211-001.youtube/",
  "400.archive/410.library/411.crawls/",
];

const FEED_FM_TYPES = new Set(["recommend", "feed", "digest", "bookmark", "auto-feed"]);

const UNIV_TOKENS = [
  "university",
  ",university,,",
  "timetable",
  "syllabus",
  "lecture",
];

const SLUG_REPLACEMENTS = [
  ["term-project", "텀프로젝트"],
  ["final-exam", "기말고사"],
  ["midterm", "중간고사"],
  ["homework", "과제"],
  ["assignment", "과제"],
  ["youtube", "유튜브"],
  ["audio", "오디오"],
  ["steam", "스팀"],
];

const KO_WEEKDAYS = ["일", "월", "화", "수", "목", "금", "토"];

let activeSettings = Object.assign({}, DEFAULT_SETTINGS);

function getChronologySettings() {
  return activeSettings;
}

/* ==================== Pure Classifier & Date Helpers ==================== */

function toLogicalVaultPath(rawPath) {
  if (!rawPath) return "";
  let norm = String(rawPath).replace(/\\/g, "/").replace(/^\/+/, "");
  if (norm.startsWith("./")) {
    norm = norm.slice(2);
  }
  if (norm.toLowerCase().startsWith(RAW_PREFIX.toLowerCase())) {
    return norm.slice(RAW_PREFIX.length);
  }
  return norm;
}

function normalizeStringList(val) {
  if (!val) return [];
  if (Array.isArray(val)) {
    return val.map((x) => String(x || "").trim()).filter(Boolean);
  }
  const s = String(val).trim();
  return s ? [s] : [];
}

function classifyFileTier(rawPath, frontmatter) {
  const fm = frontmatter || {};
  const lp = toLogicalVaultPath(rawPath);
  const lpLow = lp.toLowerCase();
  const parts = lp.split("/");
  const filename = parts[parts.length - 1] || "";
  const fnLow = filename.toLowerCase();
  const stem = fnLow.endsWith(".md") ? filename.slice(0, -3) : filename;
  const parent = parts.length >= 2 ? parts[parts.length - 2] : "";

  const fmTypes = normalizeStringList(fm.type).map((t) => t.toLowerCase());

  if (NOISE_PATH_PREFIXES.some((p) => lpLow.startsWith(p))) {
    return "NOISE";
  }
  if (ROOT_CLI_FILES.has(filename) || NOISE_FILE_PREFIXES.some((p) => fnLow.startsWith(p))) {
    return "NOISE";
  }
  if (parent && stem.toLowerCase() === parent.toLowerCase()) {
    return "NOISE";
  }
  if (fmTypes.some((t) => NOISE_FM_TYPES.has(t))) {
    return "NOISE";
  }

  if (FEED_PATH_TOKENS.some((tok) => lpLow.includes(tok))) {
    return "FEED";
  }
  if (fnLow.endsWith(".recommend.md") || fnLow.startsWith(",.digest.")) {
    return "FEED";
  }
  if (fmTypes.some((t) => FEED_FM_TYPES.has(t))) {
    return "FEED";
  }

  return "PRIMARY";
}

function classifyNoiseCategory(rawPath, frontmatter) {
  const lp = toLogicalVaultPath(rawPath).toLowerCase();
  const filename = (lp.split("/").pop() || "").toLowerCase();
  if (
    lp.includes(resolveFolderById("kcrbjvfrab", "920.prompt", true).toLowerCase()) ||
    lp.startsWith(".agents/") ||
    lp.startsWith(".cursor/") ||
    filename.startsWith(",.cskill.") ||
    filename.startsWith(",.ruskill.") ||
    filename.startsWith(",.taskill.") ||
    filename.startsWith(",.corskill.") ||
    filename.startsWith(",.wfskill.") ||
    filename.startsWith(",.txskill.") ||
    filename === "agents.md"
  ) {
    return "스킬";
  }
  if (
    lp.includes(resolveFolderById("llmwikikb1", "942.wiki", true).toLowerCase()) ||
    lp.startsWith(resolveFolderById("2qyjuircti", "500.hub").toLowerCase() + "/") ||
    filename.startsWith(",.map.") ||
    filename.startsWith(",.wiki.") ||
    filename.startsWith(",.raw.") ||
    (frontmatter && normalizeStringList(frontmatter.type).some((t) => t.toLowerCase() === "folder"))
  ) {
    return "위키/맵";
  }
  return "로그";
}

function classifyFeedCategory(rawPath) {
  const lp = toLogicalVaultPath(rawPath).toLowerCase();
  const filename = (lp.split("/").pop() || "").toLowerCase();
  if (lp.includes("211-001.youtube") || lp.includes("/youtube/") || filename.endsWith(".recommend.md")) {
    return "YouTube";
  }
  if (lp.includes("420-005.digest") || lp.includes("411.crawls") || filename.startsWith(",.digest.")) {
    return "다이제스트";
  }
  return "소스";
}

function classifyActivityDomain(logicalPath, frontmatter) {
  const fm = frontmatter || {};
  const lp = toLogicalVaultPath(logicalPath);
  const lpLow = lp.toLowerCase();
  const tagsLow = normalizeStringList(fm.tags).map((t) => t.toLowerCase());

  if (
        lpLow.startsWith("300.field/310.focus/313.university/") ||
        lpLow.startsWith("200.docket/220.work/221.mats/") ||
    lpLow.startsWith("200.docket/220.work/222.drafts/") ||
    lpLow.startsWith("200.docket/220.work/223.deliverables/") ||
    lpLow.startsWith("400.archive/470.finals/471.university/") ||
    UNIV_TOKENS.some((tok) => lpLow.includes(tok)) ||
    tagsLow.some((t) => t.startsWith("university/"))
  ) {
    return "university";
  }

  if (
    lpLow.startsWith("300.field/310.focus/312.vocal/") ||
        lpLow.startsWith("300.field/320.lounge/325.fashion/") ||
        lpLow.startsWith("100.atlas/150.practice/153.living/") ||
    lpLow.startsWith("100.atlas/150.practice/153.hobby/") ||
    lpLow.startsWith("100.atlas/150.practical/153.hobby/") ||
    lpLow.startsWith("400.archive/410.library/412.records/audio/") ||
    lpLow.startsWith("400.archive/410.library/412.records/vocal/") ||
    lpLow.includes(",arts,,vocal") ||
    lpLow.includes(",hobby,,") ||
    tagsLow.some((t) => t === "hobby/vocal" || t === "hobby/fashion")
  ) {
    return "vocal-hobby";
  }

  if (
    lpLow.startsWith("300.field/320.lounge/323.game/") ||
    lpLow.startsWith("400.archive/420.visuals/423.gallery/_game/") ||
    lpLow.includes(",arts,,game") ||
    tagsLow.includes("arts/game")
  ) {
    return "game";
  }

  if (
    lpLow.startsWith("300.field/320.lounge/321.anime-manga/") ||
    lpLow.startsWith("300.field/320.lounge/322.vtuber/") ||
    lpLow.startsWith("300.field/320.lounge/324.streams/") ||
    lpLow.startsWith("100.atlas/120.humanities/121.arts/121-001.novel/") ||
    lpLow.startsWith("300.field/310.focus/311.fiction/") ||
    lpLow.includes(",arts,,vt") ||
    lpLow.includes(",arts,,webcast") ||
    lpLow.includes(",arts,,manga") ||
    lpLow.includes(",arts,,anime")
  ) {
    return "media-vtuber";
  }

  if (lpLow.startsWith("200.docket/") || lpLow.startsWith("000.inbox/")) {
    return "plan";
  }

  if (lpLow.startsWith("100.atlas/")) {
    return "knowledge";
  }

  if (lpLow.startsWith("300.field/")) {
    return "spaces";
  }

  return "resource";
}

function isRawSlug(text) {
  const s = String(text || "").trim();
  if (!s) return true;
  if (s.startsWith(",")) return true;
  const low = s.toLowerCase();
  if (low.endsWith(".note") || low.endsWith(".md") || low.endsWith(".recommend")) return true;
  if (s.includes(";;") || s.includes(",,")) return true;
  return false;
}

function cleanHumanText(text) {
  let s = String(text || "")
    .replace(/\\"/g, '"')
    .replace(/\\'/g, "'")
    .replace(/\s+/g, " ")
    .trim();
  if (s.length > 76) {
    s = s.slice(0, 75).trimEnd() + "…";
  }
  return s;
}

function humanizeSlugStem(stem) {
  const digestMatch = stem.match(/^,\.digest\.([a-z0-9-]+)\.(\d{4})(\d{2})(\d{2})$/i);
  if (digestMatch) {
    const kindMap = {
      grok: "Grok 일일 다이제스트",
      "self-mgmt": "자기관리 일일 다이제스트",
      webchat: "웹챗 일일 다이제스트",
    };
    const kind = kindMap[digestMatch[1].toLowerCase()] || `${digestMatch[1]} 다이제스트`;
    return `${kind} (${digestMatch[3]}/${digestMatch[4]})`;
  }

  const ipynbMatch = stem.match(/^,\.md\.,\.ipynb\.(?:merged\.|part\.)?(.+)$/i);
  if (ipynbMatch) {
    let body = ipynbMatch[1];
    for (const [k, v] of SLUG_REPLACEMENTS) {
      body = body.replace(new RegExp(k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), "ig"), v);
    }
    body = body.replace(/[._-]+/g, " ").trim();
    return cleanHumanText(`${body} (노트북)`);
  }

  let text = stem;
  text = text.replace(/\.(md|note|recommend)$/i, "");
  text = text.replace(/\.(note|recommend)$/i, "");
  text = text.replace(/\$([a-z0-9가-힣-]+)$/i, "");
  text = text.replace(/@[a-z0-9_-]+$/i, "");

  if (text.includes(";")) {
    const skip = new Set([
      "arts", "f_sci", "n_sci", "a_sci", "s_sci", "occ", "hobby", "tasknote", "tasks", "routine",
    ]);
    const parts = text.split(/[;~!,{}$=&+]+/).filter(Boolean);
    const useful = parts.filter((p) => !skip.has(p.toLowerCase()));
    text = (useful.length > 3 ? useful.slice(-3) : useful).join(" ");
  } else {
    text = text.replace(/^[,.\s]+/, "");
  }

  for (const [k, v] of SLUG_REPLACEMENTS) {
    const escaped = k.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    text = text.replace(new RegExp(`\\b${escaped}\\b`, "ig"), v);
  }
  text = text.replace(/[-_]+/g, " ");
  return cleanHumanText(text) || stem;
}

function humanizeNoteTitle(basenameOrFile, frontmatter) {
  const fm = frontmatter || {};
  const rawName = typeof basenameOrFile === "string"
    ? basenameOrFile
    : String((basenameOrFile && (basenameOrFile.basename || basenameOrFile.name)) || "");
  const stem = rawName.toLowerCase().endsWith(".md") ? rawName.slice(0, -3) : rawName;

  const fmTitle = String(fm.title || "").trim();
  if (fmTitle && !isRawSlug(fmTitle)) {
    return cleanHumanText(fmTitle);
  }

  const aliases = normalizeStringList(fm.aliases);
  for (const alias of aliases) {
    if (!isRawSlug(alias)) {
      return cleanHumanText(alias);
    }
  }

  return humanizeSlugStem(stem);
}

function pad2(n) {
  return n < 10 ? "0" + n : String(n);
}

function toLocalDateKey(ms) {
  const d = new Date(ms);
  if (Number.isNaN(d.getTime())) return "";
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function formatTimeHHMM(ms, use24Hours) {
  const d = new Date(ms);
  if (Number.isNaN(d.getTime())) return "";
  const h = d.getHours();
  const m = pad2(d.getMinutes());
  if (use24Hours !== false) {
    return `${pad2(h)}:${m}`;
  }
  const suffix = h >= 12 ? "PM" : "AM";
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${pad2(h12)}:${m} ${suffix}`;
}

function parseDateString(raw) {
  if (!raw) return null;
  if (raw instanceof Date) {
    const t = raw.getTime();
    return Number.isNaN(t) ? null : { ms: t, hasTime: true };
  }
  const s = String(raw).trim();
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:[+-]\d{2}:?\d{2}|Z)?)?/);
  if (!m) return null;
  const year = Number(m[1]);
  const month = Number(m[2]) - 1;
  const day = Number(m[3]);
  const hour = m[4] !== undefined ? Number(m[4]) : 0;
  const min = m[5] !== undefined ? Number(m[5]) : 0;
  const sec = m[6] !== undefined ? Number(m[6]) : 0;
  const hasTime = m[4] !== undefined && (hour !== 0 || min !== 0 || sec !== 0);
  const dt = new Date(year, month, day, hour, min, sec, 0);
  if (Number.isNaN(dt.getTime())) return null;
  return { ms: dt.getTime(), hasTime };
}

function hasOlderFrontmatterModifiedDay(statMtime, frontmatter, options) {
  if (!statMtime || statMtime <= 0) return false;
  const fm = frontmatter || {};
  const opts = options || {};
  const mtimeKey = toLocalDateKey(statMtime);
  if (!mtimeKey) return false;

  const mKeys = opts.modifiedDateAttribute
    ? [opts.modifiedDateAttribute, "modified_date", "modified", "updated"]
    : ["modified_date", "modified", "updated"];
  for (const k of mKeys) {
    if (k && fm[k]) {
      const parsed = parseDateString(fm[k]);
      if (parsed) {
        const fmKey = toLocalDateKey(parsed.ms);
        return Boolean(fmKey && fmKey < mtimeKey);
      }
    }
  }

  const cKeys = opts.creationDateAttribute
    ? [opts.creationDateAttribute, "created_date", "created", "date", "calender"]
    : ["created_date", "created", "date", "calender"];
  for (const k of cKeys) {
    if (k && fm[k]) {
      const parsed = parseDateString(fm[k]);
      if (parsed) {
        const fmKey = toLocalDateKey(parsed.ms);
        return Boolean(fmKey && fmKey < mtimeKey);
      }
    }
  }
  return false;
}

function suppressBatchBursts(records, threshold, microThreshold) {
  const limit = typeof threshold === "number" && threshold > 0 ? threshold : BURST_THRESHOLD;
  const microLimit = typeof microThreshold === "number" && microThreshold > 0 ? microThreshold : MICRO_BURST_THRESHOLD;
  const mtimeCounts = new Map();
  const ctimeCounts = new Map();
  const primaryMtime5Counts = new Map();

  for (const rec of records) {
    const mBucket = Math.floor((rec.mtime || 0) / BURST_BUCKET_MS);
    const cBucket = Math.floor((rec.ctime || 0) / BURST_BUCKET_MS);
    mtimeCounts.set(mBucket, (mtimeCounts.get(mBucket) || 0) + 1);
    ctimeCounts.set(cBucket, (ctimeCounts.get(cBucket) || 0) + 1);

    const tier = rec.tier || classifyFileTier(rec.path || "", rec.frontmatter || {});
    if (tier === "PRIMARY" && (rec.mtime || 0) > 0) {
      const m5Bucket = Math.floor(rec.mtime / MICRO_BURST_BUCKET_MS);
      primaryMtime5Counts.set(m5Bucket, (primaryMtime5Counts.get(m5Bucket) || 0) + 1);
    }
  }

  return records.map((rec) => {
    const mBucket = Math.floor((rec.mtime || 0) / BURST_BUCKET_MS);
    const cBucket = Math.floor((rec.ctime || 0) / BURST_BUCKET_MS);
    const m5Bucket = Math.floor((rec.mtime || 0) / MICRO_BURST_BUCKET_MS);
    const tier = rec.tier || classifyFileTier(rec.path || "", rec.frontmatter || {});

    const is10sMtimeBurst = (mtimeCounts.get(mBucket) || 0) >= limit;
    const isMicroBurst =
      tier === "PRIMARY" &&
      (rec.mtime || 0) > 0 &&
      (primaryMtime5Counts.get(m5Bucket) || 0) >= microLimit &&
      hasOlderFrontmatterModifiedDay(rec.mtime, rec.frontmatter, rec);
    const isMtimeBurst = is10sMtimeBurst || isMicroBurst;
    const isCtimeBurst = (ctimeCounts.get(cBucket) || 0) >= limit;
    const resolved = resolveNoteTimestamps(
      rec.ctime || 0,
      rec.mtime || 0,
      rec.frontmatter || {},
      {
        useFrontmatterDates: rec.useFrontmatterDates !== false,
        suppressBatchBursts: true,
        isCtimeBurst,
        isMtimeBurst,
        creationDateAttribute: rec.creationDateAttribute || "",
        modifiedDateAttribute: rec.modifiedDateAttribute || "",
      }
    );
    return Object.assign({}, rec, {
      isCtimeBurst,
      isMtimeBurst,
      isMicroBurst,
      resolvedCreatedMs: resolved.createdMs,
      resolvedModifiedMs: resolved.modifiedMs,
    });
  });
}

function resolveNoteTimestamps(statCtime, statMtime, frontmatter, options) {
  const fm = frontmatter || {};
  const opts = options || {};
  const useFm = opts.useFrontmatterDates !== false;
  const suppressBursts = opts.suppressBatchBursts !== false;
  const isCtimeBurst = suppressBursts && Boolean(opts.isCtimeBurst);
  const isMtimeBurst = suppressBursts && Boolean(opts.isMtimeBurst);

  let fmCreated = null;
  if (useFm || opts.creationDateAttribute) {
    const cKeys = opts.creationDateAttribute
      ? [opts.creationDateAttribute, "created_date", "created", "date", "calender"]
      : ["created_date", "created", "date", "calender"];
    for (const k of cKeys) {
      if (k && fm[k]) {
        const parsed = parseDateString(fm[k]);
        if (parsed) {
          fmCreated = parsed;
          break;
        }
      }
    }
  }

  let fmModified = null;
  if (useFm || opts.modifiedDateAttribute) {
    const mKeys = opts.modifiedDateAttribute
      ? [opts.modifiedDateAttribute, "modified_date", "modified", "updated"]
      : ["modified_date", "modified", "updated"];
    for (const k of mKeys) {
      if (k && fm[k]) {
        const parsed = parseDateString(fm[k]);
        if (parsed) {
          fmModified = parsed;
          break;
        }
      }
    }
  }

  let createdMs = null;
  if (fmCreated) {
    if (!fmCreated.hasTime && !isCtimeBurst && toLocalDateKey(fmCreated.ms) === toLocalDateKey(statCtime)) {
      createdMs = statCtime;
    } else {
      createdMs = fmCreated.ms;
    }
  } else if (!isCtimeBurst && statCtime > 0) {
    createdMs = statCtime;
  } else if (fmModified) {
    createdMs = fmModified.ms;
  }

  let modifiedMs = null;
  if (isMtimeBurst) {
    if (fmModified) {
      modifiedMs = fmModified.ms;
    } else if (fmCreated) {
      modifiedMs = fmCreated.ms;
    }
  } else if (fmModified) {
    if (statMtime > fmModified.ms + 60000) {
      modifiedMs = statMtime;
    } else if (!fmModified.hasTime && toLocalDateKey(fmModified.ms) === toLocalDateKey(statMtime)) {
      modifiedMs = statMtime;
    } else {
      modifiedMs = fmModified.ms;
    }
  } else if (statMtime > 0) {
    modifiedMs = statMtime;
  }

  return { createdMs, modifiedMs };
}

function compactTitleForSummary(title, maxLen) {
  const limit = maxLen || 20;
  let t = String(title || "")
    .replace(/^\[[^\]]+\]\s*/, "")
    .replace(/\s*\([^)]{8,}\)/g, "")
    .trim();
  if (t.length > limit) {
    t = t.slice(0, limit - 1).trimEnd() + "…";
  }
  return t;
}

function buildDeterministicDomainGoal(domainId, items) {
  const unique = [];
  const seen = new Set();
  for (const it of items || []) {
    const short = compactTitleForSummary(it.title || "", 20);
    const key = short.toLowerCase();
    if (short && !seen.has(key)) {
      seen.add(key);
      unique.push(short);
    }
    if (unique.length >= 2) break;
  }
  const dom = DOMAIN_MAP[domainId];
  const label = dom ? dom.label : domainId;
  if (unique.length === 0) {
    return `${label} 관련 노트 ${(items || []).length}건 정리`;
  }
  let text = unique.join(" · ");
  if ((items || []).length > unique.length) {
    text = `${text} 외 ${(items || []).length - unique.length}건`;
  }
  if (text.length > 34) {
    text = text.slice(0, 33).trimEnd() + "…";
  }
  return text;
}

function buildDeterministicHeadline(groups) {
  if (!groups || groups.length === 0) {
    return "기록된 주요 활동 노트 없음";
  }
  const top = groups.slice(0, 2).map((g) => {
    const goal = String(g.goal || g.label || "");
    return goal.length > 18 ? goal.slice(0, 18).replace(/[…\s]+$/, "") : goal;
  });
  let line = top.join(" · ");
  if (groups.length > 2) {
    line = `${line} 외 ${groups.length - 2}개 영역`;
  }
  if (line.length > 44) {
    line = line.slice(0, 43).trimEnd() + "…";
  }
  return line;
}

function formatTimeRange(items, use24Hours) {
  if (!items || items.length === 0) return "";
  const formatted = items.map((it) => formatTimeHHMM(it.time, use24Hours)).filter(Boolean);
  const nonZero = formatted.filter((t) => t !== "00:00" && t !== "12:00 AM");
  const pool = (nonZero.length > 0 ? nonZero : formatted).slice().sort();
  if (pool.length === 0) return "";
  if (pool[0] === pool[pool.length - 1]) return pool[0];
  return `${pool[0]}–${pool[pool.length - 1]}`;
}

function isBulkSyncedEntry(item) {
  const name = String(item.basename || item.path || "").toLowerCase();
  const base = name.split("/").pop() || name;
  return base.startsWith(",tasknote;") || base.startsWith(",routine;;");
}

function buildDayDomainGroups(rawEntries, options) {
  const opts = options || {};
  const aiDay = opts.aiSummary || null;
  const use24Hours = opts.use24Hours !== false;

  // Deduplicate strictly: max 1 entry per file path in this view window/day
  const dedupMap = new Map();
  for (const entry of rawEntries || []) {
    const key = entry.path || (entry.file && entry.file.path) || "";
    if (!key) continue;
    const prev = dedupMap.get(key);
    if (!prev) {
      dedupMap.set(key, Object.assign({}, entry));
    } else {
      const mergedTime = Math.max(prev.time || 0, entry.time || 0);
      const isCreated = prev.attribute === 0 || entry.attribute === 0;
      dedupMap.set(
        key,
        Object.assign({}, prev, entry, {
          time: mergedTime,
          attribute: isCreated ? 0 : 1,
          createdToday: Boolean(prev.createdToday || entry.createdToday || isCreated),
          modifiedToday: Boolean(prev.modifiedToday || entry.modifiedToday || entry.attribute === 1),
        })
      );
    }
  }

  const primaryItems = [];
  const feedItems = [];
  const noiseItems = [];

  for (const item of dedupMap.values()) {
    const tier = item.tier || classifyFileTier(item.path, item.frontmatter);
    if (tier === "NOISE") {
      noiseItems.push(item);
    } else if (tier === "FEED") {
      feedItems.push(item);
    } else {
      primaryItems.push(item);
    }
  }

  const sortDesc = (a, b) => (b.time || 0) - (a.time || 0) || String(a.title || "").localeCompare(String(b.title || ""));
  primaryItems.sort(sortDesc);
  feedItems.sort(sortDesc);
  noiseItems.sort(sortDesc);

  const domainBuckets = new Map();
  for (const item of primaryItems) {
    const domId = item.domain || classifyActivityDomain(item.logicalPath || item.path, item.frontmatter);
    if (!domainBuckets.has(domId)) {
      domainBuckets.set(domId, []);
    }
    domainBuckets.get(domId).push(item);
  }

  const groups = [];
  for (const [domId, items] of domainBuckets.entries()) {
    const meta = DOMAIN_MAP[domId] || DOMAIN_MAP.resource;
    const aiGoal = aiDay && aiDay.domains && aiDay.domains[domId] && aiDay.domains[domId].goal;
    const goal = aiGoal || buildDeterministicDomainGoal(domId, items);

    const bulkSynced = items.filter(isBulkSyncedEntry);
    const regularItems = bulkSynced.length >= BULK_SUBFOLD_THRESHOLD
      ? items.filter((it) => !isBulkSyncedEntry(it))
      : items;
    const foldedBulkItems = bulkSynced.length >= BULK_SUBFOLD_THRESHOLD ? bulkSynced : [];

    groups.push({
      id: domId,
      label: meta.label,
      icon: meta.icon,
      color: meta.color,
      count: items.length,
      latestTime: items[0] ? items[0].time : 0,
      timeRange: formatTimeRange(items, use24Hours),
      goal,
      items,
      regularItems,
      foldedBulkItems,
    });
  }

  groups.sort((a, b) => b.count - a.count || b.latestTime - a.latestTime || a.id.localeCompare(b.id));

  const headline = (aiDay && aiDay.headline) || buildDeterministicHeadline(groups);
  const headlineIsAi = Boolean(aiDay && aiDay.headline && aiDay.summary_source === "spe_chan");

  return {
    groups,
    primaryItems,
    feedItems,
    noiseItems,
    headline,
    headlineIsAi,
  };
}

/* ==================== Pure TaskNotes & Daily Routine Engine ==================== */

function scalarToStr(val) {
  if (val === null || val === undefined) return "";
  if (val instanceof Date) {
    if (Number.isNaN(val.getTime())) return "";
    if (val.getUTCHours() === 0 && val.getUTCMinutes() === 0 && val.getUTCSeconds() === 0) {
      return val.toISOString().slice(0, 10);
    }
    return `${toLocalDateKey(val.getTime())}T${pad2(val.getHours())}:${pad2(val.getMinutes())}`;
  }
  return String(val).trim();
}

function extractYmd(raw) {
  const s = scalarToStr(raw);
  const m = s.match(/(\d{4}-\d{2}-\d{2})/);
  return m ? m[1] : "";
}

function extractTaskHHMM(scheduledRaw, dueRaw, hasDue) {
  const s = scalarToStr(scheduledRaw);
  const ms = s.match(/[T\s](\d{2}:\d{2})/);
  if (ms) return ms[1];
  const d = scalarToStr(dueRaw);
  const md = d.match(/[T\s](\d{2}:\d{2})/);
  if (md) return md[1];
  return hasDue ? "23:59" : "09:00";
}

function parseDateKeyToLocalDate(dateKey) {
  const m = String(dateKey || "").match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return null;
  return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 0, 0, 0, 0);
}

function addDaysToDateKey(dateKey, deltaDays) {
  const dt = parseDateKeyToLocalDate(dateKey);
  if (!dt) return "";
  dt.setDate(dt.getDate() + deltaDays);
  return toLocalDateKey(dt.getTime());
}

function diffDaysDateKey(fromKey, toKey) {
  const a = parseDateKeyToLocalDate(fromKey);
  const b = parseDateKeyToLocalDate(toKey);
  if (!a || !b) return 0;
  return Math.round((b.getTime() - a.getTime()) / 86400000);
}

function formatDdayBadge(effDate, todayKey) {
  const diff = diffDaysDateKey(todayKey, effDate);
  if (diff === 0) return { text: "오늘", kind: "today", diff };
  if (diff < 0) return { text: `${Math.abs(diff)}일 지연`, kind: "overdue", diff };
  if (diff === 1) return { text: "내일", kind: "upcoming", diff };
  return { text: `D-${diff}`, kind: "upcoming", diff };
}

function formatDateKeyHeading(dateKey, todayKey) {
  const dt = parseDateKeyToLocalDate(dateKey);
  if (!dt) return dateKey;
  const base = `${dt.getMonth() + 1}월 ${dt.getDate()}일 (${KO_WEEKDAYS[dt.getDay()]})`;
  if (dateKey === todayKey) return `오늘 · ${base}`;
  return base;
}

function detectCourseName(stem, title, projects) {
  const low = `${stem || ""} ${title || ""}`.toLowerCase();
  for (const [slug, display] of COURSE_DISPLAY) {
    if (low.includes(slug)) return display;
  }
  for (const proj of projects || []) {
    if (proj && !String(proj).includes("2026-2")) {
      return String(proj).trim();
    }
  }
  return "";
}

function isMilestoneTaskNote(stem, contexts, isMilestone) {
  if (isMilestone === true || String(isMilestone || "").trim().toLowerCase() === "true") {
    return true;
  }
  const lowStem = String(stem || "").toLowerCase();
  const ctxSet = new Set((contexts || []).map((c) => String(c || "").toLowerCase()));
  if (
    ctxSet.has("project-milestone") ||
    ctxSet.has("milestone") ||
    ctxSet.has("self-goal") ||
    ctxSet.has("goal") ||
    ctxSet.has("winter-break")
  ) {
    return true;
  }
  if (lowStem.includes("팀-최종-자료")) {
    return false;
  }
  return (
    lowStem.includes("-w11-") ||
    lowStem.includes("-w12-") ||
    lowStem.includes("-w13-") ||
    lowStem.includes("-w14-") ||
    lowStem.includes(";plan;;")
  );
}

function isStrawOrPracticalSubmission(title, _stem) {
  const titleStr = String(title || "");
  return titleStr.includes("[필수제출") || titleStr.includes("[Required]");
}

function classifyScheduleTag(title, stem, contexts, hasDue, isMilestone) {
  const lowStem = String(stem || "").toLowerCase();
  const titleStr = String(title || "");
  const lowTitle = titleStr.toLowerCase();
  const ctxSet = new Set((contexts || []).map((c) => String(c || "").toLowerCase()));

  if (ctxSet.has("online") || lowTitle.includes("온라인")) {
    return "#온라인";
  }
  if (isMilestoneTaskNote(stem, contexts, isMilestone)) {
    return "#목표";
  }
  if (isStrawOrPracticalSubmission(titleStr, lowStem) || lowStem.includes("팀-최종-자료")) {
    return "#마감";
  }
  if (
    lowStem.includes("present") ||
    lowStem.includes("final-presentation") ||
    ctxSet.has("presentation") ||
    titleStr.includes("[필수발표") ||
    titleStr.includes("최종발표") ||
    titleStr.includes("최종 발표")
  ) {
    return "#발표";
  }
  if (lowStem.includes(".makeup") || (ctxSet.has("makeup") && !ctxSet.has("exam"))) {
    return "#보강";
  }
  if (
    ctxSet.has("exam") ||
    lowStem.includes("exam") ||
    lowStem.includes("theory-exam") ||
    lowStem.includes("final-exam") ||
    titleStr.includes("기말고사") ||
    titleStr.includes("이론 시험") ||
    titleStr.includes("중간고사") ||
    titleStr.includes("시험")
  ) {
    return "#시험";
  }
  if (
    hasDue ||
    ctxSet.has("assignment") ||
    ctxSet.has("homework") ||
    ctxSet.has("submission") ||
    titleStr.includes("[마감") ||
    titleStr.includes("[시스템마감")
  ) {
    return "#마감";
  }
  if (ctxSet.has("routine") || lowStem.includes("routine")) {
    return "#온라인";
  }
  return "#수업";
}

function compactLocationLabel(rawLoc) {
  const s = scalarToStr(rawLoc);
  if (!s) return "";
  let cleaned = s.replace(/\s*\([^)]*\)/g, "").trim();
  cleaned = cleaned.replace(/\s+/g, " ");
  if (cleaned.length > 18) {
    cleaned = cleaned.slice(0, 17).trimEnd() + "…";
  }
  return cleaned;
}

function cleanSchedulePhrase(raw) {
  let txt = String(raw || "");
  txt = txt.replace(/\[[^\]]*\]/g, " ");
  txt = txt.replace(/\([^)]*\)/g, " ");
  txt = txt.replace(/\b202\d-\d{2}-\d{2}\b|\b\d{1,2}\/\d{1,2}\b|\b\d{1,2}:\d{2}\b/g, " ");
  txt = txt.replace(/\b(?:G\d{3}(?:-\d+)?|GB\d{3})\b/gi, " ");
  txt = txt.replace(/[·|/,+→]+/g, " ");
  return txt.replace(/\s+/g, " ").trim();
}

function truncatePhraseWords(phrase, maxLen) {
  const s = String(phrase || "").trim();
  if (s.length <= maxLen) return s;
  const words = s.split(/\s+/);
  let out = "";
  for (const w of words) {
    const cand = out ? `${out} ${w}` : w;
    if (cand.length > maxLen) break;
    out = cand;
  }
  return out.length >= 3 ? out : s.slice(0, maxLen).trim();
}

function buildFallbackTaskSummary(item) {
  const course = item.courseName || "";
  const cleaned = cleanSchedulePhrase(item.title || "");
  const low = `${item.stem || ""} ${item.title || ""}`.toLowerCase();

  if (item.shortTag === "#목표" && (low.includes(";plan;;") || low.includes("winter-break"))) {
    if (low.includes("winter-break") || String(item.title || "").includes("겨울방학")) {
      return "겨울방학 목표 · AI 학습 파이프라인 설계";
    }
    const plainPlan = cleaned || humanizeNoteTitle(item.stem || "", { title: item.title });
    return `개인 목표 · ${truncatePhraseWords(plainPlan, 18)}`;
  }

  if (!course) {
    const plain = cleaned || humanizeNoteTitle(item.stem || "", { title: item.title });
    return plain.length > 36 ? plain.slice(0, 35).trimEnd() + "…" : plain;
  }

  const cleanedNoCourse = cleaned.replace(course, "").trim();
  let topic = "";
  let goal = "";

  if (item.shortTag === "#시험") {
    topic = cleaned.includes("이론") ? `${course} 이론시험` : `${course} 기말고사`;
    goal = cleaned.includes("특강") ? "주관식 시험 및 특강 보강" : "지필 평가 응시 및 최종 점검";
  } else if (item.shortTag === "#발표") {
    topic = `${course} 최종발표`;
    if (cleaned.includes("5분")) {
      goal = "5분 라이브 시연·Onshape 공유";
    } else if (cleaned.includes("2일차")) {
      goal = "7분 발표 2일차 및 공식 종강";
    } else if (cleaned.includes("7분")) {
      goal = "7분 발표·2-Up 인쇄 1부 지참";
    } else {
      goal = "현장 발표 및 질의응답 방어";
    }
  } else if (item.shortTag === "#목표") {
    const wkMatch = low.match(/w(1\d)/);
    const wkTag = wkMatch ? `W${wkMatch[1]}` : "목표";
    topic = `${course} ${wkTag}`;
    if (low.includes("어셈블리") || low.includes("결합") || low.includes("mate")) {
      goal = "어셈블리 결합·10p 보고서";
    } else if (low.includes("리허설") || low.includes("인쇄물") || low.includes("2-up")) {
      goal = "7분 리허설·2-Up 인쇄 검수";
    } else if (low.includes("담당부품") || low.includes("3d모델링")) {
      goal = "담당부품 3D모델링 완성";
    } else if (low.includes("오분류") || low.includes("질의방어")) {
      goal = "오분류 분석·Q&A 방어";
    } else if (low.includes("팀통합") || low.includes("bmc")) {
      goal = "팀통합 덱·BMC 완성";
    } else {
      goal = cleanedNoCourse.length >= 4 ? truncatePhraseWords(cleanedNoCourse, 16) : "중간 목표 점검·완성";
    }
  } else if (item.shortTag === "#온라인") {
    topic = `${course} 온라인`;
    goal = low.includes("jmp") ? "JMP 실습 수행 및 과제 출결" : "온라인 실습 완료 및 출결";
  } else if (item.shortTag === "#보강") {
    topic = `${course} 보강`;
    if (cleaned.includes("풀이") || String(item.title || "").includes("범위")) {
      goal = "과제 풀이 및 기말 범위 확인";
    } else if (String(item.title || "").includes("조율") || String(item.title || "").includes("합반")) {
      goal = "보강 참석 및 기말 일정 확인";
    } else {
      goal = "보강 출석 및 운영 공지 확인";
    }
  } else if (item.shortTag === "#마감") {
    if (isStrawOrPracticalSubmission(item.title, item.stem)) {
      return `${course} 빨대 과제 제출 · 달걀 낙하 평가·조기종강`;
    }
    const shortCore = truncatePhraseWords(cleanedNoCourse || "과제", 11);
    topic = truncatePhraseWords(`${course} ${shortCore}`, 15);
    const tailParts = cleanedNoCourse.split(/[·,/]/).map((s) => s.trim()).filter(Boolean);
    const specificGoal = tailParts.length > 1 ? tailParts.slice(1).join("·") : cleanedNoCourse;
    goal = specificGoal && specificGoal.length >= 4 ? truncatePhraseWords(specificGoal, 16) : "과제 완성·제출";
  } else {
    topic = `${course} 수업`;
    goal = cleanedNoCourse.length >= 5 ? truncatePhraseWords(cleanedNoCourse, 14) : "정규 수업 출석 및 진도";
  }

  return `${truncatePhraseWords(topic, 15)} · ${truncatePhraseWords(goal, 16)}`;
}

function parseLocalDateTimeMs(raw) {
  const s = scalarToStr(raw);
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})[T\s](\d{2}):(\d{2})(?::(\d{2}))?/);
  if (!m) return null;
  const dt = new Date(
    Number(m[1]),
    Number(m[2]) - 1,
    Number(m[3]),
    Number(m[4]),
    Number(m[5]),
    m[6] ? Number(m[6]) : 0,
    0
  );
  return Number.isNaN(dt.getTime()) ? null : dt.getTime();
}

function isTimeBoundEventRecord(record) {
  if (!record || typeof record !== "object") return false;
  const ctxSet = new Set(normalizeStringList(record.contexts).map((c) => c.toLowerCase()));
  const hasDeliverableCtx = Array.from(ctxSet).some((c) => DELIVERABLE_CONTEXTS.has(c));
  const tag = String(record.shortTag || "");

  if (tag === "#목표" || tag === "#마감" || record.isMilestone) {
    return false;
  }

  if (ELAPSED_EVENT_TAGS.has(tag)) {
    return !hasDeliverableCtx;
  }

  if (tag === "#발표") {
    const low = `${record.stem || ""} ${record.title || ""}`.toLowerCase();
    const isDeliverableTitle =
      hasDeliverableCtx ||
      /(?:homework|assignment|milestone|과제\s*제출|보고서\s*제출|발표자료\s*제출|슬라이드\s*제출)/i.test(low);
    return !isDeliverableTitle;
  }

  if (!hasDeliverableCtx && Array.from(ctxSet).some((c) => ELAPSED_EVENT_CONTEXTS.has(c))) {
    return true;
  }

  return false;
}

function computeEventEndMs(record) {
  if (!record || typeof record !== "object") return null;
  const rawEst = Number(record.timeEstimate ?? record.time_estimate ?? record.duration);
  const durationMin = Number.isFinite(rawEst) && rawEst > 0 ? rawEst : 90;

  const schedStart = parseLocalDateTimeMs(record.scheduledRaw || record.scheduled);
  if (schedStart !== null) {
    return schedStart + durationMin * 60 * 1000;
  }

  const dueStart = parseLocalDateTimeMs(record.dueRaw || record.due);
  if (dueStart !== null) {
    return dueStart + durationMin * 60 * 1000;
  }

  const effDate =
    record.effDate ||
    extractYmd(record.dueRaw || record.due) ||
    extractYmd(record.scheduledRaw || record.scheduled);
  if (!effDate) return null;

  if (
    record.hasExplicitTime !== false &&
    record.hhmm &&
    /^\d{2}:\d{2}$/.test(record.hhmm) &&
    record.hhmm !== "23:59"
  ) {
    const combined = parseLocalDateTimeMs(`${effDate}T${record.hhmm}:00`);
    if (combined !== null) {
      return combined + durationMin * 60 * 1000;
    }
  }

  return parseLocalDateTimeMs(`${effDate}T23:59:00`);
}

function isElapsedTimeBoundEvent(record, nowDate) {
  if (!isTimeBoundEventRecord(record)) return false;
  const now =
    nowDate instanceof Date
      ? nowDate
      : typeof nowDate === "number" || typeof nowDate === "string"
        ? new Date(nowDate)
        : new Date();
  const nowMs = now.getTime();
  if (Number.isNaN(nowMs)) return false;
  const endMs = computeEventEndMs(record);
  if (endMs === null) return false;
  return endMs < nowMs;
}

function extractNumericOrLengthField(obj, keys) {
  if (!obj || typeof obj !== "object") return null;
  for (const k of keys) {
    if (!(k in obj) || obj[k] === undefined || obj[k] === null) continue;
    if (Array.isArray(obj[k])) return obj[k].length;
    if (typeof obj[k] === "number" && Number.isFinite(obj[k])) return obj[k];
  }
  return null;
}

function parseVerifySubmissionsOutput(stdout) {
  const raw = String(stdout || "").trim();
  let parsed = null;
  if (raw) {
    try {
      parsed = JSON.parse(raw);
    } catch (_err) {
      const start = raw.indexOf("{");
      const end = raw.lastIndexOf("}");
      if (start >= 0 && end > start) {
        try {
          parsed = JSON.parse(raw.slice(start, end + 1));
        } catch (_err2) {
          parsed = null;
        }
      }
    }
  }

  const nested =
    parsed &&
    (parsed.verify_submissions ||
      parsed.submission_verification ||
      parsed.verification ||
      parsed.auto_close ||
      null);
  const sub = nested && typeof nested === "object" ? nested : parsed || {};

  const submittedClosed =
    extractNumericOrLengthField(sub, [
      "submitted_closed",
      "auto_closed_submitted",
      "submitted_count",
      "submissions_closed",
      "closed_submitted",
      "verified_submitted",
      "submitted_stems",
      "submitted_items",
    ]) ??
    extractNumericOrLengthField(parsed, [
      "submitted_closed",
      "auto_closed_submitted",
      "submitted_count",
      "submissions_closed",
    ]);

  const elapsedClosed =
    extractNumericOrLengthField(sub, [
      "elapsed_closed",
      "auto_closed_elapsed",
      "elapsed_count",
      "elapsed_events_closed",
      "closed_elapsed",
      "elapsed_stems",
      "elapsed_items",
    ]) ??
    extractNumericOrLengthField(parsed, [
      "elapsed_closed",
      "auto_closed_elapsed",
      "elapsed_count",
      "elapsed_events_closed",
    ]);

  let totalClosed =
    extractNumericOrLengthField(sub, [
      "auto_closed_total",
      "total_closed",
      "auto_closed_count",
      "closed_count",
      "verified_closed",
      "auto_closed",
      "closed_stems",
    ]) ??
    extractNumericOrLengthField(parsed, [
      "auto_closed_total",
      "total_closed",
      "auto_closed_count",
      "closed_count",
      "verified_closed",
    ]);

  if (totalClosed === null) {
    totalClosed = (submittedClosed || 0) + (elapsedClosed || 0);
  }

  const spechanClosed =
    extractNumericOrLengthField(parsed, ["spechan_lms_closed"]) ??
    extractNumericOrLengthField(sub, ["spechan_lms_closed"]) ??
    0;

  const remainingOverdue =
    extractNumericOrLengthField(parsed, ["overdue_count", "remaining_overdue"]) ??
    extractNumericOrLengthField(sub, ["overdue_count", "remaining_overdue"]);

  const parts = [];
  if (spechanClosed > 0) parts.push(`스페짱 LMS ${spechanClosed}건`);
  if (submittedClosed !== null && submittedClosed > 0) parts.push(`제출 확인 ${submittedClosed}건`);
  if (elapsedClosed !== null && elapsedClosed > 0) parts.push(`종료 이벤트 ${elapsedClosed}건`);

  let noticeText = "";
  if (totalClosed > 0) {
    const detail = parts.length > 0 ? ` (${parts.join(" · ")})` : "";
    const remain = remainingOverdue !== null ? ` · 잔여 지연 ${remainingOverdue}건` : "";
    noticeText = `🤖 스페짱 LMS 자동 확인: ${totalClosed}건 제출·완료 처리${detail}${remain}`;
  } else if (parsed) {
    const remain = remainingOverdue !== null ? ` (잔여 지연 ${remainingOverdue}건)` : "";
    noticeText = `✓ 스페짱 LMS 확인 완료: 추가 제출 완료 없음${remain}`;
  } else {
    noticeText = "✓ 스페짱 LMS 확인 완료";
  }

  return {
    parsed,
    submittedClosed: submittedClosed || 0,
    elapsedClosed: elapsedClosed || 0,
    spechanClosed: spechanClosed || 0,
    totalClosed,
    remainingOverdue,
    noticeText,
  };
}

function buildOverdueFingerprint(overdueItems) {
  if (!Array.isArray(overdueItems) || overdueItems.length === 0) return "";
  return overdueItems
    .map((it) => String((it && (it.path || (it.file && it.file.path) || it.stem || it.title)) || ""))
    .filter(Boolean)
    .sort()
    .join("|");
}

function shouldAutoVerifyOverdue(overdueItems, state, nowMs, cooldownMs) {
  const fp = buildOverdueFingerprint(overdueItems);
  if (!fp) return { run: false, fingerprint: "" };
  const st = state || {};
  const cd = typeof cooldownMs === "number" && cooldownMs > 0 ? cooldownMs : AUTO_VERIFY_OVERDUE_COOLDOWN_MS;
  const lastAt = Number(st.lastAt || 0);
  const lastFp = String(st.lastFingerprint || "");
  if (lastFp === fp && nowMs - lastAt < cd) {
    return { run: false, fingerprint: fp };
  }
  return { run: true, fingerprint: fp };
}

function parseTaskNoteRecord(fileOrPath, frontmatter, summaryMap, options) {
  const opts = options || {};
  const fm = frontmatter || {};
  const isFileObj = Boolean(fileOrPath && typeof fileOrPath === "object" && fileOrPath.path);
  const rawPath = isFileObj ? fileOrPath.path : String(fileOrPath || "");
  const normPath = rawPath.replace(/\\/g, "/");
  const filename = normPath.split("/").pop() || "";

  if (!filename.startsWith(",tasknote;")) {
    return null;
  }
  if (opts.taskNotesDir) {
    const dirNorm = String(opts.taskNotesDir).replace(/\\/g, "/").replace(/\/+$/, "");
    if (dirNorm && !normPath.startsWith(`${dirNorm}/`)) {
      return null;
    }
  }

  const rawTypes = normalizeStringList(fm.type).map((t) => t.toLowerCase());
  if (rawTypes.length > 0 && !rawTypes.includes("tasknote")) {
    return null;
  }

  const status = scalarToStr(fm.status).toLowerCase() || "open";
  const archived = fm.archived === true || scalarToStr(fm.archived).toLowerCase() === "true";
  if (archived || status === "cancelled" || status === "canceled") {
    return null;
  }

  const isDone = status === "done" || status === "completed";
  if (isDone && !opts.includeDone) {
    return null;
  }

  const schedRaw = scalarToStr(fm.scheduled);
  const dueRaw = scalarToStr(fm.due);
  const schedDate = extractYmd(schedRaw);
  const dueDate = extractYmd(dueRaw);
  const effDate = dueDate || schedDate;
  if (!effDate) {
    return null;
  }

  if (opts.todayKey && !isDone && !opts.includePastNoDue && effDate < opts.todayKey && !dueDate) {
    return null;
  }

  const stem = filename.toLowerCase().endsWith(".md") ? filename.slice(0, -3) : filename;
  const title = scalarToStr(fm.title) || stem;
  const priority = scalarToStr(fm.priority).toLowerCase() || "normal";
  const locationRaw = scalarToStr(fm.location);
  const locationCompact = compactLocationLabel(locationRaw);
  const contexts = normalizeStringList(fm.contexts);
  const projects = normalizeStringList(fm.projects);
  const courseName = detectCourseName(stem, title, projects);
  const rawMilestone = fm.milestone === true || scalarToStr(fm.milestone).toLowerCase() === "true";
  const isMilestone = isMilestoneTaskNote(stem, contexts, rawMilestone);
  const shortTag = classifyScheduleTag(title, stem, contexts, Boolean(dueDate), rawMilestone);
  const tagMeta = SCHEDULE_TAG_META[shortTag] || SCHEDULE_TAG_META["#수업"];
  const hhmm = extractTaskHHMM(schedRaw, dueRaw, Boolean(dueDate));
  const rawEstimate = Number(fm.timeEstimate ?? fm.time_estimate ?? fm.duration);
  const timeEstimate = Number.isFinite(rawEstimate) && rawEstimate > 0 ? rawEstimate : null;
  const hasExplicitTime =
    parseLocalDateTimeMs(schedRaw) !== null || parseLocalDateTimeMs(dueRaw) !== null;

  const baseRecord = {
    file: isFileObj ? fileOrPath : null,
    path: normPath,
    stem,
    title,
    status,
    isDone,
    isElapsedEvent: false,
    isMilestone,
    priority,
    scheduledRaw: schedRaw,
    dueRaw,
    schedDate,
    dueDate,
    effDate,
    hhmm,
    hasExplicitTime,
    timeEstimate,
    locationRaw,
    locationCompact,
    contexts,
    projects,
    courseName,
    shortTag,
    tagLabel: tagMeta.label,
    color: tagMeta.color,
    dotGroup: tagMeta.dotGroup,
    tagRank: tagMeta.rank,
  };

  const cachedEntry = summaryMap && summaryMap[stem];
  const cachedTag =
    cachedEntry && typeof cachedEntry === "object" ? scalarToStr(cachedEntry.tag) : "";
  const rawCachedSummary =
    cachedEntry && typeof cachedEntry === "object"
      ? scalarToStr(cachedEntry.summary)
      : typeof cachedEntry === "string"
        ? cachedEntry.trim()
        : "";
  const cacheTagValid = !cachedTag || cachedTag === shortTag;
  const cacheSummaryValid =
    cacheTagValid &&
    Boolean(rawCachedSummary) &&
    !(isStrawOrPracticalSubmission(title, stem) && rawCachedSummary.includes("발표")) &&
    !(shortTag === "#목표" && rawCachedSummary.includes("PPT 제출"));
  baseRecord.summary = cacheSummaryValid ? rawCachedSummary : buildFallbackTaskSummary(baseRecord);
  baseRecord.summaryIsAi = Boolean(cacheSummaryValid && cachedEntry && cachedEntry.source === "spechan");

  return baseRecord;
}

function compareScheduleRecords(a, b) {
  return (
    String(a.effDate || "").localeCompare(String(b.effDate || "")) ||
    String(a.hhmm || "").localeCompare(String(b.hhmm || "")) ||
    (a.tagRank ?? 9) - (b.tagRank ?? 9) ||
    String(a.stem || "").localeCompare(String(b.stem || ""))
  );
}

function buildScheduleAgenda(taskRecords, options) {
  const opts = options || {};
  const realNow = new Date();
  const todayKey = opts.todayKey || toLocalDateKey(realNow.getTime());
  const sinceDays = typeof opts.sinceDays === "number" ? opts.sinceDays : 7;
  const sinceKey = opts.sinceDate || addDaysToDateKey(todayKey, -sinceDays);
  const includeDone = Boolean(opts.includeDone);

  let nowDate;
  if (opts.nowDate instanceof Date) {
    nowDate = opts.nowDate;
  } else if (typeof opts.nowDate === "number" || typeof opts.nowDate === "string") {
    nowDate = new Date(opts.nowDate);
  } else if (opts.todayKey && opts.todayKey !== toLocalDateKey(realNow.getTime())) {
    nowDate = parseDateKeyToLocalDate(opts.todayKey) || realNow;
  } else {
    nowDate = realNow;
  }

  const overdue = [];
  const today = [];
  const upcoming = [];
  const doneInWindow = [];
  const elapsedEvents = [];
  const allByDate = new Map();
  let pastNoDueExcluded = 0;
  let elapsedEventsExcluded = 0;

  for (const rec of taskRecords || []) {
    if (!rec || !rec.effDate) continue;
    if (rec.status === "cancelled" || rec.status === "canceled") continue;

    if (rec.isDone) {
      if (!allByDate.has(rec.effDate)) allByDate.set(rec.effDate, []);
      allByDate.get(rec.effDate).push(rec);
      if (rec.effDate >= sinceKey) {
        doneInWindow.push(rec);
      }
      continue;
    }

    if (rec.effDate < todayKey && !rec.dueDate) {
      if (!allByDate.has(rec.effDate)) allByDate.set(rec.effDate, []);
      allByDate.get(rec.effDate).push(rec);
      pastNoDueExcluded += 1;
      continue;
    }

    if (isElapsedTimeBoundEvent(rec, nowDate)) {
      const elapsedRec = Object.assign({}, rec, { isElapsedEvent: true });
      if (!allByDate.has(elapsedRec.effDate)) allByDate.set(elapsedRec.effDate, []);
      allByDate.get(elapsedRec.effDate).push(elapsedRec);
      elapsedEventsExcluded += 1;
      if (elapsedRec.effDate >= sinceKey) {
        elapsedEvents.push(elapsedRec);
        doneInWindow.push(elapsedRec);
      }
      continue;
    }

    if (!allByDate.has(rec.effDate)) allByDate.set(rec.effDate, []);
    allByDate.get(rec.effDate).push(rec);

    if (rec.effDate < todayKey) {
      if (rec.effDate >= sinceKey) {
        overdue.push(rec);
      }
    } else if (rec.effDate === todayKey) {
      today.push(rec);
    } else {
      upcoming.push(rec);
    }
  }

  overdue.sort(compareScheduleRecords);
  today.sort(compareScheduleRecords);
  upcoming.sort(compareScheduleRecords);
  doneInWindow.sort(compareScheduleRecords);
  elapsedEvents.sort(compareScheduleRecords);
  for (const list of allByDate.values()) {
    list.sort(compareScheduleRecords);
  }

  const forwardActive = [...today, ...upcoming];
  const allActive = [...overdue, ...today, ...upcoming];
  const visibleForDots = includeDone ? [...allActive, ...doneInWindow] : allActive;

  const byDate = new Map();
  const dateDots = new Map();

  for (const rec of visibleForDots) {
    if (!byDate.has(rec.effDate)) byDate.set(rec.effDate, []);
    byDate.get(rec.effDate).push(rec);
  }

  for (const [dk, list] of byDate.entries()) {
    list.sort(compareScheduleRecords);
    const activeOnDay = list.filter((x) => !x.isDone && !x.isElapsedEvent);
    const dotPool = (activeOnDay.length > 0 ? activeOnDay : list)
      .slice()
      .sort((a, b) => (a.tagRank ?? 9) - (b.tagRank ?? 9) || compareScheduleRecords(a, b));
    const seenColors = new Set();
    const dots = [];
    for (const item of dotPool) {
      if (seenColors.has(item.color)) continue;
      seenColors.add(item.color);
      dots.push({
        color: item.color,
        label: item.tagLabel,
        tag: item.shortTag,
        dotGroup: item.dotGroup,
      });
      if (dots.length >= 5) break;
    }
    dateDots.set(dk, {
      count: activeOnDay.length,
      totalCount: list.length,
      overdueCount: activeOnDay.filter((x) => x.effDate < todayKey && Boolean(x.dueDate)).length,
      dots,
    });
  }

  return {
    todayKey,
    sinceKey,
    overdue,
    today,
    upcoming,
    forwardActive,
    allActive,
    doneInWindow,
    elapsedEvents,
    byDate,
    allByDate,
    dateDots,
    pastNoDueExcluded,
    elapsedEventsExcluded,
    counts: {
      all: forwardActive.length,
      overdue: overdue.length,
      today: today.length,
      upcoming: upcoming.length,
      done: doneInWindow.length,
      elapsed: elapsedEvents.length,
    },
  };
}

function groupTasksByDateHeaders(items, todayKey) {
  const map = new Map();
  for (const item of items || []) {
    if (!map.has(item.effDate)) map.set(item.effDate, []);
    map.get(item.effDate).push(item);
  }
  const groups = [];
  for (const [dk, list] of Array.from(map.entries()).sort((a, b) => a[0].localeCompare(b[0]))) {
    const dday = formatDdayBadge(dk, todayKey);
    groups.push({
      key: dk,
      header: formatDateKeyHeading(dk, todayKey),
      ddayText: dk === todayKey ? "" : dday.text,
      kind: dk === todayKey ? "today" : dk < todayKey ? "overdue" : "upcoming",
      count: list.length,
      items: list,
    });
  }
  return groups;
}

function buildFilteredScheduleGroups(agenda, filterMode, selection, includeDone) {
  const todayKey = agenda.todayKey;
  const groups = [];

  if (filterMode === "overdue") {
    if (agenda.overdue.length > 0) {
      groups.push({
        key: "overdue",
        header: "지연",
        ddayText: "",
        kind: "overdue",
        count: agenda.overdue.length,
        items: agenda.overdue,
      });
    }
    return groups;
  }

  if (filterMode === "today") {
    if (agenda.today.length > 0) {
      groups.push({
        key: todayKey,
        header: formatDateKeyHeading(todayKey, todayKey),
        ddayText: "",
        kind: "today",
        count: agenda.today.length,
        items: agenda.today,
      });
    }
    if (includeDone) {
      const doneToday = agenda.doneInWindow.filter((x) => x.effDate === todayKey);
      if (doneToday.length > 0) {
        groups.push({
          key: "done-today",
          header: "오늘 완료 · 종료",
          ddayText: "",
          kind: "done",
          count: doneToday.length,
          items: doneToday,
        });
      }
    }
    return groups;
  }

  if (filterMode === "upcoming") {
    groups.push(...groupTasksByDateHeaders(agenda.upcoming, todayKey));
    if (includeDone) {
      const doneFuture = agenda.doneInWindow.filter((x) => x.effDate > todayKey);
      if (doneFuture.length > 0) {
        groups.push({
          key: "done-upcoming",
          header: "완료된 예정 일정",
          ddayText: "",
          kind: "done",
          count: doneFuture.length,
          items: doneFuture,
        });
      }
    }
    return groups;
  }

  if (filterMode === "date" && selection && selection.date) {
    const dk = toLocalDateKey(selection.date.getTime());
    const pool = agenda.byDate.get(dk) || agenda.allByDate.get(dk) || [];
    const filtered = includeDone ? pool : pool.filter((x) => !x.isDone && !x.isElapsedEvent);
    if (filtered.length > 0) {
      groups.push(...groupTasksByDateHeaders(filtered, todayKey));
    }
    return groups;
  }

  if (filterMode === "period" && selection && selection.date) {
    const firstDow = getEffectiveFirstDayOfWeek(activeSettings);
    let dateKeys = [];
    if (selection.type === SelectionType.Week) {
      const ws = startOfWeek(selection.date, firstDow);
      dateKeys = listDateKeysInRange(ws, addDays(ws, 6));
    } else if (selection.type === SelectionType.Month) {
      const ms = new Date(selection.date.getFullYear(), selection.date.getMonth(), 1);
      const me = new Date(selection.date.getFullYear(), selection.date.getMonth() + 1, 0);
      dateKeys = listDateKeysInRange(ms, me);
    } else if (selection.type === SelectionType.Range && selection.toDate) {
      const a = startOfLocalDay(selection.date);
      const b = startOfLocalDay(selection.toDate);
      dateKeys = a <= b ? listDateKeysInRange(a, b) : listDateKeysInRange(b, a);
    } else {
      dateKeys = [toLocalDateKey(selection.date.getTime())];
    }
    const collected = [];
    for (const dk of dateKeys) {
      const list = agenda.byDate.get(dk) || [];
      for (const item of list) {
        if (includeDone || (!item.isDone && !item.isElapsedEvent)) collected.push(item);
      }
    }
    if (collected.length > 0) {
      groups.push(...groupTasksByDateHeaders(collected, todayKey));
    }
    return groups;
  }

  // Default "all" (forward schedule): Today + Upcoming ONLY (Overdue lives strictly inside "지연" tab)
  groups.push(...groupTasksByDateHeaders([...agenda.today, ...agenda.upcoming], todayKey));
  if (includeDone && agenda.doneInWindow.length > 0) {
    groups.push({
      key: "done",
      header: "완료 · 종료",
      ddayText: "",
      kind: "done",
      count: agenda.doneInWindow.length,
      items: agenda.doneInWindow,
    });
  }
  return groups;
}

function cleanRoutineCellText(raw) {
  let s = String(raw || "");
  s = s.replace(/\[\[[^\]|]+\|([^\]]+)\]\]/g, "$1");
  s = s.replace(/\[\[,tasknote;[^\]]+\]\]/g, "");
  s = s.replace(/\[\[([^\]]+)\]\]/g, "$1");
  s = s.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  s = s.replace(/[*`]+/g, "");
  s = s.replace(/\(\s*\)/g, "");
  s = s.replace(/\s+/g, " ").trim();
  return s;
}

function extractRoutineBlocks(markdownText) {
  const lines = String(markdownText || "").split(/\r?\n/);
  const blocks = [];
  let inSection1 = false;
  let sawSection1 = false;
  let currentPeriod = "";

  const pushTimeEntry = (rawTime, rawTask) => {
    const cleanTime = String(rawTime || "").replace(/[*`]/g, "").trim();
    const tm = cleanTime.match(/^(\d{1,2}:\d{2})(?:\s*[–~-]\s*(\d{1,2}:\d{2}))?/);
    if (!tm) return;
    const startTime = tm[1].length === 4 ? `0${tm[1]}` : tm[1];
    const endTime = tm[2] ? (tm[2].length === 4 ? `0${tm[2]}` : tm[2]) : "";
    const timeLabel = endTime ? `${startTime}–${endTime}` : startTime;

    const boldLead = String(rawTask || "").match(/^\s*\*\*([^*]+)\*\*\s*(?:·\s*(.*))?$/);
    let title = "";
    let detail = "";
    if (boldLead) {
      title = cleanRoutineCellText(boldLead[1]);
      detail = cleanRoutineCellText(boldLead[2] || "");
    } else {
      const cleanedAll = cleanRoutineCellText(rawTask);
      const splitIdx = cleanedAll.indexOf(" · ");
      if (splitIdx > 0) {
        title = cleanedAll.slice(0, splitIdx).trim();
        detail = cleanedAll.slice(splitIdx + 3).trim();
      } else {
        title = cleanedAll;
      }
    }
    if (!title) return;
    if (detail.length > 70) {
      detail = detail.slice(0, 69).trimEnd() + "…";
    }
    blocks.push({
      time: timeLabel,
      startTime,
      endTime,
      period: currentPeriod || "일과",
      title,
      detail,
    });
  };

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (/^###\s+1\.\s/.test(line)) {
      inSection1 = true;
      sawSection1 = true;
      continue;
    }
    if (inSection1 && (/^####\s+1\.\d/.test(line) || /^###\s+[2-9]\./.test(line))) {
      break;
    }
    if (!inSection1) continue;

    const periodMatch = line.match(/^###\s+.*?(오전|오후|저녁|밤)/);
    if (periodMatch) {
      currentPeriod = periodMatch[1];
      continue;
    }

    if (line.startsWith("|")) {
      const cells = line
        .split("|")
        .slice(1, -1)
        .map((c) => c.trim());
      if (cells.length >= 2 && !/^:?---/.test(cells[0]) && cells[0] !== "시각") {
        pushTimeEntry(cells[0], cells.slice(1).join(" · "));
      }
    }
  }

  // Fallback for routine notes without `### 1.` section tables
  if (!sawSection1 || blocks.length === 0) {
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (line.startsWith("|")) {
        const cells = line
          .split("|")
          .slice(1, -1)
          .map((c) => c.trim());
        if (cells.length >= 2 && /\d{1,2}:\d{2}/.test(cells[0])) {
          pushTimeEntry(cells[0], cells.slice(1).join(" · "));
        }
      } else {
        const bm = line.match(/^-\s+\*\*(\d{1,2}:\d{2}(?:\s*[–~-]\s*\d{1,2}:\d{2})?)\*\*\s*(?:\||·|-|:)\s*(.+)$/);
        if (bm) {
          pushTimeEntry(bm[1], bm[2]);
        }
      }
    }
  }

  return blocks;
}

function isTimeInsideRoutineBlock(block, nowHHMM) {
  if (!block || !block.startTime || !nowHHMM) return false;
  const toMin = (hhmm) => {
    const parts = hhmm.split(":");
    return Number(parts[0]) * 60 + Number(parts[1]);
  };
  const nowM = toMin(nowHHMM);
  const startM = toMin(block.startTime);
  if (!block.endTime) {
    return nowM >= startM && nowM < startM + 30;
  }
  const endM = toMin(block.endTime);
  if (endM >= startM) {
    return nowM >= startM && nowM < endM;
  }
  // Overnight wrap (e.g. 23:10–01:00)
  return nowM >= startM || nowM < endM;
}

function parseQuickAddInput(rawInput, targetDateKey) {
  const trimmed = String(rawInput || "").trim();
  if (!trimmed) return null;
  let hhmm = "";
  let title = trimmed;
  const tm = trimmed.match(/^(\d{1,2}):(\d{2})\s+(.+)$/);
  if (tm) {
    const h = Math.min(23, Math.max(0, Number(tm[1])));
    const m = Math.min(59, Math.max(0, Number(tm[2])));
    hhmm = `${pad2(h)}:${pad2(m)}`;
    title = tm[3].trim();
  } else {
    hhmm = /마감|제출|과제/.test(trimmed) ? "23:59" : "09:00";
  }
  if (!title) return null;

  let slug = title
    .replace(/[\\/:*?"<>|#,;~@!{}[\]()]+/g, " ")
    .trim()
    .replace(/\s+/g, "-")
    .slice(0, 36)
    .replace(/^-+|-+$/g, "");
  if (!slug) slug = `task-${Date.now().toString(36)}`;

  const dateKey = targetDateKey || toLocalDateKey(Date.now());
  return {
    title,
    hhmm,
    slug,
    dateKey,
    filename: `,tasknote;~${dateKey};plan;;${slug}.md`,
  };
}

function buildQuickAddTaskNoteContent(parsed, todayKey, nowIso) {
  const escapedTitle = String(parsed.title).replace(/\\/g, "\\\\").replace(/"/g, '\\"');
  return [
    "---",
    `title: "${escapedTitle}"`,
    "type:",
    '  - "tasknote"',
    'status: "open"',
    'priority: "normal"',
    `scheduled: "${parsed.dateKey}T${parsed.hhmm}:00"`,
    `due: ${parsed.dateKey}`,
    "contexts:",
    '  - "plan"',
    `calender: ${parsed.dateKey}`,
    `dateCreated: "${todayKey}"`,
    `dateModified: "${todayKey}"`,
    `created_date: ${nowIso}`,
    `modified_date: ${nowIso}`,
    "---",
    "### 일정 메모",
    `- ${parsed.title}`,
    "",
  ].join("\n");
}

function getWeekdayRoutineMeta(date) {
  const dow = date instanceof Date ? date.getDay() : new Date().getDay();
  return WEEKDAY_ROUTINE_META[dow] || WEEKDAY_ROUTINE_META[0];
}

/* ==================== Selection State Model ==================== */

const SelectionType = {
  Day: 0,
  Week: 1,
  Month: 2,
  Year: 3,
  Range: 4,
};

function startOfLocalDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate(), 0, 0, 0, 0);
}

function addDays(date, n) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate() + n, 0, 0, 0, 0);
}

function getEffectiveFirstDayOfWeek(settings) {
  const dow = Number(settings && settings.firstDayOfWeek);
  if (dow >= 0 && dow <= 6) return dow;
  if (obsidian && obsidian.moment) {
    try {
      return obsidian.moment().localeData().firstDayOfWeek();
    } catch (_e) {
      return 0;
    }
  }
  return 0;
}

function startOfWeek(date, firstDow) {
  const d = startOfLocalDay(date);
  const diff = (d.getDay() - firstDow + 7) % 7;
  return addDays(d, -diff);
}

function getIsoWeekNumber(date) {
  const tmp = new Date(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()));
  const dayNum = tmp.getUTCDay() || 7;
  tmp.setUTCDate(tmp.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(tmp.getUTCFullYear(), 0, 1));
  return Math.ceil(((tmp - yearStart) / 86400000 + 1) / 7);
}

function listDateKeysInRange(startDate, endDate) {
  const keys = [];
  let cur = startOfLocalDay(startDate);
  const end = startOfLocalDay(endDate);
  let guard = 0;
  while (cur <= end && guard < 400) {
    keys.push(toLocalDateKey(cur.getTime()));
    cur = addDays(cur, 1);
    guard += 1;
  }
  return keys;
}

/* ==================== Incremental Zero-Lag Vault Time Index ==================== */

class VaultActivityIndex {
  constructor(app, getSettingsFn) {
    this.app = app;
    this.getSettings = getSettingsFn;
    this.built = false;
    this.fileRecords = new Map();
    this.dayIndex = new Map(); // dateKey -> Map<filePath, entry>
    this.mtimeBuckets = new Map();
    this.ctimeBuckets = new Map();
    this.primaryMtime5Buckets = new Map();
    this.summaryCache = null;
  }

  reset() {
    this.built = false;
    this.fileRecords.clear();
    this.dayIndex.clear();
    this.mtimeBuckets.clear();
    this.ctimeBuckets.clear();
    this.primaryMtime5Buckets.clear();
  }

  async loadSummaryCache() {
    const settings = this.getSettings();
    if (!settings.useSpeChanSummaryCache || !settings.summaryCachePath) {
      this.summaryCache = null;
      return;
    }
    try {
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      if (!adapter) return;
      const exists = await adapter.exists(settings.summaryCachePath);
      if (!exists) {
        this.summaryCache = null;
        return;
      }
      const raw = await adapter.read(settings.summaryCachePath);
      const parsed = JSON.parse(raw);
      this.summaryCache = parsed && parsed.days ? parsed : null;
    } catch (_err) {
      this.summaryCache = null;
    }
  }

  getAiDaySummary(dateKey) {
    if (!this.summaryCache || !this.summaryCache.days) return null;
    return this.summaryCache.days[dateKey] || null;
  }

  ensureBuilt() {
    if (this.built) return;
    this.buildFullIndex();
  }

  buildFullIndex() {
    this.reset();
    const files = this.app.vault.getMarkdownFiles();

    // Pass 1: 10s global burst + 5s PRIMARY micro-burst bucket counts (pure memory, zero I/O)
    for (const file of files) {
      const mtime = file.stat.mtime || 0;
      const ctime = file.stat.ctime || 0;
      const mb = Math.floor(mtime / BURST_BUCKET_MS);
      const cb = Math.floor(ctime / BURST_BUCKET_MS);
      this.mtimeBuckets.set(mb, (this.mtimeBuckets.get(mb) || 0) + 1);
      this.ctimeBuckets.set(cb, (this.ctimeBuckets.get(cb) || 0) + 1);

      const fm = this._getFrontmatter(file);
      const tier = classifyFileTier(file.path, fm);
      if (tier === "PRIMARY" && mtime > 0) {
        const mb5 = Math.floor(mtime / MICRO_BURST_BUCKET_MS);
        this.primaryMtime5Buckets.set(mb5, (this.primaryMtime5Buckets.get(mb5) || 0) + 1);
      }
    }

    // Pass 2: Frontmatter-first metadataCache resolution + day bucketing
    for (const file of files) {
      this._indexSingleFile(file);
    }
    this.built = true;
  }

  _getFrontmatter(file) {
    const cache = this.app.metadataCache.getFileCache(file);
    return (cache && cache.frontmatter) || {};
  }

  _indexSingleFile(file) {
    const settings = this.getSettings();
    const fm = this._getFrontmatter(file);
    const mtime = file.stat.mtime || 0;
    const ctime = file.stat.ctime || 0;
    const mb = Math.floor(mtime / BURST_BUCKET_MS);
    const cb = Math.floor(ctime / BURST_BUCKET_MS);
    const mb5 = Math.floor(mtime / MICRO_BURST_BUCKET_MS);

    const logicalPath = toLogicalVaultPath(file.path);
    const tier = classifyFileTier(file.path, fm);

    const is10sMtimeBurst = (this.mtimeBuckets.get(mb) || 0) >= BURST_THRESHOLD;
    const isMicroBurst =
      tier === "PRIMARY" &&
      mtime > 0 &&
      (this.primaryMtime5Buckets.get(mb5) || 0) >= MICRO_BURST_THRESHOLD &&
      hasOlderFrontmatterModifiedDay(mtime, fm, settings);
    const isMtimeBurst = is10sMtimeBurst || isMicroBurst;
    const isCtimeBurst = (this.ctimeBuckets.get(cb) || 0) >= BURST_THRESHOLD;

    const { createdMs, modifiedMs } = resolveNoteTimestamps(
      ctime,
      mtime,
      fm,
      {
        useFrontmatterDates: settings.useFrontmatterDates,
        suppressBatchBursts: settings.suppressBatchBursts,
        isCtimeBurst,
        isMtimeBurst,
        creationDateAttribute: settings.creationDateAttribute,
        modifiedDateAttribute: settings.modifiedDateAttribute,
      }
    );

    const domain = tier === "PRIMARY" ? classifyActivityDomain(logicalPath, fm) : "";
    const title = humanizeNoteTitle(file, fm);
    const subCategory = tier === "FEED"
      ? classifyFeedCategory(file.path)
      : tier === "NOISE"
        ? classifyNoiseCategory(file.path, fm)
        : "";

    const createdKey = createdMs ? toLocalDateKey(createdMs) : "";
    const modifiedKey = modifiedMs ? toLocalDateKey(modifiedMs) : "";
    const dayKeys = [];

    // Same-day C+M deduplication: at most 1 entry per file per calendar day
    if (createdKey && createdKey === modifiedKey) {
      const mergedTime = Math.max(createdMs, modifiedMs);
      this._putDayEntry(createdKey, {
        file,
        path: file.path,
        basename: file.basename,
        logicalPath,
        tier,
        domain,
        subCategory,
        title,
        time: mergedTime,
        attribute: 0,
        createdToday: true,
        modifiedToday: modifiedMs - createdMs > 300000,
      });
      dayKeys.push(createdKey);
    } else {
      if (createdKey) {
        this._putDayEntry(createdKey, {
          file,
          path: file.path,
          basename: file.basename,
          logicalPath,
          tier,
          domain,
          subCategory,
          title,
          time: createdMs,
          attribute: 0,
          createdToday: true,
          modifiedToday: false,
        });
        dayKeys.push(createdKey);
      }
      if (modifiedKey) {
        this._putDayEntry(modifiedKey, {
          file,
          path: file.path,
          basename: file.basename,
          logicalPath,
          tier,
          domain,
          subCategory,
          title,
          time: modifiedMs,
          attribute: 1,
          createdToday: false,
          modifiedToday: true,
        });
        dayKeys.push(modifiedKey);
      }
    }

    this.fileRecords.set(file.path, {
      path: file.path,
      tier,
      dayKeys,
      mBucket: mb,
      cBucket: cb,
      m5Bucket: tier === "PRIMARY" && mtime > 0 ? mb5 : null,
    });
  }

  _putDayEntry(dateKey, entry) {
    let bucket = this.dayIndex.get(dateKey);
    if (!bucket) {
      bucket = new Map();
      this.dayIndex.set(dateKey, bucket);
    }
    bucket.set(entry.path, entry);
  }

  removePath(filePath) {
    const prev = this.fileRecords.get(filePath);
    if (!prev) return;
    for (const dk of prev.dayKeys) {
      const dayMap = this.dayIndex.get(dk);
      if (dayMap) {
        dayMap.delete(filePath);
        if (dayMap.size === 0) {
          this.dayIndex.delete(dk);
        }
      }
    }
    const mc = (this.mtimeBuckets.get(prev.mBucket) || 1) - 1;
    if (mc <= 0) this.mtimeBuckets.delete(prev.mBucket);
    else this.mtimeBuckets.set(prev.mBucket, mc);

    const cc = (this.ctimeBuckets.get(prev.cBucket) || 1) - 1;
    if (cc <= 0) this.ctimeBuckets.delete(prev.cBucket);
    else this.ctimeBuckets.set(prev.cBucket, cc);

    if (prev.m5Bucket !== null && prev.m5Bucket !== undefined) {
      const m5c = (this.primaryMtime5Buckets.get(prev.m5Bucket) || 1) - 1;
      if (m5c <= 0) this.primaryMtime5Buckets.delete(prev.m5Bucket);
      else this.primaryMtime5Buckets.set(prev.m5Bucket, m5c);
    }

    this.fileRecords.delete(filePath);
  }

  updateSingleFile(file, oldPath) {
    if (!this.built) return;
    if (oldPath && oldPath !== file.path) {
      this.removePath(oldPath);
    }
    this.removePath(file.path);
    const mtime = file.stat.mtime || 0;
    const ctime = file.stat.ctime || 0;
    const mb = Math.floor(mtime / BURST_BUCKET_MS);
    const cb = Math.floor(ctime / BURST_BUCKET_MS);
    this.mtimeBuckets.set(mb, (this.mtimeBuckets.get(mb) || 0) + 1);
    this.ctimeBuckets.set(cb, (this.ctimeBuckets.get(cb) || 0) + 1);

    const fm = this._getFrontmatter(file);
    const tier = classifyFileTier(file.path, fm);
    if (tier === "PRIMARY" && mtime > 0) {
      const mb5 = Math.floor(mtime / MICRO_BURST_BUCKET_MS);
      this.primaryMtime5Buckets.set(mb5, (this.primaryMtime5Buckets.get(mb5) || 0) + 1);
    }
    this._indexSingleFile(file);
  }

  getCalendarIndicatorsForDay(dateKey) {
    this.ensureBuilt();
    const dayMap = this.dayIndex.get(dateKey);
    if (!dayMap || dayMap.size === 0) {
      return { primaryCount: 0, domainDots: [] };
    }
    const counts = new Map();
    let primaryCount = 0;
    for (const entry of dayMap.values()) {
      if (entry.tier !== "PRIMARY") continue;
      primaryCount += 1;
      counts.set(entry.domain, (counts.get(entry.domain) || 0) + 1);
    }
    const domainDots = Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .slice(0, 4)
      .map(([domId]) => DOMAIN_MAP[domId] || DOMAIN_MAP.resource);
    return { primaryCount, domainDots };
  }

  getEntriesForSelection(selection) {
    this.ensureBuilt();
    const firstDow = getEffectiveFirstDayOfWeek(this.getSettings());
    let dateKeys = [];

    if (selection.type === SelectionType.Day) {
      dateKeys = [toLocalDateKey(selection.date.getTime())];
    } else if (selection.type === SelectionType.Week) {
      const ws = startOfWeek(selection.date, firstDow);
      dateKeys = listDateKeysInRange(ws, addDays(ws, 6));
    } else if (selection.type === SelectionType.Month) {
      const ms = new Date(selection.date.getFullYear(), selection.date.getMonth(), 1);
      const me = new Date(selection.date.getFullYear(), selection.date.getMonth() + 1, 0);
      dateKeys = listDateKeysInRange(ms, me);
    } else if (selection.type === SelectionType.Range && selection.toDate) {
      const a = startOfLocalDay(selection.date);
      const b = startOfLocalDay(selection.toDate);
      dateKeys = a <= b ? listDateKeysInRange(a, b) : listDateKeysInRange(b, a);
    } else {
      dateKeys = [toLocalDateKey(selection.date.getTime())];
    }

    const collected = [];
    for (const dk of dateKeys) {
      const dayMap = this.dayIndex.get(dk);
      if (!dayMap) continue;
      for (const entry of dayMap.values()) {
        collected.push(entry);
      }
    }
    return collected;
  }
}

/* ==================== Live TaskNotes & Routine Schedule Index ==================== */

class TaskNotesScheduleIndex {
  constructor(app, getSettingsFn) {
    this.app = app;
    this.getSettings = getSettingsFn;
    this.summaryEntries = {};
    this.dirty = true;
    this._cachedAgenda = null;
    this._cachedTodayKey = "";
    this._cachedIncludeDone = null;
    this._cachedMinuteKey = "";
    this._routineCache = new Map(); // path:mtime -> { file, weekdayKo, blocks }
    this._optimisticStatus = new Map(); // path -> { status, expiresAt }
    this._diskStatusOverrides = new Map(); // path -> { status, mtime }
  }

  markDirty() {
    this.dirty = true;
  }

  _readDiskStatusIfAvailable(file) {
    if (!file || !file.path) return null;
    try {
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      const basePath = adapter && typeof adapter.getBasePath === "function" ? adapter.getBasePath() : "";
      if (!basePath) return null;
      const fs = require("fs");
      const pathMod = require("path");
      const fullPath = pathMod.join(basePath, file.path);
      const st = fs.statSync(fullPath);
      const prev = this._diskStatusOverrides.get(file.path);
      if (prev && prev.mtime === st.mtimeMs) {
        return prev.status;
      }
      const fd = fs.openSync(fullPath, "r");
      let head = "";
      try {
        const buf = Buffer.alloc(640);
        const bytesRead = fs.readSync(fd, buf, 0, buf.length, 0);
        head = buf.slice(0, bytesRead).toString("utf8");
      } finally {
        fs.closeSync(fd);
      }
      const fmMatch = head.match(/^---\r?\n([\s\S]*?)\r?\n---/);
      const fmText = fmMatch ? fmMatch[1] : head;
      const m = fmText.match(/^status:\s*["']?([a-zA-Z_-]+)["']?\s*$/m);
      const status = m ? m[1].toLowerCase() : null;
      this._diskStatusOverrides.set(file.path, { status, mtime: st.mtimeMs });
      return status;
    } catch (_err) {
      return null;
    }
  }

  setOptimisticStatus(filePath, status) {
    if (!filePath) return;
    this._optimisticStatus.set(filePath, {
      status: String(status || "open").toLowerCase(),
      expiresAt: Date.now() + 3000,
    });
    this.dirty = true;
  }

  clearOptimisticStatus(filePath) {
    if (filePath && this._optimisticStatus.has(filePath)) {
      this._optimisticStatus.delete(filePath);
    }
  }

  invalidateRoutine(filePath) {
    if (!filePath) {
      this._routineCache.clear();
      return;
    }
    for (const k of Array.from(this._routineCache.keys())) {
      if (k.startsWith(`${filePath}:`)) {
        this._routineCache.delete(k);
      }
    }
  }

  async loadTaskSummaryCache() {
    const settings = this.getSettings();
    const cachePath = settings.taskNotesSummaryCachePath || DEFAULT_TASKNOTES_SUMMARY_CACHE;
    if (!cachePath) {
      this.summaryEntries = {};
      this.dirty = true;
      return;
    }
    try {
      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      if (!adapter) return;
      const exists = await adapter.exists(cachePath);
      if (!exists) {
        this.summaryEntries = {};
        this.dirty = true;
        return;
      }
      const raw = await adapter.read(cachePath);
      const parsed = JSON.parse(raw);
      this.summaryEntries = parsed && parsed.entries && typeof parsed.entries === "object"
        ? parsed.entries
        : {};
      this.dirty = true;
    } catch (_err) {
      this.summaryEntries = {};
      this.dirty = true;
    }
  }

  getAgenda(todayKey, includeDone, nowDate) {
    const now = nowDate instanceof Date ? nowDate : new Date();
    const tKey = todayKey || toLocalDateKey(now.getTime());
    const incDone = Boolean(includeDone);
    const minuteKey = `${tKey}T${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
    if (
      !this.dirty &&
      this._cachedAgenda &&
      this._cachedTodayKey === tKey &&
      this._cachedIncludeDone === incDone &&
      this._cachedMinuteKey === minuteKey
    ) {
      return this._cachedAgenda;
    }

    const settings = this.getSettings();
    const dirNorm = String(settings.taskNotesDir || DEFAULT_TASKNOTES_DIR)
      .replace(/\\/g, "/")
      .replace(/\/+$/, "");
    const files = this.app && this.app.vault ? this.app.vault.getMarkdownFiles() : [];
    const records = [];

    for (const file of files) {
      const normPath = String(file.path || "").replace(/\\/g, "/");
      if (!normPath.startsWith(`${dirNorm}/`)) continue;
      const filename = normPath.split("/").pop() || "";
      if (!filename.startsWith(",tasknote;")) continue;

      const cache = this.app.metadataCache.getFileCache(file);
      let fm = (cache && cache.frontmatter) || {};
      const diskStatus = this._readDiskStatusIfAvailable(file);
      if (diskStatus && diskStatus !== String(fm.status || "").toLowerCase()) {
        fm = Object.assign({}, fm, { status: diskStatus });
      }
      const opt = this._optimisticStatus.get(file.path);
      if (opt) {
        if (Date.now() < opt.expiresAt) {
          fm = Object.assign({}, fm, { status: opt.status });
        } else {
          this._optimisticStatus.delete(file.path);
        }
      }
      const rec = parseTaskNoteRecord(file, fm, this.summaryEntries, {
        taskNotesDir: dirNorm,
        includeDone: true,
        includePastNoDue: true,
      });
      if (rec) {
        records.push(rec);
      }
    }

    this._cachedAgenda = buildScheduleAgenda(records, {
      todayKey: tKey,
      sinceDays: 7,
      includeDone: incDone,
      nowDate: now,
    });
    this._cachedTodayKey = tKey;
    this._cachedIncludeDone = incDone;
    this._cachedMinuteKey = minuteKey;
    this.dirty = false;
    return this._cachedAgenda;
  }

  findRoutineFileForDate(targetDate, todayKey) {
    const settings = this.getSettings();
    const dirNorm = String(settings.routineDir || DEFAULT_ROUTINE_DIR)
      .replace(/\\/g, "/")
      .replace(/\/+$/, "");
    const meta = getWeekdayRoutineMeta(targetDate);
    const targetKey = toLocalDateKey(targetDate.getTime());
    const files = this.app && this.app.vault ? this.app.vault.getMarkdownFiles() : [];

    const routineFiles = files.filter((f) => {
      const p = String(f.path || "").replace(/\\/g, "/");
      if (!p.startsWith(`${dirNorm}/`)) return false;
      const rel = p.slice(dirNorm.length + 1);
      return !rel.includes("/") && rel.startsWith(",routine;;");
    });

    if (targetKey === todayKey) {
      const exactToday = routineFiles.find((f) => f.name === `,routine;;00-${meta.slug}-today.md`);
      if (exactToday) return { file: exactToday, meta };
      const anyToday = routineFiles.find((f) => /^,routine;;00-[a-z]{3}-today\.md$/i.test(f.name));
      if (anyToday) return { file: anyToday, meta };
    }

    const weekdayFile = routineFiles.find(
      (f) => f.name === `,routine;;${meta.num}-${meta.slug}.md` || f.name.includes(`-${meta.slug}.md`)
    );
    return { file: weekdayFile || null, meta };
  }

  getCachedRoutineForDate(targetDate, todayKey) {
    const found = this.findRoutineFileForDate(targetDate, todayKey);
    if (!found.file) {
      return { file: null, weekdayKo: found.meta.ko, blocks: [], loaded: true };
    }
    const key = `${found.file.path}:${found.file.stat ? found.file.stat.mtime : 0}`;
    const cached = this._routineCache.get(key);
    if (cached) return cached;
    return { file: found.file, weekdayKo: found.meta.ko, blocks: [], loaded: false };
  }

  async loadRoutineForDate(targetDate, todayKey) {
    const found = this.findRoutineFileForDate(targetDate, todayKey);
    if (!found.file) {
      return { file: null, weekdayKo: found.meta.ko, blocks: [], loaded: true };
    }
    const key = `${found.file.path}:${found.file.stat ? found.file.stat.mtime : 0}`;
    if (this._routineCache.has(key)) {
      return this._routineCache.get(key);
    }
    try {
      const text = await this.app.vault.cachedRead(found.file);
      const blocks = extractRoutineBlocks(text);
      const result = {
        file: found.file,
        weekdayKo: found.meta.ko,
        blocks,
        loaded: true,
      };
      this._routineCache.set(key, result);
      return result;
    } catch (_err) {
      return { file: found.file, weekdayKo: found.meta.ko, blocks: [], loaded: true };
    }
  }
}

/* ==================== Native Obsidian DOM View ==================== */

class ChronologyView extends obsidian.ItemView {
  constructor(leaf, plugin) {
    super(leaf);
    this.plugin = plugin;
    this.icon = "clock";
    this.activePillar = plugin.settings.activePillar === "activity" ? "activity" : "schedule";
    this.scheduleFilter = "all";
    this.showCompletedTasks = Boolean(plugin.settings.showCompletedTasks);
    this.routineExpanded = false;
    this.selection = {
      type: SelectionType.Day,
      date: startOfLocalDay(new Date()),
      toDate: null,
    };
    this.viewMode = plugin.settings.viewMode || "domains";
    this.expandedDomains = new Set();
    this.expandedSubfolds = new Set();
    this.feedDrawerOpen = false;
    this.systemDrawerOpen = false;
    this._lastScrollTop = 0;
    this._routineRequestId = 0;
    this._closed = false;
    this._verifyingSubmissions = false;
    this._verifyChild = null;
    this._verifyFollowupTimer = null;
    this.index = new VaultActivityIndex(this.app, () => this.plugin.settings);
    this.scheduleIndex = new TaskNotesScheduleIndex(this.app, () => this.plugin.settings);

    this._pendingRender = obsidian.debounce(() => {
      if (!this._closed) this.render();
    }, 1500, true);

    this._pendingScheduleRender = obsidian.debounce(() => {
      if (!this._closed) this.render();
    }, 200, true);
  }

  getViewType() {
    return VIEW_TYPE;
  }

  getDisplayText() {
    return "Schedule Axis";
  }

  setPillar(pillar) {
    const next = pillar === "activity" ? "activity" : "schedule";
    if (this.activePillar !== next) {
      this.activePillar = next;
      this.plugin.settings.activePillar = next;
      this.plugin.saveSettings();
    }
    this.render();
  }

  async onOpen() {
    this._closed = false;
    await Promise.all([
      this.index.loadSummaryCache(),
      this.scheduleIndex.loadTaskSummaryCache(),
    ]);
    if (this._closed) return;
    this.index.ensureBuilt();
    this.render();

    this._onCreate = (file) => this._handleVaultChange(file, "create");
    this._onModify = (file) => this._handleVaultChange(file, "modify");
    this._onDelete = (file) => this._handleVaultDelete(file);
    this._onRename = (file, oldPath) => this._handleVaultRename(file, oldPath);
    this._onMetaChange = (file) => this._handleVaultChange(file, "meta");

    this.app.vault.on("create", this._onCreate);
    this.app.vault.on("modify", this._onModify);
    this.app.vault.on("delete", this._onDelete);
    this.app.vault.on("rename", this._onRename);
    this.app.metadataCache.on("changed", this._onMetaChange);
  }

  async onClose() {
    this._closed = true;
    if (this._pendingRender && typeof this._pendingRender.cancel === "function") {
      this._pendingRender.cancel();
    }
    if (this._pendingScheduleRender && typeof this._pendingScheduleRender.cancel === "function") {
      this._pendingScheduleRender.cancel();
    }
    if (this._autoVerifyTimer) {
      clearTimeout(this._autoVerifyTimer);
      this._autoVerifyTimer = null;
    }
    if (this._verifyFollowupTimer) {
      clearTimeout(this._verifyFollowupTimer);
      this._verifyFollowupTimer = null;
    }
    if (this._verifyChild) {
      try {
        this._verifyChild.kill();
      } catch (_err) {}
      this._verifyChild = null;
    }
    if (this._onCreate) this.app.vault.off("create", this._onCreate);
    if (this._onModify) this.app.vault.off("modify", this._onModify);
    if (this._onDelete) this.app.vault.off("delete", this._onDelete);
    if (this._onRename) this.app.vault.off("rename", this._onRename);
    if (this._onMetaChange) this.app.metadataCache.off("changed", this._onMetaChange);
    this.contentEl.empty();
  }

  _isTaskNotePath(filePath) {
    const dirNorm = String(this.plugin.settings.taskNotesDir || DEFAULT_TASKNOTES_DIR)
      .replace(/\\/g, "/")
      .replace(/\/+$/, "")
      .toLowerCase();
    const p = String(filePath || "").replace(/\\/g, "/");
    return p.toLowerCase().startsWith(`${dirNorm}/`) && (p.split("/").pop() || "").toLowerCase().startsWith(",tasknote;");
  }

  _isRoutinePath(filePath) {
    const dirNorm = String(this.plugin.settings.routineDir || DEFAULT_ROUTINE_DIR)
      .replace(/\\/g, "/")
      .replace(/\/+$/, "")
      .toLowerCase();
    const p = String(filePath || "").replace(/\\/g, "/");
    return p.toLowerCase().startsWith(`${dirNorm}/`) && (p.split("/").pop() || "").toLowerCase().startsWith(",routine;;");
  }

  _handleVaultChange(file, _kind) {
    if (!file || !file.path) return;
    const settings = this.plugin.settings;
    const fpLow = String(file.path).toLowerCase();
    if (fpLow === String(settings.summaryCachePath || "").toLowerCase()) {
      this.index.loadSummaryCache().then(() => {
        if (!this._closed) this._pendingRender();
      }).catch(() => {});
      return;
    }
    if (fpLow === String(settings.taskNotesSummaryCachePath || DEFAULT_TASKNOTES_SUMMARY_CACHE).toLowerCase()) {
      this.scheduleIndex.loadTaskSummaryCache().then(() => {
        if (!this._closed) this._pendingScheduleRender();
      }).catch(() => {});
      return;
    }
    if (!file.path.endsWith(".md")) return;

    const isTask = this._isTaskNotePath(file.path);
    const isRoutine = this._isRoutinePath(file.path);
    if (isTask) {
      if (_kind === "meta") {
        this.scheduleIndex.clearOptimisticStatus(file.path);
      }
      this.scheduleIndex.markDirty();
    }
    if (isRoutine) {
      this.scheduleIndex.invalidateRoutine(file.path);
    }

    const fm = (this.app.metadataCache.getFileCache(file) || {}).frontmatter || {};
    const tier = classifyFileTier(file.path, fm);
    if (tier !== "NOISE" || this.systemDrawerOpen) {
      this.index.updateSingleFile(file);
    }

    if ((isTask || isRoutine) && this.activePillar === "schedule") {
      this._pendingScheduleRender();
      return;
    }
    if (tier === "NOISE" && !this.systemDrawerOpen) {
      return;
    }
    this._pendingRender();
  }

  _handleVaultDelete(file) {
    if (!file || !file.path || !file.path.endsWith(".md")) return;
    const isTask = this._isTaskNotePath(file.path);
    const isRoutine = this._isRoutinePath(file.path);
    if (isTask) this.scheduleIndex.markDirty();
    if (isRoutine) this.scheduleIndex.invalidateRoutine(file.path);

    const prev = this.index.fileRecords.get(file.path);
    this.index.removePath(file.path);
    if ((isTask || isRoutine) && this.activePillar === "schedule") {
      this._pendingScheduleRender();
      return;
    }
    if (prev && prev.tier === "NOISE" && !this.systemDrawerOpen) {
      return;
    }
    this._pendingRender();
  }

  _handleVaultRename(file, oldPath) {
    if (!file || !file.path || !file.path.endsWith(".md")) return;
    const isTask = this._isTaskNotePath(file.path) || this._isTaskNotePath(oldPath);
    const isRoutine = this._isRoutinePath(file.path) || this._isRoutinePath(oldPath);
    if (isTask) this.scheduleIndex.markDirty();
    if (isRoutine) {
      this.scheduleIndex.invalidateRoutine(oldPath);
      this.scheduleIndex.invalidateRoutine(file.path);
    }

    const fm = (this.app.metadataCache.getFileCache(file) || {}).frontmatter || {};
    const tier = classifyFileTier(file.path, fm);
    this.index.updateSingleFile(file, oldPath);
    if ((isTask || isRoutine) && this.activePillar === "schedule") {
      this._pendingScheduleRender();
      return;
    }
    if (tier === "NOISE" && !this.systemDrawerOpen) {
      return;
    }
    this._pendingRender();
  }

  refreshFromSettings() {
    this.viewMode = this.plugin.settings.viewMode || this.viewMode;
    this.activePillar = this.plugin.settings.activePillar === "activity" ? "activity" : "schedule";
    this.showCompletedTasks = Boolean(this.plugin.settings.showCompletedTasks);
    this.index.reset();
    this.scheduleIndex.markDirty();
    this.scheduleIndex.invalidateRoutine();
    Promise.all([
      this.index.loadSummaryCache(),
      this.scheduleIndex.loadTaskSummaryCache(),
    ]).then(() => {
      if (this._closed) return;
      this.index.ensureBuilt();
      this.render();
    }).catch(() => {});
  }

  openNote(file, modEvent) {
    if (!file) return;
    const leaf = this.app.workspace.getLeaf(Boolean(modEvent));
    if (leaf && typeof leaf.openFile === "function") {
      leaf.openFile(file);
    }
  }

  triggerHoverPreview(evt, targetEl, file) {
    if (!file) return;
    const linktext = this.app.metadataCache.fileToLinktext(file, "/");
    this.app.workspace.trigger("hover-link", {
      event: evt,
      source: "preview",
      hoverParent: this,
      targetEl,
      linktext,
      sourcePath: "/",
    });
  }

  _bindNoteInteractions(el, file) {
    if (!el || !file) return;
    el.addEventListener("click", (evt) => {
      evt.preventDefault();
      const mod = obsidian.Keymap.isModEvent(evt);
      this.openNote(file, mod);
    });
    el.addEventListener("auxclick", (evt) => {
      if (evt.button === 1) {
        evt.preventDefault();
        this.openNote(file, true);
      }
    });
    el.addEventListener("mouseover", (evt) => {
      this.triggerHoverPreview(evt, el, file);
    });
  }

  _patchTaskFrontmatterScalars(rawText, ops) {
    if (typeof rawText !== "string" || !rawText.length || !Array.isArray(ops) || !ops.length) return rawText;
    const hasBom = rawText.charCodeAt(0) === 0xfeff;
    const src = hasBom ? rawText.slice(1) : rawText;
    const openMatch = src.match(/^---[ \t]*(\r?\n)/);
    if (!openMatch) return rawText;
    const defaultEol = openMatch[1];
    let pos = openMatch[0].length;
    const fmTokens = [];
    let closeLine = null;
    let closeEndPos = -1;
    let inBlock = false;
    let blockBaseIndent = -1;
    while (pos < src.length && fmTokens.length < 600 && pos < 65536) {
      const nlIdx = src.indexOf("\n", pos);
      let lineText, lineEol, nextPos;
      if (nlIdx === -1) { lineText = src.slice(pos); lineEol = ""; nextPos = src.length; }
      else if (nlIdx > pos && src.charCodeAt(nlIdx - 1) === 0x0d) { lineText = src.slice(pos, nlIdx - 1); lineEol = "\r\n"; nextPos = nlIdx + 1; }
      else { lineText = src.slice(pos, nlIdx); lineEol = "\n"; nextPos = nlIdx + 1; }
      const indent = lineText.match(/^[ ]*/)[0].length;
      const trimmed = lineText.trim();
      if (inBlock && trimmed.length > 0 && indent <= blockBaseIndent) { inBlock = false; blockBaseIndent = -1; }
      if (!inBlock && /^(?:---|\.\.\.)[ \t]*$/.test(lineText)) { closeLine = lineText + lineEol; closeEndPos = nextPos; break; }
      if (!inBlock && indent === 0 && /^#{1,6}\s+\S/.test(lineText)) return rawText;
      if (!inBlock && /^[ ]*[A-Za-z0-9_-]+[ \t]*:[ \t]*[|>][+-]?\d*[ \t]*(?:#.*)?$/.test(lineText)) { inBlock = true; blockBaseIndent = indent; }
      fmTokens.push({ text: lineText, eol: lineEol });
      pos = nextPos;
    }
    if (closeLine === null || closeEndPos < 0) return rawText;
    const bodySlice = src.slice(closeEndPos);
    const keySpans = new Map();
    let scanBlock = false;
    let scanBaseIndent = -1;
    for (let i = 0; i < fmTokens.length; i++) {
      const ln = fmTokens[i].text;
      const ind = ln.match(/^[ ]*/)[0].length;
      const tr = ln.trim();
      if (scanBlock) { if (tr.length > 0 && ind <= scanBaseIndent) { scanBlock = false; scanBaseIndent = -1; } else continue; }
      if (ind > 0 || tr.length === 0 || tr.startsWith("#")) continue;
      const km = ln.match(/^([A-Za-z0-9_-]+)[ \t]*:(.*)$/);
      if (!km) continue;
      const k = km[1];
      const rhs = km[2];
      if (/^[ \t]*[|>][+-]?\d*[ \t]*(?:#.*)?$/.test(rhs)) { scanBlock = true; scanBaseIndent = 0; }
      let endIdx = i + 1;
      while (endIdx < fmTokens.length && fmTokens[endIdx].text.length > 0 && /^[ \t]/.test(fmTokens[endIdx].text)) endIdx += 1;
      if (!keySpans.has(k)) keySpans.set(k, []);
      keySpans.get(k).push({ startIdx: i, endIdx });
    }
    const dropIdx = new Set();
    const replaceMap = new Map();
    const appendTokens = [];
    for (const op of ops) {
      const spans = keySpans.get(op.key) || [];
      if (op.mode === "delete") {
        for (const sp of spans) for (let idx = sp.startIdx; idx < sp.endIdx; idx++) dropIdx.add(idx);
        continue;
      }
      const rendered = op.style === "double"
        ? `"${String(op.value ?? "").replace(/\\/g, "\\\\").replace(/"/g, '\\"')}"`
        : String(op.value ?? "").trim();
      if (spans.length > 0) {
        const first = spans[0];
        replaceMap.set(first.startIdx, `${op.key}: ${rendered}`);
        for (let idx = first.startIdx + 1; idx < first.endIdx; idx++) dropIdx.add(idx);
        for (let s = 1; s < spans.length; s++) for (let idx = spans[s].startIdx; idx < spans[s].endIdx; idx++) dropIdx.add(idx);
      } else {
        appendTokens.push({ text: `${op.key}: ${rendered}`, eol: defaultEol });
      }
    }
    const outParts = [hasBom ? "\uFEFF" : "", openMatch[0]];
    for (let i = 0; i < fmTokens.length; i++) {
      if (dropIdx.has(i)) continue;
      const tok = fmTokens[i];
      outParts.push((replaceMap.has(i) ? replaceMap.get(i) : tok.text) + (tok.eol || defaultEol));
    }
    for (const at of appendTokens) outParts.push(at.text + at.eol);
    outParts.push(closeLine, bodySlice);
    const out = outParts.join("");
    return out.endsWith(bodySlice) && out !== rawText ? out : rawText;
  }

  async _toggleTaskNoteStatus(item) {
    if (!item || !item.file || !this.app.vault || typeof this.app.vault.process !== "function") {
      return;
    }
    const now = new Date();
    const todayKey = toLocalDateKey(now.getTime());
    const nowIso = `${todayKey}T${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
    const nextDone = !item.isDone;
    this.scheduleIndex.setOptimisticStatus(item.file.path, nextDone ? "done" : "open");
    this.render();
    try {
      const ops = [
        { key: "status", mode: "set", value: nextDone ? "done" : "open", style: "double" },
        nextDone
          ? { key: "completedDate", mode: "set", value: todayKey, style: "bare" }
          : { key: "completedDate", mode: "delete" },
        { key: "dateModified", mode: "set", value: todayKey, style: "bare" },
        { key: "modified_date", mode: "set", value: nowIso, style: "bare" },
      ];
      await this.app.vault.process(item.file, (rawText) => this._patchTaskFrontmatterScalars(rawText, ops));
      this.scheduleIndex.markDirty();
    } catch (_err) {
      this.scheduleIndex.clearOptimisticStatus(item.file.path);
      this.scheduleIndex.markDirty();
      this.render();
    }
  }

  async _submitQuickAdd(rawText, targetDateKey) {
    const parsed = parseQuickAddInput(rawText, targetDateKey);
    if (!parsed || !this.app || !this.app.vault) return false;

    const dirNorm = String(this.plugin.settings.taskNotesDir || DEFAULT_TASKNOTES_DIR)
      .replace(/\\/g, "/")
      .replace(/\/+$/, "");
    const now = new Date();
    const todayKey = toLocalDateKey(now.getTime());
    const nowIso = `${todayKey}T${pad2(now.getHours())}:${pad2(now.getMinutes())}`;

    let candidate = `${dirNorm}/${parsed.filename}`;
    let counter = 2;
    while (this.app.vault.getAbstractFileByPath(candidate) && counter < 50) {
      candidate = `${dirNorm}/,tasknote;~${parsed.dateKey};plan;;${parsed.slug}-${counter}.md`;
      counter += 1;
    }

    const content = buildQuickAddTaskNoteContent(parsed, todayKey, nowIso);
    try {
      await this.app.vault.create(candidate, content);
      this.scheduleIndex.markDirty();
      this._pendingScheduleRender();
      return true;
    } catch (_err) {
      return false;
    }
  }

  _notify(message, durationMs) {
    if (obsidian && typeof obsidian.Notice === "function") {
      new obsidian.Notice(String(message || ""), durationMs || 4500);
    }
  }

  _maybeAutoVerifyOverdue(agenda) {
    if (!this.plugin || !this.plugin.settings || this.plugin.settings.autoVerifyOverdueOnLoad === false) {
      return false;
    }
    if (this._verifyingSubmissions || this._autoVerifyTimer) return false;
    const overdueItems = (agenda && Array.isArray(agenda.overdue) ? agenda.overdue : []);
    if (overdueItems.length === 0) return false;
    if (!this.plugin._autoVerifyState) {
      this.plugin._autoVerifyState = { lastAt: 0, lastFingerprint: "" };
    }
    const nowMs = Date.now();
    const check = shouldAutoVerifyOverdue(
      overdueItems,
      this.plugin._autoVerifyState,
      nowMs,
      AUTO_VERIFY_OVERDUE_COOLDOWN_MS
    );
    if (!check.run) return false;

    this.plugin._autoVerifyState = {
      lastAt: nowMs,
      lastFingerprint: check.fingerprint,
    };
    this._autoVerifyTimer = setTimeout(() => {
      this._autoVerifyTimer = null;
      if (this._closed) return;
      this._runVerifySubmissions(null, { auto: true, overdueFingerprint: check.fingerprint });
    }, 900);
    return true;
  }

  async _runVerifySubmissions(btnEl, options) {
    const opts = options || {};
    const isAuto = Boolean(opts.auto);
    if (this._closed || this._verifyingSubmissions) return;

    let execFileFn = null;
    try {
      const cp = require("child_process");
      execFileFn = cp && typeof cp.execFile === "function" ? cp.execFile : null;
    } catch (_err) {
      execFileFn = null;
    }

    const adapter = this.app && this.app.vault && this.app.vault.adapter;
    const basePath = adapter && typeof adapter.getBasePath === "function" ? adapter.getBasePath() : "";

    if (!execFileFn || !basePath) {
      if (!isAuto) {
        this._notify("스페짱 LMS 자동 확인은 데스크톱(Electron) 환경에서만 실행할 수 있습니다.");
      }
      return;
    }

    this._verifyingSubmissions = true;
    if (btnEl) {
      btnEl.disabled = true;
      btnEl.classList.add("is-loading");
      btnEl.textContent = "⏳ 스페짱 확인 중…";
    } else if (isAuto) {
      this.render();
    }

    const args = [
      "-B",
      "-X",
      "utf8",
      VERIFY_SUBMISSIONS_BRIDGE_REL,
      "--verify-submissions",
      "--audit-json",
    ];
    const execOpts = {
      cwd: basePath,
      timeout: 90000,
      maxBuffer: 4 * 1024 * 1024,
      windowsHide: true,
      env: Object.assign({}, typeof process !== "undefined" && process.env ? process.env : {}, {
        PYTHONUTF8: "1",
        PYTHONIOENCODING: "utf-8",
      }),
    };

    try {
      const runResult = await new Promise((resolve, reject) => {
        const child = execFileFn("python", args, execOpts, (err, stdout, stderr) => {
          if (this._verifyChild === child) {
            this._verifyChild = null;
          }
          if (err) {
            err.stdout = stdout;
            err.stderr = stderr;
            reject(err);
            return;
          }
          resolve({ stdout: String(stdout || ""), stderr: String(stderr || "") });
        });
        this._verifyChild = child || null;
      });

      if (this._closed) return;
      const parsedOut = parseVerifySubmissionsOutput(runResult.stdout);
      const now = new Date();
      this._lastSpeChanCheckTime = `${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
      if (!isAuto || parsedOut.totalClosed > 0) {
        this._notify(parsedOut.noticeText, 5000);
      }
    } catch (err) {
      if (this._closed) return;
      const stderrStr = String((err && err.stderr) || "").trim();
      const stdoutStr = String((err && err.stdout) || "").trim();
      const parsedPartial = stdoutStr ? parseVerifySubmissionsOutput(stdoutStr) : null;
      if (parsedPartial && parsedPartial.parsed) {
        if (!isAuto || parsedPartial.totalClosed > 0) {
          this._notify(parsedPartial.noticeText, 5000);
        }
      } else if (!isAuto) {
        if (/unrecognized arguments.*--verify-submissions/i.test(stderrStr)) {
          this._notify("브리지 스크립트에 --verify-submissions 옵션이 아직 준비되지 않았습니다.", 5000);
        } else {
          const reason =
            (stderrStr.split(/\r?\n/).filter(Boolean).pop() || (err && err.message) || "알 수 없는 오류").slice(0, 90);
          this._notify(`⚠️ 스페짱 LMS 자동 확인 실패: ${reason}`, 5500);
        }
      }
    } finally {
      this._verifyingSubmissions = false;
      this._verifyChild = null;
      if (!this._closed) {
        this.scheduleIndex.markDirty();
        await Promise.all([
          this.scheduleIndex.loadTaskSummaryCache(),
          this.index.loadSummaryCache(),
        ]).catch(() => {});
        if (!this._closed) {
          this.render();
          if (this._verifyFollowupTimer) {
            clearTimeout(this._verifyFollowupTimer);
          }
          this._verifyFollowupTimer = setTimeout(() => {
            this._verifyFollowupTimer = null;
            if (this._closed) return;
            this.scheduleIndex.markDirty();
            this.render();
          }, 450);
        }
      }
    }
  }

  render() {
    if (this._closed) return;
    const container = this.contentEl;
    if (!container) return;

    const prevScrollEl = container.querySelector(".chronology-body-scroll");
    if (prevScrollEl) {
      this._lastScrollTop = prevScrollEl.scrollTop;
    }

    container.empty();
    const root = container.createDiv({ cls: "chronology-container" });

    const today = startOfLocalDay(new Date());
    const todayKey = toLocalDateKey(today.getTime());
    const agenda = this.scheduleIndex.getAgenda(todayKey, this.showCompletedTasks);

    this._renderPillarSwitcher(root, agenda);
    this._renderCalendar(root, agenda);

    if (this.activePillar === "schedule") {
      this._renderSchedulePillar(root, agenda, todayKey);
      this._maybeAutoVerifyOverdue(agenda);
    } else {
      this._renderActivityPillar(root);
    }

    const nextScrollEl = root.querySelector(".chronology-body-scroll");
    if (nextScrollEl && this._lastScrollTop > 0) {
      nextScrollEl.scrollTop = this._lastScrollTop;
    }
  }

  _renderPillarSwitcher(parent, agenda) {
    const bar = parent.createDiv({ cls: "chronology-pillar-switch" });
    const tabs = [
      {
        id: "schedule",
        label: "일정 · 루틴",
        icon: "calendar-check",
        badge: agenda && agenda.counts.all > 0 ? String(agenda.counts.all) : "",
      },
      {
        id: "activity",
        label: "행동 기록",
        icon: "compass",
        badge: "",
      },
    ];

    for (const tab of tabs) {
      const btn = bar.createEl("button", {
        cls: `chronology-pillar-btn${this.activePillar === tab.id ? " is-active" : ""}`,
        attr: { type: "button" },
      });
      const iconEl = btn.createSpan({ cls: "chronology-pillar-icon" });
      obsidian.setIcon(iconEl, tab.icon);
      btn.createSpan({ text: tab.label });
      if (tab.badge) {
        btn.createSpan({ cls: "chronology-pillar-badge", text: tab.badge });
      }
      btn.addEventListener("click", () => {
        if (this.activePillar !== tab.id) {
          this._lastScrollTop = 0;
          this.setPillar(tab.id);
        }
      });
    }
  }

  _renderSchedulePillar(root, agenda, todayKey) {
    // 1. Compact KPI Filter Strip (Forward schedule: 진행/오늘/예정 + strictly separated 지연)
    const kpiStrip = root.createDiv({ cls: "chronology-kpi-strip" });
    const kpis = [
      {
        id: "all",
        label: "진행",
        count: agenda.counts.all,
        cls: "is-all",
        title: `오늘·예정 진행 일정 ${agenda.counts.all}건 보기`,
      },
      {
        id: "today",
        label: "오늘",
        count: agenda.counts.today,
        cls: "is-today",
        title: `오늘 일정 ${agenda.counts.today}건 보기`,
      },
      {
        id: "upcoming",
        label: "예정",
        count: agenda.counts.upcoming,
        cls: "is-upcoming",
        title: `예정 일정 ${agenda.counts.upcoming}건 보기`,
      },
      {
        id: "overdue",
        label: "지연",
        count: agenda.counts.overdue,
        cls: `is-overdue${agenda.counts.overdue > 0 ? " has-items" : " is-zero"}`,
        title:
          agenda.counts.overdue > 0
            ? `지연된 미제출 일정 ${agenda.counts.overdue}건 확인`
            : "지연된 미제출 일정 없음",
      },
    ];
    for (const k of kpis) {
      const btn = kpiStrip.createEl("button", {
        cls: `chronology-kpi-pill ${k.cls}${this.scheduleFilter === k.id ? " is-active" : ""}`,
        attr: { type: "button", title: k.title },
      });
      btn.createSpan({ cls: "chronology-kpi-label", text: k.label });
      btn.createSpan({ cls: "chronology-kpi-value", text: String(k.count) });
      btn.addEventListener("click", () => {
        this.scheduleFilter = k.id;
        this._lastScrollTop = 0;
        if (k.id === "today") {
          this.selection = { type: SelectionType.Day, date: startOfLocalDay(new Date()), toDate: null };
        }
        this.render();
      });
    }

    // 2. Context Sub-bar (Selected Date/Period focus pill + Done toggle)
    const subbar = root.createDiv({ cls: "chronology-schedule-subbar" });
    const focusRow = subbar.createDiv({ cls: "chronology-focus-chip-row" });
    if (this.scheduleFilter === "date" || this.scheduleFilter === "period") {
      focusRow.createSpan({
        cls: "chronology-focus-label",
        text: `선택일 · ${this._formatSelectionTitle()}`,
      });
      const resetBtn = focusRow.createEl("button", {
        cls: "chronology-focus-reset-btn",
        text: "× 진행",
        attr: { type: "button", title: "오늘·예정 진행 일정 보기로 복귀" },
      });
      resetBtn.addEventListener("click", () => {
        this.scheduleFilter = "all";
        this._lastScrollTop = 0;
        this.render();
      });
    } else {
      const labelMap = {
        all: "진행 · 예정 일정 (오늘 + 향후)",
        overdue: "지연 기록 · 미제출 확인",
        today: `오늘 · ${formatDateKeyHeading(todayKey, "").replace(/^오늘 · /, "")}`,
        upcoming: "예정된 학사·과제 일정",
      };
      focusRow.createSpan({
        cls: "chronology-focus-label",
        text: labelMap[this.scheduleFilter] || "진행 · 예정 일정 (오늘 + 향후)",
      });
    }

    const doneToggle = subbar.createEl("button", {
      cls: `chronology-done-toggle-btn${this.showCompletedTasks ? " is-active" : ""}`,
      text: this.showCompletedTasks ? `✓ 완료 (${agenda.counts.done})` : "완료",
      attr: { type: "button", title: "완료 및 종료된 TaskNotes 표시 전환" },
    });
    doneToggle.addEventListener("click", () => {
      this.showCompletedTasks = !this.showCompletedTasks;
      this.plugin.settings.showCompletedTasks = this.showCompletedTasks;
      this.plugin.saveSettings();
      this.render();
    });

    // 3. Quick Add TaskNote Bar
    const targetDateObj =
      this.scheduleFilter === "date" && this.selection.type === SelectionType.Day
        ? this.selection.date
        : startOfLocalDay(new Date());
    const targetDateKey = toLocalDateKey(targetDateObj.getTime());
    const quickBar = root.createDiv({ cls: "chronology-quick-add" });
    const input = quickBar.createEl("input", {
      cls: "chronology-quick-add-input",
      attr: {
        type: "text",
        placeholder: "+ 빠른 일정 추가 (예: 15:00 과제 제출)...",
        "aria-label": "빠른 일정 추가",
      },
    });
    quickBar.createSpan({
      cls: "chronology-quick-add-date",
      text: `${targetDateObj.getMonth() + 1}/${targetDateObj.getDate()}`,
      attr: { title: `추가 대상 날짜: ${targetDateKey}` },
    });
    const addBtn = quickBar.createEl("button", {
      cls: "chronology-quick-add-submit",
      text: "+",
      attr: { type: "button", title: `${targetDateKey} 일정 추가` },
    });

    const handleQuickAdd = async () => {
      const val = input.value.trim();
      if (!val) return;
      input.disabled = true;
      const ok = await this._submitQuickAdd(val, targetDateKey);
      input.disabled = false;
      if (ok) {
        input.value = "";
      }
    };
    input.addEventListener("keydown", (evt) => {
      if (evt.key === "Enter" && !evt.isComposing) {
        evt.preventDefault();
        handleQuickAdd();
      }
    });
    addBtn.addEventListener("click", () => handleQuickAdd());

    // 4. Scrollable Schedule Body (Overdue Action Bar in 지연 tab, Routine Accordion otherwise)
    const scrollBody = root.createDiv({ cls: "chronology-body-scroll" });
    if (this.scheduleFilter === "overdue") {
      const overdueCount = agenda.counts.overdue;
      const overdueBar = scrollBody.createDiv({
        cls: `chronology-overdue-bar${overdueCount === 0 ? " is-zero" : ""}`,
      });
      const checkStamp = this._lastSpeChanCheckTime ? ` · 스페짱 ${this._lastSpeChanCheckTime}` : "";
      overdueBar.createSpan({
        cls: "chronology-overdue-summary",
        text:
          overdueCount > 0
            ? `지연 기록 · 미제출 확인 대상 ${overdueCount}건${checkStamp}`
            : `지연된 미제출 일정이 없습니다 ✓${checkStamp}`,
      });
      const verifyBtn = overdueBar.createEl("button", {
        cls: `chronology-verify-sub-btn${this._verifyingSubmissions ? " is-loading" : ""}`,
        text: this._verifyingSubmissions ? "⏳ 스페짱 확인 중…" : "🤖 스페짱 LMS 확인",
        attr: {
          type: "button",
          title: "스페짱 AI 제출·완료 자동 확인: 실시간 Canvas LMS 제출 기록과 볼트 완성 산출물을 대조해 제출 완료된 지연 항목을 자동 정리합니다",
        },
      });
      if (this._verifyingSubmissions) {
        verifyBtn.disabled = true;
      }
      verifyBtn.addEventListener("click", () => {
        this._runVerifySubmissions(verifyBtn);
      });
    } else {
      const routineDate = this.scheduleFilter === "date" && this.selection.type === SelectionType.Day
        ? this.selection.date
        : startOfLocalDay(new Date());
      this._renderRoutineCard(scrollBody, routineDate, todayKey);
    }

    const groups = buildFilteredScheduleGroups(
      agenda,
      this.scheduleFilter,
      this.selection,
      this.showCompletedTasks
    );

    if (groups.length === 0) {
      const emptyMsgMap = {
        overdue: "모든 마감 일정이 정상 처리되었거나 예정 상태입니다.",
        today: "오늘 예정된 TaskNote 일정이 없습니다.",
        upcoming: "예정된 향후 일정이 없습니다.",
        date: `${this._formatSelectionTitle()}에 등록된 TaskNote 일정이 없습니다.`,
        period: `${this._formatSelectionTitle()} 기간에 등록된 일정이 없습니다.`,
      };
      scrollBody.createDiv({
        cls: `chronology-empty-state${this.scheduleFilter === "overdue" ? " is-clear" : ""}`,
        text: emptyMsgMap[this.scheduleFilter] || "표시할 진행·예정 일정이 없습니다.",
      });
    } else {
      for (const grp of groups) {
        const grpEl = scrollBody.createDiv({ cls: "chronology-agenda-group" });
        const hdr = grpEl.createDiv({
          cls: `chronology-agenda-group-header is-${grp.kind}`,
        });
        hdr.createSpan({ cls: "chronology-agenda-group-dot" });
        hdr.createSpan({ cls: "chronology-agenda-group-title", text: grp.header });
        if (grp.ddayText) {
          hdr.createSpan({ cls: "chronology-agenda-group-dday", text: grp.ddayText });
        }
        hdr.createSpan({ cls: "chronology-count-pill", text: String(grp.count) });

        for (const item of grp.items) {
          this._renderTaskCard(grpEl, item, todayKey);
        }
      }
    }
  }

  _renderTaskCard(parent, item, todayKey) {
    const isElapsedOnly = Boolean(item.isElapsedEvent && !item.isDone);
    const dday = isElapsedOnly
      ? { text: "종료", kind: "elapsed", diff: 0 }
      : formatDdayBadge(item.effDate, todayKey);
    const tooltipLines = [item.title];
    if (item.locationRaw) tooltipLines.push(`장소: ${item.locationRaw}`);
    tooltipLines.push(`일시: ${item.effDate} ${item.hhmm}`);
    if (isElapsedOnly) tooltipLines.push("상태: 시간 경과로 자동 종료된 일정");

    const card = parent.createDiv({
      cls: `chronology-task-card is-group-${item.dotGroup}${item.isDone ? " is-done" : ""}${isElapsedOnly ? " is-elapsed" : ""}`,
      attr: { title: tooltipLines.join("\n") },
    });
    card.style.setProperty("--chrono-task-color", item.color);

    const checkBtn = card.createEl("button", {
      cls: `chronology-task-check${item.isDone ? " is-checked" : ""}`,
      text: item.isDone ? "✓" : "",
      attr: {
        type: "button",
        "aria-label": item.isDone ? "미완료로 되돌리기" : "완료로 체크",
        title: item.isDone ? "클릭하여 진행 중으로 되돌리기" : "클릭하여 완료 처리",
      },
    });
    checkBtn.addEventListener("click", (evt) => {
      evt.preventDefault();
      evt.stopPropagation();
      this._toggleTaskNoteStatus(item);
    });

    const body = card.createDiv({ cls: "chronology-task-body" });
    const mainRow = body.createDiv({ cls: "chronology-task-main-row" });
    mainRow.createSpan({ cls: "chronology-task-time", text: item.hhmm });
    mainRow.createSpan({ cls: "chronology-task-summary", text: item.summary });

    const metaRow = body.createDiv({ cls: "chronology-task-meta-row" });
    metaRow.createSpan({ cls: `chronology-task-cat-pill is-${item.dotGroup}`, text: item.tagLabel });
    metaRow.createSpan({
      cls: `chronology-dday-pill is-${dday.kind}`,
      text: dday.text,
    });
    if (item.locationCompact) {
      metaRow.createSpan({
        cls: "chronology-task-loc",
        text: item.locationCompact,
        attr: { title: item.locationRaw || item.locationCompact },
      });
    }

    this._bindNoteInteractions(card, item.file);
  }

  _renderRoutineCard(parent, targetDate, todayKey) {
    const routineInfo = this.scheduleIndex.getCachedRoutineForDate(targetDate, todayKey);
    const card = parent.createDiv({ cls: "chronology-routine-card" });

    const populate = (info) => {
      card.empty();
      const hdr = card.createDiv({ cls: "chronology-routine-header" });
      const countText = info.loaded
        ? `${info.blocks.length}개 블록`
        : "불러오는 중…";
      hdr.createSpan({
        cls: "chronology-routine-title",
        text: `🔄 ${info.weekdayKo} 루틴 일정 · ${countText}`,
      });

      if (info.file) {
        const openBtn = hdr.createEl("button", {
          cls: "chronology-routine-open-btn",
          attr: { type: "button", title: `${info.file.basename} 노트 열기 (Ctrl+클릭: 새 탭)` },
        });
        obsidian.setIcon(openBtn, "external-link");
        openBtn.addEventListener("click", (evt) => {
          evt.preventDefault();
          evt.stopPropagation();
          this.openNote(info.file, obsidian.Keymap.isModEvent(evt));
        });
        openBtn.addEventListener("auxclick", (evt) => {
          if (evt.button === 1) {
            evt.preventDefault();
            evt.stopPropagation();
            this.openNote(info.file, true);
          }
        });
        openBtn.addEventListener("mouseover", (evt) => {
          this.triggerHoverPreview(evt, openBtn, info.file);
        });
      }

      hdr.createSpan({ text: this.routineExpanded ? "▾" : "▸" });
      hdr.addEventListener("click", () => {
        this.routineExpanded = !this.routineExpanded;
        populate(info);
      });

      if (this.routineExpanded) {
        const body = card.createDiv({ cls: "chronology-routine-body" });
        if (!info.loaded) {
          body.createDiv({ cls: "chronology-drawer-more", text: "루틴 블록 읽는 중…" });
          return;
        }
        if (info.blocks.length === 0) {
          body.createDiv({ cls: "chronology-drawer-more", text: "표시할 루틴 시간 블록이 없습니다." });
          return;
        }
        const now = new Date();
        const isViewingToday = toLocalDateKey(targetDate.getTime()) === todayKey;
        const nowHHMM = `${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
        let lastPeriod = "";

        for (const blk of info.blocks) {
          if (blk.period && blk.period !== lastPeriod) {
            lastPeriod = blk.period;
            body.createDiv({ cls: "chronology-routine-period", text: blk.period });
          }
          const isNow = isViewingToday && isTimeInsideRoutineBlock(blk, nowHHMM);
          const row = body.createDiv({
            cls: `chronology-routine-row${isNow ? " is-now" : ""}`,
            attr: { title: blk.detail ? `${blk.time} ${blk.title}\n${blk.detail}` : `${blk.time} ${blk.title}` },
          });
          row.createSpan({ cls: "chronology-routine-time", text: blk.time });
          row.createSpan({ cls: "chronology-routine-text", text: blk.title });
          if (info.file) {
            this._bindNoteInteractions(row, info.file);
          }
        }
      }
    };

    populate(routineInfo);

    if (!routineInfo.loaded && routineInfo.file) {
      const reqId = ++this._routineRequestId;
      this.scheduleIndex.loadRoutineForDate(targetDate, todayKey).then((loadedInfo) => {
        if (!this._closed && reqId === this._routineRequestId && card.isConnected) {
          populate(loadedInfo);
        }
      }).catch(() => {});
    }
  }

  _renderActivityPillar(root) {
    const rawEntries = this.index.getEntriesForSelection(this.selection);
    const isSingleDay = this.selection.type === SelectionType.Day;
    const selectedDateKey = toLocalDateKey(this.selection.date.getTime());
    const aiDay = isSingleDay && this.plugin.settings.useSpeChanSummaryCache
      ? this.index.getAiDaySummary(selectedDateKey)
      : null;

    const summary = buildDayDomainGroups(rawEntries, {
      aiSummary: aiDay,
      use24Hours: this.plugin.settings.use24Hours,
    });

    this._renderSummaryHeader(root, summary);

    if (this.viewMode === "domains" && summary.primaryItems.length > 0) {
      const banner = root.createDiv({ cls: "chronology-headline-card" });
      banner.createSpan({
        cls: "chronology-headline-badge",
        text: summary.headlineIsAi ? "✨" : "📌",
      });
      banner.createSpan({
        cls: "chronology-headline-text",
        text: summary.headline,
        attr: { title: summary.headline },
      });
    }

    const scrollBody = root.createDiv({ cls: "chronology-body-scroll" });

    if (this.viewMode === "domains") {
      this._renderDomainsMode(scrollBody, summary);
    } else if (this.viewMode === "timeline") {
      this._renderTimelineMode(scrollBody, summary);
    } else {
      this._renderRawMode(scrollBody, summary);
    }

    this._renderFooterDrawers(scrollBody, summary);
  }

  _renderCalendar(parent, agenda) {
    const settings = this.plugin.settings;
    const isSchedule = this.activePillar === "schedule";
    const box = parent.createDiv({ cls: "chronology-calendar-box" });
    const selDate = this.selection.date;
    const today = startOfLocalDay(new Date());
    const todayKey = toLocalDateKey(today.getTime());
    const selKey = toLocalDateKey(selDate.getTime());
    const firstDow = getEffectiveFirstDayOfWeek(settings);

    const header = box.createDiv({ cls: "chronology-calendar-header" });
    const prevBtn = header.createEl("button", {
      cls: "chronology-calendar-nav-btn",
      attr: { type: "button", "aria-label": "이전 달" },
    });
    obsidian.setIcon(prevBtn, "chevron-left");
    prevBtn.addEventListener("click", () => {
      const next = new Date(selDate.getFullYear(), selDate.getMonth() - 1, 1);
      this.selection = { type: SelectionType.Month, date: next, toDate: null };
      if (isSchedule) this.scheduleFilter = "period";
      this.render();
    });

    const titleGroup = header.createDiv({ cls: "chronology-calendar-title-group" });
    const monthLabel = titleGroup.createSpan({
      cls: `chronology-calendar-month-label${this.selection.type === SelectionType.Month ? " is-selected" : ""}`,
      text: `${selDate.getMonth() + 1}월`,
      attr: { title: isSchedule ? "월 전체 일정 보기" : "월 전체 활동 보기" },
    });
    monthLabel.addEventListener("click", () => {
      this.selection = {
        type: SelectionType.Month,
        date: new Date(selDate.getFullYear(), selDate.getMonth(), 1),
        toDate: null,
      };
      if (isSchedule) this.scheduleFilter = "period";
      this.render();
    });
    titleGroup.createSpan({
      cls: "chronology-calendar-year-label",
      text: String(selDate.getFullYear()),
    });

    const rightActions = header.createDiv({ cls: "chronology-calendar-header-actions" });
    const todayPill = rightActions.createEl("button", {
      cls: "chronology-today-pill-btn",
      text: "오늘",
      attr: { type: "button", title: "오늘 날짜로 이동" },
    });
    todayPill.addEventListener("click", () => {
      this.selection = { type: SelectionType.Day, date: startOfLocalDay(new Date()), toDate: null };
      if (isSchedule) {
        this.scheduleFilter = "all";
      }
      this._lastScrollTop = 0;
      this.render();
    });

    const nextBtn = rightActions.createEl("button", {
      cls: "chronology-calendar-nav-btn",
      attr: { type: "button", "aria-label": "다음 달" },
    });
    obsidian.setIcon(nextBtn, "chevron-right");
    nextBtn.addEventListener("click", () => {
      const next = new Date(selDate.getFullYear(), selDate.getMonth() + 1, 1);
      this.selection = { type: SelectionType.Month, date: next, toDate: null };
      if (isSchedule) this.scheduleFilter = "period";
      this.render();
    });

    const table = box.createEl("table", { cls: "chronology-calendar-grid" });
    const thead = table.createEl("thead");
    const dowRow = thead.createEl("tr");
    const cornerTh = dowRow.createEl("th");
    if (selKey !== todayKey || this.selection.type !== SelectionType.Day) {
      const todayBtn = cornerTh.createSpan({
        cls: "chronology-calendar-today-btn",
        text: "⏎",
        attr: { title: "오늘로 이동" },
      });
      todayBtn.addEventListener("click", () => {
        this.selection = { type: SelectionType.Day, date: startOfLocalDay(new Date()), toDate: null };
        if (isSchedule) this.scheduleFilter = "all";
        this.render();
      });
    }

    for (let i = 0; i < 7; i += 1) {
      dowRow.createEl("th", { text: KO_WEEKDAYS[(firstDow + i) % 7] });
    }

    const tbody = table.createEl("tbody");
    const monthStart = new Date(selDate.getFullYear(), selDate.getMonth(), 1);
    const monthEnd = new Date(selDate.getFullYear(), selDate.getMonth() + 1, 0);
    let cursor = startOfWeek(monthStart, firstDow);

    const rangeStart = this.selection.type === SelectionType.Range && this.selection.toDate
      ? Math.min(startOfLocalDay(this.selection.date).getTime(), startOfLocalDay(this.selection.toDate).getTime())
      : null;
    const rangeEnd = this.selection.type === SelectionType.Range && this.selection.toDate
      ? Math.max(startOfLocalDay(this.selection.date).getTime(), startOfLocalDay(this.selection.toDate).getTime())
      : null;

    const avgDaily = Math.max(1, Number(settings.avgDailyNotes) || 3);

    for (let w = 0; w < 6; w += 1) {
      if (cursor > monthEnd && w >= 4) break;
      const weekStartDate = new Date(cursor.getTime());
      const weekNum = getIsoWeekNumber(weekStartDate);
      const isSelectedWeek =
        this.selection.type === SelectionType.Week &&
        toLocalDateKey(startOfWeek(this.selection.date, firstDow).getTime()) ===
          toLocalDateKey(weekStartDate.getTime());

      const tr = tbody.createEl("tr", {
        cls: `chronology-calendar-week-row${isSelectedWeek ? " chronology-selected" : ""}`,
      });

      const wkTd = tr.createEl("td", {
        cls: "chronology-calendar-weeknumber",
        text: String(weekNum),
        attr: { title: `${weekNum}주차 전체 보기` },
      });
      wkTd.addEventListener("click", () => {
        this.selection = { type: SelectionType.Week, date: weekStartDate, toDate: null };
        if (isSchedule) this.scheduleFilter = "period";
        this.render();
      });

      for (let d = 0; d < 7; d += 1) {
        const cellDate = new Date(cursor.getTime());
        const cellKey = toLocalDateKey(cellDate.getTime());
        const isCurrentMonth = cellDate.getMonth() === selDate.getMonth();
        const isToday = cellKey === todayKey;
        const isSelectedDay = this.selection.type === SelectionType.Day && cellKey === selKey;
        const cellMs = cellDate.getTime();
        const isInRange = rangeStart !== null && cellMs >= rangeStart && cellMs <= rangeEnd;

        const classes = ["chronology-calendar-day"];
        classes.push(isCurrentMonth ? "chronology-current-month" : "chronology-other-month");
        if (isToday) classes.push("chronology-calendar-today");
        if (isSelectedDay) classes.push("chronology-selected");
        if (isInRange) classes.push("chronology-in-range");

        let dots = [];
        let tooltip = "";

        if (isSchedule && agenda) {
          const schedInd = agenda.dateDots.get(cellKey);
          const count = schedInd ? schedInd.totalCount : 0;
          dots = schedInd ? schedInd.dots : [];
          if (settings.computeHeat && count > 0 && !isSelectedDay) {
            if (count >= 4) classes.push("chronology-tint-3");
            else if (count >= 2) classes.push("chronology-tint-2");
            else classes.push("chronology-tint-1");
          }
          tooltip = count > 0
            ? `${cellKey} · 일정 ${count}건 (${dots.map((x) => x.label).join(", ")})`
            : `${cellKey} · 예정 일정 없음`;
        } else {
          const ind = this.index.getCalendarIndicatorsForDay(cellKey);
          dots = ind.domainDots;
          if (settings.computeHeat && ind.primaryCount > 0 && !isSelectedDay) {
            const ratio = ind.primaryCount / avgDaily;
            if (ratio >= 2.2) classes.push("chronology-tint-3");
            else if (ratio >= 1.0) classes.push("chronology-tint-2");
            else classes.push("chronology-tint-1");
          }
          tooltip = ind.primaryCount > 0
            ? `${cellKey} · 주요 활동 ${ind.primaryCount}건 (${ind.domainDots.map((x) => x.label).join(", ")})`
            : `${cellKey} · 주요 활동 없음`;
        }

        const td = tr.createEl("td", {
          cls: classes.join(" "),
          attr: { title: tooltip },
        });

        td.createSpan({ cls: "chronology-day-num", text: String(cellDate.getDate()) });

        const dotsRow = td.createDiv({ cls: "chronology-day-dots" });
        if (settings.calendarIndicator !== "none" && dots.length > 0) {
          for (const dotInfo of dots) {
            const dotCls = dotInfo.dotGroup
              ? `chronology-domain-dot is-${dotInfo.dotGroup}`
              : "chronology-domain-dot";
            const dot = dotsRow.createSpan({ cls: dotCls });
            dot.style.backgroundColor = dotInfo.color;
          }
        }

        td.addEventListener("click", (evt) => {
          if (evt.shiftKey) {
            this.selection = {
              type: SelectionType.Range,
              date: this.selection.date,
              toDate: cellDate,
            };
            if (isSchedule) this.scheduleFilter = "period";
          } else if (isSchedule && this.scheduleFilter === "date" && isSelectedDay) {
            this.scheduleFilter = "all";
          } else {
            this.selection = {
              type: SelectionType.Day,
              date: cellDate,
              toDate: null,
            };
            if (isSchedule) this.scheduleFilter = "date";
          }
          this._lastScrollTop = 0;
          this.render();
        });

        cursor = addDays(cursor, 1);
      }
    }
  }

  _formatSelectionTitle() {
    const d = this.selection.date;
    if (this.selection.type === SelectionType.Day) {
      return `${d.getMonth() + 1}월 ${d.getDate()}일 (${KO_WEEKDAYS[d.getDay()]})`;
    }
    if (this.selection.type === SelectionType.Week) {
      const ws = startOfWeek(d, getEffectiveFirstDayOfWeek(this.plugin.settings));
      const we = addDays(ws, 6);
      return `${ws.getMonth() + 1}/${ws.getDate()}–${we.getMonth() + 1}/${we.getDate()} 주간`;
    }
    if (this.selection.type === SelectionType.Month) {
      return `${d.getFullYear()}년 ${d.getMonth() + 1}월`;
    }
    if (this.selection.type === SelectionType.Range && this.selection.toDate) {
      const a = this.selection.date <= this.selection.toDate ? this.selection.date : this.selection.toDate;
      const b = this.selection.date <= this.selection.toDate ? this.selection.toDate : this.selection.date;
      return `${a.getMonth() + 1}/${a.getDate()}–${b.getMonth() + 1}/${b.getDate()}`;
    }
    return `${d.getMonth() + 1}월 ${d.getDate()}일`;
  }

  _renderSummaryHeader(parent, summary) {
    const header = parent.createDiv({ cls: "chronology-summary-header" });
    const titleEl = header.createDiv({ cls: "chronology-date-heading" });
    titleEl.createSpan({ text: this._formatSelectionTitle() });
    titleEl.createSpan({
      cls: "chronology-date-meta",
      text: `· ${summary.groups.length}개 활동 영역`,
    });

    const switcher = header.createDiv({ cls: "chronology-mode-switch" });
    const modes = [
      { id: "domains", label: "요약" },
      { id: "timeline", label: "시간" },
      { id: "raw", label: "원본" },
    ];
    for (const m of modes) {
      const btn = switcher.createEl("button", {
        cls: `chronology-mode-btn${this.viewMode === m.id ? " is-active" : ""}`,
        text: m.label,
        attr: { type: "button" },
      });
      btn.addEventListener("click", () => {
        if (this.viewMode !== m.id) {
          this.viewMode = m.id;
          this.plugin.settings.viewMode = m.id;
          this.plugin.saveSettings();
          this.render();
        }
      });
    }
  }

  _renderNoteRow(parent, item, showDomainTag) {
    const row = parent.createDiv({
      cls: "chronology-note-row",
      attr: { title: `${item.title}\n${item.logicalPath || item.path}` },
    });

    row.createSpan({
      cls: "chronology-note-time",
      text: formatTimeHHMM(item.time, this.plugin.settings.use24Hours),
    });

    row.createSpan({
      cls: `chronology-note-badge ${item.attribute === 0 ? "is-created" : "is-modified"}`,
      attr: { title: item.attribute === 0 ? "생성" : "수정" },
    });

    row.createSpan({ cls: "chronology-note-title", text: item.title });

    if (showDomainTag && item.domain) {
      const dom = DOMAIN_MAP[item.domain];
      if (dom) {
        row.createSpan({ cls: "chronology-domain-tag", text: dom.label });
      }
    }

    row.addEventListener("click", (evt) => {
      evt.preventDefault();
      const mod = obsidian.Keymap.isModEvent(evt);
      this.openNote(item.file, mod);
    });

    row.addEventListener("auxclick", (evt) => {
      if (evt.button === 1) {
        evt.preventDefault();
        this.openNote(item.file, true);
      }
    });

    row.addEventListener("mouseover", (evt) => {
      this.triggerHoverPreview(evt, row, item.file);
    });
  }

  _renderDomainsMode(container, summary) {
    if (summary.groups.length === 0) {
      container.createDiv({
        cls: "chronology-empty-state",
        text: "이 기간에는 기록된 주요 활동 노트가 없습니다.",
      });
      return;
    }

    for (const group of summary.groups) {
      const isExpanded = this.expandedDomains.has(group.id);
      const card = container.createDiv({
        cls: `chronology-domain-card${isExpanded ? " is-expanded" : ""}`,
      });
      card.style.setProperty("--chrono-domain-color", group.color);

      const hdr = card.createDiv({ cls: "chronology-domain-header" });
      const topRow = hdr.createDiv({ cls: "chronology-domain-top-row" });

      const iconEl = topRow.createSpan({ cls: "chronology-domain-icon" });
      obsidian.setIcon(iconEl, group.icon);

      topRow.createSpan({ cls: "chronology-domain-label", text: group.label });

      if (group.timeRange) {
        topRow.createSpan({ cls: "chronology-domain-time", text: group.timeRange });
      }
      topRow.createSpan({ cls: "chronology-count-pill", text: String(group.count) });

      const chevEl = topRow.createSpan({ cls: "chronology-chevron-icon" });
      obsidian.setIcon(chevEl, "chevron-right");

      hdr.createDiv({
        cls: "chronology-domain-goal",
        text: group.goal,
        attr: { title: group.goal },
      });

      hdr.addEventListener("click", () => {
        if (this.expandedDomains.has(group.id)) {
          this.expandedDomains.delete(group.id);
        } else {
          this.expandedDomains.add(group.id);
        }
        this.render();
      });

      if (isExpanded) {
        const notesBox = card.createDiv({ cls: "chronology-domain-notes" });
        for (const item of group.regularItems) {
          this._renderNoteRow(notesBox, item, false);
        }

        if (group.foldedBulkItems.length > 0) {
          const subKey = `${group.id}:bulk`;
          const subOpen = this.expandedSubfolds.has(subKey);
          const toggleBtn = notesBox.createEl("button", {
            cls: "chronology-subfold-toggle",
            attr: { type: "button" },
          });
          toggleBtn.createSpan({
            text: `일괄 동기화 일정·루틴 ${group.foldedBulkItems.length}건`,
          });
          toggleBtn.createSpan({ text: subOpen ? "▾" : "▸" });
          toggleBtn.addEventListener("click", () => {
            if (subOpen) this.expandedSubfolds.delete(subKey);
            else this.expandedSubfolds.add(subKey);
            this.render();
          });

          if (subOpen) {
            const subList = notesBox.createDiv({ cls: "chronology-subfold-list" });
            for (const item of group.foldedBulkItems) {
              this._renderNoteRow(subList, item, false);
            }
          }
        }
      }
    }
  }

  _renderTimelineMode(container, summary) {
    const items = summary.primaryItems;
    if (items.length === 0) {
      container.createDiv({
        cls: "chronology-empty-state",
        text: "이 기간에는 시간별 주요 활동이 없습니다.",
      });
      return;
    }

    const byHour = new Map();
    for (const item of items) {
      const h = new Date(item.time).getHours();
      if (!byHour.has(h)) byHour.set(h, []);
      byHour.get(h).push(item);
    }

    const hours = Array.from(byHour.keys()).sort((a, b) => b - a);
    for (const h of hours) {
      const row = container.createDiv({ cls: "chronology-hour-group" });
      const label = this.plugin.settings.use24Hours
        ? `${pad2(h)}:00`
        : `${h % 12 === 0 ? 12 : h % 12} ${h >= 12 ? "PM" : "AM"}`;
      row.createDiv({ cls: "chronology-hour-label", text: label });
      const list = row.createDiv({ cls: "chronology-hour-items" });
      for (const item of byHour.get(h)) {
        this._renderNoteRow(list, item, true);
      }
    }
  }

  _renderRawMode(container, summary) {
    const items = summary.primaryItems.slice();
    if (!this.plugin.settings.collapseAutoFeeds) {
      items.push(...summary.feedItems);
    }
    if (!this.plugin.settings.hideMaintenanceNoise) {
      items.push(...summary.noiseItems);
    }
    items.sort((a, b) => (b.time || 0) - (a.time || 0));

    if (items.length === 0) {
      container.createDiv({
        cls: "chronology-empty-state",
        text: "표시할 노트가 없습니다.",
      });
      return;
    }

    const maxShow = 120;
    for (const item of items.slice(0, maxShow)) {
      this._renderNoteRow(container, item, Boolean(item.domain));
    }
    if (items.length > maxShow) {
      container.createDiv({
        cls: "chronology-drawer-more",
        text: `외 ${items.length - maxShow}건 생략`,
      });
    }
  }

  _summarizeSubcategories(items, fallbackLabel) {
    const counts = new Map();
    for (const it of items) {
      const k = it.subCategory || fallbackLabel;
      counts.set(k, (counts.get(k) || 0) + 1);
    }
    return Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1])
      .map(([k]) => k)
      .slice(0, 3)
      .join(" · ");
  }

  _renderFooterDrawers(container, summary) {
    const showFeeds = summary.feedItems.length > 0 && this.plugin.settings.collapseAutoFeeds;
    const showNoise = summary.noiseItems.length > 0 && this.plugin.settings.hideMaintenanceNoise;
    if (!showFeeds && !showNoise) return;

    const section = container.createDiv({ cls: "chronology-drawers-section" });

    if (showFeeds) {
      const breakdown = this._summarizeSubcategories(summary.feedItems, "피드");
      const drawer = section.createDiv({ cls: "chronology-drawer" });
      const hdr = drawer.createDiv({ cls: "chronology-drawer-header" });
      hdr.createSpan({
        cls: "chronology-drawer-title",
        text: `📡 자동 피드 ${summary.feedItems.length}건 (${breakdown})`,
      });
      hdr.createSpan({ text: this.feedDrawerOpen ? "▾" : "▸" });
      hdr.addEventListener("click", () => {
        this.feedDrawerOpen = !this.feedDrawerOpen;
        this.render();
      });

      if (this.feedDrawerOpen) {
        const body = drawer.createDiv({ cls: "chronology-drawer-body" });
        const limit = 80;
        for (const item of summary.feedItems.slice(0, limit)) {
          this._renderNoteRow(body, item, false);
        }
        if (summary.feedItems.length > limit) {
          body.createDiv({
            cls: "chronology-drawer-more",
            text: `외 ${summary.feedItems.length - limit}건`,
          });
        }
      }
    }

    if (showNoise) {
      const breakdown = this._summarizeSubcategories(summary.noiseItems, "시스템");
      const drawer = section.createDiv({ cls: "chronology-drawer" });
      const hdr = drawer.createDiv({ cls: "chronology-drawer-header" });
      hdr.createSpan({
        cls: "chronology-drawer-title",
        text: `⚙️ 시스템 정비 숨김 ${summary.noiseItems.length}건 (${breakdown})`,
      });
      hdr.createSpan({ text: this.systemDrawerOpen ? "▾" : "▸" });
      hdr.addEventListener("click", () => {
        this.systemDrawerOpen = !this.systemDrawerOpen;
        this.render();
      });

      if (this.systemDrawerOpen) {
        const body = drawer.createDiv({ cls: "chronology-drawer-body" });
        const limit = 80;
        for (const item of summary.noiseItems.slice(0, limit)) {
          this._renderNoteRow(body, item, false);
        }
        if (summary.noiseItems.length > limit) {
          body.createDiv({
            cls: "chronology-drawer-more",
            text: `외 ${summary.noiseItems.length - limit}건`,
          });
        }
      }
    }
  }
}

/* ==================== Settings Tab ==================== */

class ChronologySettingTab extends obsidian.PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl("h2", { text: "Chronology Settings" });

    new obsidian.Setting(containerEl)
      .setName("Default Pillar")
      .setDesc("사이드바를 열 때 기본으로 표시할 탭 (일정 · 루틴 또는 행동 기록)")
      .addDropdown((dd) => {
        dd.addOption("schedule", "일정 · 루틴 (TaskNotes + Daily Routine)");
        dd.addOption("activity", "행동 기록 (일일 활동 도메인 요약)");
        dd.setValue(this.plugin.settings.activePillar || "schedule");
        dd.onChange(async (val) => {
          this.plugin.settings.activePillar = val === "activity" ? "activity" : "schedule";
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    new obsidian.Setting(containerEl)
      .setName("TaskNotes Folder Path")
      .setDesc("TaskNotes(,tasknote;*.md) 원본 폴더 상대 경로")
      .addText((txt) => {
        txt.setValue(this.plugin.settings.taskNotesDir || DEFAULT_TASKNOTES_DIR);
        txt.onChange(async (val) => {
          this.plugin.settings.taskNotesDir = val.trim() || DEFAULT_TASKNOTES_DIR;
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    new obsidian.Setting(containerEl)
      .setName("Daily Routine Folder Path")
      .setDesc("요일별 루틴(,routine;;*.md) 폴더 상대 경로")
      .addText((txt) => {
        txt.setValue(this.plugin.settings.routineDir || DEFAULT_ROUTINE_DIR);
        txt.onChange(async (val) => {
          this.plugin.settings.routineDir = val.trim() || DEFAULT_ROUTINE_DIR;
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    new obsidian.Setting(containerEl)
      .setName("TaskNotes Summary Cache JSON Path")
      .setDesc("스페짱 AI TaskNotes '주제 · 목표' 요약 캐시 JSON 상대 경로")
      .addText((txt) => {
        txt.setValue(this.plugin.settings.taskNotesSummaryCachePath || DEFAULT_TASKNOTES_SUMMARY_CACHE);
        txt.onChange(async (val) => {
          this.plugin.settings.taskNotesSummaryCachePath = val.trim();
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    this.addBoolSetting(
      containerEl,
      "Show Completed Tasks in Schedule",
      "일정 · 루틴 탭에 완료(done/completed)된 TaskNotes도 함께 표시",
      "showCompletedTasks",
      true
    );

    new obsidian.Setting(containerEl)
      .setName("Default View Mode")
      .setDesc("요약(도메인별 목표), 시간(시간대별), 원본(목록) 중 기본 표시 모드")
      .addDropdown((dd) => {
        dd.addOption("domains", "요약 (도메인별 활동)");
        dd.addOption("timeline", "시간 (시간대별)");
        dd.addOption("raw", "원본 (전체 목록)");
        dd.setValue(this.plugin.settings.viewMode || "domains");
        dd.onChange(async (val) => {
          this.plugin.settings.viewMode = val;
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    new obsidian.Setting(containerEl)
      .setName("Calendar Activity Indicator")
      .setDesc("달력 날짜 칸에 도메인 색상 점(최대 4개) 표시")
      .addDropdown((dd) => {
        dd.addOption("domain-dots", "Domain Dots (도메인 색상 점)");
        dd.addOption("none", "None (숫자만)");
        dd.setValue(this.plugin.settings.calendarIndicator || "domain-dots");
        dd.onChange(async (val) => {
          this.plugin.settings.calendarIndicator = val;
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    this.addBoolSetting(
      containerEl,
      "Use Frontmatter Dates First",
      "YAML created_date / modified_date를 파일시스템 시각보다 우선 신뢰",
      "useFrontmatterDates",
      true
    );
    this.addBoolSetting(
      containerEl,
      "Suppress 10s Batch-Burst Timestamps",
      "10초 이내 10건 이상 일괄 변경(스크립트·동기화)된 파일의 mtime 폭주 차단",
      "suppressBatchBursts",
      true
    );
    this.addBoolSetting(
      containerEl,
      "Hide Maintenance & System Noise",
      "스킬·위키/맵·로그·폴더노트를 하단 시스템 서랍으로 자동 접기",
      "hideMaintenanceNoise",
      true
    );
    this.addBoolSetting(
      containerEl,
      "Collapse Auto Feeds",
      "YouTube 추천·RSS·일일 다이제스트를 하단 자동 피드 서랍으로 접기",
      "collapseAutoFeeds",
      true
    );
    this.addBoolSetting(
      containerEl,
      "Use Spe-Chan AI Summary Cache",
      "로컬 스페짱 AI 일일 요약 JSON 캐시 연동",
      "useSpeChanSummaryCache",
      true
    );

    new obsidian.Setting(containerEl)
      .setName("Summary Cache JSON Path")
      .setDesc("스페짱 AI 일일 요약 캐시 JSON 상대 경로")
      .addText((txt) => {
        txt.setValue(this.plugin.settings.summaryCachePath || "");
        txt.onChange(async (val) => {
          this.plugin.settings.summaryCachePath = val.trim();
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    // Preserved Original 10 Settings
    new obsidian.Setting(containerEl)
      .setName("Add Ribbon Icon")
      .setDesc("Adds an icon to the ribbon to open sidebar")
      .addToggle((t) =>
        t.setValue(this.plugin.settings.addRibbonIcon).onChange(async (val) => {
          this.plugin.settings.addRibbonIcon = val;
          await this.plugin.saveSettings();
          if (val) this.plugin.addIcon();
          else this.plugin.removeIcon();
        })
      );

    this.addBoolSetting(containerEl, "Open on start up", "Opens the chronology sidebar when Obsidian starts.", "launchOnStartup", false);
    this.addBoolSetting(
      containerEl,
      "Consolidate right sidebar (single unified tab)",
      "Keeps only one unified Chronology tab in the right sidebar and closes redundant Tasks Timeline / duplicate Chronology tabs.",
      "consolidateRightSidebar",
      false
    );
    this.addBoolSetting(containerEl, "24 hours display", "Uses 24 hours display mode in timeline", "use24Hours", true);

    new obsidian.Setting(containerEl)
      .setName("Average Daily Notes")
      .setDesc("Used to display the daily indicator in the calendar")
      .addText((txt) => {
        txt.setValue(String(this.plugin.settings.avgDailyNotes || 3));
        txt.onChange(async (val) => {
          const num = Number(val);
          if (!Number.isNaN(num) && num > 0) {
            this.plugin.settings.avgDailyNotes = num;
            await this.plugin.saveSettings();
            this.plugin.refreshViews();
          }
        });
      });

    this.addBoolSetting(containerEl, "Display Simple List", "Prefers a List of notes, for day and week view", "useSimpleList", true);
    this.addBoolSetting(containerEl, "Group Notes in same time slot", "Group notes in same time slot in the timeline view", "groupItemsInSameSlot", true);

    new obsidian.Setting(containerEl)
      .setName("First Day of the Week")
      .setDesc("Default uses locale setting.")
      .addDropdown((dd) => {
        dd.addOption("-1", "Default");
        dd.addOption("0", "Sunday");
        dd.addOption("1", "Monday");
        dd.addOption("6", "Saturday");
        dd.setValue(String(this.plugin.settings.firstDayOfWeek));
        dd.onChange(async (val) => {
          this.plugin.settings.firstDayOfWeek = parseInt(val, 10);
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    new obsidian.Setting(containerEl)
      .setName("Creation Date Attribute")
      .setDesc("The name of the metadata attribute to use for creation date")
      .addText((txt) => {
        txt.setValue(this.plugin.settings.creationDateAttribute || "");
        txt.onChange(async (val) => {
          this.plugin.settings.creationDateAttribute = val.trim();
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    new obsidian.Setting(containerEl)
      .setName("Modified Date Attribute")
      .setDesc("The name of the metadata attribute to use for modified date")
      .addText((txt) => {
        txt.setValue(this.plugin.settings.modifiedDateAttribute || "");
        txt.onChange(async (val) => {
          this.plugin.settings.modifiedDateAttribute = val.trim();
          await this.plugin.saveSettings();
          this.plugin.refreshViews();
        });
      });

    this.addBoolSetting(containerEl, "Compute Heat", "Compute subtle primary activity tint for each day in the calendar", "computeHeat", true);
  }

  addBoolSetting(containerEl, name, desc, key, shouldRefresh) {
    new obsidian.Setting(containerEl)
      .setName(name)
      .setDesc(desc)
      .addToggle((t) =>
        t.setValue(Boolean(this.plugin.settings[key])).onChange(async (val) => {
          this.plugin.settings[key] = val;
          await this.plugin.saveSettings();
          if (shouldRefresh) this.plugin.refreshViews();
        })
      );
  }
}

/* ==================== Plugin Entrypoint ==================== */


// ============================================================================
// Integrated Module — Homework Task Alarm (moved from UI Shield -> Schedule Axis)
// ============================================================================
const __ScheduleAxisTaskAlarmFactory = (function(obsidian) {
  function elAddClass(el, cls) { if (el && typeof el.addClass === 'function') el.addClass(cls); else if (el && el.classList) el.classList.add(cls); }
  function elSetText(el, text) { if (el && typeof el.setText === 'function') el.setText(text); else if (el) el.textContent = String(text); }
  function elSetAttr(el, key, val) { if (el && typeof el.setAttr === 'function') el.setAttr(key, val); else if (el && typeof el.setAttribute === 'function') el.setAttribute(key, val); }
  const DEFAULT_SETTINGS = { noticeOnLayoutReady: true, noticeMs: 12000, lookAheadDays: 0 };
// ============================================================================
// 6. MODULE 4 — task-alarm
// ============================================================================

const TASK_FILES = [
  '900.Maintenance/940.Llm-wiki/941.Raw/200.Docket/220.Work/,tasks;;daily.md',
  '900.Maintenance/940.Llm-wiki/941.Raw/200.Docket/220.Work/,tasks;;weekly.md',
  '900.Maintenance/940.Llm-wiki/941.Raw/200.Docket/220.Work/,tasks;;monthly.md',
];
const TASK_FILES_LOW = new Set(TASK_FILES.map((p) => p.toLowerCase()));

const OPEN_RE = /^\s*[-*] \[([ /])\]\s+(.*)$/;
const DUE_RE = /📅\s*(\d{4}-\d{2}-\d{2})/;

function kstToday() {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: 'Asia/Seoul',
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const g = (t) => parts.find((p) => p.type === t).value;
  return `${g('year')}-${g('month')}-${g('day')}`;
}

function daysBetween(a, b) {
  const pa = a.split('-').map(Number);
  const pb = b.split('-').map(Number);
  const da = Date.UTC(pa[0], pa[1] - 1, pa[2]);
  const db = Date.UTC(pb[0], pb[1] - 1, pb[2]);
  return Math.round((db - da) / 86400000);
}

function titleOf(desc) {
  return desc
    .replace(/\[\[[^\]]+\]\]/g, '')
    .replace(/\s+/g, ' ')
    .replace(/·\s*산출:.*$/, '')
    .trim();
}

function dedupeKey(desc) {
  return titleOf(desc)
    .replace(/[🔺⏫🔼🔽⏬🔁⏰]/g, '')
    .replace(/\bevery\s+(day|week)(\s+on\s+\w+)?/gi, '')
    .replace(/\d{4}-\d{2}-\d{2}/g, '')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 90)
    .toLowerCase();
}

function parseHomework(text, filePath, todayOverride) {
  const today = todayOverride || kstToday();
  const items = [];
  let inHw = false;
  const lines = String(text || '').split(/\r?\n/);
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const heading = line.match(/^#{2,4}\s+(.+)/);
    if (heading) {
      inHw = /숙제/.test(heading[1]);
      continue;
    }
    if (!inHw) continue;
    const m = line.match(OPEN_RE);
    if (!m) continue;
    const desc = m[2].trim();
    const dueM = desc.match(DUE_RE);
    const due = dueM ? dueM[1] : '';
    items.push({
      path: filePath,
      line: i + 1,
      due,
      overdue: !!(due && due < today),
      title: titleOf(desc) || desc,
      key: dedupeKey(desc),
      raw: desc,
    });
  }
  return items;
}

function filterWindow(items, lookAheadDays, todayOverride) {
  if (!lookAheadDays || lookAheadDays <= 0) return items;
  const today = todayOverride || kstToday();
  return items.filter((it) => {
    if (!it.due) return true;
    if (it.due < today) return true;
    return daysBetween(today, it.due) <= lookAheadDays;
  });
}

function dedupe(items) {
  const seen = new Set();
  const out = [];
  for (const it of items) {
    const k = it.key || it.title;
    if (!k || seen.has(k)) continue;
    seen.add(k);
    out.push(it);
  }
  return out;
}

function sortItems(items) {
  return items.slice().sort((a, b) => {
    if (a.overdue !== b.overdue) return a.overdue ? -1 : 1;
    if (a.due && b.due && a.due !== b.due) return a.due < b.due ? -1 : 1;
    if (a.due && !b.due) return -1;
    if (!a.due && b.due) return 1;
    return a.title.localeCompare(b.title, 'ko');
  });
}

class HomeworkModal extends obsidian.Modal {
  constructor(app, items) {
    super(app);
    this.items = items;
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.addClass('task-alarm-modal');
    contentEl.createEl('h2', { text: '안 한 숙제' });
    if (!this.items.length) {
      contentEl.createEl('p', { text: '열린 숙제·제출물 없음', cls: 'task-alarm-empty' });
      return;
    }
    for (const it of this.items) {
      const btn = contentEl.createEl('button', { cls: 'task-alarm-item' });
      if (it.overdue) btn.addClass('is-overdue');
      const due = btn.createSpan({ cls: 'task-alarm-due' });
      due.setText(it.due ? it.due.slice(5) : '--');
      btn.createSpan({ text: it.title });
      btn.addEventListener('click', () => {
        this.app.workspace.openLinkText(it.path, '', false);
        this.close();
      });
    }
  }

  onClose() {
    this.contentEl.empty();
  }
}

function createTaskAlarmModule() {
  return {
    id: 'task-alarm',
    _ctx: null,
    _app: null,
    _unloaded: false,
    status: null,
    _items: null,

    load(ctx) {
      this._ctx = ctx;
      this._app = ctx.app;
      this._unloaded = false;
      this._items = null;

      this.status = ctx.addStatusBarItem();
      elAddClass(this.status, 'task-alarm-status');
      elSetAttr(this.status, 'aria-label', '안 한 숙제');
      ctx.registerDomEvent(this.status, 'click', () => this.showModal());

      ctx.registerCommand({
        id: 'task-alarm-show',
        name: '안 한 숙제 알림',
        callback: () => this.showModal(),
      });

      ctx.registerVaultEvent('modify', (file) => {
        if (file && TASK_FILES_LOW.has(String(file.path || '').toLowerCase())) {
          this.refreshStatus();
        }
      });

      ctx.onLayoutReady(() => {
        const refreshPromise = this.refreshStatus();
        if (ctx.getSettings().noticeOnLayoutReady) {
          refreshPromise
            .then(() => {
              if (!this._unloaded) this.noticeIfOpen();
            })
            .catch(() => {});
        }
      });
    },

    async collect() {
      const acc = [];
      for (const filePath of TASK_FILES) {
        const af = this._app.vault.getAbstractFileByPath(filePath);
        if (!af) continue;
        let text = '';
        try {
          text = await this._app.vault.cachedRead(af);
        } catch (_e) {
          continue;
        }
        acc.push.apply(acc, parseHomework(text, filePath));
      }
      const settings = this._ctx ? this._ctx.getSettings() : DEFAULT_SETTINGS;
      return dedupe(sortItems(filterWindow(acc, settings.lookAheadDays)));
    },

    async refreshStatus() {
      if (this._unloaded || !this._app) return [];
      const items = await this.collect();
      if (this._unloaded) return items;
      this._items = items;
      if (this.status) {
        elSetText(this.status, items.length ? `숙제 ${items.length}` : '숙제 0');
      }
      return items;
    },

    async noticeIfOpen() {
      if (this._unloaded) return;
      const items = this._items || (await this.refreshStatus());
      if (this._unloaded || !items.length) return;
      const settings = this._ctx ? this._ctx.getSettings() : DEFAULT_SETTINGS;
      const head = items
        .slice(0, 4)
        .map((it) => `${it.due ? it.due.slice(5) : '--'} ${it.title}`)
        .join(' · ');
      new obsidian.Notice(`안 한 숙제 ${items.length}건 — ${head}`, settings.noticeMs);
    },

    async showModal() {
      if (this._unloaded || !this._app) return;
      const items = await this.refreshStatus();
      if (this._unloaded) return;
      new HomeworkModal(this._app, items).open();
    },

    unload() {
      this._unloaded = true;
      this.status = null;
      this._items = null;
      this._ctx = null;
      this._app = null;
    },
  };
}


  return { createTaskAlarmModule, HomeworkModal, parseHomework, filterWindow, dedupe, sortItems, TASK_FILES, DEFAULT_SETTINGS };
})(obsidian);

class ChronologyPlugin extends obsidian.Plugin {
  async onload() {
    _bindVaultFolderFidApp(this.app);
    await this.loadSettings();
    if (
      this.app &&
      this.app.viewRegistry &&
      this.app.viewRegistry.viewByType &&
      this.app.viewRegistry.viewByType[VIEW_TYPE] &&
      typeof this.app.viewRegistry.unregisterView === "function"
    ) {
      try {
        this.app.viewRegistry.unregisterView(VIEW_TYPE);
      } catch (_err) {}
    }
    this.registerView(VIEW_TYPE, (leaf) => new ChronologyView(leaf, this));

    if (this.settings.addRibbonIcon) {
      this.addIcon();
    }

    this._unloaded = false;
    this._startupConsolidateTimer = null;
    this.app.workspace.onLayoutReady(() => {
      if (this._unloaded) return;
      if (this.settings.consolidateRightSidebar !== false) {
        this.ensureSingleUnifiedSidebarLeaf();
        // Catch late-loading tasks-calendar-wrapper startup leaves if any appear shortly after layoutReady
        if (this._startupConsolidateTimer) {
          window.clearTimeout(this._startupConsolidateTimer);
        }
        this._startupConsolidateTimer = window.setTimeout(() => {
          this._startupConsolidateTimer = null;
          if (!this._unloaded) this.ensureSingleUnifiedSidebarLeaf();
        }, 1200);
      }
      if (this.settings.launchOnStartup) {
        this.activateView().catch(() => {});
      }
    });

    this.addCommand({
      id: "show-chronology-view",
      name: "Show Sidebar",
      callback: () => {
        this.activateView().catch(() => {});
      },
    });

    this.addCommand({
      id: "show-schedule-view",
      name: "Show Schedule & Routine Sidebar",
      callback: () => {
        this.activateView("schedule").catch(() => {});
      },
    });

    this.addSettingTab(new ChronologySettingTab(this.app, this));

    // Integrated Homework Task Alarm (Desktop only)
    this._taskAlarmDisposers = [];
    this._taskAlarmMod = null;
    if (!obsidian.Platform || !obsidian.Platform.isMobile) {
      try {
        const plugin = this;
        const app = this.app;
        const taDisposers = this._taskAlarmDisposers;
        const taSettings = Object.assign(
          {},
          __ScheduleAxisTaskAlarmFactory.DEFAULT_SETTINGS,
          (this.settings && this.settings.taskAlarm) || {}
        );
        const taCtx = {
          app,
          plugin,
          getSettings: () => taSettings,
          addStatusBarItem: () => {
            const el = plugin.addStatusBarItem();
            taDisposers.push(() => { try { if (el && el.remove) el.remove(); } catch (_e) {} });
            return el;
          },
          registerDomEvent: (t, ev, fn, opts) => {
            if (t && typeof t.addEventListener === 'function') {
              t.addEventListener(ev, fn, opts);
              taDisposers.push(() => { try { t.removeEventListener(ev, fn, opts); } catch (_e) {} });
            }
          },
          registerCommand: (def) => plugin.addCommand(def),
          registerVaultEvent: (name, fn) => {
            if (app && app.vault && typeof app.vault.on === 'function') {
              const ref = app.vault.on(name, fn);
              taDisposers.push(() => { try { if (ref && app.vault.offref) app.vault.offref(ref); } catch (_e) {} });
            }
          },
          onLayoutReady: (fn) => {
            if (app && app.workspace && typeof app.workspace.onLayoutReady === 'function') {
              app.workspace.onLayoutReady(() => { if (!plugin._unloaded) fn(); });
            }
          },
        };
        this._taskAlarmMod = __ScheduleAxisTaskAlarmFactory.createTaskAlarmModule();
        this._taskAlarmMod.load(taCtx);
      } catch (err) {
        console.warn('[vault-chronology:task-alarm] init skipped:', err);
      }
    }
  }

  addIcon() {
    this.removeIcon();
    this.ribbonIconEl = this.addRibbonIcon("clock", "Open Schedule Axis", () => {
      this.activateView().catch(() => {});
    });
    if (this.ribbonIconEl && typeof this.ribbonIconEl.addClass === "function") {
      this.ribbonIconEl.addClass("chronology-ribbon-class");
    }
  }

  removeIcon() {
    if (this.ribbonIconEl) {
      this.ribbonIconEl.remove();
      this.ribbonIconEl = null;
    }
  }

  onunload() {
    this._unloaded = true;
    if (this._startupConsolidateTimer) {
      window.clearTimeout(this._startupConsolidateTimer);
      this._startupConsolidateTimer = null;
    }
    if (this._taskAlarmMod) {
      try { this._taskAlarmMod.unload(); } catch (_e) {}
      this._taskAlarmMod = null;
    }
    if (Array.isArray(this._taskAlarmDisposers)) {
      for (let i = this._taskAlarmDisposers.length - 1; i >= 0; i--) {
        try { this._taskAlarmDisposers[i](); } catch (_e) {}
      }
      this._taskAlarmDisposers = [];
    }
    this.removeIcon();
  }

  async loadSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
    activeSettings = this.settings;
  }

  async saveSettings() {
    activeSettings = this.settings;
    await this.saveData(this.settings);
  }

  refreshViews() {
    const leaves = this.app.workspace.getLeavesOfType(VIEW_TYPE);
    for (const leaf of leaves) {
      if (leaf.view && typeof leaf.view.refreshFromSettings === "function") {
        leaf.view.refreshFromSettings();
      }
    }
  }

  ensureSingleUnifiedSidebarLeaf() {
    const ws = this.app && this.app.workspace;
    if (!ws || typeof ws.getLeavesOfType !== "function") {
      return { detachedDuplicates: 0, detachedTimeline: 0 };
    }
    let detachedDuplicates = 0;
    let detachedTimeline = 0;

    // 1. Deduplicate Chronology leaves: keep exactly ONE unified tab
    const chronoLeaves = ws.getLeavesOfType(VIEW_TYPE) || [];
    if (chronoLeaves.length > 1) {
      for (let i = 1; i < chronoLeaves.length; i++) {
        try {
          if (chronoLeaves[i] && typeof chronoLeaves[i].detach === "function") {
            chronoLeaves[i].detach();
            detachedDuplicates += 1;
          }
        } catch (_) {}
      }
    }

    // 2. Remove redundant Tasks Timeline leaf from right sidebar (unified Chronology replaces it)
    if (this.settings.consolidateRightSidebar !== false) {
      const rightSplit = ws.rightSplit || null;
      const timelineLeaves = ws.getLeavesOfType("tasks_timeline_view") || [];
      for (const leaf of timelineLeaves) {
        if (!leaf) continue;
        const root = typeof leaf.getRoot === "function" ? leaf.getRoot() : rightSplit;
        if (!rightSplit || root === rightSplit) {
          try {
            if (typeof leaf.detach === "function") {
              leaf.detach();
              detachedTimeline += 1;
            }
          } catch (_) {}
        }
      }
    }

    if ((detachedDuplicates > 0 || detachedTimeline > 0) && typeof ws.requestSaveLayout === "function") {
      try {
        ws.requestSaveLayout();
      } catch (_) {}
    }
    return { detachedDuplicates, detachedTimeline };
  }

  async activateView(targetPillar) {
    if (this.settings.consolidateRightSidebar !== false) {
      this.ensureSingleUnifiedSidebarLeaf();
    }
    let leaf = this.app.workspace.getLeavesOfType(VIEW_TYPE)[0];
    if (!leaf) {
      const rightLeaf = this.app.workspace.getRightLeaf(false);
      if (rightLeaf) {
        await rightLeaf.setViewState({ type: VIEW_TYPE, active: true });
      }
      leaf = this.app.workspace.getLeavesOfType(VIEW_TYPE)[0];
    }
    if (leaf) {
      this.app.workspace.revealLeaf(leaf);
      if (targetPillar && leaf.view && typeof leaf.view.setPillar === "function") {
        leaf.view.setPillar(targetPillar);
      }
    }
  }
}

const _internals = {
  VIEW_TYPE,
  DEFAULT_SETTINGS,
  DOMAINS,
  DOMAIN_MAP,
  SCHEDULE_TAG_META,
  toLogicalVaultPath,
  classifyFileTier,
  classifyNoiseCategory,
  classifyFeedCategory,
  classifyActivityDomain,
  humanizeNoteTitle,
  parseDateString,
  hasOlderFrontmatterModifiedDay,
  suppressBatchBursts,
  resolveNoteTimestamps,
  buildDayDomainGroups,
  buildDeterministicDomainGoal,
  buildDeterministicHeadline,
  toLocalDateKey,
  formatTimeHHMM,
  SelectionType,
  // Schedule & Routine pure functions
  isMilestoneTaskNote,
  isStrawOrPracticalSubmission,
  classifyScheduleTag,
  compactLocationLabel,
  formatDdayBadge,
  buildFallbackTaskSummary,
  isTimeBoundEventRecord,
  computeEventEndMs,
  isElapsedTimeBoundEvent,
  parseVerifySubmissionsOutput,
  buildOverdueFingerprint,
  shouldAutoVerifyOverdue,
  parseTaskNoteRecord,
  buildScheduleAgenda,
  buildFilteredScheduleGroups,
  extractRoutineBlocks,
  isTimeInsideRoutineBlock,
  parseQuickAddInput,
  buildQuickAddTaskNoteContent,
  getWeekdayRoutineMeta,
};

Object.defineProperty(exports, "__esModule", { value: true });
exports.default = ChronologyPlugin;
exports.getChronologySettings = getChronologySettings;
exports._internals = _internals;
