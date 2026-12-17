'use strict';

const obsidian = require('obsidian');

function _folderNoteFromRel(rel) {
  if (!rel) return '';
  const name = rel.split('/').pop();
  return rel + '/' + name + '.md';
}

function vshPathStartsWithCi(pathStr, ...prefixes) {
  const low = String(pathStr || '').replace(/\\/g, '/').toLowerCase();
  for (let i = 0; i < prefixes.length; i += 1) {
    const pfx = String(prefixes[i] || '').replace(/\\/g, '/').toLowerCase();
    if (!pfx) continue;
    if (pfx.endsWith('/')) {
      if (low.startsWith(pfx)) return true;
    } else if (low === pfx || low.startsWith(pfx + '/')) {
      return true;
    }
  }
  return false;
}

function vshPathIncludesCi(pathStr, needle) {
  const low = String(pathStr || '').replace(/\\/g, '/').toLowerCase();
  const n = String(needle || '').replace(/\\/g, '/').toLowerCase();
  return Boolean(n && low.includes(n));
}

function vshGetDomainCountCi(domainCounts, rel) {
  if (!domainCounts || !rel) return 0;
  if (typeof domainCounts[rel] === 'number') return domainCounts[rel];
  const low = String(rel).toLowerCase();
  if (typeof domainCounts[low] === 'number') return domainCounts[low];
  let total = 0;
  for (const [k, v] of Object.entries(domainCounts)) {
    if (String(k).toLowerCase() === low && typeof v === 'number') total += v;
  }
  return total;
}

function vshGetAbstractFileByPathCi(vault, relPath) {
  if (!vault || !relPath) return null;
  const direct = typeof vault.getAbstractFileByPath === 'function' ? vault.getAbstractFileByPath(relPath) : null;
  if (direct) return direct;
  const targetLow = String(relPath).replace(/\\/g, '/').toLowerCase();
  if (typeof vault.getFiles === 'function') {
    const files = vault.getFiles() || [];
    for (let i = 0; i < files.length; i += 1) {
      const f = files[i];
      if (f && f.path && String(f.path).replace(/\\/g, '/').toLowerCase() === targetLow) {
        return f;
      }
    }
  }
  return null;
}

const RAW_PREFIX = '900.maintenance/940.llm-wiki/941.raw' + '/';
const SEMESTER_START_MS = Date.UTC(2026, 8, 1); // 2026-09-01
const KST_OFFSET_MS = 9 * 3600000;
const DAY_MS = 86400000;

const DEFAULT_SETTINGS = {
  openFilesInNewTab: true,
  openNavInNewTab: false,
  autoReadingModeForHubAndFolders: true,
  trackViewCount: true,
  viewDwellMs: 3000,
  viewCooldownMin: 10,
  viewFlushIdleMs: 12000,
  minActiveViewCount: 1,
  recentGraceDays: 7,
  shortenPmestTitles: true,
  // Unified Filename Shorten Filter (1:1 parity with file-tree-alternative)
  shortenFilterMasterEnabled: true,
  pmestFilterEnabled: true,
  pmestDisplayPreset: 'facets-target',
  pmestAutoElideRedundant: true,
  pmestShowPersonality: false,
  pmestShowTarget: true,
  pmestShowSpace: true,
  pmestShowMatter: true,
  pmestShowEnergy: true,
  pmestShowMethod: false,
  pmestShowRole: false,
  pmestShowSymbols: true,
  pmestColorizeFacets: true,
  pmestCleanUnderscores: false,
  assetFilterEnabled: true,
  assetStripExtPrefix: true,
  assetStripCoursePrefix: true,
  assetStripAuthorMeta: true,
  assetStripDateMeta: true,
  assetShowStageBadge: true,
  assetCleanUnderscores: true,
  // Unified File Filtering & University Auto-Sort (1:1 parity with file-tree-alternative)
  flexibleFolderFilterEnabled: true,
  autoFolderFilterEnabled: true,
  aiAutoFilterEnabled: true,
  folderAutoSortEnabled: true,
  groupByCourseEnabled: true,
  defaultSortBy: 'mtime',
  showViewCountBadge: true,
  tableScrollMaxHeight: 540,
  tableChunkSize: 80,
  pendingViews: {},
  // WeatherNext 3 Free Weather Widget (Home Portal)
  weatherEnabled: true,
  weatherDefaultCityId: 'last',
  weatherActiveCityId: 'global-seoul',
  weatherViewMode: 'hourly',
  weatherCacheTtlMin: 20,
  weatherPinnedCities: [],
  weatherCache: {},
};

const PMEST_KNOWN_ROLES = new Set([
  'note', 'plan', 'source', 'workpaper', 'moc', 'wiki', 'folder',
  'dic', 'guide', 'data', 'catalog', 'spec', 'rule', 'recommend',
  'cskill', 'taskill', 'txskill', 'wfskill', 'corskill', 'ruskill', 'baking', 'map', 'base',
]);

const BRAND_MARK_SVG =
  '<svg width="16" height="16" viewBox="0 0 20 20" fill="none" xmlns="http://www.w3.org/2000/svg">' +
  '<path d="M10 2L17.5 6.33V13.67L10 18L2.5 13.67V6.33L10 2Z" stroke="currentColor" stroke-width="1.75" stroke-linejoin="round"/>' +
  '<path d="M10 6.2L13.8 8.4V12.8L10 15L6.2 12.8V8.4L10 6.2Z" fill="currentColor" fill-opacity="0.24" stroke="currentColor" stroke-width="1.3"/>' +
  '</svg>';

const FALLBACK_ICON_SVG =
  '<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' +
  '<rect x="3.5" y="3.5" width="17" height="17" rx="4"/>' +
  '<path d="M8 12h8"/>' +
  '</svg>';

const NAV_ITEMS = [
  { id: 'home', label: 'Home', icon: 'layout-dashboard', path: '500.Hub' + '/home.md' },
  { id: 'today', label: 'Today', icon: 'zap', path: '500.Hub' + '/today.md' },
  { id: 'projects', label: 'Projects', icon: 'graduation-cap', path: '500.Hub' + '/projects.md' },
  { id: 'spaces', label: 'Spaces', icon: 'compass', path: '500.Hub' + '/spaces.md' },
  { id: 'knowledge', label: 'Knowledge', icon: 'layers', path: '500.Hub' + '/knowledge.md' },
  { id: 'outbox', label: 'Publish', icon: 'package-check', path: _folderNoteFromRel('400.Archive/480.Publish') },
  { id: 'system', label: 'System', icon: 'sliders-horizontal', path: _folderNoteFromRel('900.maintenance') },
];

const SORT_OPTIONS = [
  { id: 'priority', label: 'Smart Priority', low: 'High', high: 'Low' },
  { id: 'views', label: 'Views', low: 'High', high: 'Low' },
  { id: 'lastViewed', label: 'Last Viewed', low: 'New', high: 'Old' },
  { id: 'mtime', label: 'Last Update', low: 'New', high: 'Old' },
  { id: 'ctime', label: 'Created', low: 'New', high: 'Old' },
  { id: 'name', label: 'File Name', low: 'A', high: 'Z' },
  { id: 'size', label: 'File Size', low: 'Big', high: 'Small' },
  { id: 'ext', label: 'Format', low: 'A', high: 'Z' },
];

const AI_FILTER_IDS = new Set(['humanFocus', 'noAiNoise']);

const FILTER_DEFS = {
  all: { id: 'all', label: 'All (No Filter)', icon: 'layers', category: 'reset', isAi: false },
  // 1. Type (파일 형식)
  pdfOnly: { id: 'pdfOnly', label: 'PDF Only', icon: 'file-text', category: 'type', isAi: false },
  deliverable: { id: 'deliverable', label: 'PDF & Deliverables', icon: 'package-check', category: 'type', isAi: false },
  docsOnly: { id: 'docsOnly', label: 'Docs & Notes', icon: 'file-text', category: 'type', isAi: false },
  mediaOnly: { id: 'mediaOnly', label: 'Media (Img/Audio/Video)', icon: 'image', category: 'type', isAi: false },
  codeOnly: { id: 'codeOnly', label: 'Code & Config', icon: 'file-code-2', category: 'type', isAi: false },
  skillOnly: { id: 'skillOnly', label: 'Skills & Rules', icon: 'shield-check', category: 'type', isAi: false },
  baseOnly: { id: 'baseOnly', label: 'Base Only (.base)', icon: 'table-2', category: 'type', isAi: false },
  // 2. Time (기간 / 기한)
  today: { id: 'today', label: 'Today', icon: 'zap', category: 'time', isAi: false },
  recent3: { id: 'recent3', label: 'Recent 3d', icon: 'clock', category: 'time', isAi: false },
  recent7: { id: 'recent7', label: 'Recent 7d', icon: 'clock', category: 'time', isAi: false },
  recent14: { id: 'recent14', label: 'Recent 14d', icon: 'clock', category: 'time', isAi: false },
  recent30: { id: 'recent30', label: 'Recent 30d', icon: 'calendar', category: 'time', isAi: false },
  upcoming: { id: 'upcoming', label: 'Upcoming Due', icon: 'calendar-clock', category: 'time', isAi: false },
  // 3. Activity (열람 / 진행 상태)
  viewed: { id: 'viewed', label: 'Viewed', icon: 'eye', category: 'activity', isAi: false },
  unviewed: { id: 'unviewed', label: 'Unviewed (0)', icon: 'circle-dot', category: 'activity', isAi: false },
  lowView: { id: 'lowView', label: 'Low-View (≤1)', icon: 'compass', category: 'activity', isAi: false },
  active: { id: 'active', label: 'Hide Low-View (Active)', icon: 'filter', category: 'activity', isAi: false },
  openWork: { id: 'openWork', label: 'Open Work', icon: 'hammer', category: 'activity', isAi: false },
  // 4a. AI Automated Filters
  humanFocus: { id: 'humanFocus', label: 'Core Docs & Notes (AI Focus)', icon: 'sparkles', category: 'ai', isAi: true },
  noAiNoise: { id: 'noAiNoise', label: 'Hide AI & Visual Noise', icon: 'eye-off', category: 'ai', isAi: true },
  // 4b. Context / Domain Smart Filters
  hasTarget: { id: 'hasTarget', label: 'Has {target}', icon: 'target', category: 'context', isAi: false },
  corePlan: { id: 'corePlan', label: 'Core Plan', icon: 'star', category: 'context', isAi: false },
  examPrep: { id: 'examPrep', label: 'Exam Prep', icon: 'graduation-cap', category: 'context', isAi: false },
  dailyLog: { id: 'dailyLog', label: 'Daily Log', icon: 'book-open', category: 'context', isAi: false },
};

const FILTER_CATEGORIES = [
  {
    id: 'type',
    label: 'Type',
    icon: 'file-type',
    filters: ['pdfOnly', 'deliverable', 'docsOnly', 'mediaOnly', 'codeOnly', 'skillOnly', 'baseOnly'],
  },
  {
    id: 'time',
    label: 'Time',
    icon: 'clock',
    filters: ['today', 'recent3', 'recent7', 'recent14', 'recent30', 'upcoming'],
  },
  {
    id: 'activity',
    label: 'Activity',
    icon: 'eye',
    filters: ['viewed', 'unviewed', 'lowView', 'active', 'openWork'],
  },
  {
    id: 'smart',
    label: 'AI & Smart',
    icon: 'sparkles',
    aiFilters: ['humanFocus', 'noAiNoise'],
    contextFilters: ['hasTarget', 'corePlan', 'examPrep', 'dailyLog'],
  },
];

const FOLDER_POLICIES = [
  {
    id: 'workspace',
    label: '작업공간 · 과제·PDF 우선',
    match: /^200\.plan\/220\.tasks\/221\.workpaper(\/|$)/,
    defaultPreset: 'std',
    presets: [
      { id: 'std', label: '최근 작업', filters: ['recent14', 'humanFocus', 'openWork'] },
      { id: 'docs', label: '과제·PDF만', filters: ['deliverable', 'openWork'] },
      { id: 'all', label: '전체', filters: [] },
    ],
    filters: ['humanFocus', 'deliverable', 'noAiNoise', 'recent14', 'openWork', 'viewed'],
    defaultSortBy: 'priority',
    defaultSortDir: 'desc',
  },
  {
    id: 'routine-daily',
    label: '일간 루틴 · 최신순',
    match: /^200\.plan\/210\.routine\/211\.daily(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '오늘 추천', filters: ['today'] },
    ],
    filters: ['today', 'recent3', 'viewed', 'baseOnly'],
    defaultSortBy: 'mtime',
    defaultSortDir: 'desc',
  },
  {
    id: 'plan-hub',
    label: '플랜 허브 · 저조회 MD 숨김',
    match: /^200\.plan(\/|$)/,
    defaultPreset: 'std',
    presets: [
      { id: 'std', label: '표준 (저조회 숨김)', filters: ['active'] },
      { id: 'all', label: '전체', filters: [] },
    ],
    filters: ['active', 'corePlan', 'upcoming', 'viewed'],
    defaultSortBy: 'views',
    defaultSortDir: 'desc',
  },
  {
    id: 'inbox-gateway',
    label: '수집함 · 미열람/최신 우선',
    match: /^000\.inbox(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '미열람 신규', filters: ['unviewed'] },
    ],
    filters: ['unviewed', 'noAiNoise', 'recent7', 'viewed'],
    defaultSortBy: 'priority',
    defaultSortDir: 'desc',
  },
  {
    id: 'outbox-deliverables',
    label: '제출 정본 · 과제·PDF 우선',
    match: /^400\.resource\/480\.outbox(\/|$)/,
    defaultPreset: 'std',
    presets: [
      { id: 'std', label: '제출 산출물', filters: ['deliverable'] },
      { id: 'all', label: '전체', filters: [] },
    ],
    filters: ['deliverable', 'noAiNoise', 'recent14', 'viewed'],
    defaultSortBy: 'priority',
    defaultSortDir: 'desc',
  },
  {
    id: 'knowledge-ref',
    label: '지식 아카이브 · 조회순 / AI 탐구',
    match: /^100\.vault(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '자주 본 지식', filters: ['viewed'] },
      { id: 'ai-explore', label: 'AI 탐구 추천', mode: 'ai-discovery', filters: ['lowView'] },
    ],
    filters: ['viewed', 'lowView', 'active', 'hasTarget', 'recent30'],
    defaultSortBy: 'views',
    defaultSortDir: 'desc',
  },
  {
    id: 'daily-studio',
    label: '실천 로그 · 최신 피드백 우선',
    match: /^300\.areas\/320\.domains\/323\.practice(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '일일 로그', filters: ['dailyLog'] },
    ],
    filters: ['dailyLog', 'recent30', 'viewed'],
    defaultSortBy: 'mtime',
    defaultSortDir: 'desc',
  },
  {
    id: 'projects-force',
    label: '핵심 프로젝트 · 마일스톤 우선',
    match: /^300\.areas\/310\.projects(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '핵심 요약', filters: ['examPrep'] },
    ],
    filters: ['examPrep', 'humanFocus', 'deliverable', 'recent14', 'viewed'],
    defaultSortBy: 'priority',
    defaultSortDir: 'desc',
  },
  {
    id: 'spaces-active',
    label: '스페이스 · 최근 수정 우선',
    match: /^300\.areas(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '타겟 노트', filters: ['hasTarget'] },
    ],
    filters: ['hasTarget', 'recent14', 'active', 'viewed'],
    defaultSortBy: 'mtime',
    defaultSortDir: 'desc',
  },
  {
    id: 'resource-archive',
    label: '리소스 · 문서·자료 우선',
    match: /^400\.resource(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '문서·자료', filters: ['humanFocus'] },
    ],
    filters: ['humanFocus', 'deliverable', 'mediaOnly', 'recent30', 'viewed'],
    defaultSortBy: 'priority',
    defaultSortDir: 'desc',
  },
  {
    id: 'system-maint',
    label: '유지보수 · 최근 수정 우선',
    match: /^900\.maintenance(\/|$)/,
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '최근 수정', filters: ['recent7'] },
    ],
    filters: ['recent7', 'codeOnly', 'skillOnly', 'viewed'],
    defaultSortBy: 'mtime',
    defaultSortDir: 'desc',
  },
];

const COURSES = [
  {
    code: 'TRK·01',
    slug: 'core-research',
    tokens: ['core-research', 'research'],
    name: 'Core Research',
    icon: 'lightbulb',
    accent: '#fb7185',
    room: 'Lab A',
    nlm: '',
    desc: 'Literature review, hypotheses, and active research deliverables',
  },
  {
    code: 'TRK·02',
    slug: 'engineering-lab',
    tokens: ['engineering', 'eng-lab', 'systems'],
    name: 'Engineering Lab',
    icon: 'drafting-compass',
    accent: '#38bdf8',
    room: 'Lab B',
    nlm: '',
    desc: 'System architecture, prototypes, and technical implementation notes',
  },
  {
    code: 'TRK·03',
    slug: 'data-analytics',
    tokens: ['analytics', 'statistics', 'metrics'],
    name: 'Data & Analytics',
    icon: 'bar-chart-3',
    accent: '#34d399',
    room: 'Studio C',
    nlm: '',
    desc: 'Quantitative models, experiments, and reproducible analysis notebooks',
  },
  {
    code: 'TRK·04',
    slug: 'applied-math',
    tokens: ['math', 'algorithms', 'modeling'],
    name: 'Applied Math',
    icon: 'sigma',
    accent: '#818cf8',
    room: 'Room D',
    nlm: '',
    desc: 'Formal foundations, optimization theory, and worked proofs',
  },
  {
    code: 'TRK·05',
    slug: 'ai-systems',
    tokens: ['ai-systems', 'ml', 'llm'],
    name: 'AI & Knowledge Systems',
    icon: 'cpu',
    accent: '#c084fc',
    room: 'Lab E',
    nlm: '',
    desc: 'Local RAG pipelines, LLM-Wiki indexing, and agent workflows',
  },
  {
    code: 'TRK·06',
    slug: 'product-design',
    tokens: ['design', 'prototype', 'ux'],
    name: 'Product & Design',
    icon: 'box',
    accent: '#fbbf24',
    room: 'Studio F',
    nlm: '',
    desc: 'Interface prototypes, user studies, and portfolio artifacts',
  },
];

const FOLDER_THEMES = [
  { match: /^000\.inbox/, icon: 'inbox', accent: '#e5be6a', badge: 'INBOX & DIGEST HUB', glow1: 'rgba(229,190,106,0.22)', glow2: 'rgba(52,211,153,0.12)', art: '', desc: '외부 수집·초기 분류 게이트웨이 (Inbox & Triage Gateway)' },
  { match: /^100\.vault\/110\.science/, icon: 'flask-conical', accent: '#60a5fa', badge: 'SCIENCE ARCHIVE', glow1: 'rgba(96,165,250,0.20)', glow2: 'rgba(229,190,106,0.14)', art: '', desc: '자연과학 · 형식과학 · 응용과학 · 사회과학 체계적 학문 아카이브' },
  { match: /^100\.vault/, icon: 'layers', accent: '#a78bfa', badge: 'KNOWLEDGE VAULT', glow1: 'rgba(167,139,250,0.20)', glow2: 'rgba(229,190,106,0.14)', art: '', desc: 'PMEST + UDC 패싯 기반 영구 지식 아카이브 (Permanent Knowledge Base)' },
  { match: /^200\.plan\/210\.routine\/213\.health/, icon: 'heart-pulse', accent: '#34d399', badge: 'HEALTH & VITALITY', glow1: 'rgba(52,211,153,0.22)', glow2: 'rgba(251,191,36,0.15)', art: '', desc: '식단 · 영양 · 운동 · 수면위생 및 신체 밸런스 관리 허브' },
  { match: /^200\.plan\/210\.routine\/211\.daily/, icon: 'sun', accent: '#60a5fa', badge: 'DAILY ROUTINE', glow1: 'rgba(96,165,250,0.20)', glow2: 'rgba(229,190,106,0.14)', art: '', desc: '핵심 일간 루틴 · 데일리 실행 체크리스트 아카이브' },
  { match: /^200\.plan\/220\.tasks\/221\.workpaper/, icon: 'hammer', accent: '#fbbf24', badge: 'ACTIVE WORKPAPER STUDIO', glow1: 'rgba(251,191,36,0.22)', glow2: 'rgba(251,113,133,0.13)', art: '', desc: '진행 중 핵심 프로젝트 작업지 및 초안 스튜디오' },
  { match: /^200\.plan/, icon: 'calendar-clock', accent: '#e5be6a', badge: 'PLAN · ROUTINE · TIMELINE', glow1: 'rgba(229,190,106,0.20)', glow2: 'rgba(52,211,153,0.13)', art: '', desc: '루틴 · 가변 일정 · 주간 타임라인 관리 센터' },
  { match: /^300\.areas\/310\.projects/, icon: 'graduation-cap', accent: '#818cf8', badge: 'PROJECTS & STUDY COMMAND', glow1: 'rgba(129,140,248,0.22)', glow2: 'rgba(229,190,106,0.15)', art: '', desc: '핵심 프로젝트 · 학습 노트 · 마일스톤 관리 허브' },
  { match: /^300\.areas/, icon: 'compass', accent: '#e5be6a', badge: 'AREAS & SPACES PORTAL', glow1: 'rgba(229,190,106,0.20)', glow2: 'rgba(251,113,133,0.14)', art: '', desc: '지속 관심 영역(Areas) 및 창작·취미 스페이스(Spaces) 포털' },
  { match: /^400\.resource\/480\.outbox/, icon: 'package-check', accent: '#34d399', badge: 'VERIFIED DELIVERABLE OUTBOX', glow1: 'rgba(52,211,153,0.22)', glow2: 'rgba(229,190,106,0.15)', art: '', desc: '검증 완료 최종 산출물 정본 아카이브 (Verified Deliverables)' },
  { match: /^400\.resource/, icon: 'archive', accent: '#fbbf24', badge: 'RESOURCE & ARCHIVE HUB', glow1: 'rgba(251,191,36,0.20)', glow2: 'rgba(52,211,153,0.13)', art: '', desc: '원본 참고 자료 · 미디어 · 이미지 갤러리 · 최종 산출물 허브' },
  { match: /^900\.maintenance/, icon: 'cpu', accent: '#d8b56c', badge: 'ENGINE · SYSTEM · HARNESS', glow1: 'rgba(216,181,108,0.22)', glow2: 'rgba(251,146,60,0.14)', art: '', desc: '자동화 스크립트 · 프롬프트 스킬 · LLM-Wiki 엔진' },
];

function resolveFolderHeroArt(folderRel) {
  const norm = String(folderRel || '').replace(/\\/g, '/').replace(/^\/+|\/+$/g, '');
  if (!norm) return '';
  const hit = FOLDER_THEMES.find((t) => t.match.test(norm) && t.art);
  return hit ? hit.art : '';
}

const _dayStrCache = new Map();

function formatEpochToKstDate(epochMs) {
  if (!epochMs) return '';
  const kstMs = epochMs + KST_OFFSET_MS;
  const bucket = Math.floor(kstMs / DAY_MS);
  const hit = _dayStrCache.get(bucket);
  if (hit !== undefined) return hit;
  const d = new Date(bucket * DAY_MS);
  const y = d.getUTCFullYear();
  const m = String(d.getUTCMonth() + 1).padStart(2, '0');
  const day = String(d.getUTCDate()).padStart(2, '0');
  const out = `${y}-${m}-${day}`;
  if (_dayStrCache.size > 2048) _dayStrCache.clear();
  _dayStrCache.set(bucket, out);
  return out;
}

function kstNowParts(nowMs = Date.now()) {
  const kstMs = nowMs + KST_OFFSET_MS;
  const d = new Date(kstMs);
  const year = d.getUTCFullYear();
  const month = d.getUTCMonth();
  const date = d.getUTCDate();
  const day = d.getUTCDay();
  const hours = d.getUTCHours();
  const minutes = d.getUTCMinutes();
  const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(date).padStart(2, '0')}`;
  const isoMinute = `${dateStr}T${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}`;
  const todayUtcMs = Date.UTC(year, month, date);
  const academicWk = Math.max(1, Math.floor((todayUtcMs - SEMESTER_START_MS) / DAY_MS / 7) + 1);
  return { year, month, date, day, hours, minutes, dateStr, isoMinute, todayUtcMs, academicWk };
}

function parseKstIsoToMs(val) {
  if (!val) return 0;
  if (typeof val === 'number' && Number.isFinite(val)) return val;
  const s = String(val).trim();
  const m = s.match(/^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/);
  if (!m) return 0;
  const utc = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4] || 0), Number(m[5] || 0));
  return utc - KST_OFFSET_MS;
}

const VSH_DAEMON_TOUCH_WINDOW_MS = 120000;
const VSH_CANONICAL_BLOCKED_8DIGIT = new Set();

function buildVshValidatedKstMs(y, mo, d, hh = 12, mm = 0, ss = 0) {
  if (!Number.isInteger(y) || y < 2000 || y > 2039) return 0;
  if (!Number.isInteger(mo) || mo < 1 || mo > 12) return 0;
  if (!Number.isInteger(d) || d < 1 || d > 31) return 0;
  if (!Number.isInteger(hh) || hh < 0 || hh > 23) return 0;
  if (!Number.isInteger(mm) || mm < 0 || mm > 59) return 0;
  if (!Number.isInteger(ss) || ss < 0 || ss > 59) return 0;
  const dt = new Date(Date.UTC(y, mo - 1, d, hh, mm, ss));
  if (dt.getUTCFullYear() !== y || dt.getUTCMonth() !== mo - 1 || dt.getUTCDate() !== d) return 0;
  return dt.getTime() - KST_OFFSET_MS;
}

function extractVshCanonicalFileDateInfo(nameOrItem) {
  const raw = typeof nameOrItem === 'string'
    ? nameOrItem
    : String((nameOrItem && (nameOrItem.basename || nameOrItem.name || nameOrItem.displayTitle)) || '');
  if (!raw) return { ms: 0, dateStr: '', source: 'none' };

  // 1) Explicit PMEST time facet '=YYYY-MM-DD[tHHMM[SS]]'
  const rxEq = /(?:^|[^0-9A-Za-z])=(20[0-3]\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?:[tT_-]?(\d{2}):?(\d{2})(?::?(\d{2}))?)?(?=$|[^0-9])/g;
  let m;
  while ((m = rxEq.exec(raw)) !== null) {
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    let hh = 12, mm = 0, ss = 0;
    if (m[4] !== undefined && m[5] !== undefined) {
      const th = Number(m[4]), tm = Number(m[5]), ts = m[6] !== undefined ? Number(m[6]) : 0;
      if (th <= 23 && tm <= 59 && ts <= 59) { hh = th; mm = tm; ss = ts; }
    }
    const ms = buildVshValidatedKstMs(y, mo, d, hh, mm, ss);
    if (ms > 0) return { ms, dateStr: `${m[1]}-${m[2]}-${m[3]}`, source: 'filename' };
  }

  // 2) Boundary-delimited '20[23]Y-MM-DD[t/T/_/-HH[:]MM[:SS]]'
  const rxHyphen = /(?:^|[^0-9])(20[23]\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])(?:[tT_\-\s](\d{2}):?(\d{2})(?::?(\d{2}))?)?(?=$|[^0-9])/g;
  while ((m = rxHyphen.exec(raw)) !== null) {
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    let hh = 12, mm = 0, ss = 0;
    if (m[4] !== undefined && m[5] !== undefined) {
      const th = Number(m[4]), tm = Number(m[5]), ts = m[6] !== undefined ? Number(m[6]) : 0;
      if (th <= 23 && tm <= 59 && ts <= 59) { hh = th; mm = tm; ss = ts; }
    }
    const ms = buildVshValidatedKstMs(y, mo, d, hh, mm, ss);
    if (ms > 0) return { ms, dateStr: `${m[1]}-${m[2]}-${m[3]}`, source: 'filename' };
  }

  // 3) Compact 8-digit '20[23]YMMDD[_HHMMSS]' (strict month 01..12, day 01..31)
  const rxCompact = /(?:^|[^0-9])(20[23]\d)(\d{2})(\d{2})(?:[_-](\d{2})(\d{2})(\d{2}))?(?=$|[^0-9])/g;
  while ((m = rxCompact.exec(raw)) !== null) {
    const raw8 = m[1] + m[2] + m[3];
    if (VSH_CANONICAL_BLOCKED_8DIGIT.has(raw8)) continue;
    const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    if (mo < 1 || mo > 12 || d < 1 || d > 31) continue;
    let hh = 12, mm = 0, ss = 0;
    if (m[4] !== undefined && m[5] !== undefined && m[6] !== undefined) {
      const th = Number(m[4]), tm = Number(m[5]), ts = Number(m[6]);
      if (th <= 23 && tm <= 59 && ts <= 59) { hh = th; mm = tm; ss = ts; }
    }
    const ms = buildVshValidatedKstMs(y, mo, d, hh, mm, ss);
    if (ms > 0) return { ms, dateStr: `${m[1]}-${m[2]}-${m[3]}`, source: 'filename' };
  }

  // 4) Compact timestamp '2[4-9]MMDD_HHMMSS'
  const rxShortTs = /(?:^|[^0-9])(2[4-9])(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])_([01]\d|2[0-3])([0-5]\d)([0-5]\d)(?=$|[^0-9])/g;
  while ((m = rxShortTs.exec(raw)) !== null) {
    const y = 2000 + Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
    const hh = Number(m[4]), mm = Number(m[5]), ss = Number(m[6]);
    const ms = buildVshValidatedKstMs(y, mo, d, hh, mm, ss);
    if (ms > 0) return { ms, dateStr: `${y}-${m[2]}-${m[3]}`, source: 'filename' };
  }

  return { ms: 0, dateStr: '', source: 'none' };
}

function extractVshFmCalenderMs(fm) {
  if (!fm || typeof fm !== 'object') return 0;
  const raw = fm.calender != null ? fm.calender : fm.calendar;
  if (!raw) return 0;
  const s = String(raw).trim();
  const m = s.match(/^(20[0-3]\d)-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])/);
  if (!m) return 0;
  return buildVshValidatedKstMs(Number(m[1]), Number(m[2]), Number(m[3]), 12, 0, 0);
}

function extractVshCanonicalFileDateMs(nameOrItem) {
  if (nameOrItem && typeof nameOrItem === 'object' && typeof nameOrItem.explicitDateMs === 'number') {
    return nameOrItem.explicitDateMs;
  }
  return extractVshCanonicalFileDateInfo(nameOrItem).ms;
}

function vshBuildRecencyMeta(item) {
  const expMs = extractVshCanonicalFileDateMs(item);
  const calMs = item && typeof item.calenderMs === 'number'
    ? item.calenderMs
    : extractVshFmCalenderMs(item && item.fm);
  const mtime = Number((item && item.mtime) || 0);
  const wk = extractVshItemWeekInfo(item);
  return { expMs, calMs, mtime, wk };
}

function compareVshCanonicalRecency(a, b, metaMap = null) {
  const ma = (metaMap && metaMap.get(a)) || vshBuildRecencyMeta(a);
  const mb = (metaMap && metaMap.get(b)) || vshBuildRecencyMeta(b);

  // 1) Explicit filename dates take strict 1st priority over daemon stat.mtime
  if (ma.expMs > 0 && mb.expMs > 0) {
    if (ma.expMs !== mb.expMs) return ma.expMs - mb.expMs;
    if (Math.abs(ma.mtime - mb.mtime) >= VSH_DAEMON_TOUCH_WINDOW_MS) {
      return ma.mtime - mb.mtime;
    }
  } else {
    const effA = ma.expMs > 0 ? ma.expMs : ma.mtime;
    const effB = mb.expMs > 0 ? mb.expMs : mb.mtime;
    if (Math.abs(effA - effB) >= VSH_DAEMON_TOUCH_WINDOW_MS) {
      // If both files' raw mtimes fall inside the same daemon bulk-touch window (<120s), break via semantic/calender date
      if (ma.mtime > 0 && mb.mtime > 0 && Math.abs(ma.mtime - mb.mtime) < VSH_DAEMON_TOUCH_WINDOW_MS) {
        const semA = ma.expMs || ma.calMs;
        const semB = mb.expMs || mb.calMs;
        if (semA > 0 && semB > 0 && semA !== semB) return semA - semB;
      }
      return effA - effB;
    }
  }

  // 2) Within <120s daemon bulk-touch window: discard ms touch noise -> explicit/calender date -> week/hw/chapter -> 0 (natural tiebreak)
  if (ma.expMs !== mb.expMs) return ma.expMs - mb.expMs;
  if (ma.calMs !== mb.calMs) return ma.calMs - mb.calMs;
  if (ma.wk.week !== mb.wk.week) return ma.wk.week - mb.wk.week;
  if (ma.wk.sub !== mb.wk.sub) return ma.wk.sub - mb.wk.sub;
  if (ma.wk.hw !== mb.wk.hw) return ma.wk.hw - mb.wk.hw;
  if (ma.wk.chapter !== mb.wk.chapter) return ma.wk.chapter - mb.wk.chapter;
  return 0;
}

function vshNaturalTitleCompare(a, b) {
  const aStr = String((a && (a.basename || a.displayTitle || a.name)) || '');
  const bStr = String((b && (b.basename || b.displayTitle || b.name)) || '');
  return aStr.localeCompare(bStr, 'ko', { numeric: true, sensitivity: 'base' });
}

function compareVshCourseWeekInternal(a, b, metaMap = null) {
  const ma = (metaMap && metaMap.get(a)) || vshBuildRecencyMeta(a);
  const mb = (metaMap && metaMap.get(b)) || vshBuildRecencyMeta(b);
  if (mb.wk.week !== ma.wk.week) return mb.wk.week - ma.wk.week;
  if (mb.wk.sub !== ma.wk.sub) return mb.wk.sub - ma.wk.sub;
  if (mb.wk.weekMin !== ma.wk.weekMin) return mb.wk.weekMin - ma.wk.weekMin;
  if (mb.wk.chapter !== ma.wk.chapter) return mb.wk.chapter - ma.wk.chapter;
  if (mb.wk.hw !== ma.wk.hw) return mb.wk.hw - ma.wk.hw;
  if (ma.wk.pairKey === mb.wk.pairKey && ma.wk.isMerged !== mb.wk.isMerged) {
    return (ma.wk.isMerged ? 1 : 0) - (mb.wk.isMerged ? 1 : 0);
  }
  const recCmp = compareVshCanonicalRecency(b, a, metaMap);
  if (recCmp !== 0) return recCmp;
  return vshNaturalTitleCompare(a, b);
}

function compareVshTimePeriodInternal(a, b, metaMap = null) {
  const recCmp = compareVshCanonicalRecency(b, a, metaMap);
  if (recCmp !== 0) return recCmp;
  return vshNaturalTitleCompare(a, b);
}

function formatFileSize(bytes) {
  const n = Number(bytes || 0);
  if (!n || n < 0) return '0 B';
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

function shortenPmestTitle(rawTitle) {
  const raw = String(rawTitle || '');
  if (!raw.startsWith(',') || raw.startsWith(',.')) return raw;
  let body = raw;
  const dotIdx = body.lastIndexOf('.');
  if (dotIdx > 1) {
    const cand = body.slice(dotIdx + 1).toLowerCase();
    const before = body.slice(0, dotIdx);
    if (PMEST_KNOWN_ROLES.has(cand) && /[,{;~!@=]/.test(before)) {
      body = before;
    }
  }
  const firstIdx = body.search(/[{;~!@=]/);
  if (firstIdx === -1) return raw;
  const tail = body.slice(firstIdx);
  const parts = [];
  let i = 0;
  while (i < tail.length) {
    const ch = tail[i];
    if (ch === '{') {
      const close = tail.indexOf('}', i + 1);
      if (close !== -1) {
        const v = tail.slice(i + 1, close).trim();
        if (v) parts.push(`{${v}}`);
        i = close + 1;
        continue;
      }
      break;
    }
    if (ch === '~' || ch === ';' || ch === '!' || ch === '=' || ch === '@') {
      const sym = ch;
      while (i < tail.length && tail[i] === sym) i += 1;
      const start = i;
      while (i < tail.length && !'{;~!@='.includes(tail[i])) i += 1;
      const v = tail.slice(start, i).trim();
      if (v && sym !== '@') parts.push(`${sym}${v}`);
      continue;
    }
    i += 1;
  }
  return parts.length ? parts.join(' ') : raw;
}

/* ============================================================================
   UNIFIED PMEST v2 + PDF/ASSET SHORTENING & 2026-2 UNIVERSITY TIMETABLE ENGINE
   (1:1 Parity with file-tree-alternative)
   ============================================================================ */
const VSH_ASSET_EXT_PREFIX_RE = /^,\.(?:pdf|pptx?|docx?|hwpx?|xlsx?|ipynb|img|png|jpe?g|webp|m4a|mp3|wav|mp4|py|mjs|js|ts|bat|vbs|ps1|yaml|yml|json|csv|txt|md|html|css|xml|stl|step|dwg|zip|base|map|ui|ruskill|taskill|cskill|txskill|corskill|wfskill|baking|memory)\.(?:(?:merged|raw|result|part)\.)?/i;
const VSH_ASSET_PROTECTED_BASENAMES = new Set(['agents', 'claude', 'gemini', 'grok', 'codex', 'readme', 'home', 'today', 'projects', 'university', 'spaces', 'knowledge']);
const VSH_ASSET_STRUCTURAL_PREFIXES = [',.map.', ',.base.', ',.ui.', ',.raw.list.', ',.raw.folders-overview'];
const VSH_ASSET_KNOWN_COURSES = [
  'core-research', 'engineering-lab', 'data-analytics', 'applied-math', 'ai-systems', 'product-design',
];
const VSH_DATE8_RE = /^20\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])$/;
const VSH_DATE_DASH_RE = /^20\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01])$/;
const VSH_DATE6_RE = /^2\d(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])$/;
const VSH_AUTHOR_TOKEN_RE = /^(?:20\d{6}|[A-Za-z]반\d+조|\d+팀|team[_\-]?\d+)$/i;
const VSH_STAGE_WEEK_RE = /^w(\d{1,2})(?:-(\d{1,2}))?$/i;
const VSH_STAGE_WEEK_ALT_RE = /^(?:week(\d{1,2})|(\d{1,2})(?:[~-](\d{1,2}))?주차)$/i;
const VSH_STAGE_HW_RE = /^hw\d{1,2}(?:-\d+)?$/i;
const VSH_STAGE_CH_RE = /^ch\d+(?:-\d+)?$/i;
const VSH_STAGE_MILESTONES = new Set(['기말프로젝트', '기말과제', '중간고사', '기말고사', 'term-project', 'midterm', 'final']);

const VSH_DOW_KR = ['일', '월', '화', '수', '목', '금', '토'];
const VSH_UNI_COURSES = [
  {
    id: 'core-research',
    name: 'Core Research',
    short: 'RES',
    color: '#fb7185',
    slots: [{ day: 1, hour: 10 }, { day: 3, hour: 10 }],
    patterns: [/(?:^|[\/._\s,-;~{}=@])core[-_]?research(?=$|[\/._\s,-;~{}=@])/i],
  },
  {
    id: 'engineering-lab',
    name: 'Engineering Lab',
    short: 'ENG',
    color: '#38bdf8',
    slots: [{ day: 2, hour: 10 }, { day: 4, hour: 10 }],
    patterns: [/(?:^|[\/._\s,-;~{}=@])engineering[-_]?lab(?=$|[\/._\s,-;~{}=@])/i],
  },
  {
    id: 'data-analytics',
    name: 'Data & Analytics',
    short: 'DATA',
    color: '#34d399',
    slots: [{ day: 2, hour: 14 }, { day: 4, hour: 14 }],
    patterns: [/(?:^|[\/._\s,-;~{}=@])data[-_]?analytics(?=$|[\/._\s,-;~{}=@])/i],
  },
  {
    id: 'applied-math',
    name: 'Applied Math',
    short: 'MATH',
    color: '#818cf8',
    slots: [{ day: 1, hour: 14 }, { day: 3, hour: 14 }],
    patterns: [/(?:^|[\/._\s,-;~{}=@])applied[-_]?math(?=$|[\/._\s,-;~{}=@])/i],
  },
  {
    id: 'ai-systems',
    name: 'AI & Knowledge Systems',
    short: 'AI',
    color: '#c084fc',
    slots: [{ day: 5, hour: 10 }],
    patterns: [/(?:^|[\/._\s,-;~{}=@])ai[-_]?systems(?=$|[\/._\s,-;~{}=@])/i],
  },
  {
    id: 'product-design',
    name: 'Product & Design',
    short: 'DES',
    color: '#fbbf24',
    slots: [{ day: 5, hour: 14 }],
    patterns: [/(?:^|[\/._\s,-;~{}=@])product[-_]?design(?=$|[\/._\s,-;~{}=@])/i],
  },
];
const VSH_UNI_COURSE_MAP = new Map(VSH_UNI_COURSES.map((c) => [c.id, c]));

/* ============================================================================
   WEATHERNEXT 3 FREE WEATHER ENGINE (GOOGLE DEEPMIND ENSEMBLE + OPEN-METEO)
   Zero Unicode emojis · CORS-safe obsidian.requestUrl · 0ms SWR Disk Cache
   ============================================================================ */
const VSH_WEATHER_KR_CITIES = [
  { id: 'global-seoul', name: 'Seoul', region: 'Seoul', country: 'South Korea', countryCode: 'KR', lat: 37.5665, lon: 126.9780, tz: 'Asia/Seoul', group: 'primary' },
  { id: 'global-tokyo', name: 'Tokyo', region: 'Tokyo', country: 'Japan', countryCode: 'JP', lat: 35.6762, lon: 139.6503, tz: 'Asia/Tokyo', group: 'primary' },
  { id: 'global-newyork', name: 'New York', region: 'New York', country: 'United States', countryCode: 'US', lat: 40.7128, lon: -74.0060, tz: 'America/New_York', group: 'primary' },
  { id: 'global-london', name: 'London', region: 'England', country: 'United Kingdom', countryCode: 'GB', lat: 51.5072, lon: -0.1276, tz: 'Europe/London', group: 'primary' },
];

const VSH_WEATHER_WORLD_CITIES = [
  { id: 'world-paris', name: 'Paris', region: 'Ile-de-France', country: 'France', countryCode: 'FR', lat: 48.8566, lon: 2.3522, tz: 'Europe/Paris', group: 'world' },
  { id: 'world-sydney', name: 'Sydney', region: 'New South Wales', country: 'Australia', countryCode: 'AU', lat: -33.8688, lon: 151.2093, tz: 'Australia/Sydney', group: 'world' },
  { id: 'world-singapore', name: 'Singapore', region: 'Singapore', country: 'Singapore', countryCode: 'SG', lat: 1.3521, lon: 103.8198, tz: 'Asia/Singapore', group: 'world' },
  { id: 'world-berlin', name: 'Berlin', region: 'Berlin', country: 'Germany', countryCode: 'DE', lat: 52.5200, lon: 13.4050, tz: 'Europe/Berlin', group: 'world' },
  { id: 'world-sf', name: 'San Francisco', region: 'California', country: 'United States', countryCode: 'US', lat: 37.7749, lon: -122.4194, tz: 'America/Los_Angeles', group: 'world' },
  { id: 'world-taipei', name: 'Taipei', region: 'Taipei', country: 'Taiwan', countryCode: 'TW', lat: 25.0330, lon: 121.5654, tz: 'Asia/Taipei', group: 'world' },
];
const VSH_AQI_GRADE_META = {
  good: { grade: 'good', label: '좋음', rank: 0 },
  moderate: { grade: 'moderate', label: '보통', rank: 1 },
  bad: { grade: 'bad', label: '나쁨', rank: 2 },
  'very-bad': { grade: 'very-bad', label: '매우나쁨', rank: 3 },
};

function buildWeatherNextUrls(lat, lon) {
  const la = Number.isFinite(Number(lat)) ? Number(lat) : 0;
  const lo = Number.isFinite(Number(lon)) ? Number(lon) : 0;
  const hourlyFields = 'temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,snowfall,weather_code,cloud_cover,wind_speed_10m';
  return [
    {
      tag: 'WN3',
      label: 'Google DeepMind WeatherNext 3 Ensemble Mean',
      url: `https://ensemble-api.open-meteo.com/v1/ensemble?latitude=${la}&longitude=${lo}&hourly=${hourlyFields}&models=google_weathernext3_ensemble_mean&timezone=auto&forecast_days=5`,
    },
    {
      tag: 'WN2',
      label: 'Google DeepMind WeatherNext 2 Ensemble Mean',
      url: `https://ensemble-api.open-meteo.com/v1/ensemble?latitude=${la}&longitude=${lo}&hourly=${hourlyFields}&models=google_weathernext2_ensemble_mean&timezone=auto&forecast_days=5`,
    },
    {
      tag: 'OM',
      label: 'Open-Meteo Global Forecast (Fallback)',
      url: `https://api.open-meteo.com/v1/forecast?latitude=${la}&longitude=${lo}&hourly=${hourlyFields}&timezone=auto&forecast_days=5`,
    },
  ];
}

function buildAirQualityUrl(lat, lon) {
  const la = Number.isFinite(Number(lat)) ? Number(lat) : 0;
  const lo = Number.isFinite(Number(lon)) ? Number(lon) : 0;
  return `https://air-quality-api.open-meteo.com/v1/air-quality?latitude=${la}&longitude=${lo}&current=pm10,pm2_5,european_aqi&timezone=auto`;
}

function buildGeocodingSearchUrl(query) {
  return `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(String(query || '').trim())}&count=6&language=ko&format=json`;
}

function mapWmoWeatherCode(code, isNight = false) {
  const c = Number(code);
  if (!Number.isFinite(c)) return { label: '흐림', icon: 'cloud' };
  if (c === 0) return { label: '맑음', icon: isNight ? 'moon' : 'sun' };
  if (c === 1) return { label: '대체로 맑음', icon: isNight ? 'cloud-moon' : 'cloud-sun' };
  if (c === 2) return { label: '구름 조금', icon: isNight ? 'cloud-moon' : 'cloud-sun' };
  if (c === 3) return { label: '흐림', icon: 'cloud' };
  if (c === 45) return { label: '안개', icon: 'cloud-fog' };
  if (c === 48) return { label: '서리 안개', icon: 'cloud-fog' };
  if (c === 51 || c === 53 || c === 55) return { label: '이슬비', icon: 'cloud-drizzle' };
  if (c === 56 || c === 57) return { label: '어는 이슬비', icon: 'cloud-drizzle' };
  if (c === 61 || c === 63) return { label: '비', icon: 'cloud-rain' };
  if (c === 65) return { label: '강한 비', icon: 'cloud-rain' };
  if (c === 66 || c === 67) return { label: '어는 비', icon: 'cloud-rain' };
  if (c === 71 || c === 73) return { label: '눈', icon: 'cloud-snow' };
  if (c === 75) return { label: '폭설', icon: 'snowflake' };
  if (c === 77) return { label: '싸락눈', icon: 'snowflake' };
  if (c === 80 || c === 81) return { label: '소나기', icon: 'cloud-rain' };
  if (c === 82) return { label: '강한 소나기', icon: 'cloud-rain' };
  if (c === 85 || c === 86) return { label: '눈보라', icon: 'cloud-snow' };
  if (c === 95) return { label: '뇌우', icon: 'cloud-lightning' };
  if (c === 96 || c === 99) return { label: '우박 뇌우', icon: 'cloud-lightning' };
  return { label: '흐림', icon: 'cloud' };
}

function inferWmoCodeFallback(wmoCode, cloud, precip, snowfall) {
  if (wmoCode !== null && wmoCode !== undefined && Number.isFinite(Number(wmoCode))) {
    return Number(wmoCode);
  }
  const snow = Number.isFinite(Number(snowfall)) ? Number(snowfall) : 0;
  const rain = Number.isFinite(Number(precip)) ? Number(precip) : 0;
  const cld = Number.isFinite(Number(cloud)) ? Number(cloud) : 0;
  if (snow > 0.1) return 71;
  if (rain >= 2.5) return 63;
  if (rain > 0.1) return 61;
  if (cld >= 80) return 3;
  if (cld >= 40) return 2;
  if (cld >= 15) return 1;
  return 0;
}

function gradeKoreanAirQuality(pm25, pm10) {
  const has25 = pm25 !== null && pm25 !== undefined && Number.isFinite(Number(pm25));
  const has10 = pm10 !== null && pm10 !== undefined && Number.isFinite(Number(pm10));
  if (!has25 && !has10) return null;

  const raw25 = has25 ? Number(pm25) : null;
  const raw10 = has10 ? Number(pm10) : null;

  const grade25 = (v) => {
    if (v === null) return null;
    if (v <= 15) return 'good';
    if (v <= 35) return 'moderate';
    if (v <= 75) return 'bad';
    return 'very-bad';
  };
  const grade10 = (v) => {
    if (v === null) return null;
    if (v <= 30) return 'good';
    if (v <= 80) return 'moderate';
    if (v <= 150) return 'bad';
    return 'very-bad';
  };

  const pm25Grade = grade25(raw25);
  const pm10Grade = grade10(raw10);
  let worstGrade = pm25Grade || pm10Grade || 'good';
  if (pm25Grade && pm10Grade) {
    worstGrade = VSH_AQI_GRADE_META[pm25Grade].rank >= VSH_AQI_GRADE_META[pm10Grade].rank ? pm25Grade : pm10Grade;
  }

  return {
    pm25: raw25 !== null ? Math.round(raw25) : null,
    pm10: raw10 !== null ? Math.round(raw10) : null,
    pm25Grade,
    pm25Label: pm25Grade ? VSH_AQI_GRADE_META[pm25Grade].label : '',
    pm10Grade,
    pm10Label: pm10Grade ? VSH_AQI_GRADE_META[pm10Grade].label : '',
    worstGrade,
    worstLabel: VSH_AQI_GRADE_META[worstGrade].label,
  };
}

function parseWeatherNextPayload(forecastJson, airJson, modelMeta, nowMs = Date.now()) {
  if (!forecastJson || typeof forecastJson !== 'object' || forecastJson.error) return null;
  const hourly = forecastJson.hourly;
  if (!hourly || typeof hourly !== 'object' || !Array.isArray(hourly.time) || !hourly.time.length) return null;

  const pickHourlyArr = (baseKey) => {
    if (Array.isArray(hourly[baseKey])) return hourly[baseKey];
    const prefix = baseKey + '_';
    for (const k of Object.keys(hourly)) {
      if (k.startsWith(prefix) && Array.isArray(hourly[k])) return hourly[k];
    }
    return [];
  };
  const isFin = (v) => v !== null && v !== undefined && Number.isFinite(Number(v));
  const parseLocalIsoMs = (iso) => {
    if (typeof iso !== 'string' || iso.length < 16) return NaN;
    return Date.parse(iso.length === 16 ? `${iso}:00Z` : `${iso}Z`);
  };

  const times = hourly.time;
  const temps = pickHourlyArr('temperature_2m');
  const appTemps = pickHourlyArr('apparent_temperature');
  const hums = pickHourlyArr('relative_humidity_2m');
  const precips = pickHourlyArr('precipitation');
  const snows = pickHourlyArr('snowfall');
  const wmos = pickHourlyArr('weather_code');
  const clouds = pickHourlyArr('cloud_cover');
  const winds = pickHourlyArr('wind_speed_10m');

  const validIndices = [];
  const validMsMap = new Map();
  for (let i = 0; i < times.length; i++) {
    if (!isFin(temps[i])) continue;
    const tms = parseLocalIsoMs(times[i]);
    if (!Number.isFinite(tms)) continue;
    validIndices.push(i);
    validMsMap.set(i, tms);
  }
  if (!validIndices.length) return null;

  const utcOffsetSec = Number.isFinite(Number(forecastJson.utc_offset_seconds))
    ? Number(forecastJson.utc_offset_seconds)
    : 0;
  const tz = String(forecastJson.timezone || '');
  const localNow = new Date(nowMs + utcOffsetSec * 1000);
  const targetHourIso = localNow.toISOString().slice(0, 13) + ':00';
  const localTodayIso = localNow.toISOString().slice(0, 10);
  const localHm = localNow.toISOString().slice(11, 16);
  const localNowHour = localNow.getUTCHours();
  const targetMs = parseLocalIsoMs(targetHourIso);

  let curIdx = validIndices[0];
  let bestDiff = Infinity;
  for (const i of validIndices) {
    const tms = validMsMap.get(i);
    const diff = Math.abs(tms - targetMs);
    if (diff < bestDiff || (diff === bestDiff && tms <= targetMs)) {
      bestDiff = diff;
      curIdx = i;
    }
  }

  // Group hourly slots into daily5 buckets
  const dayBuckets = new Map();
  for (const i of validIndices) {
    const iso = String(times[i]);
    const dStr = iso.slice(0, 10);
    if (dStr < localTodayIso) continue;
    let b = dayBuckets.get(dStr);
    if (!b) {
      b = { date: dStr, temps: [], precipSum: 0, dayWmos: [], allWmos: [] };
      dayBuckets.set(dStr, b);
    }
    const tVal = Number(temps[i]);
    const pVal = isFin(precips[i]) ? Number(precips[i]) : 0;
    const sVal = isFin(snows[i]) ? Number(snows[i]) : 0;
    const cVal = isFin(clouds[i]) ? Number(clouds[i]) : null;
    const wVal = inferWmoCodeFallback(wmos[i], cVal, pVal, sVal);
    const hr = Number(iso.slice(11, 13));
    b.temps.push(tVal);
    b.precipSum += Math.max(0, pVal);
    b.allWmos.push({ hr, code: wVal });
    if (hr >= 8 && hr <= 19) b.dayWmos.push({ hr, code: wVal });
  }

  const wmoSeverity = (code) => {
    if (code >= 95) return 6;
    if (code >= 71 && code <= 86 && code !== 80 && code !== 81 && code !== 82) return 5;
    if (code >= 61 && code <= 82) return 4;
    if (code >= 51 && code <= 57) return 3;
    if (code === 45 || code === 48) return 2;
    if (code === 3) return 1;
    return 0;
  };
  const pickRepWmo = (list) => {
    if (!list.length) return 0;
    let best = list[Math.floor(list.length / 2)].code;
    let bestSev = wmoSeverity(best);
    for (const it of list) {
      const sv = wmoSeverity(it.code);
      if (sv > bestSev || (sv === bestSev && it.code > best)) {
        bestSev = sv;
        best = it.code;
      }
    }
    return best;
  };

  const todayEpoch = Date.parse(`${localTodayIso}T00:00:00Z`);
  const daily5 = [];
  for (const [, b] of Array.from(dayBuckets.entries()).sort((a, c) => a[0].localeCompare(c[0])).slice(0, 5)) {
    const dayEpoch = Date.parse(`${b.date}T00:00:00Z`);
    const dayDiff = Math.round((dayEpoch - todayEpoch) / DAY_MS);
    const dayLabel = dayDiff === 0
      ? '오늘'
      : dayDiff === 1
      ? '내일'
      : VSH_DOW_KR[new Date(Date.parse(`${b.date}T12:00:00Z`)).getUTCDay()];
    const repWmo = pickRepWmo(b.dayWmos.length ? b.dayWmos : b.allWmos);
    const wm = mapWmoWeatherCode(repWmo, false);
    daily5.push({
      date: b.date,
      dayLabel,
      min: Math.round(Math.min(...b.temps)),
      max: Math.round(Math.max(...b.temps)),
      precipSum: Math.round(b.precipSum * 10) / 10,
      wmoCode: repWmo,
      icon: wm.icon,
      label: wm.label,
    });
  }

  // Current telemetry
  const curTempRaw = Number(temps[curIdx]);
  const curAppRaw = isFin(appTemps[curIdx]) ? Number(appTemps[curIdx]) : curTempRaw;
  const curHumRaw = isFin(hums[curIdx]) ? Number(hums[curIdx]) : null;
  const curWindKmhRaw = isFin(winds[curIdx]) ? Number(winds[curIdx]) : null;
  const curPrecipRaw = isFin(precips[curIdx]) ? Number(precips[curIdx]) : 0;
  const curSnowRaw = isFin(snows[curIdx]) ? Number(snows[curIdx]) : 0;
  const curCloudRaw = isFin(clouds[curIdx]) ? Number(clouds[curIdx]) : null;
  const curWmo = inferWmoCodeFallback(wmos[curIdx], curCloudRaw, curPrecipRaw, curSnowRaw);
  const curIsNight = localNowHour < 6 || localNowHour >= 19;
  const curWm = mapWmoWeatherCode(curWmo, curIsNight);
  const todayBucket = daily5.find((d) => d.date === localTodayIso) || daily5[0] || null;

  const current = {
    temp: Math.round(curTempRaw * 10) / 10,
    apparent: Math.round(curAppRaw),
    humidity: curHumRaw !== null ? Math.round(curHumRaw) : null,
    windKmh: curWindKmhRaw !== null ? Math.round(curWindKmhRaw * 10) / 10 : null,
    windMs: curWindKmhRaw !== null ? Math.round((curWindKmhRaw / 3.6) * 10) / 10 : null,
    precip: Math.round(Math.max(0, curPrecipRaw) * 10) / 10,
    snowfall: Math.round(Math.max(0, curSnowRaw) * 10) / 10,
    cloud: curCloudRaw !== null ? Math.round(curCloudRaw) : null,
    wmoCode: curWmo,
    isNight: curIsNight,
    label: curWm.label,
    icon: curWm.icon,
    localHm,
    todayMin: todayBucket ? todayBucket.min : Math.round(curTempRaw),
    todayMax: todayBucket ? todayBucket.max : Math.round(curTempRaw),
  };

  // Next 6 slots at +3h steps (or next 6 valid ensemble slots if native cadence > 1.5h)
  const stepDiffs = [];
  for (let k = 1; k < Math.min(validIndices.length, 12); k++) {
    const d = validMsMap.get(validIndices[k]) - validMsMap.get(validIndices[k - 1]);
    if (d > 0) stepDiffs.push(d);
  }
  stepDiffs.sort((a, b) => a - b);
  const medianStepMs = stepDiffs.length ? stepDiffs[Math.floor(stepDiffs.length / 2)] : 3600000;
  const curTimeMs = validMsMap.get(curIdx);
  const futureValid = validIndices.filter((i) => i > curIdx);
  const chosenHourlyIndices = [];
  const usedIdx = new Set();

  if (medianStepMs <= 1.5 * 3600000) {
    for (let step = 1; step <= 6; step++) {
      const wantMs = curTimeMs + step * 3 * 3600000;
      let pick = -1;
      let pickDiff = Infinity;
      for (const i of futureValid) {
        if (usedIdx.has(i)) continue;
        const diff = Math.abs(validMsMap.get(i) - wantMs);
        if (diff <= 2 * 3600000 && diff < pickDiff) {
          pickDiff = diff;
          pick = i;
        }
      }
      if (pick >= 0) {
        usedIdx.add(pick);
        chosenHourlyIndices.push(pick);
      }
    }
  } else {
    for (const i of futureValid.slice(0, 6)) {
      chosenHourlyIndices.push(i);
    }
  }

  const hourly6 = chosenHourlyIndices.map((i) => {
    const iso = String(times[i]);
    const hr = Number(iso.slice(11, 13));
    const pVal = isFin(precips[i]) ? Number(precips[i]) : 0;
    const sVal = isFin(snows[i]) ? Number(snows[i]) : 0;
    const cVal = isFin(clouds[i]) ? Number(clouds[i]) : null;
    const wVal = inferWmoCodeFallback(wmos[i], cVal, pVal, sVal);
    const isNt = hr < 6 || hr >= 19;
    const wm = mapWmoWeatherCode(wVal, isNt);
    return {
      time: iso,
      hourLabel: `${String(hr).padStart(2, '0')}시`,
      temp: Math.round(Number(temps[i])),
      precip: Math.round(Math.max(0, pVal) * 10) / 10,
      wmoCode: wVal,
      isNight: isNt,
      icon: wm.icon,
      label: wm.label,
    };
  });

  const airQuality = airJson && airJson.current
    ? gradeKoreanAirQuality(airJson.current.pm2_5, airJson.current.pm10)
    : null;

  return {
    fetchedAt: nowMs,
    modelTag: (modelMeta && modelMeta.tag) || 'WN3',
    modelLabel: (modelMeta && modelMeta.label) || 'Google DeepMind WeatherNext 3 Ensemble Mean',
    utcOffsetSec,
    tz,
    current,
    hourly6,
    daily5,
    airQuality,
  };
}

function normalizeGeocodingResults(geoJson) {
  const results = geoJson && Array.isArray(geoJson.results) ? geoJson.results : [];
  const seen = new Set();
  const out = [];
  for (const r of results) {
    if (!r || !Number.isFinite(Number(r.latitude)) || !Number.isFinite(Number(r.longitude))) continue;
    const id = 'geo-' + String(r.id != null ? r.id : `${Number(r.latitude).toFixed(3)}_${Number(r.longitude).toFixed(3)}`);
    if (seen.has(id)) continue;
    seen.add(id);
    const name = String(r.name || '').trim();
    if (!name) continue;
    const region = String(r.admin1 || r.admin2 || '').trim();
    const country = String(r.country || '').trim();
    const countryCode = String(r.country_code || '').trim().toUpperCase();
    out.push({
      id,
      name,
      region,
      country,
      countryCode,
      lat: Number(r.latitude),
      lon: Number(r.longitude),
      tz: String(r.timezone || 'auto'),
      group: 'custom',
    });
  }
  return out;
}

function pruneVshWeatherCache(cacheObj, maxEntries = 14) {
  if (!cacheObj || typeof cacheObj !== 'object') return {};
  const entries = Object.entries(cacheObj).filter(([, v]) => v && typeof v === 'object' && Number.isFinite(Number(v.fetchedAt)));
  if (entries.length <= maxEntries) {
    const clean = {};
    for (const [k, v] of entries) clean[k] = v;
    return clean;
  }
  entries.sort((a, b) => Number(b[1].fetchedAt || 0) - Number(a[1].fetchedAt || 0));
  const kept = {};
  for (const [k, v] of entries.slice(0, maxEntries)) {
    kept[k] = v;
  }
  return kept;
}

async function vshFetchJson(url, timeoutMs = 9000) {
  let tid = null;
  try {
    if (obsidian && typeof obsidian.requestUrl === 'function') {
      const res = await Promise.race([
        obsidian.requestUrl({ url, method: 'GET', throw: false }),
        new Promise((_, reject) => {
          tid = window.setTimeout(() => reject(new Error('timeout')), timeoutMs);
        }),
      ]);
      if (!res || res.status < 200 || res.status >= 300) return null;
      if (res.json && typeof res.json === 'object') return res.json;
      if (typeof res.text === 'string' && res.text.trim()) {
        return JSON.parse(res.text);
      }
      return null;
    }
    if (typeof fetch === 'function') {
      const ctrl = typeof AbortController === 'function' ? new AbortController() : null;
      if (ctrl) tid = window.setTimeout(() => ctrl.abort(), timeoutMs);
      const res = await fetch(url, ctrl ? { signal: ctrl.signal } : undefined);
      if (!res || !res.ok) return null;
      return await res.json();
    }
  } catch (_e) {
    return null;
  } finally {
    if (tid) window.clearTimeout(tid);
  }
  return null;
}

function formatVshTaskRailMeta(task) {
  const rawTitle = String((task && task.title) || '').trim();
  const rawLoc = String((task && task.location) || '').trim();
  const rawPath = String((task && task.path) || '').toLowerCase();
  const rawSubject = String((task && task.subject) || '').trim();

  let matchedCourse = VSH_UNI_COURSES.find((c) => c.name === rawSubject) || null;
  if (!matchedCourse) {
    matchedCourse = VSH_UNI_COURSES.find((c) => c.patterns.some((re) => re.test(rawPath) || re.test(rawTitle))) || null;
  }
  const courseShort = matchedCourse ? matchedCourse.short : (rawSubject || '일정');
  const courseColor = matchedCourse ? matchedCourse.color : '';
  const courseName = matchedCourse ? matchedCourse.name : rawSubject;

  const titleLoc = `${rawTitle} ${rawLoc}`;
  const combined = `${titleLoc} ${rawPath}`;
  const hasExamKw = /기말고사|중간고사|쪽지시험|퀴즈|이론시험|final[-_\s]?exam|midterm|\bexam\b/i.test(combined);
  const isNotRealExam = /자체\s*목표|리허설|팀\s*프로젝트|팀프로젝트|팀플|과제/i.test(titleLoc);

  let kind = '마감';
  let kindCls = 'is-task';
  if (hasExamKw && !isNotRealExam) {
    kind = '시험';
    kindCls = 'is-exam';
  } else if (/발표|리허설|\bPT\b|데모|시연/i.test(`${rawTitle} ${rawPath}`)) {
    kind = '발표';
    kindCls = 'is-present';
  } else if (/자체\s*목표|목표/i.test(titleLoc)) {
    kind = '목표';
    kindCls = 'is-goal';
  } else if (/팀플|대면|미팅/i.test(titleLoc)) {
    kind = '팀플';
    kindCls = 'is-team';
  }

  let cleaned = rawTitle.replace(/^(?:\s*\[[^\]]{1,28}\]\s*)+/, '').trim();
  const coursePrefixes = [
    rawSubject,
    courseName,
    ...VSH_UNI_COURSES.map((c) => c.name),
  ].filter(Boolean);
  for (const pref of coursePrefixes) {
    const esc = pref.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const rx = new RegExp(`^${esc}(?:[\\s:·\\-–—]+|$)`, 'i');
    if (rx.test(cleaned)) {
      const candidate = cleaned.replace(rx, '').trim();
      if (candidate) {
        cleaned = candidate;
        break;
      }
    }
  }
  const cleanTitle = cleaned.replace(/\s+/g, ' ').trim() || rawTitle;

  return {
    kind,
    kindCls,
    courseShort,
    courseColor,
    courseName,
    cleanTitle,
    fullTitle: rawTitle,
  };
}

function filterHomeRecentFeed(recentContentFiles, nowMs = Date.now()) {
  if (!Array.isArray(recentContentFiles)) return [];
  const k = kstNowParts(nowMs);
  const todayEndMs = Date.UTC(k.year, k.month, k.date, 23, 59, 59, 999) - KST_OFFSET_MS;
  return recentContentFiles.filter((it) => {
    if (!it) return false;
    const logical = String(it.logical || it.path || '');
    const name = String(it.name || '');
    const isTimelineTasknote =
      vshPathStartsWithCi(logical, '200.Docket/230.Timeline/') &&
      (name.startsWith(',tasknote;') || logical.includes('/,tasknote;'));
    if (isTimelineTasknote) {
      const expMs = extractVshCanonicalFileDateMs(it);
      if (expMs > todayEndMs) return false;
    }
    return true;
  });
}

function isVshShortenMasterEnabled(settings) {
  return !settings || settings.shortenFilterMasterEnabled !== false;
}

function isVshPmestShortenActive(settings) {
  const s = settings || {};
  return isVshShortenMasterEnabled(s) && Boolean(s.pmestFilterEnabled || s.shortenPmestTitles);
}

function isVshAssetShortenActive(settings) {
  const s = settings || {};
  return isVshShortenMasterEnabled(s) && s.assetFilterEnabled !== false;
}

function isVshAnyShortenActive(settings) {
  return isVshPmestShortenActive(settings) || isVshAssetShortenActive(settings);
}

function applyVshMenuCheck(item, checked, uncheckedIcon) {
  const isOn = Boolean(checked);
  if (typeof item.setChecked === 'function') {
    item.setChecked(isOn);
    if (!isOn && uncheckedIcon && typeof item.setIcon === 'function') {
      item.setIcon(uncheckedIcon);
    }
  } else if (typeof item.setIcon === 'function') {
    if (isOn) item.setIcon('check');
    else if (uncheckedIcon) item.setIcon(uncheckedIcon);
  }
  return item;
}

function getVshCurrentSemesterWeek(nowMs = Date.now()) {
  const kst = new Date(nowMs + KST_OFFSET_MS);
  const kstMidnightUtc = Date.UTC(kst.getUTCFullYear(), kst.getUTCMonth(), kst.getUTCDate());
  const diffDays = Math.floor((kstMidnightUtc - SEMESTER_START_MS) / DAY_MS);
  if (diffDays < 0) return 1;
  return Math.min(20, Math.floor(diffDays / 7) + 1);
}

function detectVshUniversityCourse(item) {
  if (!item) return null;
  const base = String(item.basename || item.name || item.displayTitle || '');
  const logical = String(item.logical || item.path || '');
  if (/(?:^|[\/._\s,-;~{}=@])data[-_]?anal(?=$|[\/._\s,-;~{}=@])/i.test(base) || /(?:^|[\/._\s,-;~{}=@])data[-_]?anal(?=$|[\/._\s,-;~{}=@])/i.test(logical)) {
    return null;
  }
  for (const c of VSH_UNI_COURSES) {
    if (c.patterns.some((rx) => rx.test(base))) return c;
  }
  for (const c of VSH_UNI_COURSES) {
    if (c.patterns.some((rx) => rx.test(logical))) return c;
  }
  return null;
}

function getVshCourseScheduleMeta(courseId, nowMs = Date.now()) {
  const course = VSH_UNI_COURSE_MAP.get(courseId);
  if (!course) {
    return {
      id: 'other',
      name: '기타 · 공통',
      short: '기타',
      color: '#94a3b8',
      isToday: false,
      isTomorrow: false,
      daysUntil: 99,
      dayBadge: '',
      sortRank: 9999,
    };
  }
  const kst = new Date(nowMs + KST_OFFSET_MS);
  const todayDow = kst.getUTCDay();
  let bestDaysUntil = 99;
  let bestHour = 99;
  for (const sl of course.slots) {
    const delta = (sl.day - todayDow + 7) % 7;
    if (delta < bestDaysUntil || (delta === bestDaysUntil && sl.hour < bestHour)) {
      bestDaysUntil = delta;
      bestHour = sl.hour;
    }
  }
  const isToday = bestDaysUntil === 0;
  const isTomorrow = bestDaysUntil === 1;
  const uniqueDays = Array.from(new Set(course.slots.map((s) => VSH_DOW_KR[s.day]))).join('·');
  let dayBadge = uniqueDays;
  if (isToday) dayBadge = `${VSH_DOW_KR[todayDow]} · 오늘`;
  else if (isTomorrow) dayBadge = `${VSH_DOW_KR[(todayDow + 1) % 7]} · 내일`;
  return {
    id: course.id,
    name: course.name,
    short: course.short,
    color: course.color,
    isToday,
    isTomorrow,
    daysUntil: bestDaysUntil,
    dayBadge,
    sortRank: bestDaysUntil * 100 + bestHour,
  };
}

function extractVshItemWeekInfo(item) {
  const raw = item && item.basename
    ? String(item.basename)
    : String((item && (item.name || item.displayTitle)) || '').replace(/\.[a-z0-9]{1,8}$/i, '');
  const isMerged = /_merged$/i.test(raw);
  const pairKey = raw.replace(/_merged$/i, '').toLowerCase();
  let week = 0;
  let weekMin = 0;
  let sub = 0;

  const wMatch = raw.match(/(?:^|[_\s.\-,=;~{]|=20\d{2}-\d-)w0?(\d{1,2})(?:-(\d{1,2}))?(?=$|[_\s.\-,;@!~}=])/i);
  if (wMatch) {
    const a = Number(wMatch[1]);
    const b = wMatch[2] != null ? Number(wMatch[2]) : null;
    if (a >= 1 && a <= 20) {
      if (b != null && b === a + 1 && a >= 2 && b <= 20) {
        week = b;
        weekMin = a;
      } else if (b != null) {
        week = a;
        weekMin = a;
        sub = b;
      } else {
        week = a;
        weekMin = a;
      }
    }
  }
  if (!week) {
    const krMatch = raw.match(/(?:^|[_\s.\-,])(\d{1,2})(?:[~-](\d{1,2}))?주차/);
    if (krMatch) {
      const a = Number(krMatch[1]);
      const b = krMatch[2] != null ? Number(krMatch[2]) : null;
      if (a >= 1 && a <= 20) {
        week = (b && b >= a && b <= 20) ? b : a;
        weekMin = a;
      }
    } else {
      const enMatch = raw.match(/week[_\s-]?0?(\d{1,2})(?=$|[^0-9])/i);
      if (enMatch) {
        const a = Number(enMatch[1]);
        if (a >= 1 && a <= 20) {
          week = a;
          weekMin = a;
        }
      }
    }
  }
  let chapter = 0;
  const chMatch = raw.match(/(?:chapter|chap|ch|lec)[_\s-]?0?(\d{1,2})(?:-(\d{1,2}))?/i);
  if (chMatch) chapter = Number(chMatch[1]) * 10 + (chMatch[2] ? Number(chMatch[2]) : 0);
  let hw = 0;
  const hwMatch = raw.match(/(?:hw|과제)[_\s#\-]?0?(\d{1,2})(?:-(\d{1,2}))?/i);
  if (hwMatch) hw = Number(hwMatch[1]) * 10 + (hwMatch[2] ? Number(hwMatch[2]) : 0);
  return { week, weekMin, sub, chapter, hw, isMerged, pairKey };
}

function groupVshItemsByCourse(items, nowMs = Date.now(), sortCtx = null) {
  const list = Array.isArray(items) ? items : [];
  const groupsMap = new Map();
  const order = [];
  for (const it of list) {
    const course = detectVshUniversityCourse(it);
    const cid = course ? course.id : 'other';
    let grp = groupsMap.get(cid);
    if (!grp) {
      const meta = getVshCourseScheduleMeta(cid, nowMs);
      grp = {
        id: cid,
        mode: 'course',
        rawKey: cid === 'other' ? '' : cid,
        name: meta.name,
        short: meta.short,
        color: meta.color,
        isToday: meta.isToday,
        isTomorrow: meta.isTomorrow,
        dayBadge: meta.dayBadge,
        sortRank: meta.sortRank,
        maxWeek: 0,
        defaultCollapsed: true,
        items: [],
      };
      groupsMap.set(cid, grp);
      order.push(grp);
    }
    const wi = extractVshItemWeekInfo(it);
    if (wi.week > grp.maxWeek) grp.maxWeek = wi.week;
    grp.items.push(it);
  }
  const isManualNonChrono = Boolean(
    sortCtx && sortCtx.isManualSort && ['name', 'size', 'views', 'lastViewed', 'ext'].includes(sortCtx.sortBy)
  );
  if (!isManualNonChrono) {
    for (const grp of order) {
      if (grp.items.length >= 2) {
        const metaMap = new Map();
        for (const it of grp.items) metaMap.set(it, vshBuildRecencyMeta(it));
        grp.items.sort((a, b) => compareVshCourseWeekInternal(a, b, metaMap));
      }
    }
  }
  order.sort((a, b) => (a.sortRank - b.sortRank) || (b.maxWeek - a.maxWeek) || a.name.localeCompare(b.name, 'ko'));
  return order;
}

const VSH_GROUP_MODES = [
  { id: 'auto', label: 'Auto (Folder Optimal)' },
  { id: 'course', label: 'By Course (과목 · 수업요일)' },
  { id: 'week', label: 'By Week (주차 wN)' },
  { id: 'code-domain', label: 'By Code Domain (코드 12대 도메인)' },
  { id: 'skill-domain', label: 'By Skill Domain (스킬 도메인)' },
  { id: 'discipline', label: 'By Discipline (학문 분과)' },
  { id: 'target', label: 'By Target ({target} · IP)' },
  { id: 'space', label: 'By Space (~소속 · 플랫폼)' },
  { id: 'matter-topic', label: 'By Matter (;주제 · 개념)' },
  { id: 'method-role', label: 'By Method / Role (@방법론 · 유형)' },
  { id: 'artist', label: 'By Artist (아티스트 · 가수)' },
  { id: 'time-period', label: 'By Time Period (=T · 월별)' },
  { id: 'plan-kind', label: 'By Plan / Status (역할 · 일정)' },
  { id: 'recency', label: 'By Recency (오늘 · 7일 · 30일)' },
  { id: 'ext', label: 'By File Type (파일 형식)' },
  { id: 'none', label: 'None (Flat List)' },
];
const VSH_CODE_MACRO_DOMAINS = [
  {
    id: 'vault-note-graph',
    label: '볼트 · 노트 · 그래프',
    color: '#34d399',
    stems: ['yaml', 'mkdn', 'markdown', 'md', 'outlink', 'outlink-manual', 'outlink-cleanup', 'dead-link-purge', 'rename', 'folder', 'path-denest', 'registry', 'id', 'vault', 'obsidian', 'home', 'graph', 'base', 'dbfolder-to-bases', 'sortbase', 'canvas', 'snippets', 'txt', 'note', 'frontmatter', 'tag', 'tags', 'moc', 'link'],
  },
  {
    id: 'university-academic',
    label: '대학 · 학업 자동화',
    color: '#60a5fa',
    stems: ['project', 'research', 'academic', 'pdf', 'doc', 'outbox', 'lab', 'study', 'lecture', 'course'],
  },
  {
    id: 'cli-shell-sync',
    label: 'CLI · 셸 · 동기화',
    color: '#38bdf8',
    stems: ['cli', 'tool', 'tools', 'sync', 'resync', 'backup', 'schedule', 'maintenance', 'migrate', 'sys', 'system', 'cmd', 'setting', 'display', 'notify', 'polyglot', 'rust', 'shell', 'bat', 'ps1', 'vbs', 'windows', 'gdrive', 'drive', 'daemon', 'watch', 'startup'],
  },
  {
    id: 'agent-harness',
    label: '에이전트 · 멀티-CLI 하네스',
    color: '#a78bfa',
    stems: ['multi-cli', 'cli-harness', 'agent-router', 'agent', 'agy', 'antigravity', 'cursor', 'gemini', 'grok', 'copilot', 'hook', 'intent', 'harness', 'code-harness', 'claude', 'codex', 'swarm', 'subagent', 'decider', 'opendecider'],
  },
  {
    id: 'web-crawl-comms',
    label: '웹 · 크롤링 · 커뮤니케이션',
    color: '#f472b6',
    stems: ['crawl', 'browser', 'chrome', 'mcp', 'youtube', 'rss', 'inbox', 'discord', 'web', 'http', 'fetch', 'telegram', 'mail'],
  },
  {
    id: 'quality-test-audit',
    label: '품질 · 테스트 · 감사',
    color: '#fbbf24',
    stems: ['test', 'smoke', 'audit', 'security', 'observability', 'log', 'logs', 'conflict-marker-purge', 'fix', 'check', 'verify', 'lint', 'sentinel', 'guard', 'inspect', 'pytest', 'bench'],
  },
  {
    id: 'prompt-governance',
    label: '프롬프트 · 스킬 · 규칙',
    color: '#fb923c',
    stems: ['skill', 'wfskill', 'ruskill', 'cskill', 'taskill', 'txskill', 'corskill', 'rule', 'rule-yaml-refresh', 'baking', 'stem-leaf', 'code', 'prompt', 'constitution', 'policy'],
  },
  {
    id: 'domain-spaces-apps',
    label: '도메인 · 스페이스 · 앱',
    color: '#2dd4bf',
    stems: ['market', 'stock', 'game', 'gamedev', 'fiction', 'novel', 'app', 'spaces', 'creative'],
  },
  {
    id: 'knowledge-rag-ai',
    label: '지식 · RAG · 스페짱 AI',
    color: '#818cf8',
    stems: ['rag', 'embedding', 'llm-wiki', 'llm', 'wiki', 'spe-chan', 'spe_chan', 'memory', 'ai', 'lance', 'lancedb', 'harrier', 'ollama', 'model', 'rerank'],
  },
  {
    id: 'media-audio-visual',
    label: '미디어 · 오디오 · 비주얼',
    color: '#e879f9',
    stems: ['image', 'img', 'media', 'audio', 'mp3', 'm4a', 'voice', 'geo', 'video', 'tts', 'stt', 'gallery', 'thumbnail'],
  },
  {
    id: 'plugin-integrations',
    label: '플러그인 · 외부 연동',
    color: '#4ade80',
    stems: ['plugin', 'anki', 'vsh', 'fta', 'site-hub', 'file-tree'],
  },
  {
    id: 'plan-routine-time',
    label: '플랜 · 루틴 · 일정',
    color: '#facc15',
    stems: ['routine', 'timeline', 'spacelife', 'pomodoro-timethings', 'plan', 'calendar', 'task', 'tasks', 'tasknote', 'todo'],
  },
];
const VSH_CODE_MACRO_META = new Map(VSH_CODE_MACRO_DOMAINS.map((d) => [d.id, d]));
const VSH_CODE_STEM_TO_MACRO = new Map();
for (const d of VSH_CODE_MACRO_DOMAINS) {
  VSH_CODE_STEM_TO_MACRO.set(d.id, d.id);
  for (const s of d.stems) VSH_CODE_STEM_TO_MACRO.set(s, d.id);
}
const VSH_CODE_EXTS = new Set(['py', 'mjs', 'js', 'ts', 'bat', 'ps1', 'vbs', 'sh', 'yaml', 'yml', 'json', 'xml', 'toml', 'html', 'css']);
const VSH_SKILL_PREFIX_RE = /^,\.(cskill|taskill|txskill|corskill|ruskill|wfskill|baking)\./i;
const VSH_SKILL_KIND_META = {
  ruskill: { label: '규칙 SSOT (ruskill)', color: '#f472b6', badge: 'SSOT' },
  corskill: { label: '코어 · 블런더 (corskill)', color: '#fbbf24', badge: 'Core' },
  taskill: { label: '업무 스킬 (taskill)', color: '#34d399', badge: 'Task' },
  cskill: { label: '도구 스킬 (cskill)', color: '#38bdf8', badge: 'Tool' },
  txskill: { label: '텍스트 스킬 (txskill)', color: '#2dd4bf', badge: 'Text' },
  wfskill: { label: '워크플로우 (wfskill)', color: '#a78bfa', badge: 'WF' },
  baking: { label: '베이킹 프롬프트 (baking)', color: '#fb923c', badge: 'Bake' },
};
const VSH_METHOD_KR = {
  comparative: '비교 분석 (@comparative)',
  empirical: '실증 · 데이터 (@empirical)',
  structural: '구조 분석 (@structural)',
  causal: '인과 분석 (@causal)',
  case_study: '사례 연구 (@case_study)',
  chronological: '시계열 · 연대기 (@chronological)',
  critical: '비평 · 피드백 (@critical)',
  taxonomic: '분류 체계 (@taxonomic)',
  statistical: '통계 분석 (@statistical)',
  deductive: '연역 추론 (@deductive)',
  inductive: '귀납 추론 (@inductive)',
  guide: '가이드 · 매뉴얼 (@guide)',
  profile: '프로필 · 인물 (@profile)',
  term: '용어 정의 (@term)',
  dic: '사전 · 어휘 (@dic)',
  spec: '명세 · 스펙 (@spec)',
  'spec-list': '아키타입 명세 (@spec-list)',
  data: '데이터 · 지표 (@data)',
  catalog: '카탈로그 · 목록 (@catalog)',
  qa: '질의응답 (@qa)',
  checklist: '체크리스트 (@checklist)',
  lecture: '강의 노트 (@lecture)',
  solution: '풀이 · 해법 (@solution)',
  review: '리뷰 · 회고 (@review)',
  news: '뉴스 · 동향 (@news)',
};
const VSH_FACET_TAIL_NOUN = {
  'code-domain': '코드 도메인',
  'skill-domain': '스킬 도메인',
  discipline: '학문 분과',
  target: '타겟',
  space: '공간 · 소속',
  'matter-topic': '주제 · 개념',
  'energy-action': '행위 · 이슈',
  'method-role': '방법론 · 유형',
  artist: '아티스트',
  'time-period': '기간',
  month: '월',
  'plan-kind': '일정 유형',
  course: '과목',
  week: '주차',
  ext: '파일 형식',
};
const VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL = {
  schema_version: 1,
  engine: 'spe_chan_modular_facet_grouping',
  hard_gates: {
    min_folder_files: 5,
    min_raw_coverage: 0.55,
    min_named_coverage: 0.35,
    max_group_share: 0.78,
    min_groups: 2,
    max_named_groups: 8,
    max_total_groups: 12,
    min_group_support_ratio: 0.015,
    null_baseline_score: 0.46,
    sequential_flat_bonus: 0.16,
  },
  fitness_weights: {
    w_cov: 0.30,
    w_bal: 0.22,
    w_ent: 0.20,
    w_cog: 0.14,
    w_sem: 0.14,
    tail_penalty_gamma: 0.50,
  },
  feature_names: [
    'rho_pmest', 'rho_uni', 'rho_code', 'rho_skill', 'rho_temporal',
    'rho_audio', 'rho_visual', 'rho_seq', 'rho_sub', 'log_size_norm',
  ],
  ranganathan_base_mu0: {
    course: 1.45,
    'code-domain': 1.50,
    'skill-domain': 1.48,
    artist: 1.42,
    'plan-kind': 1.25,
    week: 1.15,
    target: 1.12,
    space: 1.08,
    discipline: 1.02,
    'matter-topic': 0.78,
    'energy-action': 0.65,
    'method-role': 0.62,
    'time-period': 0.58,
    recency: 0.25,
    ext: -0.25,
  },
  theta_matrix: {
    'plan-kind': [0.0, -0.10, 0.0, 0.0, 0.32, 0.0, 0.0, -0.15, 0.0, 0.05],
    space: [0.24, 0.0, 0.0, 0.0, -0.10, 0.0, 0.12, 0.0, 0.20, 0.05],
    'code-domain': [0.0, -0.20, 0.30, 0.0, 0.0, 0.0, 0.0, -0.15, 0.0, 0.05],
    'skill-domain': [0.0, -0.20, 0.0, 0.30, 0.0, 0.0, 0.0, -0.20, 0.0, 0.05],
  },
  folder_priors_cache: {},
  online_feedback: {
    l2_decay: 0.92,
    weight_clamp: [-1.2, 1.2],
    folder_overrides: {},
    feedback_log: [],
  },
};
let vshSpeChanGroupingModel = Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL, {
  hard_gates: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.hard_gates),
  fitness_weights: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.fitness_weights),
  ranganathan_base_mu0: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.ranganathan_base_mu0),
  theta_matrix: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.theta_matrix),
  folder_priors_cache: {},
  online_feedback: { l2_decay: 0.92, weight_clamp: [-1.2, 1.2], folder_overrides: {}, feedback_log: [] },
});
const VSH_GROUP_PALETTE = ['#34d399', '#60a5fa', '#f472b6', '#fbbf24', '#38bdf8', '#a78bfa', '#fb923c', '#2dd4bf', '#94a3b8'];
let vshActiveAiSortPlan = null;

function vshHashColor(str) {
  let h = 0;
  const s = String(str || '');
  for (let i = 0; i < s.length; i += 1) h = ((h * 31) + s.charCodeAt(i)) | 0;
  return VSH_GROUP_PALETTE[Math.abs(h) % (VSH_GROUP_PALETTE.length - 1)];
}

function vshSigmoid(x) {
  const v = Number(x) || 0;
  if (v >= 0) return 1 / (1 + Math.exp(-v));
  const e = Math.exp(v);
  return e / (1 + e);
}

function mapVshCodeDomainMacro(basename) {
  const raw = String(basename || '').trim();
  if (!raw) return null;
  const low = raw.toLowerCase();
  const mStd = low.match(/^,\.(?:py|mjs|js|ts|bat|ps1|vbs|sh|ya?ml|json|xml|html|css|txt|csv|base|code-harness)\.([^.]+)/);
  if (mStd) {
    const s1 = mStd[1];
    if (VSH_CODE_STEM_TO_MACRO.has(s1)) return VSH_CODE_STEM_TO_MACRO.get(s1);
    const head = s1.split(/[-_]/)[0];
    if (VSH_CODE_STEM_TO_MACRO.has(head)) return VSH_CODE_STEM_TO_MACRO.get(head);
    if (/^(?:cad|hw\d*|eng[-_]?math|build|dm|stat[-_]?qual|prod[-_]?svc|3d[-_]?(?:cad|proto)|data[-_]?mining)/.test(s1)) {
      return 'university-academic';
    }
    return s1;
  }
  if (low.startsWith(',.code-harness.')) return 'agent-harness';
  if (/^(?:cad|hw\d*|eng[-_]?math|build|dm|stat[-_]?qual|prod[-_]?svc|3d[-_]?(?:cad|proto)|data[-_]?mining)(?:[-_.]|$)/.test(low)) {
    return 'university-academic';
  }
  const stripped = low.replace(/^,\.[^.]+\./, '');
  const tokens = stripped.split(/[._\-\s@]+/).filter(Boolean);
  for (const tok of tokens) {
    if (VSH_CODE_STEM_TO_MACRO.has(tok)) return VSH_CODE_STEM_TO_MACRO.get(tok);
  }
  return null;
}

function vshExtractExplicitTimePeriod(basename, parsed) {
  const canon = extractVshCanonicalFileDateInfo(basename);
  if (canon.ms > 0 && canon.dateStr) return canon.dateStr.slice(0, 7);
  if (parsed && Array.isArray(parsed.times) && parsed.times.length > 0) {
    const t0 = String(parsed.times[0] || '').trim().toLowerCase();
    const mYm = t0.match(/^(20\d{2}-\d{2})/);
    if (mYm) return mYm[1];
    if (t0) return t0;
  }
  const raw = String(basename || '');
  const mYmOnly = raw.match(/(?:^|[^0-9])(20[23]\d)-(0[1-9]|1[0-2])(?=$|[^0-9-])/);
  if (mYmOnly) return `${mYmOnly[1]}-${mYmOnly[2]}`;
  return null;
}

function vshIsSequentialName(basename) {
  const low = String(basename || '').toLowerCase();
  return (
    /(?:^|[._\s-])\d{1,2}[-_][a-z가-힣]/.test(low) ||
    /(?:^|[._\s-])\d{1,3}화(?=$|[._\s-])/.test(low) ||
    /constitution\.\d{2}-/.test(low) ||
    /^(?:ch|ep|part|chapter)[-_]?\d{1,3}/i.test(low)
  );
}

function vshIsSequentialFolder(items) {
  const list = Array.isArray(items) ? items : [];
  if (list.length < 3) return false;
  let nSeq = 0;
  let nUniWeek = 0;
  for (const it of list) {
    const base = String((it && (it.basename || it.displayTitle || it.name)) || '');
    if (vshIsSequentialName(base)) nSeq += 1;
    if (detectVshUniversityCourse(it) && extractVshItemWeekInfo(it).week > 0) nUniWeek += 1;
  }
  if (nUniWeek / list.length >= 0.4) return false;
  return (nSeq / list.length) >= 0.65;
}

function vshToLogicalRel(rawPath) {
  const clean = String(rawPath || '').replace(/\\/g, '/').replace(/^\/+|\/+$/g, '');
  return clean.startsWith(RAW_PREFIX) ? clean.slice(RAW_PREFIX.length) : clean;
}

function vshComputeFolderSignature(items, logicalFolder) {
  const list = Array.isArray(items) ? items : [];
  const N = list.length;
  if (!N) return [0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
  let nPmest = 0;
  let nUni = 0;
  let nCode = 0;
  let nSkill = 0;
  let nTemporal = 0;
  let nAudio = 0;
  let nVisual = 0;
  let nSeq = 0;
  let nSub = 0;
  const baseDepth = logicalFolder ? logicalFolder.split('/').filter(Boolean).length : 0;
  for (const it of list) {
    const base = String((it && (it.basename || it.displayTitle || it.name)) || '');
    const ext = String((it && it.ext) || '').toLowerCase();
    const logical = vshToLogicalRel((it && (it.logical || it.path)) || '');
    const parsed = parseVshPmestFileName(base);
    if (parsed.isPmest) nPmest += 1;
    if (detectVshUniversityCourse(it)) nUni += 1;
    if (VSH_CODE_EXTS.has(ext) || /^,\.(?:py|bat|ps1|mjs|vbs|ya?ml|json|code-harness)\./i.test(base)) nCode += 1;
    if (VSH_SKILL_PREFIX_RE.test(base)) nSkill += 1;
    if (vshExtractExplicitTimePeriod(base, parsed) || /^,tasknote/i.test(base) || /^,routine/i.test(base)) nTemporal += 1;
    if (AUDIO_VIDEO_EXTS.has(ext)) nAudio += 1;
    if (VISUAL_EXTS.has(ext)) nVisual += 1;
    if (vshIsSequentialName(base)) nSeq += 1;
    const segs = logical ? logical.split('/').filter(Boolean) : [];
    if (baseDepth > 0 && segs.length > baseDepth + 1) nSub += 1;
    else if (baseDepth === 0 && segs.length >= 3) nSub += 1;
  }
  return [
    nPmest / N,
    nUni / N,
    nCode / N,
    nSkill / N,
    nTemporal / N,
    nAudio / N,
    nVisual / N,
    nSeq / N,
    nSub / N,
    Math.min(1, Math.log(1 + N) / Math.log(1000)),
  ];
}

function vshIsModuleEligible(mode, logicalFolder, policy, phi) {
  const logical = vshToLogicalRel(logicalFolder || '');
  const pid = (policy && policy.id) || '';
  const [rhoPmest, , rhoCode, rhoSkill, rhoTemporal, rhoAudio, rhoVisual, , rhoSub] = phi;
  const isPureKnowledge = vshPathStartsWithCi(logical, '100.Atlas') || pid === 'knowledge-ref';
  const isMaint = vshPathStartsWithCi(logical, '900.maintenance') || pid === 'system-maint';
  const isTimelineOrRoutine = /^200\.docket\/(?:210\.routine|230\.timeline)(?:\/|$)/i.test(logical);

  if (mode === 'course' || mode === 'week') {
    if (isPureKnowledge || isMaint) return false;
    if (mode === 'course' && isTimelineOrRoutine) return false;
    return true;
  }
  if (mode === 'code-domain') return rhoCode >= 0.50;
  if (mode === 'skill-domain') return rhoSkill >= 0.50;
  if (mode === 'artist') return rhoAudio >= 0.50;
  if (mode === 'discipline') return rhoPmest >= 0.40 || rhoSub >= 0.40 || isPureKnowledge;
  if (mode === 'space') return rhoPmest >= 0.40 || rhoSub >= 0.40;
  if (mode === 'target') return rhoPmest >= 0.40 || rhoVisual >= 0.50 || rhoAudio >= 0.50;
  if (mode === 'matter-topic' || mode === 'energy-action') return rhoPmest >= 0.40;
  if (mode === 'method-role') return rhoPmest >= 0.40 || logical.includes('410-004.md');
  if (mode === 'time-period') return rhoTemporal >= 0.40 || rhoAudio >= 0.50 || rhoVisual >= 0.50 || logical.includes('logs');
  if (mode === 'plan-kind') return vshPathStartsWithCi(logical, '200.Docket') || pid === 'plan-hub' || pid === 'routine-daily';
  if (mode === 'recency') return vshPathStartsWithCi(logical, '000.Inbox') || pid === 'inbox-gateway';
  if (mode === 'ext') return true;
  return false;
}

function vshResolveSkillPeelDepth(items, maxShareCap = 0.78) {
  const list = Array.isArray(items) ? items : [];
  const N = list.length;
  if (!N) return 0;
  const tokenized = list.map((it) => {
    const base = String((it && (it.basename || it.displayTitle || it.name)) || '').toLowerCase();
    if (!base.startsWith(',.')) return [];
    return base.slice(2).split('.').filter(Boolean);
  });
  for (let d = 0; d <= 2; d += 1) {
    const counts = new Map();
    let nonNull = 0;
    for (const toks of tokenized) {
      const v = toks[d];
      if (!v) continue;
      nonNull += 1;
      counts.set(v, (counts.get(v) || 0) + 1);
    }
    if (!nonNull) continue;
    let maxC = 0;
    for (const c of counts.values()) if (c > maxC) maxC = c;
    if (maxC / N <= maxShareCap) return d;
  }
  return 2;
}

function vshExtractFacetKey(it, mode, ctx) {
  const base = String((it && (it.basename || it.displayTitle || it.name)) || '');
  const low = base.toLowerCase();
  const ext = String((it && it.ext) || '').toLowerCase();
  const logical = vshToLogicalRel((it && (it.logical || it.path)) || '');
  const parsed = parseVshPmestFileName(base);

  if (mode === 'course') {
    const c = detectVshUniversityCourse(it);
    return c ? c.id : null;
  }
  if (mode === 'week') {
    const wi = extractVshItemWeekInfo(it);
    return wi.week > 0 ? `w-${wi.week}` : null;
  }
  if (mode === 'code-domain') {
    return mapVshCodeDomainMacro(base);
  }
  if (mode === 'skill-domain') {
    if (!low.startsWith(',.')) return null;
    const toks = low.slice(2).split('.').filter(Boolean);
    const depth = ctx && typeof ctx.skillPeelDepth === 'number' ? ctx.skillPeelDepth : 0;
    const tok = toks[depth];
    if (!tok) return null;
    if (depth === 0) return tok;
    if (depth === 2 && (toks[1] === 'py' || toks[1] === 'bat' || toks[1] === 'ps1' || toks[1] === 'mjs')) {
      const macro = VSH_CODE_STEM_TO_MACRO.get(tok) || VSH_CODE_STEM_TO_MACRO.get(tok.split(/[-_]/)[0]);
      if (macro) return macro;
    }
    return tok;
  }
  if (mode === 'discipline') {
    if (vshPathStartsWithCi(logical, '100.Atlas/')) {
      const fk = extractVaultDiscipline(logical);
      const slug = fk.replace(/^\d+(?:-\d+)?\./, '').toLowerCase();
      if (slug && slug !== 'general') return slug;
    }
    if (parsed.isPmest && (parsed.pMinor || parsed.pMajor)) {
      return String(parsed.pMinor || parsed.pMajor).toLowerCase();
    }
    return null;
  }
  if (mode === 'target') {
    if (parsed.isPmest && parsed.targets.length > 0) {
      return parsed.targets[0].split('+')[0].toLowerCase();
    }
    const mShot = base.match(/^Screenshot_\d{8}_\d{6}_(.+)$/i);
    if (mShot && mShot[1]) return mShot[1].trim().toLowerCase();
    return null;
  }
  if (mode === 'space') {
    if (parsed.isPmest && parsed.spaces.length > 0) {
      const validSpace = parsed.spaces.find((sp) => !/^20\d{2}-\d{2}-\d{2}/.test(sp));
      if (validSpace) return validSpace.split('+')[0].toLowerCase();
    }
    const folderRel = (ctx && ctx.logicalFolder) || '';
    if (folderRel && logical.startsWith(folderRel + '/')) {
      const rest = logical.slice(folderRel.length + 1).split('/');
      if (rest.length >= 2 && rest[0]) return rest[0].toLowerCase();
    }
    return null;
  }
  if (mode === 'matter-topic') {
    if (parsed.isPmest && parsed.matters.length > 0) {
      const rawM = parsed.matters[0].toLowerCase().replace(/-20\d{2}(?:-\d{2}){0,2}$/, '');
      const head = rawM.split(/[-+]/)[0].trim();
      if (head && !/^\d{2,4}$/.test(head)) return head;
    }
    return null;
  }
  if (mode === 'energy-action') {
    if (parsed.isPmest && parsed.energies.length > 0) {
      const head = parsed.energies[0].toLowerCase().split(/[-+]/)[0].trim();
      if (head) return head;
    }
    return null;
  }
  if (mode === 'method-role') {
    if (parsed.isPmest && parsed.methods.length > 0) {
      return `m:${parsed.methods[0].toLowerCase()}`;
    }
    if (parsed.isPmest && parsed.role && parsed.role.toLowerCase() !== 'note') {
      return `r:${parsed.role.toLowerCase()}`;
    }
    const mRole = low.match(/\.(lecture|stt|concepts|exam|class|hw|moc|wiki|routine|diary)$/);
    if (mRole) return `r:${mRole[1]}`;
    return null;
  }
  if (mode === 'artist') {
    const mAudioSub = logical.match(/(?:420-003\.media|410-005\.audio)\/([^/]+)\//i);
    if (mAudioSub && mAudioSub[1] && !/^(?:versions|_inbox|_archive)$/i.test(mAudioSub[1])) {
      return mAudioSub[1].toLowerCase();
    }
    const mDash = base.match(/^([^-\n]{2,36})\s+-\s+/);
    if (mDash && mDash[1]) return mDash[1].trim().toLowerCase();
    return null;
  }
  if (mode === 'time-period' || mode === 'month') {
    const exp = vshExtractExplicitTimePeriod(base, parsed);
    if (exp) return exp;
    if (ctx && ctx.allowMtimeFallback) {
      if (it && it.dateStr) return String(it.dateStr).slice(0, 7);
      const mtime = Number((it && it.mtime) || 0);
      if (mtime > 0) return formatEpochToKstDate(mtime).slice(0, 7);
    }
    return null;
  }
  if (mode === 'plan-kind') {
    const nowMs = (ctx && ctx.nowMs) || Date.now();
    const mtime = Number((it && it.mtime) || 0);
    if (ext === 'base' || low.startsWith(',.base.') || low.startsWith(',.ui.')) return 'plan-view';
    if (/(?:\.class$|;class\b|수업)/.test(low)) return 'plan-class';
    if (/(?:cancel|휴강|보강|공휴일|holiday)/.test(low)) return 'plan-cancelled';
    if (/(?:\.hw$|\.exam$|과제|시험|프로젝트|발표|deliverable|midterm|final)/.test(low)) return 'plan-deliverable';
    if (it.isCorePlan || it.isPinned || isCorePlanLogicalPath(logical) || /routine|루틴/.test(low)) return 'plan-routine';
    if (it.isUpcomingDue) return 'plan-upcoming';
    if (mtime > 0 && nowMs - mtime <= 7 * DAY_MS) return 'plan-recent';
    return 'plan-archive';
  }
  if (mode === 'recency') {
    const nowMs = (ctx && ctx.nowMs) || Date.now();
    const mtime = Number((it && it.mtime) || 0);
    const ageDays = mtime > 0 ? Math.max(0, (nowMs - mtime) / DAY_MS) : 999;
    if (ageDays <= 1) return 'rec-today';
    if (ageDays <= 7) return 'rec-7d';
    if (ageDays <= 30) return 'rec-30d';
    return 'rec-old';
  }
  if (mode === 'ext') {
    if (ext === 'pdf') return 'ext-pdf';
    if (PRIMARY_DOC_EXTS.has(ext)) return 'ext-doc';
    if (ext === 'md' || ext === 'base' || ext === 'canvas') return 'ext-md';
    if (VISUAL_EXTS.has(ext)) return 'ext-img';
    if (AUDIO_VIDEO_EXTS.has(ext)) return 'ext-av';
    if (['json', 'jsonl', 'yaml', 'yml', 'xml', 'csv', 'tsv', 'toml', 'npz'].includes(ext)) return 'ext-data';
    if (['html', 'htm', 'css'].includes(ext)) return 'ext-web';
    if (['txt', 'log', 'srt', 'vtt'].includes(ext)) return 'ext-txt';
    if (['zip', '7z', 'rar', 'tar', 'gz'].includes(ext)) return 'ext-zip';
    if (VSH_CODE_EXTS.has(ext)) return 'ext-code';
    return null;
  }
  return null;
}

function vshScorePartition(mode, N, namedCounts, tailCount, nullCount, phi, model) {
  const gates = (model && model.hard_gates) || VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.hard_gates;
  const w = (model && model.fitness_weights) || VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.fitness_weights;
  const buckets = namedCounts.slice();
  let effTail = tailCount;
  let effNull = nullCount;
  if (effTail === 1 && effNull > 0) {
    effNull += 1;
    effTail = 0;
  }
  if (effTail > 0) buckets.push(effTail);
  if (effNull > 0) buckets.push(effNull);

  const K = buckets.length;
  if (K < 2 || K > (gates.max_total_groups || 12)) return { feasible: false, J: 0 };
  const multiCount = buckets.filter((c) => c >= 2).length;
  if (multiCount < 2) return { feasible: false, J: 0 };

  const rNull = effNull / N;
  const rTail = effTail / N;
  const cNamed = 1 - rNull - rTail;
  if (1 - rNull < (gates.min_raw_coverage || 0.55)) return { feasible: false, J: 0 };
  if (cNamed < (gates.min_named_coverage || 0.35)) return { feasible: false, J: 0 };

  let maxC = 0;
  let singCount = 0;
  let entropy = 0;
  for (const c of buckets) {
    if (c > maxC) maxC = c;
    if (c === 1) singCount += 1;
    const p = c / N;
    if (p > 0) entropy -= p * Math.log(p);
  }
  const rMax = maxC / N;
  if (rMax > (gates.max_group_share || 0.78)) return { feasible: false, J: 0 };

  const hNorm = K > 1 ? entropy / Math.log(K) : 0;
  const gamma = typeof w.tail_penalty_gamma === 'number' ? w.tail_penalty_gamma : 0.50;
  const sCov = Math.max(0, 1 - rNull - gamma * rTail);
  const sBal = 1 - rMax;
  const kOpt = Math.max(3, Math.min(8, Math.round(1.8 * Math.log(Math.max(2, N)))));
  const rSing = singCount / K;
  const omegaCog = Math.exp(-Math.pow(K - kOpt, 2) / (2 * 3.5 * 3.5)) * Math.min(1, (N / K) / 2.0) * Math.pow(1 - rSing, 2);

  const mu0Map = (model && model.ranganathan_base_mu0) || VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.ranganathan_base_mu0;
  const thetaMap = (model && model.theta_matrix) || VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.theta_matrix;
  const mu0 = typeof mu0Map[mode] === 'number' ? mu0Map[mode] : 0;
  const theta = Array.isArray(thetaMap[mode]) ? thetaMap[mode] : null;
  let logit = mu0;
  if (theta && Array.isArray(phi)) {
    for (let i = 0; i < Math.min(theta.length, phi.length); i += 1) {
      logit += (Number(theta[i]) || 0) * (Number(phi[i]) || 0);
    }
  }
  const piSem = vshSigmoid(logit);
  const J = (w.w_cov || 0.30) * sCov + (w.w_bal || 0.22) * sBal + (w.w_ent || 0.20) * hNorm + (w.w_cog || 0.14) * omegaCog + (w.w_sem || 0.14) * piSem;
  return { feasible: true, J, K, rNull, rTail, rMax, cNamed, hNorm, sCov, sBal, omegaCog, piSem };
}

function evaluateVshFolderGrouping(folderRel, items, policy, model = vshSpeChanGroupingModel, nowMs = Date.now()) {
  const list = Array.isArray(items) ? items : [];
  const N = list.length;
  const logical = vshToLogicalRel(folderRel || '');
  const gates = (model && model.hard_gates) || VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.hard_gates;
  const minFiles = gates.min_folder_files || 5;
  const phi = vshComputeFolderSignature(list, logical);
  const rhoSeq = phi[7];
  const jNone = N < minFiles
    ? 0.50
    : (gates.null_baseline_score || 0.46) + (rhoSeq >= 0.65 ? (gates.sequential_flat_bonus || 0.16) : 0);

  if (N < minFiles) {
    return { winner: 'none', bestJ: jNone, jNone, phi, candidates: {}, headKeys: [] };
  }

  const candidateModes = [
    'course', 'week', 'code-domain', 'skill-domain', 'discipline',
    'target', 'space', 'matter-topic', 'energy-action', 'method-role',
    'artist', 'time-period', 'plan-kind', 'recency', 'ext',
  ];
  const nMin = Math.max(2, Math.ceil((gates.min_group_support_ratio || 0.015) * N));
  const skillPeelDepth = vshResolveSkillPeelDepth(list, gates.max_group_share || 0.78);
  const ctx = {
    logicalFolder: logical,
    skillPeelDepth,
    nowMs,
    allowMtimeFallback: false,
  };

  let bestMode = 'none';
  let bestJ = jNone;
  let bestHeadKeys = [];
  const candidates = {};

  for (const mode of candidateModes) {
    if (!vshIsModuleEligible(mode, logical, policy, phi)) continue;
    const kCap = mode === 'code-domain' ? 12 : (gates.max_named_groups || 8);
    const counts = new Map();
    let nullCount = 0;
    for (const it of list) {
      const key = vshExtractFacetKey(it, mode, ctx);
      if (!key) nullCount += 1;
      else counts.set(key, (counts.get(key) || 0) + 1);
    }
    const sortedEntries = Array.from(counts.entries()).sort((a, b) => (b[1] - a[1]) || a[0].localeCompare(b[0]));
    const validEntries = sortedEntries.filter((e) => e[1] >= nMin);
    const maxK = Math.min(validEntries.length, kCap);
    if (maxK < 1) continue;

    let bestForMode = null;
    let bestK = 0;
    for (let k = 1; k <= maxK; k += 1) {
      const namedCounts = validEntries.slice(0, k).map((e) => e[1]);
      const namedSum = namedCounts.reduce((s, c) => s + c, 0);
      const tailCount = (N - nullCount) - namedSum;
      const sc = vshScorePartition(mode, N, namedCounts, tailCount, nullCount, phi, model);
      if (sc.feasible && (!bestForMode || sc.J > bestForMode.J)) {
        bestForMode = sc;
        bestK = k;
      }
    }
    if (bestForMode) {
      const headKeys = validEntries.slice(0, bestK).map((e) => e[0]);
      candidates[mode] = Object.assign({ headKeys, skillPeelDepth }, bestForMode);
      if (bestForMode.J > bestJ) {
        bestJ = bestForMode.J;
        bestMode = mode;
        bestHeadKeys = headKeys;
      }
    }
  }

  return { winner: bestMode, bestJ, jNone, phi, candidates, headKeys: bestHeadKeys, skillPeelDepth };
}

function resolveVshOptimalGroupMode(folderRel, items, policy, requestedMode, aiSortPlan) {
  if (aiSortPlan && aiSortPlan.groupMode) {
    if (aiSortPlan.groupMode === 'ai-custom' && Array.isArray(aiSortPlan.groups) && aiSortPlan.groups.length > 0) {
      return 'ai-custom';
    }
    if (aiSortPlan.groupMode !== 'auto') return aiSortPlan.groupMode;
  }
  if (requestedMode && requestedMode !== 'auto') return requestedMode;

  const list = Array.isArray(items) ? items : [];
  const logical = vshToLogicalRel(folderRel || '');
  const fb = vshSpeChanGroupingModel && vshSpeChanGroupingModel.online_feedback;
  const overrides = (fb && (fb.folder_overrides || fb.user_overrides)) || null;
  if (logical && overrides && overrides[logical]) {
    const rawOv = overrides[logical];
    const ovMode = typeof rawOv === 'string' ? rawOv : rawOv.mode;
    if (ovMode && ovMode !== 'auto') {
      if (ovMode === 'none') return 'none';
      if (list.length >= 2) return ovMode;
    }
  }

  const ev = evaluateVshFolderGrouping(folderRel, list, policy, vshSpeChanGroupingModel);
  return ev.winner;
}

function vshFormatFacetGroupMeta(mode, key, curWeek, curMonth) {
  if (mode === 'week') {
    const w = Number(String(key).replace(/^w-/, '')) || 0;
    const isCur = w >= curWeek;
    return { id: `w-${w}`, name: `${w}주차 (w${w})`, color: isCur ? '#34d399' : '#60a5fa', dayBadge: isCur ? '이번 주' : '', sortKey: -w, isToday: isCur, maxWeek: w };
  }
  if (mode === 'code-domain') {
    const meta = VSH_CODE_MACRO_META.get(key);
    if (meta) return { id: `cd-${key}`, name: `${meta.label} (${key})`, color: meta.color, dayBadge: key.split('-')[0].toUpperCase(), sortKey: 0, isToday: false, maxWeek: 0 };
    return { id: `cd-${key}`, name: key, color: vshHashColor(key), dayBadge: '', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'skill-domain') {
    const kindMeta = VSH_SKILL_KIND_META[key];
    if (kindMeta) return { id: `sd-${key}`, name: kindMeta.label, color: kindMeta.color, dayBadge: kindMeta.badge, sortKey: 0, isToday: key === 'ruskill', maxWeek: 0 };
    const macro = VSH_CODE_MACRO_META.get(key);
    if (macro) return { id: `sd-${key}`, name: `${macro.label} (${key})`, color: macro.color, dayBadge: 'Skill', sortKey: 0, isToday: false, maxWeek: 0 };
    return { id: `sd-${key}`, name: `${key}`, color: vshHashColor(key), dayBadge: 'Skill', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'discipline') {
    const lbl = getVaultDisciplineLabel(key);
    return { id: `disc-${key}`, name: lbl === key ? key : `${lbl} (${key})`, color: vshHashColor(key), dayBadge: '', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'target') {
    return { id: `tgt-${key}`, name: `{${String(key).replace(/_/g, ' ')}}`, color: vshHashColor(key), dayBadge: '', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'space') {
    return { id: `sp-${key}`, name: `~${String(key).replace(/_/g, ' ')}`, color: vshHashColor(key), dayBadge: 'Space', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'matter-topic') {
    return { id: `mat-${key}`, name: `;${String(key).replace(/_/g, ' ')}`, color: vshHashColor(key), dayBadge: '', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'energy-action') {
    return { id: `eng-${key}`, name: `!${String(key).replace(/_/g, ' ')}`, color: vshHashColor(key), dayBadge: '', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'method-role') {
    const clean = String(key).replace(/^[mr]:/, '');
    const label = VSH_METHOD_KR[clean] || (String(key).startsWith('m:') ? `@${clean}` : `.${clean}`);
    return { id: `mr-${clean}`, name: label, color: vshHashColor(clean), dayBadge: String(key).startsWith('m:') ? `@${clean}` : `.${clean}`, sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'artist') {
    return { id: `art-${key}`, name: String(key).replace(/[-_]/g, ' '), color: vshHashColor(key), dayBadge: 'Artist', sortKey: 0, isToday: false, maxWeek: 0 };
  }
  if (mode === 'time-period' || mode === 'month') {
    const isCurM = key === curMonth;
    const numKey = /^20\d{2}-\d{2}$/.test(key) ? -Number(key.replace('-', '')) : 0;
    const prefix = mode === 'month' ? 'm-' : 'tp-';
    return { id: `${prefix}${key}`, name: key, color: isCurM ? '#34d399' : '#60a5fa', dayBadge: isCurM ? '이번 달' : '', sortKey: numKey, isToday: isCurM, maxWeek: 0 };
  }
  if (mode === 'plan-kind') {
    const map = {
      'plan-routine': { name: '루틴 · 핵심 대시보드', color: '#34d399', dayBadge: '핵심', sortKey: 1, isToday: true },
      'plan-class': { name: '수업 일정 (Class)', color: '#60a5fa', dayBadge: '수업', sortKey: 2, isToday: false },
      'plan-deliverable': { name: '과제 · 시험 · 마감', color: '#f472b6', dayBadge: '과제', sortKey: 3, isToday: false },
      'plan-upcoming': { name: '예정 일정 (Upcoming)', color: '#fbbf24', dayBadge: '예정', sortKey: 4, isToday: false },
      'plan-cancelled': { name: '휴강 · 공휴일 · 변동', color: '#fb923c', dayBadge: '변동', sortKey: 5, isToday: false },
      'plan-view': { name: '뷰 · 대시보드 (.base)', color: '#38bdf8', dayBadge: 'View', sortKey: 6, isToday: false },
      'plan-recent': { name: '최근 7일 활동', color: '#a78bfa', dayBadge: '최근', sortKey: 7, isToday: false },
      'plan-archive': { name: '지난 기록 · 아카이브', color: '#94a3b8', dayBadge: '', sortKey: 8, isToday: false },
    };
    const m = map[key] || map['plan-archive'];
    return Object.assign({ id: key, maxWeek: 0 }, m);
  }
  if (mode === 'recency') {
    const map = {
      'rec-today': { name: '오늘 (Today)', color: '#34d399', dayBadge: '오늘', sortKey: 1, isToday: true },
      'rec-7d': { name: '최근 7일', color: '#60a5fa', dayBadge: '7d', sortKey: 2, isToday: false },
      'rec-30d': { name: '최근 30일', color: '#a78bfa', dayBadge: '30d', sortKey: 3, isToday: false },
      'rec-old': { name: '이전 항목', color: '#94a3b8', dayBadge: '', sortKey: 4, isToday: false },
    };
    const m = map[key] || map['rec-old'];
    return Object.assign({ id: key, maxWeek: 0 }, m);
  }
  const extMap = {
    'ext-pdf': { name: 'PDF 문서', color: '#f472b6', dayBadge: 'PDF', sortKey: 1 },
    'ext-doc': { name: '오피스 · 과제 문서', color: '#60a5fa', dayBadge: 'DOC', sortKey: 2 },
    'ext-md': { name: '마크다운 노트', color: '#34d399', dayBadge: 'MD', sortKey: 3 },
    'ext-img': { name: '이미지 자산', color: '#fbbf24', dayBadge: 'IMG', sortKey: 4 },
    'ext-av': { name: '오디오 · 영상', color: '#a78bfa', dayBadge: 'MEDIA', sortKey: 5 },
    'ext-data': { name: '데이터 · 설정', color: '#2dd4bf', dayBadge: 'DATA', sortKey: 6 },
    'ext-web': { name: '웹 · 스타일', color: '#fb923c', dayBadge: 'WEB', sortKey: 7 },
    'ext-txt': { name: '텍스트 · 로그', color: '#94a3b8', dayBadge: 'TXT', sortKey: 8 },
    'ext-zip': { name: '압축 아카이브', color: '#facc15', dayBadge: 'ZIP', sortKey: 9 },
    'ext-code': { name: '코드 스크립트', color: '#38bdf8', dayBadge: 'CODE', sortKey: 10 },
    'ext-other': { name: '기타 · 미분류 자료', color: '#94a3b8', dayBadge: '', sortKey: 11 },
  };
  const em = extMap[key] || extMap['ext-other'];
  return Object.assign({ id: key, isToday: false, maxWeek: 0 }, em);
}

function buildVshSmartGroups(items, groupMode, nowMs = Date.now(), aiSortPlan = null, folderRel = '', sortCtx = null) {
  const list = Array.isArray(items) ? items : [];
  if (!list.length || !groupMode || groupMode === 'none') return [];

  if (groupMode === 'course') {
    return groupVshItemsByCourse(list, nowMs, sortCtx);
  }

  if (groupMode === 'ai-custom' && aiSortPlan && Array.isArray(aiSortPlan.groups)) {
    const collapsedSet = new Set(Array.isArray(aiSortPlan.collapsedGroupIds) ? aiSortPlan.collapsedGroupIds : []);
    const byPath = new Map();
    const byBase = new Map();
    for (const it of list) {
      if (it.path) byPath.set(it.path, it);
      if (it.logical) byPath.set(it.logical, it);
      const b = String(it.basename || it.displayTitle || '').toLowerCase();
      if (b) byBase.set(b, it);
    }
    const used = new Set();
    const out = [];
    for (let idx = 0; idx < aiSortPlan.groups.length; idx += 1) {
      const gdef = aiSortPlan.groups[idx];
      if (!gdef) continue;
      const matched = [];
      for (const cand of (gdef.paths || [])) {
        const key = String(cand || '');
        const clean = key.startsWith(RAW_PREFIX) ? key.slice(RAW_PREFIX.length) : key;
        const hit = byPath.get(key) || byPath.get(clean) || byBase.get(key.toLowerCase()) || byBase.get(key.toLowerCase().replace(/\.[a-z0-9]{1,8}$/i, ''));
        if (hit && !used.has(hit.path)) {
          used.add(hit.path);
          matched.push(hit);
        }
      }
      if (matched.length > 0) {
        const gid = gdef.id || `ai-g${idx + 1}`;
        let maxW = 0;
        for (const m of matched) {
          const w = extractVshItemWeekInfo(m).week;
          if (w > maxW) maxW = w;
        }
        out.push({
          id: gid,
          mode: 'ai-custom',
          rawKey: gid,
          name: gdef.label || `AI 추천 그룹 ${idx + 1}`,
          short: gdef.badge || 'AI',
          color: gdef.color || VSH_GROUP_PALETTE[idx % (VSH_GROUP_PALETTE.length - 1)],
          isToday: idx === 0,
          isTomorrow: idx === 1,
          dayBadge: gdef.badge || (idx === 0 ? 'AI 1순위' : `AI ${idx + 1}`),
          maxWeek: maxW,
          defaultCollapsed: collapsedSet.has(gid) ? true : (gdef.collapsed !== undefined ? Boolean(gdef.collapsed) : true),
          items: matched,
        });
      }
    }
    const rest = list.filter((it) => !used.has(it.path));
    if (rest.length > 0) {
      out.push({
        id: 'ai-rest',
        mode: 'ai-custom',
        rawKey: '',
        name: '기타 항목 (AI 미분류)',
        short: '기타',
        color: '#94a3b8',
        isToday: false,
        isTomorrow: false,
        dayBadge: '',
        maxWeek: 0,
        defaultCollapsed: true,
        items: rest,
      });
    }
    return out;
  }

  const curWeek = getVshCurrentSemesterWeek(nowMs);
  const curMonth = formatEpochToKstDate(nowMs).slice(0, 7);
  const groupsMap = new Map();
  const ensure = (id, name, color, dayBadge = '', sortKey = 0, isToday = false, maxWeek = 0, defaultCollapsed = true, mode = groupMode, rawKey = '') => {
    let g = groupsMap.get(id);
    if (!g) {
      g = { id, mode: mode || groupMode, rawKey: rawKey || '', name, short: name.slice(0, 4), color, isToday, isTomorrow: false, dayBadge, sortKey, maxWeek, defaultCollapsed, items: [], viewSum: 0, maxMtime: 0 };
      groupsMap.set(id, g);
    }
    return g;
  };

  if (groupMode === 'maint-kind') {
    for (const it of list) {
      const mtime = Number(it.mtime || 0);
      const vc = Number(it.viewCount || 0);
      const low = String(it.basename || it.name || '').toLowerCase();
      const ext = String(it.ext || '').toLowerCase();
      let grp;
      if (low.startsWith(',.ruskill.')) grp = ensure('m-ru', '규칙 (ruskill)', '#f472b6', 'SSOT', 1, true, 0);
      else if (low.startsWith(',.corskill.')) grp = ensure('m-cor', '코어 · 블런더 (corskill)', '#fbbf24', 'Core', 2, false, 0);
      else if (low.startsWith(',.taskill.')) grp = ensure('m-task', '업무 스킬 (taskill)', '#34d399', 'Task', 3, false, 0);
      else if (low.startsWith(',.cskill.')) grp = ensure('m-cs', '도구 스킬 (cskill)', '#38bdf8', 'Tool', 4, false, 0);
      else if (low.startsWith(',.wfskill.') || low.startsWith(',.baking.')) grp = ensure('m-wf', '워크플로우 · 베이킹', '#a78bfa', 'WF', 5, false, 0);
      else if (['py', 'js', 'mjs', 'ts', 'bat', 'ps1', 'vbs'].includes(ext)) grp = ensure('m-code', '실행 스크립트 (.py/.js/.bat)', '#60a5fa', 'Code', 6, false, 0);
      else if (['json', 'yaml', 'yml', 'toml', 'csv', 'base'].includes(ext)) grp = ensure('m-cfg', '설정 · 데이터 (.json/.yaml)', '#2dd4bf', 'Data', 7, false, 0);
      else grp = ensure('m-other', '위키 · 로그 · 기타', '#94a3b8', '', 8, false, 0);
      grp.items.push(it);
      grp.viewSum += vc;
      if (mtime > grp.maxMtime) grp.maxMtime = mtime;
    }
    return Array.from(groupsMap.values()).sort((a, b) => (a.sortKey - b.sortKey) || a.name.localeCompare(b.name, 'ko', { numeric: true, sensitivity: 'base' }));
  }

  const logicalFolder = vshToLogicalRel(folderRel || '') || (() => {
    const p0 = vshToLogicalRel((list[0] && (list[0].logical || list[0].path)) || '');
    const idx = p0.lastIndexOf('/');
    return idx > 0 ? p0.slice(0, idx) : '';
  })();
  const gates = (vshSpeChanGroupingModel && vshSpeChanGroupingModel.hard_gates) || VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.hard_gates;
  const skillPeelDepth = groupMode === 'skill-domain' ? vshResolveSkillPeelDepth(list, gates.max_group_share || 0.78) : 0;
  const ctx = {
    logicalFolder,
    skillPeelDepth,
    nowMs,
    allowMtimeFallback: groupMode === 'month' || groupMode === 'time-period',
  };

  const keyCounts = new Map();
  const itemKeys = [];
  for (const it of list) {
    const key = vshExtractFacetKey(it, groupMode, ctx);
    itemKeys.push(key);
    if (key) keyCounts.set(key, (keyCounts.get(key) || 0) + 1);
  }

  const rollupModes = new Set(['code-domain', 'skill-domain', 'discipline', 'target', 'space', 'matter-topic', 'energy-action', 'method-role', 'artist', 'time-period']);
  let headSet = null;
  let tailDistinctCount = 0;
  const kCap = groupMode === 'code-domain' ? 12 : (gates.max_named_groups || 8);
  const nMin = Math.max(2, Math.ceil((gates.min_group_support_ratio || 0.015) * list.length));
  if (rollupModes.has(groupMode) && list.length >= 5) {
    const entries = Array.from(keyCounts.entries()).sort((a, b) => (b[1] - a[1]) || a[0].localeCompare(b[0]));
    const hasSingletons = entries.some((e) => e[1] < nMin);
    if (entries.length > kCap || hasSingletons) {
      const valid = entries.filter((e) => e[1] >= nMin);
      if (valid.length > 0) {
        const kept = valid.slice(0, kCap);
        headSet = new Set(kept.map((e) => e[0]));
        tailDistinctCount = entries.length - kept.length;
      }
    }
  }

  let tailItemsCount = 0;
  let nullItemsCount = 0;
  if (headSet) {
    for (const k of itemKeys) {
      if (!k) nullItemsCount += 1;
      else if (!headSet.has(k)) tailItemsCount += 1;
    }
  }
  const mergeSingletonTailIntoNull = Boolean(headSet && tailItemsCount === 1 && nullItemsCount > 0);

  const nullGroupMeta = (() => {
    if (groupMode === 'week') return { id: 'w-0', name: '과제 · 공통 · 주차 미지정' };
    if (groupMode === 'target') return { id: 'tgt-other', name: '일반 · 공통 노트' };
    if (groupMode === 'ext') return { id: 'ext-other', name: '기타 · 미분류 자료' };
    if (groupMode === 'month' || groupMode === 'time-period') return { id: groupMode === 'month' ? 'm-unknown' : 'tp-unknown', name: '날짜 미상' };
    return { id: `${groupMode}-other`, name: '미분류 · 공통' };
  })();

  for (let i = 0; i < list.length; i += 1) {
    const it = list[i];
    const key = itemKeys[i];
    const mtime = Number(it.mtime || 0);
    const vc = Number(it.viewCount || 0);
    let grp = null;

    if (!key || (mergeSingletonTailIntoNull && !headSet.has(key))) {
      grp = ensure(nullGroupMeta.id, nullGroupMeta.name, '#94a3b8', '', 999999, false, 0, true, groupMode, '');
    } else if (headSet && !headSet.has(key)) {
      const noun = VSH_FACET_TAIL_NOUN[groupMode] || groupMode;
      grp = ensure(`${groupMode}-tail`, `소규모 ${noun} 모음 (외 ${tailDistinctCount}개)`, '#94a3b8', `+${tailDistinctCount}`, 999998, false, 0, true, groupMode, '');
    } else {
      const meta = vshFormatFacetGroupMeta(groupMode, key, curWeek, curMonth);
      grp = ensure(meta.id, meta.name, meta.color, meta.dayBadge, meta.sortKey, meta.isToday, meta.maxWeek, true, groupMode, key);
    }

    grp.items.push(it);
    grp.viewSum += vc;
    if (mtime > grp.maxMtime) grp.maxMtime = mtime;
  }

  const arr = Array.from(groupsMap.values());
  const isManualNonChrono = Boolean(
    sortCtx && sortCtx.isManualSort && ['name', 'size', 'views', 'lastViewed', 'ext'].includes(sortCtx.sortBy)
  );
  // Invariant (3): Group internal sorting consistency
  if (groupMode === 'week' && !isManualNonChrono) {
    for (const grp of arr) {
      if (grp.items.length >= 2) {
        const metaMap = new Map();
        for (const it of grp.items) metaMap.set(it, vshBuildRecencyMeta(it));
        grp.items.sort((a, b) => compareVshCourseWeekInternal(a, b, metaMap));
      }
    }
  } else if (groupMode === 'time-period' || groupMode === 'month') {
    for (const grp of arr) {
      if (grp.items.length >= 2) {
        const metaMap = new Map();
        for (const it of grp.items) metaMap.set(it, vshBuildRecencyMeta(it));
        grp.items.sort((a, b) => compareVshTimePeriodInternal(a, b, metaMap));
      }
    }
  }

  // Invariant (4): Fixed deterministic group header order (immune to daemon maxMtime churn)
  const tailOrderRank = (g) => {
    if (g.id === nullGroupMeta.id) return 2;
    if (g.id === `${groupMode}-tail`) return 1;
    return 0;
  };
  if (groupMode === 'time-period' || groupMode === 'month') {
    const ymRank = (g) => (/^20\d{2}-\d{2}$/.test(String(g.rawKey || g.name || '')) ? 0 : 1);
    arr.sort((a, b) => (
      (tailOrderRank(a) - tailOrderRank(b)) ||
      (ymRank(a) - ymRank(b)) ||
      String(b.rawKey || b.name || '').localeCompare(String(a.rawKey || a.name || ''), 'en', { numeric: true })
    ));
  } else if (groupMode === 'discipline') {
    arr.sort((a, b) => (tailOrderRank(a) - tailOrderRank(b)) || (b.viewSum - a.viewSum) || (b.items.length - a.items.length) || a.name.localeCompare(b.name, 'ko', { numeric: true, sensitivity: 'base' }));
  } else if (['code-domain', 'skill-domain', 'target', 'space', 'matter-topic', 'energy-action', 'method-role', 'artist'].includes(groupMode)) {
    arr.sort((a, b) => (tailOrderRank(a) - tailOrderRank(b)) || (b.items.length - a.items.length) || a.name.localeCompare(b.name, 'ko', { numeric: true, sensitivity: 'base' }));
  } else {
    arr.sort((a, b) => (tailOrderRank(a) - tailOrderRank(b)) || (a.sortKey - b.sortKey) || a.name.localeCompare(b.name, 'ko', { numeric: true, sensitivity: 'base' }));
  }
  return arr;
}

function isVshGroupCollapsed(collapsedMap, grp) {
  if (!grp) return true;
  const map = collapsedMap && typeof collapsedMap === 'object' ? collapsedMap : {};
  if (map[grp.id] !== undefined) return Boolean(map[grp.id]);
  return grp.defaultCollapsed !== undefined ? Boolean(grp.defaultCollapsed) : true;
}

function computeVshGroupFoldStats(collapsedMap, groups) {
  const list = Array.isArray(groups) ? groups : [];
  const total = list.length;
  if (total === 0) {
    return { total: 0, collapsedCount: 0, expandedCount: 0, allCollapsed: false, allExpanded: false };
  }
  let collapsedCount = 0;
  for (const grp of list) {
    if (isVshGroupCollapsed(collapsedMap, grp)) collapsedCount += 1;
  }
  const expandedCount = total - collapsedCount;
  return {
    total,
    collapsedCount,
    expandedCount,
    allCollapsed: collapsedCount === total,
    allExpanded: expandedCount === total,
  };
}

function setAllVshGroupsCollapsed(collapsedMap, groups, collapsed) {
  const next = Object.assign({}, collapsedMap && typeof collapsedMap === 'object' ? collapsedMap : {});
  const flag = Boolean(collapsed);
  for (const grp of (Array.isArray(groups) ? groups : [])) {
    if (grp && grp.id != null) next[grp.id] = flag;
  }
  return next;
}

function soloExpandVshGroup(collapsedMap, groups, targetId) {
  const next = Object.assign({}, collapsedMap && typeof collapsedMap === 'object' ? collapsedMap : {});
  const tid = String(targetId || '');
  for (const grp of (Array.isArray(groups) ? groups : [])) {
    if (grp && grp.id != null) next[grp.id] = String(grp.id) !== tid;
  }
  return next;
}

function parseVshPmestFileName(basename) {
  const raw = String(basename || '');
  if (!raw.startsWith(',') || raw.startsWith(',.')) {
    return { isPmest: false, raw, personality: '', pMajor: '', pMinor: '', targets: [], spaces: [], matters: [], energies: [], times: [], methods: [], role: '' };
  }
  let body = raw;
  let role = '';
  const dotIdx = body.lastIndexOf('.');
  if (dotIdx > 1) {
    const cand = body.slice(dotIdx + 1).toLowerCase();
    const before = body.slice(0, dotIdx);
    if (PMEST_KNOWN_ROLES.has(cand) && /[,{;~!@=]/.test(before)) {
      role = cand;
      body = before;
    }
  }
  const firstIdx = body.search(/[{;~!@=]/);
  const personality = (firstIdx === -1 ? body.slice(1) : body.slice(1, firstIdx)).trim();
  const pSegs = personality ? personality.split(/,+/).filter(Boolean) : [];
  const pMajor = pSegs[0] || '';
  const pMinor = pSegs.slice(1).join('/') || '';
  const tail = firstIdx === -1 ? '' : body.slice(firstIdx);
  const targets = [];
  const spaces = [];
  const matters = [];
  const energies = [];
  const times = [];
  const methods = [];
  let i = 0;
  while (i < tail.length) {
    const ch = tail[i];
    if (ch === '{') {
      const close = tail.indexOf('}', i + 1);
      if (close !== -1) {
        const v = tail.slice(i + 1, close).trim();
        if (v) targets.push(v);
        i = close + 1;
        continue;
      }
      break;
    }
    if (ch === '~' || ch === ';' || ch === '!' || ch === '=' || ch === '@') {
      const sym = ch;
      while (i < tail.length && tail[i] === sym) i += 1;
      const start = i;
      while (i < tail.length && !'{;~!@='.includes(tail[i])) i += 1;
      const v = tail.slice(start, i).trim();
      if (v) {
        if (sym === '~') spaces.push(v);
        else if (sym === ';') matters.push(v);
        else if (sym === '!') energies.push(v);
        else if (sym === '=') times.push(v);
        else if (sym === '@') methods.push(v);
      }
      continue;
    }
    i += 1;
  }
  const hasAny = Boolean(targets.length || spaces.length || matters.length || energies.length || times.length || methods.length || pSegs.length >= 2);
  return { isPmest: hasAny, raw, personality, pMajor, pMinor, targets, spaces, matters, energies, times, methods, role };
}

function resolveVshEffectivePmestFlags(settings) {
  const s = settings || {};
  const preset = s.pmestDisplayPreset || 'facets-target';
  if (preset === 'facets-target') {
    return { showPersonality: false, showTarget: true, showSpace: true, showMatter: true, showEnergy: true, showMethod: false, showRole: false, aliasFirst: false, targetOnly: false };
  }
  if (preset === 'target-matter') {
    return { showPersonality: false, showTarget: true, showSpace: false, showMatter: true, showEnergy: false, showMethod: false, showRole: false, aliasFirst: false, targetOnly: false };
  }
  if (preset === 'all-facets') {
    return { showPersonality: false, showTarget: true, showSpace: true, showMatter: true, showEnergy: true, showMethod: true, showRole: false, aliasFirst: false, targetOnly: false };
  }
  if (preset === 'target-only') {
    return { showPersonality: false, showTarget: true, showSpace: false, showMatter: false, showEnergy: false, showMethod: false, showRole: false, aliasFirst: false, targetOnly: true };
  }
  if (preset === 'alias-first') {
    return { showPersonality: Boolean(s.pmestShowPersonality), showTarget: s.pmestShowTarget !== false, showSpace: Boolean(s.pmestShowSpace), showMatter: s.pmestShowMatter !== false, showEnergy: s.pmestShowEnergy !== false, showMethod: Boolean(s.pmestShowMethod), showRole: Boolean(s.pmestShowRole), aliasFirst: true, targetOnly: false };
  }
  return { showPersonality: Boolean(s.pmestShowPersonality), showTarget: s.pmestShowTarget !== false, showSpace: Boolean(s.pmestShowSpace), showMatter: s.pmestShowMatter !== false, showEnergy: s.pmestShowEnergy !== false, showMethod: Boolean(s.pmestShowMethod), showRole: Boolean(s.pmestShowRole), aliasFirst: false, targetOnly: false };
}

function parseVshAssetName(item, settings) {
  const s = settings || {};
  const raw = String((item && (item.basename || item.displayTitle)) || '');
  const ext = String((item && item.ext) || '').toLowerCase();
  const lowRaw = raw.toLowerCase();
  if (!raw || VSH_ASSET_PROTECTED_BASENAMES.has(lowRaw) || VSH_ASSET_STRUCTURAL_PREFIXES.some((p) => lowRaw.startsWith(p))) {
    return { isAssetShortenable: false, raw, stages: [], core: raw };
  }
  if (parseVshPmestFileName(raw).isPmest) {
    return { isAssetShortenable: false, raw, stages: [], core: raw };
  }
  const isNonMd = Boolean(ext && ext !== 'md');
  if (!isNonMd && !raw.startsWith(',.')) {
    return { isAssetShortenable: false, raw, stages: [], core: raw };
  }

  const stripExt = s.assetStripExtPrefix !== false;
  const stripCourse = s.assetStripCoursePrefix !== false;
  const stripAuthor = s.assetStripAuthorMeta !== false;
  const stripDate = s.assetStripDateMeta !== false;
  const showStage = s.assetShowStageBadge !== false;
  const cleanSep = s.assetCleanUnderscores !== false;

  let work = raw;
  let extPrefix = '';
  if (stripExt) {
    const mExt = work.match(VSH_ASSET_EXT_PREFIX_RE);
    if (mExt) {
      extPrefix = mExt[0];
      work = work.slice(mExt[0].length);
    }
  }
  let coursePrefix = '';
  if (stripCourse) {
    const workLow = work.toLowerCase();
    for (const cand of VSH_ASSET_KNOWN_COURSES) {
      if (workLow.startsWith(cand.toLowerCase()) && work.length > cand.length) {
        const nextCh = work[cand.length];
        if (nextCh === '_' || nextCh === '-' || nextCh === '.' || nextCh === ' ') {
          coursePrefix = work.slice(0, cand.length);
          work = work.slice(cand.length + 1);
          break;
        }
      }
    }
    if (coursePrefix && /cad/i.test(coursePrefix)) {
      work = work.replace(/(^|[_\-.\s])CAD(?=[_\-.\s])/gi, '$1');
    }
  }
  const isCodeStyle = !work.includes('_') && work.includes('.') && ['py', 'mjs', 'js', 'ts', 'yaml', 'yml', 'json', 'bat', 'vbs', 'ps1', 'xml', 'html', 'css', 'md'].includes(ext);
  const stages = [];
  const seenWeeks = new Set();
  const pushStage = (lbl) => {
    const norm = String(lbl || '').trim();
    if (norm && !stages.some((x) => x.toLowerCase() === norm.toLowerCase())) stages.push(norm);
  };
  const pushWeekStage = (a, b) => {
    const na = Number(a);
    const nb = b != null ? Number(b) : null;
    if (!(na >= 1 && na <= 20)) return;
    if (seenWeeks.has(na) && (nb == null || seenWeeks.has(nb))) return;
    seenWeeks.add(na);
    if (nb != null) seenWeeks.add(nb);
    pushStage(nb != null ? `w${na}-${nb}` : `w${na}`);
  };

  if (isCodeStyle) {
    const segs = work.split('.').filter(Boolean);
    const kept = [];
    for (const seg of segs) {
      if (stripAuthor && VSH_AUTHOR_TOKEN_RE.test(seg)) continue;
      if (stripDate && /^(?:20\d{6}|20\d{2}-\d{2}-\d{2})$/.test(seg)) continue;
      if (showStage && VSH_STAGE_WEEK_RE.test(seg)) {
        const mw = seg.match(VSH_STAGE_WEEK_RE);
        pushWeekStage(mw[1], mw[2]);
        continue;
      }
      if (showStage && VSH_STAGE_HW_RE.test(seg)) {
        pushStage(seg.toUpperCase());
        continue;
      }
      if (showStage && VSH_STAGE_CH_RE.test(seg)) {
        pushStage(seg.toLowerCase());
        continue;
      }
      kept.push(seg);
    }
    const core = kept.length > 0 ? kept.join('.') : work;
    return { isAssetShortenable: core !== raw || stages.length > 0, raw, stages, core };
  }

  const rawTokens = work
    .replace(/\.((?:20\d{6}|20\d{2}-\d{2}-\d{2}|26\d{4}))(?=\.|$)/gi, '_$1')
    .split(/[_\s]+/)
    .filter(Boolean);
  const nonDate = [];
  const dates = [];
  const milestones = [];
  for (let idx = 0; idx < rawTokens.length; idx += 1) {
    const tok = rawTokens[idx];
    const low = tok.toLowerCase();
    if (VSH_DATE6_RE.test(tok) && idx + 1 < rawTokens.length && /^\d{6}$/.test(rawTokens[idx + 1])) {
      dates.push(`${tok} ${rawTokens[idx + 1].slice(0, 2)}:${rawTokens[idx + 1].slice(2, 4)}`);
      idx += 1;
      continue;
    }
    if (VSH_DATE8_RE.test(tok) || VSH_DATE_DASH_RE.test(tok) || VSH_DATE6_RE.test(tok)) {
      dates.push(tok);
      continue;
    }
    if (stripAuthor && VSH_AUTHOR_TOKEN_RE.test(tok)) continue;
    if (stripCourse && coursePrefix && /cad/i.test(coursePrefix) && low === 'cad') continue;
    if (showStage && VSH_STAGE_WEEK_RE.test(tok)) {
      const mw = tok.match(VSH_STAGE_WEEK_RE);
      pushWeekStage(mw[1], mw[2]);
      continue;
    }
    if (showStage && VSH_STAGE_WEEK_ALT_RE.test(tok)) {
      const mwa = tok.match(VSH_STAGE_WEEK_ALT_RE);
      if (mwa[1]) pushWeekStage(mwa[1], null);
      else if (mwa[2]) pushWeekStage(mwa[2], mwa[3] || null);
      continue;
    }
    if (showStage && VSH_STAGE_HW_RE.test(tok)) {
      pushStage(tok.toUpperCase());
      continue;
    }
    if (showStage && VSH_STAGE_CH_RE.test(tok)) {
      pushStage(low);
      continue;
    }
    if (showStage && VSH_STAGE_MILESTONES.has(low)) {
      milestones.push(tok);
      continue;
    }
    nonDate.push(tok);
  }
  if (nonDate.length > 0 && milestones.length > 0) {
    for (const ms of milestones) pushStage(ms);
  } else if (milestones.length > 0) {
    nonDate.push(...milestones);
  }
  const coreList = [...nonDate];
  const coreLen = coreList.join('').replace(/[^0-9A-Za-z가-힣]/g, '').length;
  if ((!stripDate || coreLen < 2) && dates.length > 0) coreList.push(...dates);
  const joinChar = cleanSep ? ' ' : '_';
  let core = coreList.join(joinChar).replace(/^[\s._-]+|[\s._-]+$/g, '');
  if (!core && stages.length === 0) core = cleanSep ? raw.replace(/_/g, ' ') : raw;
  const finalPlain = stages.length > 0 ? (core ? `[${stages.join('·')}] ${core}` : `[${stages.join('·')}]`) : core;
  const isShortened = finalPlain !== raw || Boolean(extPrefix) || Boolean(coursePrefix) || stages.length > 0;
  return { isAssetShortenable: isShortened, raw, stages, core };
}

const VSH_CONTEXT_SLUG_ALIASES = {
  fiction: ['fict', 'fiction'],
  fict: ['fict', 'fiction'],
  projects: ['proj', 'projects'],
  science: ['sci', 'science'],
  'natural-science': ['n_sci', 'natural-science'],
  'formal-science': ['f_sci', 'formal-science'],
  'applied-science': ['a_sci', 'applied-science'],
  'social-science': ['s_sci', 'social-science'],
  youtube: ['youtube'],
  cs: ['cs'],
  domains: ['domains', 'spaces'],
  spaces: ['spaces', 'domains'],
};

function vshNormFacetToken(val) {
  return String(val || '')
    .trim()
    .replace(/^[#{};~!@=\[\]]+|[}\]]+$/g, '')
    .toLowerCase()
    .replace(/_/g, '-');
}

function vshCollectContextSlugs(folderRel, portal) {
  const set = new Set();
  const addSlug = (raw) => {
    const clean = String(raw || '').trim().replace(/^\d+(?:-\d+)?\./, '').toLowerCase();
    if (!clean) return;
    const norm = clean.replace(/_/g, '-');
    set.add(clean);
    set.add(norm);
    const aliases = VSH_CONTEXT_SLUG_ALIASES[clean] || VSH_CONTEXT_SLUG_ALIASES[norm];
    if (aliases) {
      for (const a of aliases) {
        set.add(a);
        set.add(a.replace(/_/g, '-'));
      }
    }
  };
  const logical = vshToLogicalRel(folderRel || '');
  if (logical) {
    for (const seg of logical.split('/').filter(Boolean)) addSlug(seg);
  }
  if (portal) addSlug(portal);
  return set;
}

function computeVshGroupElideMeta(items) {
  const list = Array.isArray(items) ? items : [];
  const constantTargets = new Set();
  const constantSpaces = new Set();
  if (list.length < 4) return { constantTargets, constantSpaces };
  let firstTarget = null;
  let allSameTarget = true;
  let firstSpace = null;
  let allSameSpace = true;
  for (const it of list) {
    const rawBase = String((it && (it.basename || it.displayTitle || it.name)) || '');
    const p = parseVshPmestFileName(rawBase);
    if (!p.isPmest) {
      allSameTarget = false;
      allSameSpace = false;
      break;
    }
    const t0 = p.targets.length === 1 ? vshNormFacetToken(p.targets[0]) : '';
    if (!t0) allSameTarget = false;
    else if (firstTarget === null) firstTarget = t0;
    else if (firstTarget !== t0) allSameTarget = false;

    const validSpaces = p.spaces.filter((sp) => !/^20\d{2}-\d{2}-\d{2}/.test(sp));
    const s0 = validSpaces.length === 1 ? vshNormFacetToken(validSpaces[0]) : '';
    if (!s0) allSameSpace = false;
    else if (firstSpace === null) firstSpace = s0;
    else if (firstSpace !== s0) allSameSpace = false;

    if (!allSameTarget && !allSameSpace) break;
  }
  if (allSameTarget && firstTarget) constantTargets.add(firstTarget);
  if (allSameSpace && firstSpace) constantSpaces.add(firstSpace);
  return { constantTargets, constantSpaces };
}

function vshJoinDisplayParts(parts, joiner) {
  if (!Array.isArray(parts) || parts.length === 0) return '';
  if (parts[0].kind === 'elided-cont') {
    const rest = parts.slice(1).map((p) => p.text).join(joiner);
    return rest ? `${parts[0].text} ${rest}` : parts[0].text;
  }
  return parts.map((p) => p.text).join(joiner);
}

function filterVshRedundantChips(item, disp, elideCtx, prevRenderedChipKey = '') {
  const rawChips = Array.isArray(item && item.chips) ? item.chips : [];
  if (!rawChips.length) return { chips: [], chipSig: '' };

  const covered = new Set();
  const addWords = (str) => {
    const s = vshNormFacetToken(str);
    if (!s) return;
    covered.add(s);
    const tail = s.includes('/') ? s.split('/').pop() : s;
    if (tail) covered.add(tail);
    for (const tok of s.split(/[-_+/\s.,:]+/)) {
      if (tok && tok.length >= 2) covered.add(tok);
    }
  };

  if (elideCtx) {
    for (const sl of vshCollectContextSlugs(elideCtx.folderRel || '', elideCtx.portal || '')) {
      addWords(sl);
    }
    const ag = elideCtx.activeGroup;
    if (ag && ag.rawKey) {
      addWords(String(ag.rawKey).replace(/^(?:[mr]:|w-)/, ''));
    }
    if (elideCtx.groupConstantTargets) {
      for (const t of elideCtx.groupConstantTargets) addWords(t);
    }
    if (elideCtx.groupConstantSpaces) {
      for (const sp of elideCtx.groupConstantSpaces) addWords(sp);
    }
  }

  const titleParts = (disp && Array.isArray(disp.logicalParts) && disp.logicalParts.length > 0)
    ? disp.logicalParts
    : ((disp && Array.isArray(disp.parts)) ? disp.parts : []);
  for (const part of titleParts) {
    if (!part || part.kind === 'elided-cont') continue;
    addWords(part.rawVal || part.text || '');
  }

  const kept = [];
  for (const ch of rawChips) {
    const norm = vshNormFacetToken(ch);
    if (!norm) continue;
    const tail = norm.includes('/') ? norm.split('/').pop() : norm;
    const subToks = tail.split(/[-_+\s.,:]+/).filter((t) => t.length >= 2);
    const isRedundant = (
      covered.has(norm) ||
      (tail && covered.has(tail)) ||
      (subToks.length > 0 && subToks.every((t) => covered.has(t)))
    );
    if (!isRedundant) kept.push(ch);
  }
  const capped = kept.slice(0, 3);
  const chipSig = capped.map((c) => vshNormFacetToken(c)).join('|');
  if (disp && disp.isElidedCont && chipSig && prevRenderedChipKey && chipSig === prevRenderedChipKey) {
    return { chips: [], chipSig };
  }
  return { chips: capped, chipSig };
}

function formatVshItemDisplay(item, settings, elideCtx = null) {
  const s = settings || {};
  const defaultText = String((item && (item.displayTitle || item.basename || item.name)) || '');
  const rawBase = String((item && (item.basename || item.displayTitle)) || '');
  const parsed = parseVshPmestFileName(rawBase);
  const autoElideOn = Boolean(elideCtx) && s.pmestAutoElideRedundant !== false;
  const activeGroup = elideCtx && elideCtx.activeGroup ? elideCtx.activeGroup : null;

  if (!parsed.isPmest) {
    if (isVshAssetShortenActive(s)) {
      const ap = parseVshAssetName(item, s);
      if (ap.isAssetShortenable) {
        const showSym = s.pmestShowSymbols !== false;
        const stages = Array.isArray(ap.stages) ? ap.stages.slice() : [];
        let filteredStages = stages;
        if (autoElideOn && activeGroup && activeGroup.mode === 'week' && activeGroup.rawKey) {
          const wkNum = String(activeGroup.rawKey).replace(/^w-/, '');
          const wkRx = new RegExp(`^w0?${wkNum}$`, 'i');
          const reduced = stages.filter((st) => !wkRx.test(String(st).trim()));
          if (reduced.length > 0 || ap.core) filteredStages = reduced;
        }
        const parts = [];
        if (filteredStages.length > 0) {
          const badgeBody = filteredStages.join('·');
          parts.push({ kind: 'asset-badge', rawVal: badgeBody, normKey: `asset-badge:${vshNormFacetToken(badgeBody)}`, text: showSym ? `[${badgeBody}]` : badgeBody });
        }
        if (ap.core) {
          parts.push({ kind: 'asset-core', rawVal: ap.core, normKey: `asset-core:${vshNormFacetToken(ap.core)}`, text: ap.core });
        }
        if (parts.length > 0) {
          const joiner = showSym ? ' ' : ' · ';
          return { text: vshJoinDisplayParts(parts, joiner), parts, logicalParts: parts, isFiltered: true, isElidedCont: false, fullTitle: defaultText };
        }
      }
    }
    return { text: defaultText, parts: null, logicalParts: null, isFiltered: false, isElidedCont: false, fullTitle: defaultText };
  }
  if (!isVshPmestShortenActive(s)) {
    return { text: defaultText, parts: null, logicalParts: null, isFiltered: false, isElidedCont: false, fullTitle: defaultText };
  }
  const flags = resolveVshEffectivePmestFlags(s);
  const showSym = s.pmestShowSymbols !== false;
  const cleanSep = Boolean(s.pmestCleanUnderscores);
  const tidy = (v) => (cleanSep ? String(v).replace(/_/g, ' ') : String(v));
  const joiner = showSym ? ' ' : ' · ';

  if (flags.aliasFirst && item && item.firstAlias) {
    const parts = [];
    if (flags.showTarget && parsed.targets.length > 0) {
      for (const t of parsed.targets) parts.push({ kind: 'target', rawVal: t, normKey: `target:${vshNormFacetToken(t)}`, text: showSym ? `{${tidy(t)}}` : tidy(t) });
    }
    parts.push({ kind: 'alias', rawVal: item.firstAlias, normKey: `alias:${vshNormFacetToken(item.firstAlias)}`, text: item.firstAlias });
    return { text: parts.map((p) => p.text).join(' '), parts, logicalParts: parts, isFiltered: true, isElidedCont: false, fullTitle: defaultText };
  }

  // Standalone (no elideCtx or auto-elide disabled): 100% backward-compatible output
  if (!autoElideOn) {
    const parts = [];
    if (flags.showPersonality && parsed.personality) {
      parts.push({ kind: 'personality', text: showSym ? `,${tidy(parsed.personality)}` : tidy(parsed.personality.replace(/,,/g, '/')) });
    }
    if (flags.showTarget) {
      for (const t of parsed.targets) parts.push({ kind: 'target', text: showSym ? `{${tidy(t)}}` : tidy(t) });
    }
    if (!flags.targetOnly || parts.length === 0) {
      if (flags.showSpace) for (const sp of parsed.spaces) parts.push({ kind: 'space', text: showSym ? `~${tidy(sp)}` : tidy(sp) });
      if (flags.showMatter || (flags.targetOnly && parts.length === 0)) for (const m of parsed.matters) parts.push({ kind: 'matter', text: showSym ? `;${tidy(m)}` : tidy(m) });
      if (flags.showEnergy) for (const en of parsed.energies) parts.push({ kind: 'energy', text: showSym ? `!${tidy(en)}` : tidy(en) });
      if (Array.isArray(parsed.times) && parsed.times.length > 0) for (const tm of parsed.times) parts.push({ kind: 'time', text: showSym ? `=${tidy(tm)}` : tidy(tm) });
      if (flags.showMethod) for (const mt of parsed.methods) parts.push({ kind: 'method', text: showSym ? `@${tidy(mt)}` : tidy(mt) });
      if (flags.showRole && parsed.role) parts.push({ kind: 'role', text: `.${parsed.role}` });
    }
    if (parts.length === 0) {
      const fb = parsed.matters[0] || parsed.spaces[0] || parsed.energies[0] || (parsed.times && parsed.times[0]) || parsed.methods[0] || parsed.pMinor || parsed.pMajor || rawBase;
      parts.push({ kind: 'matter', text: tidy(fb) });
    }
    return { text: parts.map((p) => p.text).join(joiner), parts, logicalParts: parts, isFiltered: true, isElidedCont: false, fullTitle: defaultText };
  }

  // Layer [2]: Context / Active Group / Constant-Facet Redundant Elision + Legacy Date Split + Prefix Peel
  const contextSlugs = vshCollectContextSlugs(elideCtx.folderRel || '', elideCtx.portal || '');
  const groupConstTargets = elideCtx.groupConstantTargets instanceof Set ? elideCtx.groupConstantTargets : new Set();
  const groupConstSpaces = elideCtx.groupConstantSpaces instanceof Set ? elideCtx.groupConstantSpaces : new Set();
  const agMode = activeGroup && activeGroup.mode ? activeGroup.mode : '';
  const agRaw = activeGroup && activeGroup.rawKey ? String(activeGroup.rawKey) : '';
  const agNorm = vshNormFacetToken(agRaw.replace(/^(?:[mr]:|w-)/, ''));

  const effectiveTimes = Array.isArray(parsed.times) ? parsed.times.slice() : [];
  const prefixPool = new Set(contextSlugs);
  for (const t of parsed.targets) prefixPool.add(vshNormFacetToken(t));
  if (agNorm && ['target', 'space', 'course', 'discipline'].includes(agMode)) prefixPool.add(agNorm);

  const processedMatters = [];
  for (const rawM of parsed.matters) {
    let mWork = String(rawM || '').trim();
    const mLegacyDate = mWork.match(/-(20\d{2}-\d{2}(?:-\d{2})?)$/);
    if (mLegacyDate && mLegacyDate.index > 0) {
      const stemOnly = mWork.slice(0, mLegacyDate.index).trim();
      const dateTok = mLegacyDate[1];
      if (stemOnly) {
        mWork = stemOnly;
        if (!effectiveTimes.includes(dateTok)) effectiveTimes.push(dateTok);
      }
    }
    const mPref = mWork.match(/^([A-Za-z0-9]+)[-_](.{2,})$/);
    if (mPref && prefixPool.has(vshNormFacetToken(mPref[1]))) {
      mWork = mPref[2];
    } else {
      const mPref2 = mWork.match(/^([A-Za-z0-9]+_[A-Za-z0-9]+)[-_](.{2,})$/);
      if (mPref2 && prefixPool.has(vshNormFacetToken(mPref2[1]))) {
        mWork = mPref2[2];
      }
    }
    if (mWork) processedMatters.push(mWork);
  }

  const candidates = [];
  const pushCand = (kind, rawVal, text, redundant) => {
    const normVal = vshNormFacetToken(rawVal);
    candidates.push({ kind, rawVal, normVal, normKey: `${kind}:${normVal}`, text, redundant: Boolean(redundant) });
  };

  if (flags.showPersonality && parsed.personality) {
    const pNorm = vshNormFacetToken(parsed.pMinor || parsed.pMajor);
    const red = contextSlugs.has(pNorm) || (agMode === 'discipline' && agNorm && pNorm === agNorm);
    pushCand('personality', parsed.personality, showSym ? `,${tidy(parsed.personality)}` : tidy(parsed.personality.replace(/,,/g, '/')), red);
  }
  if (flags.showTarget) {
    for (const t of parsed.targets) {
      const tn = vshNormFacetToken(t);
      const red = contextSlugs.has(tn) || (agMode === 'target' && agNorm && tn === agNorm) || groupConstTargets.has(tn);
      pushCand('target', t, showSym ? `{${tidy(t)}}` : tidy(t), red);
    }
  }
  const hasVisibleBeforeBody = candidates.some((c) => !c.redundant);
  if (!flags.targetOnly || !hasVisibleBeforeBody) {
    if (flags.showSpace) {
      for (const sp of parsed.spaces) {
        const sn = vshNormFacetToken(sp);
        const red = contextSlugs.has(sn) || (agMode === 'space' && agNorm && sn === agNorm) || groupConstSpaces.has(sn);
        pushCand('space', sp, showSym ? `~${tidy(sp)}` : tidy(sp), red);
      }
    }
    if (flags.showMatter || (flags.targetOnly && !hasVisibleBeforeBody)) {
      for (const m of processedMatters) {
        const mn = vshNormFacetToken(m);
        const red = agMode === 'matter-topic' && agNorm && mn === agNorm;
        pushCand('matter', m, showSym ? `;${tidy(m)}` : tidy(m), red);
      }
    }
    if (flags.showEnergy) {
      for (const en of parsed.energies) {
        const enn = vshNormFacetToken(en);
        const red = agMode === 'energy-action' && agNorm && enn === agNorm;
        pushCand('energy', en, showSym ? `!${tidy(en)}` : tidy(en), red);
      }
    }
    for (const tm of effectiveTimes) {
      let dispTm = String(tm || '').trim();
      let red = false;
      if ((agMode === 'time-period' || agMode === 'month') && /^20\d{2}-\d{2}$/.test(agRaw)) {
        if (dispTm === agRaw) {
          red = true;
        } else if (dispTm.startsWith(`${agRaw}-`) && dispTm.length >= 10) {
          dispTm = dispTm.slice(5); // '2026-11-09' -> '11-09'
        }
      } else if (agMode === 'week' && agNorm) {
        const wkNum = agNorm.replace(/^w-?/, '');
        if (new RegExp(`^w0?${wkNum}$`, 'i').test(dispTm)) red = true;
      }
      pushCand('time', dispTm, showSym ? `=${tidy(dispTm)}` : tidy(dispTm), red);
    }
    if (flags.showMethod) {
      for (const mt of parsed.methods) {
        const mtn = vshNormFacetToken(mt);
        const red = agMode === 'method-role' && agNorm && mtn === agNorm;
        pushCand('method', mt, showSym ? `@${tidy(mt)}` : tidy(mt), red);
      }
    }
    if (flags.showRole && parsed.role) {
      const rn = vshNormFacetToken(parsed.role);
      const red = agMode === 'method-role' && agNorm && rn === agNorm;
      pushCand('role', parsed.role, `.${parsed.role}`, red);
    }
  }

  let logicalParts = candidates.filter((c) => !c.redundant);
  // Minimum-1-Identifying-Part Invariant
  if (logicalParts.length === 0) {
    const priorityOrder = ['matter', 'time', 'energy', 'target', 'space', 'method', 'role', 'personality'];
    let picked = null;
    for (const k of priorityOrder) {
      picked = candidates.find((c) => c.kind === k);
      if (picked) break;
    }
    if (picked) {
      logicalParts = [picked];
    } else {
      const fb = processedMatters[0] || parsed.matters[0] || parsed.spaces[0] || parsed.energies[0] || effectiveTimes[0] || parsed.methods[0] || parsed.pMinor || parsed.pMajor || rawBase;
      logicalParts = [{ kind: 'matter', rawVal: fb, normVal: vshNormFacetToken(fb), normKey: `matter:${vshNormFacetToken(fb)}`, text: tidy(fb) }];
    }
  }

  // Layer [3]: Consecutive Row ('쭉') Shared Leading Parts Elision ('↳' U+21B3)
  let renderParts = logicalParts;
  let isElidedCont = false;
  const prevLogical = Array.isArray(elideCtx.prevLogicalParts) ? elideCtx.prevLogicalParts : null;
  if (prevLogical && prevLogical.length >= 2 && logicalParts.length >= 2) {
    let sharedLen = 0;
    const maxShared = Math.min(prevLogical.length, logicalParts.length) - 1; // keep >= 1 trailing distinguishing part
    while (
      sharedLen < maxShared &&
      prevLogical[sharedLen] &&
      logicalParts[sharedLen] &&
      prevLogical[sharedLen].kind !== 'elided-cont' &&
      prevLogical[sharedLen].kind === logicalParts[sharedLen].kind &&
      prevLogical[sharedLen].normKey === logicalParts[sharedLen].normKey
    ) {
      sharedLen += 1;
    }
    if (sharedLen >= 1) {
      renderParts = [
        { kind: 'elided-cont', rawVal: '↳', normVal: 'cont', normKey: 'elided-cont:cont', text: '↳' },
        ...logicalParts.slice(sharedLen),
      ];
      isElidedCont = true;
    }
  }

  return {
    text: vshJoinDisplayParts(renderParts, joiner),
    parts: renderParts,
    logicalParts,
    isFiltered: true,
    isElidedCont,
    fullTitle: defaultText,
  };
}

function renderIcon(parentEl, iconName, extraCls = '') {
  const span = parentEl.createSpan({ cls: ('vsh-icon ' + extraCls).trim() });
  try {
    obsidian.setIcon(span, iconName);
    if (!span.querySelector('svg')) {
      obsidian.setIcon(span, 'circle-dot');
    }
  } catch (_e) { /* fallback below */ }
  if (!span.querySelector('svg')) {
    span.innerHTML = FALLBACK_ICON_SVG;
  }
  return span;
}

function renderIconWell(parentEl, iconName, accentHex = '') {
  const well = parentEl.createDiv({ cls: 'vsh-icon-well' });
  if (accentHex) {
    well.style.setProperty('--well-color', accentHex);
    well.style.setProperty('--well-border', `${accentHex}42`);
  }
  try {
    obsidian.setIcon(well, iconName);
  } catch (_e) { /* fallback */ }
  if (!well.querySelector('svg')) {
    well.innerHTML = FALLBACK_ICON_SVG;
  }
  return well;
}

function fileExtIconName(ext) {
  if (ext === 'md') return 'file-text';
  if (ext === 'base') return 'table-2';
  if (ext === 'pdf') return 'file-type';
  if (ext === 'pptx' || ext === 'ppt') return 'presentation';
  if (ext === 'ipynb' || ext === 'py' || ext === 'js' || ext === 'mjs') return 'file-code-2';
  if (ext === 'xlsx' || ext === 'csv') return 'file-spreadsheet';
  if (ext === 'png' || ext === 'jpg' || ext === 'jpeg' || ext === 'webp' || ext === 'svg') return 'image';
  return 'paperclip';
}

function smoothSvgPath(pts) {
  if (!pts.length) return '';
  if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
  let d = `M ${pts[0].x} ${pts[0].y}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[Math.max(0, i - 1)];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[Math.min(pts.length - 1, i + 2)];
    const cp1x = Math.round((p1.x + (p2.x - p0.x) / 6) * 10) / 10;
    const cp1y = Math.round((p1.y + (p2.y - p0.y) / 6) * 10) / 10;
    const cp2x = Math.round((p2.x - (p3.x - p1.x) / 6) * 10) / 10;
    const cp2y = Math.round((p2.y - (p3.y - p1.y) / 6) * 10) / 10;
    d += ` C ${cp1x} ${cp1y}, ${cp2x} ${cp2y}, ${p2.x} ${p2.y}`;
  }
  return d;
}

function parseSimpleConfig(src) {
  const trimmed = (src || '').trim();
  if (!trimmed) return {};
  if (trimmed.startsWith('{')) {
    try {
      return JSON.parse(trimmed);
    } catch (_e) { /* fallthrough */ }
  }
  const out = {};
  for (const line of trimmed.split(/\r?\n/)) {
    const idx = line.indexOf(':');
    if (idx <= 0) continue;
    const k = line.slice(0, idx).trim();
    let v = line.slice(idx + 1).trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) {
      v = v.slice(1, -1);
    }
    out[k] = v;
  }
  return out;
}

function logicalRelPath(p) {
  return p.startsWith(RAW_PREFIX) ? p.slice(RAW_PREFIX.length) : p;
}

function isIgnoredChurnPath(p) {
  if (!p) return true;
  const low = String(p).replace(/\\/g, '/').replace(/^\/+/, '').toLowerCase();
  if (
    low.startsWith('.obsidian/') ||
    low.startsWith('.trash/') ||
    low.startsWith('.smart-env/') ||
    low.startsWith('.git/') ||
    low.includes('/919.logs/') ||
    low.includes('/939.logs/') ||
    low.includes('/949.logs/') ||
    low.includes('/481-999.log/') ||
    low.includes('/_trash') ||
    low.includes('/_superseded/') ||
    low.includes('/.stversions/') ||
    low.includes('/__pycache__/') ||
    low.includes('/.ipynb_checkpoints/') ||
    low.includes('/node_modules/') ||
    low.startsWith('900.maintenance/930.agent/931.session/') ||
    low.startsWith('900.maintenance/910.codey/912.vein/912-008.json/') ||
    low.startsWith('900.maintenance/910.codey/911.test/') ||
    low.startsWith('900.maintenance/920.prompt/921.skill/921-900.log/') ||
    low.startsWith('900.maintenance/920.prompt/921.skill/921-900.logs/')
  ) {
    return true;
  }
  const slash = low.lastIndexOf('/');
  const base = slash >= 0 ? low.slice(slash + 1) : low;
  if (
    base === 'desktop.ini' ||
    base === '.gitkeep' ||
    base === 'thumbs.db' ||
    base === '.ds_store' ||
    base.startsWith('~$') ||
    base.startsWith('_tmp_') ||
    base.startsWith('tmp_pmest_') ||
    base.endsWith('.tmp') ||
    /\.tmp\.\d+$/.test(base) ||
    base.endsWith('.bak') ||
    base.endsWith('.pid') ||
    base.endsWith('.crdownload') ||
    base.endsWith('.pyc') ||
    base.endsWith('.jsonl') ||
    base.endsWith('.sqlite') ||
    base.endsWith('.sqlite-wal') ||
    base.endsWith('.sqlite-shm') ||
    base.endsWith('.db-wal') ||
    base.endsWith('.db-shm')
  ) {
    return true;
  }
  return false;
}

function isStructuralFile(file) {
  const n = file.name;
  if (
    n === 'VAULT.md' ||
    n === 'space.md' ||
    n === 'AGENTS.md' ||
    n === 'CLAUDE.md' ||
    n === 'GEMINI.md' ||
    n === 'CURSOR.md' ||
    n === 'CODEX.md' ||
    n === 'OPENCODE.md' ||
    n === 'GROK.md'
  ) return true;
  if (n.startsWith(',.map.') || n.startsWith(',.base.') || n.startsWith(',.raw.list.')) return true;
  const parentName = file.parent ? file.parent.name : '';
  if (parentName && n === `${parentName}.md`) return true;
  return false;
}

function isHubOrFolderPortalFile(fileOrPath, app) {
  if (!fileOrPath) return false;
  let file = fileOrPath;
  if (typeof fileOrPath === 'string') {
    const norm = fileOrPath.replace(/\\/g, '/').replace(/^\/+/, '');
    if (!norm) return false;
    const resolved = app && app.vault && typeof app.vault.getAbstractFileByPath === 'function'
      ? app.vault.getAbstractFileByPath(norm)
      : null;
    file = resolved || { path: norm };
  }
  if (!file || !file.path) return false;
  const p = String(file.path).replace(/\\/g, '/');
  const ext = String(file.extension || (p.includes('.') ? p.split('.').pop() : '')).toLowerCase();
  if (ext !== 'md') return false;
  if (vshPathStartsWithCi(p, '500.Hub/')) return true;

  const parts = p.split('/');
  const fileName = file.name || parts[parts.length - 1] || '';
  const base = file.basename || fileName.replace(/\.md$/i, '');
  const parentName = (file.parent && file.parent.name) || (parts.length >= 2 ? parts[parts.length - 2] : '');
  if (parentName && base === parentName && !p.startsWith(RAW_PREFIX)) return true;

  try {
    const mc = app && app.metadataCache;
    const cache = mc && typeof mc.getFileCache === 'function' ? mc.getFileCache(file) : null;
    const fm = cache && cache.frontmatter;
    if (fm) {
      const types = Array.isArray(fm.type) ? fm.type : (fm.type ? [fm.type] : []);
      if (types.some((t) => ['folder', 'homepage', 'hub', 'portal'].includes(String(t || '').toLowerCase()))) {
        return true;
      }
      const clsRaw = fm.cssclasses || fm.cssclass;
      const clsList = Array.isArray(clsRaw) ? clsRaw : (clsRaw ? String(clsRaw).split(/\s+/) : []);
      if (clsList.some((c) => /site-hub|homepage|vault-hub/i.test(String(c || '')))) {
        return true;
      }
    }
  } catch (_e) { /* ignore */ }
  return false;
}

function isViewTrackablePath(filePath, fileName, ext, structural, size) {
  if (!filePath || ext !== 'md' || structural) return false;
  if (typeof size === 'number' && size <= 0) return false;
  if (isIgnoredChurnPath(filePath)) return false;
  if (vshPathStartsWithCi(filePath, '500.Hub/')) return false;
  if (filePath.startsWith('900.maintenance/')) {
    if (!filePath.startsWith(RAW_PREFIX)) return false;
  }
  if (fileName && fileName.startsWith(',.tmpl.')) return false;
  return true;
}

function isCorePlanLogicalPath(logical, fileName) {
  if (!logical) return false;
  if (vshPathStartsWithCi(logical, '200.Docket/220.Work/222.Drafts/')) return true;
  const low = (fileName || '').toLowerCase();
  if (
    low === ',tasks;;daily.md' ||
    low === ',tasks;;weekly.md' ||
    low === ',tasks;;monthly.md' ||
    low === ',tasks;;schedule.md' ||
    (low.startsWith(',routine;;00-') && low.endsWith('-today.md'))
  ) {
    return true;
  }
  return false;
}

function isBulkAutoMd(logical, fileName, fm, todayUtcMs) {
  if (!logical || !fileName || !fileName.toLowerCase().endsWith('.md')) return false;
  if (vshPathIncludesCi(logical, '321.Media/') || fileName.toLowerCase().endsWith('.recommend.md')) {
    return true;
  }
  const low = fileName.toLowerCase();
  if (low.startsWith(',tasknote;') && vshPathStartsWithCi(logical, '200.Docket/230.Timeline/')) {
    const status = fm && fm.status ? String(fm.status).toLowerCase() : 'open';
    const archived = fm && fm.archived ? String(fm.archived).toLowerCase() : 'false';
    if (['cancelled', 'done', 'closed'].includes(status) || archived === 'true' || low.endsWith('.cancelled.md')) {
      return true;
    }
    const isRegClass = ['.class.md', '.class-mon.md', '.class-tue.md', '.class-wed.md', '.class-thu.md', '.class-fri.md'].some((s) => low.endsWith(s));
    if (isRegClass) return true;
    const mDue = (fm && fm.due ? String(fm.due).slice(0, 10) : '') || ((fileName.match(/[~;](\d{4}-\d{2}-\d{2})/) || [])[1] || '');
    if (/^\d{4}-\d{2}-\d{2}$/.test(mDue) && todayUtcMs) {
      const dueUtc = Date.UTC(Number(mDue.slice(0, 4)), Number(mDue.slice(5, 7)) - 1, Number(mDue.slice(8, 10)));
      if (dueUtc < todayUtcMs - DAY_MS) return true;
    }
  }
  return false;
}

/* ============================================================================
   FLEXIBLE FILE-NATURE CLASSIFICATION & PRIORITY ENGINE (VSH)
   ============================================================================ */
const PRIMARY_DOC_EXTS = new Set([
  'pdf', 'pptx', 'ppt', 'docx', 'doc', 'hwp', 'hwpx', 'xlsx', 'xls',
  'ipynb', 'stl', 'step', 'stp', 'sldprt', 'sldasm', 'f3d', 'dwg',
]);
const VISUAL_EXTS = new Set(['png', 'jpg', 'jpeg', 'webp', 'gif', 'svg', 'bmp', 'ico', 'avif']);
const AUDIO_VIDEO_EXTS = new Set(['m4a', 'mp3', 'wav', 'flac', 'ogg', 'mp4', 'mov', 'mkv', 'webm']);
const ARCHIVE_EXTS = new Set(['zip', 'rar', '7z', 'tar', 'gz', 'bz2']);
const CODE_DATA_EXTS = new Set(['py', 'js', 'mjs', 'ts', 'bat', 'ps1', 'vbs', 'json', 'jsonl', 'csv', 'tsv', 'txt', 'log', 'xml', 'yaml', 'yml', 'html', 'css', 'pkl', 'npz', 'm']);

const EXTENSION_PRIORITY_ORDER = [
  'pdf', 'pptx', 'ppt', 'docx', 'doc', 'hwpx', 'hwp', 'ipynb', 'xlsx', 'xls',
  'md', 'base', 'canvas', 'stl', 'step', 'sldprt', 'dwg',
  'm4a', 'mp3', 'wav', 'mp4', 'py', 'csv', 'html', 'json', 'zip', 'png', 'jpg', 'jpeg', 'webp',
];

const RX_AI_DUMP_DIR = /\/(?:submission_by_model|canvas_assets|charts_[^/]*|figures|plots|frames|renders|_work|_staging|_build|_ai|cache|logs)\//i;
const RX_AI_SCAFFOLD_MD = /(?:^|[_\-\s.;,])(?:readme|howto|changelog|manifest|handoff|build[_\-]?log|audit|verify|smoke|debug)(?:[_\-\s.;]|$)|사용법|제출검수리포트|검수리포트|자동생성|[;_\-]chunk\d+|^,\.md\.,\.ipynb\./i;
const RX_DELIVERABLE_SIGNAL = /최종|final|제출|submit|통합본|merged|보고서|제안서|주제제안서|발표|과제|hw\d*|term[_\s-]?project|기말|중간|시험|치트시트|완전풀이|도면|컨셉시트|실습|가이드|시간표|실전팩|w\d{1,2}\b/i;
const RX_USER_AUTHOR_SIGNAL = /\b(?:author|draft-by|owner)\b/i;

/* ============================================================================
   SPE-CHAN ADAPTIVE 16-FEATURE FILE SIGNAL-NOISE ENGINE (ZERO-OVERFIT L2 MODEL)
   ============================================================================ */
const SPE_CHAN_DEFAULT_FILTER_MODEL = {
  schema_version: 1,
  noise_threshold: 0.58,
  demote_threshold: 0.38,
  bias: -1.2074,
  weights: {
    f_hidden_tool_dir: 2.8,
    f_pipeline_stage_dir: 2.8,
    f_pipeline_role_token: 1.3877,
    f_numbered_pipeline_combo: 1.0421,
    f_machine_double_ext: 1.5214,
    f_superseded_archive: 2.0498,
    f_untitled_or_stub: 1.6513,
    f_batch_sibling_burst: 1.8438,
    f_folder_naming_outlier: 0.1802,
    f_ai_or_log_frontmatter: 2.8,
    f_non_doc_visual_noise: 2.2987,
    f_missing_vault_id: 0.1,
    f_human_engagement_shield: -2.2,
    f_human_vault_curation: -2.1675,
    f_primary_deliverable_ext: -2.3266,
    f_active_recency_human: -1.4151,
  },
  online_feedback: { token_deltas: {}, path_overrides: { keep: [], hide: [] } },
};
let vshSpeChanFilterModel = SPE_CHAN_DEFAULT_FILTER_MODEL;

const SPE_RX_PIPELINE_DIR = /\/(?:outputs?|artifacts?|logs?|cache|tmp|temp|staging|generated|runs|checkpoints|evals?|ablation|submission_by_model|ppt_model_animation_kit|canvas_assets|charts[^/]*|figures|plots|frames|renders|dist|build|prompts?|scaffolds?)\//i;
const SPE_RX_SUPERSEDED = /\/(?:_superseded|_trash[^/]*|_archive|\.stversions|\.extracted|\.ipynb_converted)\/|(?:^|[_\-.\s])(?:superseded|deprecated|obsolete)(?:$|[_\-.\s])/i;
const SPE_RX_ROLE_TOKEN = /(?:^|[_\-.\s;,])(?:prompt|validation[_\-]?prompt|edit[_\-]?prompt|continuity[_\-]?report|validation|continuity|outline|draft|scaffold|boilerplate|stub|placeholder|smoke|selftest|sync[_\-]?test|dryrun|debug|trace|dump|scratch|sandbox|checkpoint|ablation|preview|chunk\d*|batch\d*|stt|ocr|converted|manifest|changelog|readme|howto|handoff|build[_\-]?log|audit|telemetry|benchmark)(?:$|[_\-.\s;,])|검수리포트|제출검수리포트|사용법|자동생성/gi;
const SPE_RX_NUMBERED_PREFIX = /^(?:chapter|scene|chunk|part|batch|step|iter|run|trial|test|exp|sample|eval|fig|plot|slide|page|frame|drawing|tmp)[_\-\s]?\d+/i;
const SPE_RX_DOUBLE_EXT = /(?:\.(?:jsonl|json|log|raw|tmp|bak|lock|csv|tsv)\.(?:md|txt|log)$|\.tmp\.\d+$|^,\.(?:log|dump|harvest|tmp)\.)/i;
const SPE_RX_UNTITLED_STUB = /^(?:무제(?:\s*\d+)?|untitled(?:\s*\d+)?|new\s*note(?:\s*\d+)?|sync-test-[\d-]+|test[-_]?\d*)$/i;
const SPE_RX_HANGUL = /[가-힣]/;
const SPE_TEMP_EXTS = new Set(['tmp', 'bak', 'lock', 'ini', 'pid', 'pyc', 'pyo', 'swp', 'orig', 'rej']);

function vshSpeSigmoid(z) {
  if (z >= 35) return 1;
  if (z <= -35) return 0;
  return 1 / (1 + Math.exp(-z));
}

function vshIsPmestBase(base) {
  const b = String(base || '');
  if (!b.startsWith(',') || b.startsWith(',.')) return false;
  return b.includes(',,') || /^,(?:tasknote|routine|tasks|goal|source|calendar|certificate|plugin)\b/i.test(b);
}

function vshNormalizeBurstStem(base) {
  const low = String(base || '').toLowerCase().replace(/\d+/g, '#');
  const parts = low.split(/[_\-\s.]+/).filter(Boolean);
  return parts.length >= 2 ? `${parts[0]}_${parts[1]}` : low.slice(0, 14);
}

function loadVshSpeChanFilterModel(app) {
  try {
    const adapter = app && app.vault && app.vault.adapter;
    const basePath = adapter && typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : '';
    if (!basePath) return vshSpeChanFilterModel;
    const fsMod = require('fs');
    const pathMod = require('path');
    const full = pathMod.join(basePath, ...'900.maintenance/910.codey/912.vein/912-008.json'.split('/'), ',.json.spe-chan.file-filter-model.json');
    if (fsMod.existsSync(full)) {
      const parsed = JSON.parse(fsMod.readFileSync(full, 'utf8'));
      if (parsed && parsed.weights && typeof parsed.bias === 'number') {
        vshSpeChanFilterModel = Object.assign({}, SPE_CHAN_DEFAULT_FILTER_MODEL, parsed);
      }
    }
  } catch (_e) { /* keep embedded calibrated model */ }
  return vshSpeChanFilterModel;
}

function loadVshSpeChanGroupingModel(app) {
  try {
    const adapter = app && app.vault && app.vault.adapter;
    const basePath = adapter && typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : '';
    if (!basePath) return vshSpeChanGroupingModel;
    const fsMod = require('fs');
    const pathMod = require('path');
    const full = pathMod.join(basePath, ...'900.maintenance/910.codey/912.vein/912-008.json'.split('/'), ',.json.spe-chan.folder-grouping-model.json');
    if (fsMod.existsSync(full)) {
      const parsed = JSON.parse(fsMod.readFileSync(full, 'utf8'));
      if (parsed && typeof parsed === 'object') {
        const rawFb = parsed.online_feedback || {};
        const mergedOverrides = Object.assign({}, rawFb.user_overrides || {}, rawFb.folder_overrides || {});
        vshSpeChanGroupingModel = Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL, parsed, {
          hard_gates: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.hard_gates, parsed.hard_gates || {}),
          fitness_weights: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.fitness_weights, parsed.fitness_weights || {}),
          ranganathan_base_mu0: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.ranganathan_base_mu0, parsed.ranganathan_base_mu0 || {}),
          theta_matrix: Object.assign({}, VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL.theta_matrix, parsed.theta_matrix || {}),
          folder_priors_cache: Object.assign({}, parsed.folder_priors_cache || {}),
          online_feedback: Object.assign(
            { l2_decay: 0.92, weight_clamp: [-1.2, 1.2], folder_overrides: {}, feedback_log: [] },
            rawFb,
            { folder_overrides: mergedOverrides }
          ),
        });
        if (parsed.canonical_12_macro_domains && typeof parsed.canonical_12_macro_domains === 'object') {
          for (const [domId, stems] of Object.entries(parsed.canonical_12_macro_domains)) {
            VSH_CODE_STEM_TO_MACRO.set(domId, domId);
            if (Array.isArray(stems)) {
              for (const st of stems) VSH_CODE_STEM_TO_MACRO.set(String(st).toLowerCase(), domId);
            }
          }
        }
      }
    }
  } catch (_e) { /* keep embedded calibrated grouping model */ }
  return vshSpeChanGroupingModel;
}

function recordVshGroupingManualPreference(app, folderRel, selectedMode, items, policy) {
  const logical = vshToLogicalRel(folderRel || '');
  if (!logical) return vshSpeChanGroupingModel;
  if (!vshSpeChanGroupingModel.online_feedback) {
    vshSpeChanGroupingModel.online_feedback = { l2_decay: 0.92, weight_clamp: [-1.2, 1.2], folder_overrides: {}, feedback_log: [] };
  }
  const overrides = vshSpeChanGroupingModel.online_feedback.folder_overrides || {};
  const logArr = Array.isArray(vshSpeChanGroupingModel.online_feedback.feedback_log)
    ? vshSpeChanGroupingModel.online_feedback.feedback_log
    : [];
  const list = Array.isArray(items) ? items : [];

  if (selectedMode === 'auto') {
    delete overrides[logical];
  } else {
    overrides[logical] = { mode: selectedMode, ts: Date.now(), n_at_pin: list.length };
    if (selectedMode !== 'none' && list.length >= 5) {
      const ev = evaluateVshFolderGrouping(logical, list, policy, vshSpeChanGroupingModel);
      const autoMode = ev.winner;
      if (ev.candidates && ev.candidates[selectedMode] && ev.candidates[selectedMode].feasible && autoMode !== selectedMode) {
        const eta = 0.04;
        const beta = 0.99;
        const dMax = 0.35;
        const clamp = (v) => Math.max(-dMax, Math.min(dMax, v));
        const phi = ev.phi || [];
        const tMat = vshSpeChanGroupingModel.theta_matrix || {};
        const curPos = Array.isArray(tMat[selectedMode]) ? tMat[selectedMode].slice() : new Array(10).fill(0);
        for (let i = 0; i < Math.min(10, phi.length); i += 1) {
          curPos[i] = Number(clamp(beta * (Number(curPos[i]) || 0) + eta * phi[i]).toFixed(4));
        }
        tMat[selectedMode] = curPos;
        if (autoMode && autoMode !== 'none') {
          const curNeg = Array.isArray(tMat[autoMode]) ? tMat[autoMode].slice() : new Array(10).fill(0);
          for (let i = 0; i < Math.min(10, phi.length); i += 1) {
            curNeg[i] = Number(clamp(beta * (Number(curNeg[i]) || 0) - eta * phi[i]).toFixed(4));
          }
          tMat[autoMode] = curNeg;
        }
        vshSpeChanGroupingModel.theta_matrix = tMat;
      }
    }
    logArr.push({ folder: logical, mode: selectedMode, n: list.length, ts: Date.now() });
    if (logArr.length > 100) logArr.splice(0, logArr.length - 100);
  }
  vshSpeChanGroupingModel.online_feedback.folder_overrides = overrides;
  vshSpeChanGroupingModel.online_feedback.feedback_log = logArr;

  try {
    const adapter = app && app.vault && app.vault.adapter;
    const basePath = adapter && typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : '';
    if (basePath) {
      const fsMod = require('fs');
      const pathMod = require('path');
      const full = pathMod.join(basePath, ...'900.maintenance/910.codey/912.vein/912-008.json'.split('/'), ',.json.spe-chan.folder-grouping-model.json');
      if (fsMod.existsSync(full)) {
        const disk = JSON.parse(fsMod.readFileSync(full, 'utf8'));
        disk.theta_matrix = vshSpeChanGroupingModel.theta_matrix;
        disk.online_feedback = Object.assign({}, disk.online_feedback || {}, vshSpeChanGroupingModel.online_feedback);
        fsMod.writeFileSync(full, JSON.stringify(disk, null, 2) + '\n', 'utf8');
      }
    }
  } catch (_e) { /* keep in-memory preference */ }
  return vshSpeChanGroupingModel;
}

function computeVshSpeChanFolderStats(items) {
  const mdTotal = new Map();
  const mdStructured = new Map();
  const burstMap = new Map();
  const list = Array.isArray(items) ? items : [];
  for (const it of list) {
    if (!it || it.structural) continue;
    const logical = String(it.logical || it.path || '');
    const parts = logical.split('/');
    const parentDir = parts.slice(0, -1).join('/');
    const topFolder = parts.slice(0, 3).join('/');
    const ext = String(it.ext || '').toLowerCase();
    const base = String(it.basename || '');
    const isPmest = vshIsPmestBase(base);
    if (ext === 'md') {
      mdTotal.set(topFolder, (mdTotal.get(topFolder) || 0) + 1);
      if (isPmest || it.hasFileId) mdStructured.set(topFolder, (mdStructured.get(topFolder) || 0) + 1);
    }
    const ctx = detectFolderNatureContext(logical);
    const isNaturalMedia = (VISUAL_EXTS.has(ext) || AUDIO_VIDEO_EXTS.has(ext)) && (ctx === 'audio' || ctx === 'image-gallery');
    if (!(Number(it.viewCount || 0) >= 1) && !it.isPinned && !isPmest && !isNaturalMedia) {
      const stem = vshNormalizeBurstStem(base);
      if (stem.length >= 3) {
        const key = `${parentDir}::${stem}`;
        let arr = burstMap.get(key);
        if (!arr) { arr = []; burstMap.set(key, arr); }
        arr.push(Number(it.mtime || 0));
      }
    }
  }
  const folderPmestRatio = new Map();
  for (const [k, tot] of mdTotal.entries()) {
    if (tot >= 5) folderPmestRatio.set(k, (mdStructured.get(k) || 0) / tot);
  }
  const burstCounts = new Map();
  for (const it of list) {
    if (!it || it.structural) continue;
    const logical = String(it.logical || it.path || '');
    const ext = String(it.ext || '').toLowerCase();
    const base = String(it.basename || '');
    const ctx = detectFolderNatureContext(logical);
    const isNaturalMedia = (VISUAL_EXTS.has(ext) || AUDIO_VIDEO_EXTS.has(ext)) && (ctx === 'audio' || ctx === 'image-gallery');
    if (Number(it.viewCount || 0) >= 1 || it.isPinned || vshIsPmestBase(base) || isNaturalMedia) {
      burstCounts.set(logical, 1);
      continue;
    }
    const parts = logical.split('/');
    const key = `${parts.slice(0, -1).join('/')}::${vshNormalizeBurstStem(base)}`;
    const times = burstMap.get(key);
    if (!times || times.length < 3) {
      burstCounts.set(logical, times ? times.length : 1);
      continue;
    }
    const mt = Number(it.mtime || 0);
    let near = 0;
    for (const t of times) {
      if (Math.abs(t - mt) <= 900000) near += 1;
    }
    burstCounts.set(logical, near);
  }
  return { folderPmestRatio, burstCounts };
}

function scoreVshSpeChanNoise(item, folderStats, modelOverride, nowMs) {
  const model = modelOverride || vshSpeChanFilterModel || SPE_CHAN_DEFAULT_FILTER_MODEL;
  const logical = String((item && (item.logical || item.path)) || '');
  const lowPath = '/' + logical.toLowerCase();
  const name = String((item && item.name) || '');
  const base = String((item && item.basename) || name.replace(/\.[a-z0-9]{1,8}$/i, ''));
  const lowBase = base.toLowerCase();
  const ext = String((item && item.ext) || '').toLowerCase();
  const vc = Math.max(0, Number((item && item.viewCount) || 0));
  const isPinned = Boolean(item && item.isPinned);
  const userEngaged = Boolean(isPinned || vc >= 1);
  const ctx = detectFolderNatureContext(logical);

  const fb = model.online_feedback || {};
  const overrides = fb.path_overrides || {};
  if (Array.isArray(overrides.keep) && overrides.keep.includes(logical)) {
    return { prob: 0.01, isNoise: false, isDemoted: false, reasons: ['user_keep'] };
  }
  if (Array.isArray(overrides.hide) && overrides.hide.includes(logical)) {
    return { prob: 0.99, isNoise: true, isDemoted: true, reasons: ['user_hide'] };
  }

  const parts = logical.split('/');
  const dirParts = parts.slice(0, -1);
  const hiddenSegs = dirParts.filter((seg) =>
    (seg.startsWith('_') || seg.startsWith('.')) &&
    !(ctx === 'image-gallery' && ['_game', '_plugin', '_inbox'].includes(seg.toLowerCase())) &&
    !(ctx === 'audio' && seg.toLowerCase() === '_inbox')
  );
  const f_hidden_tool_dir = hiddenSegs.length ? Math.min(1, 0.75 + 0.25 * (hiddenSegs.length - 1)) : 0;
  const f_pipeline_stage_dir = SPE_RX_PIPELINE_DIR.test(lowPath) ? 1 : 0;

  const inUniMdStt = lowPath.includes('/410-004.md/') && lowBase.endsWith('_stt');
  const roleMatches = inUniMdStt ? null : lowBase.match(SPE_RX_ROLE_TOKEN);
  const roleHits = roleMatches ? roleMatches.length : 0;
  const f_pipeline_role_token = roleHits > 0 ? Math.min(1, 0.75 + 0.25 * (roleHits - 1)) : 0;

  const burstN = folderStats && folderStats.burstCounts ? (folderStats.burstCounts.get(logical) || 1) : 1;
  const f_batch_sibling_burst = burstN >= 3 ? Math.min(1, Math.max(0, (burstN - 2) / 5)) : 0;
  const f_numbered_pipeline_combo =
    SPE_RX_NUMBERED_PREFIX.test(lowBase) &&
    (f_pipeline_role_token > 0 || f_hidden_tool_dir > 0 || f_pipeline_stage_dir > 0 || f_batch_sibling_burst >= 0.4)
      ? 1
      : 0;
  const f_machine_double_ext = SPE_TEMP_EXTS.has(ext) || SPE_RX_DOUBLE_EXT.test(name) ? 1 : 0;
  const f_superseded_archive = SPE_RX_SUPERSEDED.test(lowPath) ? 1 : 0;
  const isTinyMd = ext === 'md' && typeof item.size === 'number' && item.size > 0 && item.size < 80 && !userEngaged;
  const f_untitled_or_stub = SPE_RX_UNTITLED_STUB.test(base.trim()) || isTinyMd ? 1 : 0;

  const isPmest = vshIsPmestBase(base);
  const hasFileId = Boolean(item && item.hasFileId);
  const hasKorean = SPE_RX_HANGUL.test(base);
  const topFolder = parts.slice(0, 3).join('/');
  const pmestRatio = folderStats && folderStats.folderPmestRatio ? (folderStats.folderPmestRatio.get(topFolder) || 0) : 0;
  const isSnakeAscii = /^[a-z0-9_.\-]+$/.test(lowBase) && (lowBase.includes('_') || lowBase.includes('-'));
  let f_folder_naming_outlier = 0;
  if (ext === 'md' && !isPmest && !hasFileId && !(item && item.structural)) {
    if (pmestRatio >= 0.6 && isSnakeAscii && !hasKorean) f_folder_naming_outlier = 1;
    else if (pmestRatio >= 0.75 && !hasKorean) f_folder_naming_outlier = 0.65;
  }

  const isLogDump =
    lowPath.includes('/logs/') ||
    lowPath.includes('/ledger/') ||
    lowBase.endsWith('.latest') ||
    lowBase.endsWith('.jsonl') ||
    lowBase.endsWith('.json') ||
    lowBase.endsWith('.log') ||
    lowBase.startsWith(',.log.');
  const f_ai_or_log_frontmatter = (item && item.fmAiFlag) || isLogDump ? 1 : 0;

  let f_non_doc_visual_noise = 0;
  if (!userEngaged) {
    if (VISUAL_EXTS.has(ext) && ctx !== 'image-gallery') {
      f_non_doc_visual_noise = f_pipeline_stage_dir > 0 || f_hidden_tool_dir > 0 ? 0.85 : 0.55;
    } else if (ARCHIVE_EXTS.has(ext) && ctx !== 'maintenance') {
      f_non_doc_visual_noise = 0.65;
    } else if (['json', 'jsonl', 'log', 'csv'].includes(ext) && (ctx === 'knowledge' || ctx === 'work') && (f_hidden_tool_dir > 0 || f_pipeline_stage_dir > 0)) {
      f_non_doc_visual_noise = 0.85;
    }
  }
  const f_missing_vault_id = ext === 'md' && ctx === 'knowledge' && !hasFileId && !isPmest && !hasKorean ? 0.7 : 0;
  const f_human_engagement_shield = userEngaged ? Math.min(1, 0.8 + 0.1 * vc) : 0;

  let curationPts = 0;
  if (isPmest) curationPts += 0.65;
  if (hasFileId && f_untitled_or_stub === 0 && f_ai_or_log_frontmatter === 0) curationPts += 0.35;
  if ((RX_DELIVERABLE_SIGNAL.test(base) || RX_USER_AUTHOR_SIGNAL.test(base)) && f_superseded_archive === 0 && f_pipeline_role_token === 0) {
    curationPts += 0.55;
  }
  if (hasKorean && ext === 'md' && f_hidden_tool_dir === 0 && f_pipeline_stage_dir === 0 && f_untitled_or_stub === 0) {
    curationPts += 0.35;
  }
  const f_human_vault_curation = Math.min(1, curationPts);
  const f_primary_deliverable_ext =
    PRIMARY_DOC_EXTS.has(ext) && f_superseded_archive === 0 && f_hidden_tool_dir === 0 && !lowPath.includes('submission_by_model') ? 1 : 0;

  const refNow = nowMs || Date.now();
  const ageDays = item && item.mtime > 0 ? Math.max(0, (refNow - item.mtime) / DAY_MS) : 365;
  const isCleanRec =
    f_hidden_tool_dir === 0 &&
    f_machine_double_ext === 0 &&
    f_superseded_archive === 0 &&
    f_pipeline_role_token === 0 &&
    f_untitled_or_stub === 0 &&
    f_ai_or_log_frontmatter === 0;
  const f_active_recency_human = isCleanRec && ageDays <= 14 ? 1 : 0;

  const feats = {
    f_hidden_tool_dir,
    f_pipeline_stage_dir,
    f_pipeline_role_token,
    f_numbered_pipeline_combo,
    f_machine_double_ext,
    f_superseded_archive,
    f_untitled_or_stub,
    f_batch_sibling_burst,
    f_folder_naming_outlier,
    f_ai_or_log_frontmatter,
    f_non_doc_visual_noise,
    f_missing_vault_id,
    f_human_engagement_shield,
    f_human_vault_curation,
    f_primary_deliverable_ext,
    f_active_recency_human,
  };
  const w = model.weights || SPE_CHAN_DEFAULT_FILTER_MODEL.weights;
  let z = typeof model.bias === 'number' ? model.bias : SPE_CHAN_DEFAULT_FILTER_MODEL.bias;
  const reasons = [];
  for (const [k, fv] of Object.entries(feats)) {
    if (!fv) continue;
    const wk = Number(w[k] || 0);
    z += wk * fv;
    if (wk > 0.3 && fv >= 0.4) reasons.push(k);
  }
  const tokenDeltas = fb.token_deltas || {};
  const baseTokens = lowBase.split(/[^a-z0-9가-힣_-]+/).filter(Boolean);
  for (const tk of baseTokens) {
    if (tokenDeltas[tk]) z += Math.max(-1.2, Math.min(1.2, Number(tokenDeltas[tk])));
  }

  let prob = vshSpeSigmoid(z);
  if (userEngaged) prob = Math.min(prob, 0.08);
  const thr = typeof model.noise_threshold === 'number' ? model.noise_threshold : 0.58;
  const demThr = typeof model.demote_threshold === 'number' ? model.demote_threshold : 0.38;
  return {
    prob: Number(prob.toFixed(4)),
    isNoise: prob >= thr,
    isDemoted: prob >= demThr,
    reasons,
  };
}

function detectFolderNatureContext(logical) {
  const low = String(logical || '').toLowerCase();
  if (/(?:^|\/)(?:420\.visuals|423\.gallery|430\.assets|images|gallery)(?:\/|$)/.test(low)) {
    return 'image-gallery';
  }
  if (/(?:^|\/)(?:420-003\.media|410-005\.audio|audio|recordings)(?:\/|$)/.test(low)) {
    return 'audio';
  }
  if (
    vshPathStartsWithCi(
      low,
      '200.Docket/220.Work/222.Drafts/',
      '400.Archive/480.Publish/',
      '400.Archive/410.Library/',
      '300.Field/310.Focus/311.Projects/'
    )
  ) {
    return 'work';
  }
  if (low.startsWith('900.maintenance/910.codey/') || low.startsWith('900.maintenance/920.prompt/')) {
    return 'maintenance';
  }
  return 'knowledge';
}

function classifyFileNature(logical, fileName, ext, fm, viewCount, isPinned, isBulkAuto, mtime, nowMs, folderStats, sizeBytes) {
  const lowPath = String(logical || '').toLowerCase();
  const lowName = String(fileName || '').toLowerCase();
  const e = String(ext || '').toLowerCase();
  const ctx = detectFolderNatureContext(lowPath);
  const vc = Math.max(0, Number(viewCount || 0));
  const userEngaged = Boolean(isPinned || vc >= 1);

  const inAiDumpDir = RX_AI_DUMP_DIR.test('/' + lowPath);
  const inAnimKit = lowPath.includes('/ppt_model_animation_kit/');
  const isPrimaryDocExt = PRIMARY_DOC_EXTS.has(e);
  const isVisualExt = VISUAL_EXTS.has(e);
  const isAudioExt = AUDIO_VIDEO_EXTS.has(e);
  const isArchiveExt = ARCHIVE_EXTS.has(e);
  const isNoteExt = e === 'md' || e === 'base' || e === 'canvas';
  const isCodeDataExt = CODE_DATA_EXTS.has(e);

  const fmAiFlag = Boolean(
    fm && (
      fm.ai_generated === true ||
      String(fm.ai_generated || '').toLowerCase() === 'true' ||
      fm.ai_artifact === true ||
      fm.generated_by
    )
  );
  const isAiMdName = e === 'md' && (RX_AI_SCAFFOLD_MD.test(lowName) || Boolean(isBulkAuto) || fmAiFlag);

  const speChanScore = scoreVshSpeChanNoise(
    {
      logical,
      path: logical,
      name: fileName,
      basename: String(fileName || '').replace(/\.[a-z0-9]{1,8}$/i, ''),
      ext: e,
      viewCount: vc,
      isPinned,
      hasFileId: Boolean(fm && fm.file_id),
      fmAiFlag,
      mtime: Number(mtime || 0),
      size: typeof sizeBytes === 'number' ? sizeBytes : 256,
    },
    folderStats || null,
    vshSpeChanFilterModel,
    nowMs || Date.now()
  );

  let isAiArtifact = false;
  if (!userEngaged) {
    if (speChanScore.isNoise && ctx !== 'maintenance') {
      isAiArtifact = true;
    } else if (inAiDumpDir && !isPrimaryDocExt) {
      isAiArtifact = true;
    } else if (inAiDumpDir && lowPath.includes('/submission_by_model/')) {
      isAiArtifact = true;
    } else if (inAnimKit && !isPrimaryDocExt) {
      isAiArtifact = true;
    } else if (isAiMdName) {
      isAiArtifact = true;
    } else if (ctx === 'work' && isCodeDataExt && (lowPath.includes('/output/') || lowPath.includes('/term_project_') || lowName.startsWith('fig') || lowName.startsWith('plot') || lowName.startsWith('eval_'))) {
      isAiArtifact = true;
    }
  }

  const isVisualNoise = isVisualExt && ctx !== 'image-gallery' && !userEngaged;

  let fileNature = 'other';
  let natureTier = 3;

  if (ctx === 'work') {
    if (isPrimaryDocExt && !isAiArtifact) {
      fileNature = 'assignment-doc';
      natureTier = 5;
    } else if (isNoteExt && !isAiArtifact && userEngaged) {
      fileNature = 'curated-note';
      natureTier = 5;
    } else if (isNoteExt && !isAiArtifact) {
      fileNature = 'curated-note';
      natureTier = 4;
    } else if (isAudioExt) {
      fileNature = 'audio-media';
      natureTier = 3;
    } else if (isCodeDataExt && !isAiArtifact) {
      fileNature = 'data-code';
      natureTier = 3;
    } else if (isArchiveExt) {
      fileNature = 'archive';
      natureTier = 2;
    } else if (isAiArtifact) {
      fileNature = 'ai-artifact';
      natureTier = 1;
    } else if (isVisualExt) {
      fileNature = 'visual-asset';
      natureTier = userEngaged ? 4 : 1;
    } else {
      fileNature = 'other';
      natureTier = 2;
    }
  } else if (ctx === 'image-gallery') {
    if (isVisualExt || e === 'base') {
      fileNature = 'visual-asset';
      natureTier = 5;
    } else if (isNoteExt && !isAiArtifact) {
      fileNature = 'curated-note';
      natureTier = 4;
    } else {
      fileNature = isAiArtifact ? 'ai-artifact' : 'other';
      natureTier = isAiArtifact ? 1 : 2;
    }
  } else if (ctx === 'audio') {
    if (isAudioExt || (isNoteExt && !isAiArtifact) || e === 'pdf') {
      fileNature = isAudioExt ? 'audio-media' : (e === 'pdf' ? 'assignment-doc' : 'curated-note');
      natureTier = 5;
    } else if (isVisualNoise || isAiArtifact) {
      fileNature = isAiArtifact ? 'ai-artifact' : 'visual-asset';
      natureTier = 1;
    } else {
      fileNature = 'other';
      natureTier = 3;
    }
  } else if (ctx === 'maintenance') {
    if ((isNoteExt && !isAiArtifact) || ['py', 'js', 'mjs', 'ts', 'bat', 'ps1'].includes(e)) {
      fileNature = isNoteExt ? 'curated-note' : 'data-code';
      natureTier = 5;
    } else if (['json', 'yaml', 'yml', 'base'].includes(e)) {
      fileNature = 'data-code';
      natureTier = 4;
    } else if (isPrimaryDocExt) {
      fileNature = 'assignment-doc';
      natureTier = 3;
    } else {
      fileNature = isVisualExt ? 'visual-asset' : 'other';
      natureTier = 2;
    }
  } else {
    // knowledge / plan / spaces
    if ((isNoteExt && !isAiArtifact) || e === 'pdf') {
      fileNature = e === 'pdf' ? 'assignment-doc' : 'curated-note';
      natureTier = 5;
    } else if (isPrimaryDocExt) {
      fileNature = 'assignment-doc';
      natureTier = 4;
    } else if (isAudioExt || (isCodeDataExt && !isAiArtifact)) {
      fileNature = isAudioExt ? 'audio-media' : 'data-code';
      natureTier = 3;
    } else if (isArchiveExt) {
      fileNature = 'archive';
      natureTier = 2;
    } else {
      fileNature = isAiArtifact ? 'ai-artifact' : 'visual-asset';
      natureTier = userEngaged ? 4 : 1;
    }
  }

  // Smooth recency bonus (0..240 pts) using explicit filename date when present (immune to daemon bulk-touch mtime)
  const refNow = nowMs || Date.now();
  const explicitDateMs = extractVshCanonicalFileDateMs(fileName || '');
  const effRecencyMs = explicitDateMs > 0 ? explicitDateMs : mtime;
  const ageDays = effRecencyMs > 0 ? Math.max(0, (refNow - effRecencyMs) / DAY_MS) : 365;
  let recencyPts = 0;
  if (ageDays <= 1) recencyPts = 240;
  else if (ageDays <= 3) recencyPts = 215;
  else if (ageDays <= 7) recencyPts = 185;
  else if (ageDays <= 14) recencyPts = 155;
  else if (ageDays <= 30) recencyPts = 115;
  else recencyPts = Math.max(0, Math.round(95 - ageDays * 0.35));

  // Format & assignment deliverable affinity bonus
  let formatPts = 0;
  if (e === 'pdf') formatPts = 46;
  else if (e === 'pptx' || e === 'ppt') formatPts = 36;
  else if (e === 'docx' || e === 'doc' || e === 'hwp' || e === 'hwpx') formatPts = 34;
  else if (e === 'ipynb') formatPts = 30;
  else if (e === 'xlsx' || e === 'xls') formatPts = 24;
  else if (isPrimaryDocExt) formatPts = 22;
  else if (isNoteExt && !isAiArtifact) formatPts = userEngaged ? 40 : 18;

  let signalPts = 0;
  if (isPinned) signalPts += 120;
  if (vc >= 1) signalPts += Math.min(50, 20 + vc * 7);
  if (ctx === 'work' && (isPrimaryDocExt || (isNoteExt && !isAiArtifact))) {
    if (RX_DELIVERABLE_SIGNAL.test(lowName)) signalPts += 32;
    if (RX_USER_AUTHOR_SIGNAL.test(fileName || '')) signalPts += 20;
    if (inAnimKit) signalPts -= 18;
    else if (!lowPath.includes('/output/') && !inAiDumpDir) signalPts += 14;
    else if (/\/output\/(?:final|reports|hw\d)/i.test(lowPath)) signalPts += 12;
  }

  const noisePenalty = (!userEngaged && ctx !== 'maintenance' && speChanScore.isDemoted) ? Math.round(speChanScore.prob * 1800) : 0;
  const priorityScore = natureTier * 1000 + recencyPts + formatPts + signalPts - noisePenalty;
  const isHumanFocus = userEngaged || (natureTier >= 4 && !isAiArtifact && !isVisualNoise);

  return {
    fileNature,
    natureTier,
    priorityScore,
    isAiArtifact,
    isVisualNoise,
    isHumanFocus,
    folderContext: ctx,
    noiseProb: speChanScore.prob,
    noiseReasons: speChanScore.reasons,
    isSpeChanNoise: speChanScore.isNoise,
  };
}

function resolveFolderPolicy(portal, folderRel) {
  const p = (portal || '').toLowerCase();
  if (p === 'knowledge') {
    return {
      id: 'portal-knowledge',
      label: '지식 포털 · 조회순 / AI 탐구',
      defaultPreset: 'all',
      presets: [
        { id: 'all', label: '전체', filters: [] },
        { id: 'std', label: '자주 본 지식', filters: ['viewed'] },
        { id: 'ai-explore', label: 'AI 탐구 추천', mode: 'ai-discovery', filters: ['lowView'] },
      ],
      filters: ['viewed', 'lowView', 'active', 'hasTarget', 'recent30'],
      defaultSortBy: 'views',
      defaultSortDir: 'desc',
    };
  }
  if (p === 'projects' || p === 'university') {
    return {
      id: 'portal-projects',
      label: '프로젝트 포털 · 작업지·산출물 우선',
      defaultPreset: 'std',
      presets: [
        { id: 'std', label: '과제·핵심만', filters: ['humanFocus', 'openWork'] },
        { id: 'docs', label: 'PDF·과제자료', filters: ['deliverable', 'openWork'] },
        { id: 'exam', label: '시험·핵심', filters: ['examPrep'] },
        { id: 'all', label: '전체', filters: [] },
      ],
      filters: ['humanFocus', 'deliverable', 'examPrep', 'noAiNoise', 'recent14', 'viewed'],
      defaultSortBy: 'priority',
      defaultSortDir: 'desc',
    };
  }
  if (p === 'spaces') {
    return {
      id: 'portal-spaces',
      label: '스페이스 · 최근 수정 우선',
      defaultPreset: 'all',
      presets: [
        { id: 'all', label: '전체', filters: [] },
        { id: 'std', label: '일일 로그', filters: ['dailyLog'] },
      ],
      filters: ['dailyLog', 'hasTarget', 'active', 'viewed', 'recent14'],
      defaultSortBy: 'mtime',
      defaultSortDir: 'desc',
    };
  }
  if (p) {
    return {
      id: `portal-${p}`,
      label: '허브 포털 · 최근 수정 우선',
      defaultPreset: 'all',
      presets: [
        { id: 'all', label: '전체', filters: [] },
        { id: 'std', label: '저조회 숨김', filters: ['active'] },
      ],
      filters: ['active', 'viewed', 'recent7'],
      defaultSortBy: 'mtime',
      defaultSortDir: 'desc',
    };
  }
  const rel = String(folderRel || '').replace(/^\/+|\/+$/g, '');
  const matched = FOLDER_POLICIES.find((pol) => pol.match.test(rel));
  if (matched) return matched;
  return {
    id: 'default',
    label: '기본 · 최근 수정 우선',
    defaultPreset: 'all',
    presets: [
      { id: 'all', label: '전체', filters: [] },
      { id: 'std', label: '저조회 숨김', filters: ['active'] },
    ],
    filters: ['active', 'viewed', 'recent14'],
    defaultSortBy: 'mtime',
    defaultSortDir: 'desc',
  };
}

function createVshFilterState(policy, overridePreset, opts) {
  const autoOn = !opts || opts.autoFolderFilterEnabled !== false;
  return {
    preset: overridePreset || (autoOn ? ((policy && policy.defaultPreset) || 'all') : 'all'),
    checks: [],
  };
}

function applyVshFilterPreset(presetId) {
  return {
    preset: presetId || 'all',
    checks: [],
  };
}

function toggleVshMultiFilter(state, fid) {
  const cur = state && Array.isArray(state.checks) ? state.checks : [];
  const next = cur.includes(fid) ? cur.filter((x) => x !== fid) : [...cur, fid];
  if (next.length === 0) {
    return { preset: 'all', checks: [] };
  }
  return { preset: null, checks: next };
}

function getEffectiveVshFilterIds(state, policy, opts) {
  if (opts && opts.autoFolderFilterEnabled === false && !opts.isManualOverride) {
    return [];
  }
  let ids = [];
  if (state && Array.isArray(state.checks) && state.checks.length > 0) {
    ids = state.checks;
  } else {
    const pid = (state && state.preset) || (policy && policy.defaultPreset) || 'all';
    if (pid === 'all') ids = [];
    else if (pid === 'ai-explore') ids = ['lowView'];
    else {
      const pdef = policy && Array.isArray(policy.presets) ? policy.presets.find((p) => p.id === pid) : null;
      ids = pdef && Array.isArray(pdef.filters) ? pdef.filters : [];
    }
  }
  if (opts && opts.aiAutoFilterEnabled === false) {
    return ids.filter((fid) => !AI_FILTER_IDS.has(fid));
  }
  return ids;
}

function matchesViewFilter(item, filterMode, opts = {}) {
  const mode = filterMode || 'all';
  if (mode === 'all') return true;
  const minViews = Math.max(1, Number(opts.minActiveViewCount || 1));
  const graceDays = Math.max(0, Number(opts.recentGraceDays != null ? opts.recentGraceDays : 7));
  const nowMs = opts.nowMs || Date.now();
  const todayStr = opts.todayStr || formatEpochToKstDate(nowMs);
  const vc = Number(item.viewCount || 0);
  const refTs = Math.max(item.mtime || 0, item.ctime || 0);
  const aiAutoEnabled = opts.aiAutoFilterEnabled !== false;

  if (mode === 'viewed') return vc >= minViews;
  if (mode === 'unviewed') return vc === 0;
  if (mode === 'lowView') return item.ext === 'md' && vc <= 1;
  if (mode === 'today') return item.dateStr === todayStr || item.ctimeDateStr === todayStr;
  if (mode === 'recent3') return refTs > 0 && nowMs - refTs <= 3 * DAY_MS;
  if (mode === 'recent7') return refTs > 0 && nowMs - refTs <= 7 * DAY_MS;
  if (mode === 'recent14' || mode === 'recent') return refTs > 0 && nowMs - refTs <= 14 * DAY_MS;
  if (mode === 'recent30') return refTs > 0 && nowMs - refTs <= 30 * DAY_MS;
  if (mode === 'corePlan') return Boolean(item.isCorePlan || item.isPinned || vc >= minViews);
  if (mode === 'upcoming') return Boolean(item.isUpcomingDue);
  if (mode === 'openWork') return Boolean(item.isOpenWork);
  if (mode === 'hasTarget') return Boolean(item.hasTarget);
  if (mode === 'dailyLog') return Boolean(item.isDailyLog);
  if (mode === 'examPrep') return Boolean(item.isExamPrep);
  if (mode === 'humanFocus') {
    if (!aiAutoEnabled) return true;
    if (opts.explicitExt && item.ext === opts.explicitExt) return true;
    if (item.isPinned || vc >= minViews) return true;
    if (typeof item.isHumanFocus === 'boolean') return item.isHumanFocus;
    return !item.isAiArtifact && !item.isVisualNoise && (PRIMARY_DOC_EXTS.has(item.ext) || item.ext === 'md' || item.ext === 'base');
  }
  if (mode === 'noAiNoise') {
    if (!aiAutoEnabled) return true;
    if (opts.explicitExt && item.ext === opts.explicitExt) return true;
    if (item.isPinned || vc >= minViews) return true;
    return !item.isAiArtifact && !item.isVisualNoise;
  }
  if (mode === 'baseOnly') return item.ext === 'base';
  if (mode === 'pdfOnly') return item.ext === 'pdf';
  if (mode === 'deliverable') {
    if (!aiAutoEnabled) return PRIMARY_DOC_EXTS.has(item.ext);
    return PRIMARY_DOC_EXTS.has(item.ext) && !item.isAiArtifact;
  }
  if (mode === 'docsOnly') {
    const isDocExt = PRIMARY_DOC_EXTS.has(item.ext) || item.ext === 'md' || item.ext === 'base';
    if (!aiAutoEnabled) return isDocExt;
    return isDocExt && !item.isAiArtifact;
  }
  if (mode === 'mediaOnly') {
    return ['png', 'jpg', 'jpeg', 'webp', 'svg', 'gif', 'mp3', 'wav', 'm4a', 'mp4', 'mov'].includes(item.ext);
  }
  if (mode === 'codeOnly') {
    return ['py', 'js', 'mjs', 'ts', 'bat', 'ps1', 'vbs', 'xml', 'json', 'yaml', 'yml', 'css', 'html'].includes(item.ext);
  }
  if (mode === 'skillOnly') {
    return item.ext === 'md' && (item.logical.includes('/921.skill/') || item.logical.includes('/922.baking/') || item.nameLow.startsWith(',.'));
  }
  if (mode === 'active') {
    if (item.ext !== 'md') return true;
    if (vc >= minViews) return true;
    if (item.isPinned || item.isCorePlan) return true;
    if (item.isBulkAutoMd) return false;
    if (graceDays > 0 && item.mtime && nowMs - item.mtime <= graceDays * DAY_MS) {
      return true;
    }
    return false;
  }
  return true;
}

function sortFileItems(list, sortBy, sortDir = 'desc', shortenPmest = false, sortOpts = {}) {
  const dir = sortDir === 'asc' ? 1 : -1;
  const key = sortBy || 'mtime';
  const refNowMs = (sortOpts && sortOpts.nowMs) || Date.now();
  const groupByCourse = !sortOpts || sortOpts.groupByCourseEnabled !== false;
  const settingsObj = (sortOpts && sortOpts.settings) || null;
  const isManualSort = Boolean(sortOpts && sortOpts.isManualSort);
  const autoSortOn = !sortOpts || sortOpts.folderAutoSortEnabled !== false;

  // Invariant (5): Sequential numbered folders (rho_seq >= 0.65) auto-sort natural ascending when no manual sort override
  if (!isManualSort && autoSortOn && (!sortOpts || sortOpts.autoSequential !== false) && (key === 'mtime' || key === 'priority') && vshIsSequentialFolder(list)) {
    return [...list].sort((a, b) => vshNaturalTitleCompare(a, b));
  }

  const dateMetaMap = new Map();
  for (const it of list) {
    dateMetaMap.set(it, vshBuildRecencyMeta(it));
  }

  let uniMetaMap = null;
  let isUniList = false;
  let isMultiCourseGroupSort = false;
  if (key === 'priority') {
    uniMetaMap = new Map();
    const detectedCourses = new Set();
    let uniHit = 0;
    for (const it of list) {
      const course = detectVshUniversityCourse(it);
      const cid = course ? course.id : 'other';
      const sched = getVshCourseScheduleMeta(cid, refNowMs);
      const dm = dateMetaMap.get(it);
      const wk = dm ? dm.wk : extractVshItemWeekInfo(it);
      const tier = it.natureTier != null ? Number(it.natureTier) : 3;
      if (course && tier >= 2) {
        detectedCourses.add(course.id);
        uniHit += 1;
      }
      uniMetaMap.set(it, { courseId: cid, courseRank: sched.sortRank, wk, tier });
    }
    isUniList = uniHit > 0;
    isMultiCourseGroupSort = Boolean(groupByCourse && detectedCourses.size >= 2);
  }

  return [...list].sort((a, b) => {
    let cmp = 0;
    if (key === 'priority') {
      if (isUniList && uniMetaMap) {
        const ma = uniMetaMap.get(a);
        const mb = uniMetaMap.get(b);
        if (ma && mb) {
          const aLow = ma.tier <= 1 ? 1 : 0;
          const bLow = mb.tier <= 1 ? 1 : 0;
          if (aLow !== bLow) return (aLow - bLow) * (sortDir === 'asc' ? -1 : 1);
          if (aLow === 0) {
            if (isMultiCourseGroupSort && ma.courseRank !== mb.courseRank) {
              return (ma.courseRank - mb.courseRank) * (sortDir === 'asc' ? -1 : 1);
            }
            if (mb.wk.week !== ma.wk.week) return (mb.wk.week - ma.wk.week) * (sortDir === 'asc' ? -1 : 1);
            if (mb.wk.sub !== ma.wk.sub) return (mb.wk.sub - ma.wk.sub) * (sortDir === 'asc' ? -1 : 1);
            if (mb.wk.weekMin !== ma.wk.weekMin) return (mb.wk.weekMin - ma.wk.weekMin) * (sortDir === 'asc' ? -1 : 1);
            if (!isMultiCourseGroupSort && ma.courseRank !== mb.courseRank) {
              return (ma.courseRank - mb.courseRank) * (sortDir === 'asc' ? -1 : 1);
            }
            if (mb.wk.chapter !== ma.wk.chapter) return (mb.wk.chapter - ma.wk.chapter) * (sortDir === 'asc' ? -1 : 1);
            if (mb.wk.hw !== ma.wk.hw) return (mb.wk.hw - ma.wk.hw) * (sortDir === 'asc' ? -1 : 1);
            if (ma.wk.pairKey === mb.wk.pairKey && ma.wk.isMerged !== mb.wk.isMerged) {
              return ((ma.wk.isMerged ? 1 : 0) - (mb.wk.isMerged ? 1 : 0)) * (sortDir === 'asc' ? -1 : 1);
            }
            if (mb.tier !== ma.tier) return (mb.tier - ma.tier) * (sortDir === 'asc' ? -1 : 1);
          }
        }
      }
      const dma = dateMetaMap.get(a);
      const dmb = dateMetaMap.get(b);
      const sameTier = (a.natureTier != null ? Number(a.natureTier) : 3) === (b.natureTier != null ? Number(b.natureTier) : 3);
      const sameEngage = Boolean(a.isPinned) === Boolean(b.isPinned) && Number(a.viewCount || 0) === Number(b.viewCount || 0);
      if (dma && dmb && dma.expMs > 0 && dmb.expMs > 0 && sameTier && sameEngage && dma.expMs !== dmb.expMs) {
        cmp = dma.expMs - dmb.expMs;
      } else {
        cmp = (a.priorityScore || 0) - (b.priorityScore || 0);
        if (cmp === 0) cmp = compareVshCanonicalRecency(a, b, dateMetaMap);
        if (cmp === 0) cmp = (a.viewCount || 0) - (b.viewCount || 0);
      }
    } else if (key === 'views') {
      cmp = (a.viewCount || 0) - (b.viewCount || 0);
      if (cmp === 0) cmp = (a.lastViewedMs || 0) - (b.lastViewedMs || 0);
      if (cmp === 0) cmp = compareVshCanonicalRecency(a, b, dateMetaMap);
    } else if (key === 'lastViewed') {
      cmp = (a.lastViewedMs || 0) - (b.lastViewedMs || 0);
      if (cmp === 0) cmp = (a.viewCount || 0) - (b.viewCount || 0);
      if (cmp === 0) cmp = compareVshCanonicalRecency(a, b, dateMetaMap);
    } else if (key === 'ctime') {
      cmp = (a.ctime || 0) - (b.ctime || 0);
      if (cmp === 0) cmp = compareVshCanonicalRecency(a, b, dateMetaMap);
    } else if (key === 'size') {
      cmp = (a.size || 0) - (b.size || 0);
      if (cmp === 0) cmp = compareVshCanonicalRecency(a, b, dateMetaMap);
    } else if (key === 'ext') {
      cmp = String(a.ext || '').localeCompare(String(b.ext || ''), 'en');
      if (cmp === 0) cmp = vshNaturalTitleCompare(a, b);
      return sortDir === 'asc' ? cmp : -cmp;
    } else if (key === 'name') {
      const aName = settingsObj && isVshAnyShortenActive(settingsObj)
        ? formatVshItemDisplay(a, settingsObj).text
        : (shortenPmest ? a.shortTitle : a.displayTitle);
      const bName = settingsObj && isVshAnyShortenActive(settingsObj)
        ? formatVshItemDisplay(b, settingsObj).text
        : (shortenPmest ? b.shortTitle : b.displayTitle);
      cmp = String(aName || '').localeCompare(String(bName || ''), 'ko', { numeric: true, sensitivity: 'base' });
      return sortDir === 'asc' ? cmp : -cmp;
    } else if (sortOpts && sortOpts.preferRealMtime) {
      cmp = (a.mtime || 0) - (b.mtime || 0);
      if (cmp === 0) cmp = compareVshCanonicalRecency(a, b, dateMetaMap);
    } else {
      cmp = compareVshCanonicalRecency(a, b, dateMetaMap);
    }
    if (cmp !== 0) return cmp * dir;
    return vshNaturalTitleCompare(a, b);
  });
}

/* ============================================================================
   100.ATLAS HYBRID AI RANDOM DISCOVERY ENGINE (LAYER 1 INSTANT + LAYER 2 OLLAMA)
   ============================================================================ */
const VAULT_DISCIPLINE_LABELS = {
  astro: '천문학',
  bio: '생물학',
  chem: '화학',
  earth: '지구과학',
  phys: '물리학',
  cs: '컴퓨터',
  data: '데이터',
  info: '정보이론',
  logic: '논리학',
  math: '수학',
  opres: 'OR·최적화',
  stat: '통계학',
  syst: '시스템학',
  tcs: '이론전산',
  actuar: '보험수리',
  agri: '농학',
  arch: '건축학',
  bus: '경영학',
  design: '디자인',
  edu: '교육학',
  eng: '공학',
  env: '환경학',
  fcs: '가정·소비',
  health: '보건학',
  law: '법학',
  med: '의학',
  mil: '군사학',
  anthro: '인류학',
  archaeo: '고고학',
  comm: '커뮤니케이션',
  crim: '범죄학',
  cult: '문화학',
  demog: '인구학',
  econ: '경제학',
  geog: '지리학',
  hist: '역사학',
  ir: '국제관계',
  ling: '언어학',
  media: '미디어',
  pol: '정치학',
  psych: '심리학',
  pubadm: '행정학',
  pubpol: '정책학',
  soc: '사회학',
  socwk: '사회복지',
  urban: '도시학',
  arts: '예술',
  lit: '문학',
  philosophy: '철학',
  religion: '종교',
  mythology: '신화',
  occult: '오컬트',
  pseudoscience: '유사과학',
  specialized: '전문지식',
  work: '직업·커리어',
  learning: '학습·역량',
  hobby: '취미·실천',
  friends: '인간관계',
};

const OLLAMA_DISCOVERY_MODELS = ['spark-x2.6-1.7b:latest', 'qwen3.8-4b:latest'];

function mulberry32(seed) {
  let a = (Number(seed) || 1) >>> 0;
  return function () {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function extractVaultDiscipline(logical) {
  const rel = String(logical || '').replace(/^\/+/, '');
  const segs = rel.split('/');
  const dirs = segs.length > 1 ? segs.slice(0, -1) : [];
  if (dirs[0] && dirs[0].toLowerCase() === '100.atlas') {
    if (dirs.length >= 4 && /^11[1-4]\./.test(dirs[2])) {
      return dirs[3];
    }
    if (dirs.length >= 3) {
      return dirs[2];
    }
    if (dirs.length >= 2) {
      return dirs[1];
    }
  }
  return dirs.length ? dirs[dirs.length - 1] : 'general';
}

function getVaultDisciplineLabel(fieldKey) {
  const raw = String(fieldKey || 'general');
  const slug = raw.replace(/^\d+(?:-\d+)?\./, '').toLowerCase();
  if (VAULT_DISCIPLINE_LABELS[slug]) return VAULT_DISCIPLINE_LABELS[slug];
  return slug || raw;
}

function extractDiscoveryTokens(item) {
  const out = [];
  if (Array.isArray(item.chips)) {
    for (const c of item.chips) {
      const t = String(c || '').toLowerCase().trim();
      if (t.length >= 2) out.push(t);
    }
  }
  const titleSrc = String(item.shortTitle || item.displayTitle || item.name || '').toLowerCase();
  const parts = titleSrc.split(/[^a-z0-9가-힣]+/).filter((w) => w.length >= 2);
  for (const w of parts.slice(0, 8)) out.push(w);
  return out;
}

function computeAiDiscoveryPicks(candidates, opts = {}) {
  const nowMs = opts.nowMs || Date.now();
  const maxLowViews = opts.maxLowViews != null ? Number(opts.maxLowViews) : 1;
  const seed = Number(opts.seed || 1);
  const curatedMap = opts.curatedMap instanceof Map ? opts.curatedMap : new Map();
  const allPool = Array.isArray(opts.allPool) && opts.allPool.length ? opts.allPool : candidates;

  // 1. Compute per-discipline exposure stats & user interest tokens from high-view notes
  const fieldStats = new Map();
  const highViewed = [];
  for (const it of allPool) {
    if (!it || it.ext !== 'md') continue;
    const fk = extractVaultDiscipline(it.logical || it.path || '');
    const st = fieldStats.get(fk) || { total: 0, viewSum: 0, unviewed: 0 };
    const vc = Number(it.viewCount || 0);
    st.total += 1;
    st.viewSum += vc;
    if (vc === 0) st.unviewed += 1;
    fieldStats.set(fk, st);
    if (vc >= 2) highViewed.push(it);
  }
  for (const st of fieldStats.values()) {
    st.avgViews = st.total > 0 ? st.viewSum / st.total : 0;
    st.unviewedRatio = st.total > 0 ? st.unviewed / st.total : 1;
  }

  highViewed.sort((a, b) => (b.viewCount || 0) - (a.viewCount || 0));
  const interestTokens = new Set();
  for (const hv of highViewed.slice(0, 25)) {
    for (const tok of extractDiscoveryTokens(hv)) {
      interestTokens.add(tok);
    }
  }

  // 2. Filter to low-view markdown notes & canonically sort by path before seeded PRNG
  const lowPool = (candidates || [])
    .filter((it) => it && it.ext === 'md' && Number(it.viewCount || 0) <= maxLowViews)
    .slice()
    .sort((a, b) => String(a.path || a.logical || '').localeCompare(String(b.path || b.logical || '')));

  if (!lowPool.length) {
    return {
      items: [],
      metaMap: new Map(),
      stats: { totalLowView: 0, uniqueFields: 0, top16Fields: 0, aiCuratedCount: 0 },
    };
  }

  // 3. Score each candidate (Inverse-Exposure Domain Neglect + Forgetting Curve + Richness + Interest Bridge + Serendipity)
  const rng = mulberry32(seed);
  const scored = [];
  const uniqueFieldSet = new Set();

  for (const it of lowPool) {
    const fk = extractVaultDiscipline(it.logical || it.path || '');
    const fLabel = getVaultDisciplineLabel(fk);
    uniqueFieldSet.add(fk);
    const fStat = fieldStats.get(fk) || { total: 1, avgViews: 0, unviewedRatio: 1 };
    const vc = Number(it.viewCount || 0);
    const size = Number(it.size || 0);
    const mtime = Number(it.mtime || it.ctime || 0);
    const ageDays = mtime > 0 ? Math.max(0, (nowMs - mtime) / DAY_MS) : 0;

    const neglectScore =
      3.2 / (1 + fStat.avgViews * 1.5) +
      1.4 * fStat.unviewedRatio +
      0.85 / Math.log2(fStat.total + 2);
    const viewBoost = vc === 0 ? 2.4 : 1.2;
    const ageBoost = Math.min(1.0, ageDays / 45);
    const sizeBoost = size >= 800 ? 0.75 : size > 0 && size < 180 ? -1.8 : 0.2;
    const richBoost = it.hasTarget || (Array.isArray(it.chips) && it.chips.length >= 2) ? 0.45 : 0;

    let bridgeHit = false;
    if (interestTokens.size > 0) {
      for (const tok of extractDiscoveryTokens(it)) {
        if (interestTokens.has(tok)) {
          bridgeHit = true;
          break;
        }
      }
    }
    const bridgeBoost = bridgeHit ? 0.7 : 0;
    const randBoost = rng() * 2.2;
    const totalScore = neglectScore + viewBoost + ageBoost + sizeBoost + richBoost + bridgeBoost + randBoost;

    const curEntry = curatedMap.get(it.path);
    const isAiCurated = Boolean(curEntry);
    let reason = '';
    if (isAiCurated) {
      reason = typeof curEntry === 'string' ? curEntry : String(curEntry.reason || 'AI 탐구 추천');
    } else if (fStat.avgViews < 0.25 && vc === 0) {
      reason = '소외 분야 · 미열람';
    } else if (bridgeHit && vc === 0) {
      reason = '관심 연결 · 미열람';
    } else if (vc === 1 && ageDays >= 14) {
      reason = '망각 복습 · 1회';
    } else if (vc === 0 && ageDays >= 30) {
      reason = `미열람 · ${Math.floor(ageDays)}일 전`;
    } else if (vc === 0) {
      reason = `미탐색 · ${fLabel}`;
    } else {
      reason = '저조회 탐구 · 1회';
    }

    scored.push({
      item: it,
      fieldKey: fk,
      fieldLabel: fLabel,
      score: totalScore,
      reason,
      isAiCurated,
      aiRank: isAiCurated && typeof curEntry === 'object' && curEntry.rank != null ? Number(curEntry.rank) : 999,
    });
  }

  // 4. Stratified Domain Diversity Rerank (AI-curated pinned first -> Phase 1 max 2/field in top 16 -> Phase 2 max 3/field in top 32 -> rest)
  const aiPicks = scored.filter((x) => x.isAiCurated).sort((a, b) => a.aiRank - b.aiRank || b.score - a.score);
  const restPool = scored.filter((x) => !x.isAiCurated).sort((a, b) => b.score - a.score);

  const orderedEntries = [];
  const fieldCounts = new Map();
  for (const entry of aiPicks) {
    orderedEntries.push(entry);
    fieldCounts.set(entry.fieldKey, (fieldCounts.get(entry.fieldKey) || 0) + 1);
  }

  const deferred1 = [];
  for (const entry of restPool) {
    const cnt = fieldCounts.get(entry.fieldKey) || 0;
    if (orderedEntries.length < 16 && cnt < 2) {
      orderedEntries.push(entry);
      fieldCounts.set(entry.fieldKey, cnt + 1);
    } else {
      deferred1.push(entry);
    }
  }

  const deferred2 = [];
  for (const entry of deferred1) {
    const cnt = fieldCounts.get(entry.fieldKey) || 0;
    if (orderedEntries.length < 32 && cnt < 3) {
      orderedEntries.push(entry);
      fieldCounts.set(entry.fieldKey, cnt + 1);
    } else {
      deferred2.push(entry);
    }
  }

  for (const entry of deferred2) {
    orderedEntries.push(entry);
  }

  const metaMap = new Map();
  const top16Fields = new Set();
  const finalItems = [];
  for (let i = 0; i < orderedEntries.length; i++) {
    const e = orderedEntries[i];
    finalItems.push(e.item);
    metaMap.set(e.item.path, {
      fieldKey: e.fieldKey,
      fieldLabel: e.fieldLabel,
      score: e.score,
      reason: e.reason,
      isAiCurated: e.isAiCurated,
    });
    if (i < 16) top16Fields.add(e.fieldKey);
  }

  return {
    items: finalItems,
    metaMap,
    stats: {
      totalLowView: lowPool.length,
      uniqueFields: uniqueFieldSet.size,
      top16Fields: top16Fields.size,
      aiCuratedCount: aiPicks.length,
    },
  };
}

function parseOllamaJsonPicks(rawText, sample) {
  const map = new Map();
  if (!rawText || !Array.isArray(sample) || !sample.length) return map;
  let cleaned = String(rawText).trim();
  const fence = cleaned.match(/```(?:json)?\s*([\s\S]*?)```/i);
  if (fence) cleaned = fence[1].trim();
  const braceStart = cleaned.indexOf('{');
  const braceEnd = cleaned.lastIndexOf('}');
  if (braceStart >= 0 && braceEnd > braceStart) {
    cleaned = cleaned.slice(braceStart, braceEnd + 1);
  }
  let parsed = null;
  try {
    parsed = JSON.parse(cleaned);
  } catch (_) {
    return map;
  }
  const picks = parsed && Array.isArray(parsed.picks) ? parsed.picks : [];
  let rank = 1;
  for (const p of picks) {
    if (!p || typeof p !== 'object') continue;
    const idx = Number(p.idx);
    if (!Number.isInteger(idx) || idx < 1 || idx > sample.length) continue;
    const target = sample[idx - 1];
    if (!target || !target.path || map.has(target.path)) continue;
    let reason = String(p.reason || '소외 분야 탐구 추천').replace(/\s+/g, ' ').trim();
    if (reason.length > 46) reason = reason.slice(0, 45) + '…';
    map.set(target.path, { reason, rank: rank++ });
  }
  return map;
}

async function runLocalOllamaCuration(candidates, topViewedItems) {
  const sample = (candidates || []).slice(0, 24);
  if (!sample.length) {
    return { map: new Map(), modelUsed: '' };
  }
  const viewedSummary =
    Array.isArray(topViewedItems) && topViewedItems.length
      ? topViewedItems
          .slice(0, 6)
          .map((it) => `[${getVaultDisciplineLabel(extractVaultDiscipline(it.logical || it.path))}] ${it.shortTitle || it.displayTitle}`)
          .join(', ')
      : '아직 없음 (다양한 기초·교양 분야 우선 추천)';

  const candLines = sample
    .map((it, i) => {
      const fLabel = getVaultDisciplineLabel(extractVaultDiscipline(it.logical || it.path));
      const title = String(it.shortTitle || it.displayTitle || it.name || '').slice(0, 64);
      return `${i + 1}. [${fLabel}] ${title}`;
    })
    .join('\n');

  const prompt =
    `당신은 옵시디언 지식 아카이브(100.Atlas) 학습 큐레이터입니다.\n` +
    `사용자가 자주 본 주제: ${viewedSummary}\n` +
    `아래 저조회(잘 안 본) 노트 후보 중 서로 다른 분야가 골고루 섞이도록 6~8개를 고르고, 각 노트를 오늘 읽어보면 좋은 이유를 한국어 한 줄(22자 이내)로 작성하세요.\n` +
    `반드시 순수 JSON 형식으로만 답하세요: {"picks":[{"idx":1,"reason":"짧은 한국어 추천 이유"}]}\n\n` +
    `후보 목록:\n${candLines}`;

  let lastErr = null;
  for (const model of OLLAMA_DISCOVERY_MODELS) {
    try {
      const bodyStr = JSON.stringify({
        model,
        prompt,
        stream: false,
        format: 'json',
        options: { temperature: 0.55, num_predict: 420 },
      });
      let data = null;
      if (typeof obsidian.requestUrl === 'function') {
        const res = await obsidian.requestUrl({
          url: 'http://127.0.0.1:11434/api/generate',
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: bodyStr,
          throw: false,
        });
        if (!res || res.status < 200 || res.status >= 300) {
          throw new Error(`HTTP ${res ? res.status : 'ERR'}`);
        }
        data = res.json || JSON.parse(res.text || '{}');
      } else if (typeof fetch === 'function') {
        const ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;
        const timer = ctrl ? setTimeout(() => ctrl.abort(), 14000) : null;
        try {
          const res = await fetch('http://127.0.0.1:11434/api/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: bodyStr,
            signal: ctrl ? ctrl.signal : undefined,
          });
          if (!res.ok) throw new Error(`HTTP ${res.status}`);
          data = await res.json();
        } finally {
          if (timer) clearTimeout(timer);
        }
      } else {
        throw new Error('HTTP client unavailable');
      }
      const map = parseOllamaJsonPicks(data && data.response, sample);
      if (map.size > 0) {
        return { map, modelUsed: model.replace(/:latest$/, '') };
      }
      lastErr = new Error('Empty JSON picks');
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error('Ollama curation failed');
}

function prettyNoteTitle(file, fm) {
  if (fm && typeof fm.title === 'string' && fm.title.trim() && !fm.title.startsWith(',')) {
    return fm.title.trim();
  }
  const s = file.basename;
  if (s.startsWith(',tasknote;')) {
    return fm && fm.title ? String(fm.title) : s.replace(/^,tasknote;~?\d{4}-\d{2}-\d{2};?/, '');
  }
  return s;
}

class SiteHubRenderChild extends obsidian.MarkdownRenderChild {
  constructor(containerEl, plugin, cfg, sourcePath) {
    super(containerEl);
    this.plugin = plugin;
    this.cfg = cfg;
    this.sourcePath = sourcePath;
    this.portal = (cfg.portal || '').toLowerCase();
    this.folderRel = (cfg.folder || this.inferFolderFromSource()).replace(/^\/+|\/+$/g, '');
    this.policy = resolveFolderPolicy(this.portal, this.folderRel);

    const initSettings = (plugin && plugin.settings) || DEFAULT_SETTINGS;
    this.searchQuery = '';
    this.activeTab = cfg.defaultTab || 'all';
    this.isManualFilter = Boolean(cfg.defaultPreset || cfg.defaultFilter);
    this.isManualSort = Boolean(cfg.defaultSort);
    this.filterState = createVshFilterState(this.policy, cfg.defaultPreset || cfg.defaultFilter, {
      autoFolderFilterEnabled: initSettings.autoFolderFilterEnabled !== false,
    });
    const autoSortInit = initSettings.folderAutoSortEnabled !== false;
    this.sortBy = cfg.defaultSort || (autoSortInit ? (this.policy.defaultSortBy || 'mtime') : (initSettings.defaultSortBy || 'mtime'));
    this.sortDir = cfg.defaultSortDir || (autoSortInit ? (this.policy.defaultSortDir || 'desc') : (this.sortBy === 'name' || this.sortBy === 'ext' ? 'asc' : 'desc'));
    this.shortenPmest = Boolean(initSettings.pmestFilterEnabled || initSettings.shortenPmestTitles);
    this.groupModeOverride = 'auto';
    this.collapsedCourses = {};
    this._lastRenderedItems = [];

    this.aiSeed = Math.floor(Date.now() / 60000);
    this.aiCuratedMap = new Map();
    this.aiCurating = false;
    this.aiModelUsed = '';

    this.clockTimer = null;
    this.searchDebounce = null;
    this._resultsUpdater = null;
    this._searchInputEl = null;
    this._searchJumpEl = null;
    this._keyHandler = null;
    this._weatherReqSeq = 0;
    this._weatherSearchSeq = 0;
    this._weatherSearchTimer = null;
    this._weatherOutsideClick = null;
    this._weatherActiveCity = null;
  }

  _syncPreviewSectionHeight() {
    try {
      if (!this.containerEl || !this.containerEl.isConnected) return;
      const ws = this.plugin && this.plugin.app && this.plugin.app.workspace;
      if (!ws || typeof ws.getLeavesOfType !== 'function') return;
      const leaves = ws.getLeavesOfType('markdown') || [];
      for (const leaf of leaves) {
        const renderer = leaf && leaf.view && leaf.view.previewMode && leaf.view.previewMode.renderer;
        if (!renderer || !Array.isArray(renderer.sections) || !renderer.previewEl) continue;
        if (!renderer.previewEl.contains(this.containerEl)) continue;
        const targetEl = this._portalBlockEl || this.containerEl;
        let touched = false;
        for (const sec of renderer.sections) {
          if (!sec || !sec.el) continue;
          if (sec.el === targetEl || sec.el.contains(this.containerEl)) {
            const realH = Math.max(sec.el.offsetHeight || 0, this.containerEl.offsetHeight || 0);
            if (realH > 0 && (!sec.computed || sec.height < realH - 2 || sec.height !== realH)) {
              sec.height = realH;
              sec.computed = true;
              touched = true;
            }
          } else if (sec.height < 0) {
            sec.height = 0;
            sec.computed = true;
            touched = true;
          }
        }
        if (touched && renderer.sizerEl) {
          let totalH = 0;
          for (const sec of renderer.sections) {
            if (sec && sec.shown !== false && sec.height > 0) totalH += sec.height;
          }
          if (totalH > 0) {
            renderer.sizerEl.style.minHeight = `${Math.max(0, totalH - 1)}px`;
          }
        }
        break;
      }
    } catch (_e) { /* ignore */ }
  }

  _attachHostClasses() {
    if (!this.containerEl) return false;
    const hostView = this.containerEl.closest('.markdown-preview-view, .markdown-source-view');
    let blockEl = this.containerEl;
    while (
      blockEl &&
      blockEl.parentElement &&
      !blockEl.parentElement.classList.contains('markdown-preview-sizer') &&
      !blockEl.parentElement.classList.contains('cm-content')
    ) {
      blockEl = blockEl.parentElement;
    }
    if (
      hostView &&
      blockEl &&
      blockEl.parentElement &&
      (blockEl.parentElement.classList.contains('markdown-preview-sizer') ||
        blockEl.parentElement.classList.contains('cm-content'))
    ) {
      // R-VSH-STARTUP-01: Tag .vsh-portal-block BEFORE .vsh-hosted-page atomically so the portal
      // can NEVER be matched by :not(.vsh-portal-block) even for a single layout frame!
      blockEl.classList.add('vsh-portal-block');
      hostView.addClass('vsh-hosted-page');
      this._portalBlockEl = blockEl;
      this._hostView = hostView;
      this._syncPreviewSectionHeight();
      return true;
    }
    return false;
  }

  onload() {
    this.render();
    this.plugin.registerMountedChild(this);
    this._attachHostClasses();
    const ensureAttached = () => {
      if (!this.containerEl || !this.containerEl.isConnected) return;
      const missingHost = !this._hostView || (this._hostView.classList && !this._hostView.classList.contains('vsh-hosted-page'));
      const missingBlock = !this._portalBlockEl || (this._portalBlockEl.classList && !this._portalBlockEl.classList.contains('vsh-portal-block'));
      if (missingHost || missingBlock) {
        this._attachHostClasses();
      } else {
        this._syncPreviewSectionHeight();
      }
    };
    if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
      this._attachCheckRaf = window.requestAnimationFrame(() => {
        this._attachCheckRaf = 0;
        ensureAttached();
      });
    }
    if (typeof window !== 'undefined' && typeof window.setTimeout === 'function') {
      this._attachCheckTimer = window.setTimeout(() => {
        this._attachCheckTimer = null;
        ensureAttached();
      }, 160);
    }
    // Keep Obsidian Reading View virtualizer height in lockstep with live portal DOM height (R-VSH-SCROLL-01)
    if (typeof ResizeObserver === 'function' && this.containerEl) {
      this._heightSyncRaf = 0;
      this._resizeObserver = new ResizeObserver(() => {
        if (this._heightSyncRaf) return;
        const runSync = () => {
          this._heightSyncRaf = 0;
          this._syncPreviewSectionHeight();
        };
        if (typeof window !== 'undefined' && typeof window.requestAnimationFrame === 'function') {
          this._heightSyncRaf = window.requestAnimationFrame(runSync);
        } else {
          runSync();
        }
      });
      this._resizeObserver.observe(this.containerEl);
    }
    this.clockTimer = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      const clockEl = this.containerEl.querySelector('.vsh-clock-badge');
      if (clockEl) {
        clockEl.textContent = this.getClockText();
      }
    }, 30000);

    // Wire '/' keyboard shortcut to focus search bar (when this view is active and not typing)
    this._keyHandler = (ev) => {
      if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey) return;
      const activeEl = document.activeElement;
      if (
        activeEl &&
        (activeEl.tagName === 'INPUT' ||
          activeEl.tagName === 'TEXTAREA' ||
          activeEl.tagName === 'SELECT' ||
          activeEl.isContentEditable)
      ) {
        return;
      }
      if (!this._searchInputEl || !this.containerEl.isConnected) return;
      const rect = this._searchInputEl.getBoundingClientRect();
      if (rect.width === 0 && rect.height === 0) return;
      ev.preventDefault();
      this._searchInputEl.focus();
      this._searchInputEl.select();
    };
    window.addEventListener('keydown', this._keyHandler);
  }

  onunload() {
    this.plugin.unregisterMountedChild(this);
    if (this._attachCheckRaf && typeof window !== 'undefined' && typeof window.cancelAnimationFrame === 'function') {
      window.cancelAnimationFrame(this._attachCheckRaf);
      this._attachCheckRaf = 0;
    }
    if (this._attachCheckTimer && typeof window !== 'undefined' && typeof window.clearTimeout === 'function') {
      window.clearTimeout(this._attachCheckTimer);
      this._attachCheckTimer = null;
    }
    if (this._resizeObserver) {
      try { this._resizeObserver.disconnect(); } catch (_e) { /* ignore */ }
      this._resizeObserver = null;
    }
    if (this._heightSyncRaf && typeof window !== 'undefined' && typeof window.cancelAnimationFrame === 'function') {
      window.cancelAnimationFrame(this._heightSyncRaf);
      this._heightSyncRaf = 0;
    }
    if (this._keyHandler) {
      window.removeEventListener('keydown', this._keyHandler);
      this._keyHandler = null;
    }
    // R-VSH-STARTUP-01: Obsidian rerender(true) reuses the exact same section DOM node (f.el) and runs
    // Child#1.onunload() AFTER Child#2.onload(). NEVER strip .vsh-portal-block if an active .vsh-root
    // is mounted inside _portalBlockEl, otherwise .vsh-hosted-page collapses the portal itself to 0px!
    if (this._portalBlockEl) {
      const hasLivePortalRoot =
        typeof this._portalBlockEl.querySelector === 'function' &&
        Boolean(this._portalBlockEl.querySelector('.vsh-root'));
      if (!hasLivePortalRoot) {
        this._portalBlockEl.classList.remove('vsh-portal-block');
      }
      this._portalBlockEl = null;
    }
    if (this._hostView && !this._hostView.querySelector('.vsh-root')) {
      this._hostView.removeClass('vsh-hosted-page');
    }
    if (this.clockTimer) {
      window.clearInterval(this.clockTimer);
      this.clockTimer = null;
    }
    if (this.searchDebounce) {
      window.clearTimeout(this.searchDebounce);
      this.searchDebounce = null;
    }
    if (this._weatherSearchTimer) {
      window.clearTimeout(this._weatherSearchTimer);
      this._weatherSearchTimer = null;
    }
    if (this._weatherOutsideClick && typeof document !== 'undefined' && typeof document.removeEventListener === 'function') {
      document.removeEventListener('click', this._weatherOutsideClick);
      this._weatherOutsideClick = null;
    }
  }

  getClockText() {
    const k = kstNowParts();
    const dow = ['SUN', 'MON', 'TUE', 'WED', 'THU', 'FRI', 'SAT'][k.day];
    const hh = String(k.hours).padStart(2, '0');
    const mm = String(k.minutes).padStart(2, '0');
    return `${k.dateStr} ${dow} ${hh}:${mm} · W${String(k.academicWk).padStart(2, '0')}`;
  }

  shouldOpenInNewTab(ev, isFileAction = true) {
    if (ev) {
      if (ev.button === 1) return true; // Middle-click always opens in new tab
      if (ev.ctrlKey || ev.metaKey) return true; // Ctrl/Cmd+Click always opens in new tab
      if (ev.altKey) return false; // Alt+Click forces current tab
    }
    const s = this.plugin.settings || DEFAULT_SETTINGS;
    return isFileAction ? s.openFilesInNewTab !== false : Boolean(s.openNavInNewTab);
  }

  openVaultPath(targetPath, evOrNewLeaf = false, isFileAction = true, splitRight = false) {
    const app = this.plugin.app;
    let newLeaf = false;
    if (typeof evOrNewLeaf === 'boolean') {
      newLeaf = evOrNewLeaf;
    } else {
      newLeaf = this.shouldOpenInNewTab(evOrNewLeaf, isFileAction);
    }

    let f = vshGetAbstractFileByPathCi(app.vault, targetPath);
    if (!f && !targetPath.startsWith(RAW_PREFIX)) {
      f = vshGetAbstractFileByPathCi(app.vault, RAW_PREFIX + targetPath);
    }
    if (!f) {
      const clean = targetPath.replace(/\/+$/, '');
      const seg = clean.split('/').pop();
      f =
        vshGetAbstractFileByPathCi(app.vault, `${clean}/${seg}.md`) ||
        vshGetAbstractFileByPathCi(app.vault, `${RAW_PREFIX}${clean}/${seg}.md`);
    }

    const leafArg = splitRight ? 'split' : newLeaf ? 'tab' : false;
    const autoRead = this.plugin && this.plugin.settings ? this.plugin.settings.autoReadingModeForHubAndFolders !== false : true;
    if (f && f instanceof obsidian.TFile) {
      const wantsPreview = autoRead && isHubOrFolderPortalFile(f, app);
      const openOpts = wantsPreview
        ? { active: true, state: { mode: 'preview' } }
        : { active: true };
      const targetLeaf = app.workspace.getLeaf(leafArg);
      const openPromise = targetLeaf.openFile(f, openOpts);
      if (wantsPreview && this.plugin && typeof this.plugin.ensureReadingModeForLeaf === 'function') {
        Promise.resolve(openPromise)
          .then(() => this.plugin.ensureReadingModeForLeaf(targetLeaf, f))
          .catch(() => {});
      }
    } else {
      app.workspace.openLinkText(targetPath, this.sourcePath, leafArg);
    }
  }

  bindClickOpen(el, targetPath, isFileAction = true) {
    el.addEventListener('click', (ev) => {
      this.openVaultPath(targetPath, ev, isFileAction);
    });
    el.addEventListener('auxclick', (ev) => {
      if (ev.button === 1) {
        ev.preventDefault();
        this.openVaultPath(targetPath, true, isFileAction);
      }
    });
  }

  openRowContextMenu(ev, item) {
    ev.preventDefault();
    ev.stopPropagation();
    const menu = new obsidian.Menu();
    menu.addItem((mi) => {
      mi.setTitle('새 탭에서 열기')
        .setIcon('file-plus')
        .onClick(() => this.openVaultPath(item.path, true, true));
    });
    menu.addItem((mi) => {
      mi.setTitle('현재 탭에서 열기')
        .setIcon('file-text')
        .onClick(() => this.openVaultPath(item.path, false, true));
    });
    menu.addItem((mi) => {
      mi.setTitle('오른쪽 분할로 열기')
        .setIcon('columns')
        .onClick(() => this.openVaultPath(item.path, true, true, true));
    });
    menu.addSeparator();
    menu.addItem((mi) => {
      mi.setTitle('파일 트리에서 위치 보기')
        .setIcon('folder-search')
        .onClick(() => {
          const f = this.plugin.app.vault.getAbstractFileByPath(item.path);
          if (f) {
            window.dispatchEvent(new CustomEvent('fta-reveal-file', { detail: { file: f } }));
            window.dispatchEvent(new CustomEvent('fileTreeRevealFile', { detail: { file: f } }));
          }
        });
    });
    menu.addItem((mi) => {
      mi.setTitle('볼트 경로 복사')
        .setIcon('copy')
        .onClick(() => {
          if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
            navigator.clipboard.writeText(item.path);
            new obsidian.Notice('경로 복사 완료');
          }
        });
    });
    menu.showAtMouseEvent(ev);
  }

  runObsidianCommand(cmdId) {
    const app = this.plugin.app;
    if (app.commands && typeof app.commands.executeCommandById === 'function') {
      app.commands.executeCommandById(cmdId);
    }
  }

  inferFolderFromSource() {
    const rel = logicalRelPath(this.sourcePath || '');
    const idx = rel.lastIndexOf('/');
    return idx > 0 ? rel.slice(0, idx) : '';
  }

  refreshResultsOnly() {
    if (typeof this._resultsUpdater === 'function' && this.containerEl.isConnected) {
      this._resultsUpdater();
    }
  }

  _releaseHostClassesOnError() {
    try {
      if (this._portalBlockEl) {
        const hasLivePortalRoot =
          typeof this._portalBlockEl.querySelector === 'function' &&
          Boolean(this._portalBlockEl.querySelector('.vsh-root'));
        if (!hasLivePortalRoot && this._portalBlockEl.classList) {
          this._portalBlockEl.classList.remove('vsh-portal-block');
        }
      }
      if (this._hostView && (!this._hostView.querySelector || !this._hostView.querySelector('.vsh-root'))) {
        if (typeof this._hostView.removeClass === 'function') {
          this._hostView.removeClass('vsh-hosted-page');
        } else if (this._hostView.classList) {
          this._hostView.classList.remove('vsh-hosted-page');
        }
      }
    } catch (_e) { /* ignore */ }
  }

  render() {
    const root = this.containerEl;
    if (!root) return;
    // Blank-Page Root Guard (R-VSH-BLANK-GUARD-01): wrap portal render() in try/catch
    // so an unexpected runtime error NEVER traps the note behind a blank hidden view.
    try {
      root.empty();
      const wrap = root.createDiv({ cls: 'vsh-root' });

      const portal = this.portal;
      const folderRel = this.folderRel;

      this.renderNavbar(wrap, portal, folderRel);
      if (!portal && folderRel) {
        this.renderBreadcrumbs(wrap, folderRel);
      }

      const bodyHost = wrap.createDiv({ cls: 'vsh-body-host' });
      this.renderBody(bodyHost, portal, folderRel);
    } catch (err) {
      try {
        if (typeof console !== 'undefined' && typeof console.error === 'function') {
          console.error('[vault-site-hub] portal render error:', err);
        }
        root.empty();
        this._releaseHostClassesOnError();
        const fb = root.createDiv({ cls: 'vsh-render-fallback' });
        const head = fb.createDiv({ cls: 'vsh-render-fallback-head' });
        head.createSpan({ text: 'Vault Site Hub — Portal render fallback (underlying note preserved)' });
        const retryBtn = head.createEl('button', { cls: 'vsh-btn', text: 'Retry' });
        retryBtn.addEventListener('click', () => {
          this.render();
          this._attachHostClasses();
        });
        fb.createDiv({
          cls: 'vsh-render-fallback-msg',
          text: String(err && err.message ? err.message : err || 'Unknown render error'),
        });
      } catch (_fallbackErr) {
        this._releaseHostClassesOnError();
      }
    }
  }

  triggerFilterRefresh(wrap, portal, folderRel) {
    if (typeof this._resultsUpdater === 'function') {
      this._resultsUpdater();
      return;
    }
    const host = wrap.querySelector('.vsh-body-host');
    if (host) {
      host.empty();
      this.renderBody(host, portal, folderRel);
    }
  }

  renderNavbar(wrap, portal, folderRel) {
    const nav = wrap.createEl('nav', { cls: 'vsh-navbar' });
    const left = nav.createDiv({ cls: 'vsh-nav-left' });

    const brand = left.createDiv({ cls: 'vsh-brand' });
    const mark = brand.createSpan({ cls: 'vsh-brand-mark' });
    mark.innerHTML = BRAND_MARK_SVG;
    brand.createSpan({ cls: 'vsh-brand-text', text: 'SPACE' });
    brand.createSpan({ cls: 'vsh-brand-tag', text: 'HUB' });
    this.bindClickOpen(brand, '500.Hub' + '/home.md', false);

    for (const item of NAV_ITEMS) {
      const isAct =
        (portal && (portal === item.id || (item.id === 'projects' && portal === 'university'))) ||
        (!portal && item.id === 'outbox' && vshPathStartsWithCi(folderRel, '400.Archive/480.Publish')) ||
        (!portal && item.id === 'system' && vshPathStartsWithCi(folderRel, '900.maintenance'));
      const btn = left.createEl('button', {
        cls: 'vsh-nav-item' + (isAct ? ' is-active' : ''),
      });
      renderIcon(btn, item.icon);
      btn.createSpan({ text: item.label });
      this.bindClickOpen(btn, item.path, false);
    }

    const right = nav.createDiv({ cls: 'vsh-nav-right' });
    const sWrap = right.createDiv({ cls: 'vsh-search-wrap' });
    const sIcon = sWrap.createSpan({ cls: 'vsh-search-icon' });
    renderIcon(sIcon, 'search', 'is-xs');

    const inp = sWrap.createEl('input', {
      cls: 'vsh-search-input',
      attr: { type: 'text', placeholder: '노트 빠른 필터...' },
    });
    inp.value = this.searchQuery;
    this._searchInputEl = inp;

    const kbdHint = sWrap.createSpan({ cls: 'vsh-search-kbd', text: '/' });
    const clearBtn = sWrap.createEl('button', {
      cls: 'vsh-clear-btn' + (this.searchQuery ? ' is-visible' : ''),
      attr: { 'aria-label': '필터 초기화' },
    });
    renderIcon(clearBtn, 'x', 'is-xs');
    if (this.searchQuery) kbdHint.style.display = 'none';

    const scrollToResults = () => {
      const target = wrap.querySelector('.vsh-results-mount');
      if (target && typeof target.scrollIntoView === 'function') {
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    };

    this._searchJumpEl = null;
    if (portal === 'home') {
      const jumpBtn = right.createEl('button', {
        cls: 'vsh-search-jump' + (this.searchQuery ? ' is-visible' : ''),
        attr: { title: '검색 결과 테이블로 이동 (Enter)' },
      });
      jumpBtn.textContent = '0건 ↵';
      jumpBtn.addEventListener('click', (ev) => {
        ev.preventDefault();
        scrollToResults();
      });
      this._searchJumpEl = jumpBtn;
    }

    const applySearch = (val) => {
      this.searchQuery = val.trim().toLowerCase();
      if (this.searchQuery) {
        clearBtn.addClass('is-visible');
        kbdHint.style.display = 'none';
      } else {
        clearBtn.removeClass('is-visible');
        kbdHint.style.display = '';
        if (this._searchJumpEl) this._searchJumpEl.removeClass('is-visible');
      }
      this.triggerFilterRefresh(wrap, portal, folderRel);
    };

    inp.addEventListener('input', () => {
      if (this.searchDebounce) window.clearTimeout(this.searchDebounce);
      this.searchDebounce = window.setTimeout(() => {
        applySearch(inp.value);
      }, 90);
    });

    inp.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        if (inp.value) {
          inp.value = '';
          applySearch('');
        }
        inp.blur();
      } else if (ev.key === 'Enter' && portal === 'home') {
        ev.preventDefault();
        if (this.searchDebounce) {
          window.clearTimeout(this.searchDebounce);
          this.searchDebounce = null;
        }
        applySearch(inp.value);
        scrollToResults();
      }
    });

    clearBtn.addEventListener('click', (ev) => {
      ev.stopPropagation();
      inp.value = '';
      applySearch('');
      inp.focus();
    });

    const refreshBtn = right.createEl('button', {
      cls: 'vsh-icon-btn',
      attr: { 'aria-label': '목록 새로고침', title: '스냅샷 새로고침' },
    });
    renderIcon(refreshBtn, 'refresh-cw', 'is-xs');
    refreshBtn.addEventListener('click', () => {
      this.plugin.forceRefreshCache();
      this.triggerFilterRefresh(wrap, portal, folderRel);
      new obsidian.Notice('허브 목록을 새로고침했습니다.');
    });

    const clockPill = right.createDiv({ cls: 'vsh-clock-pill' });
    clockPill.createSpan({ cls: 'vsh-status-dot' });
    clockPill.createSpan({ cls: 'vsh-clock-badge', text: this.getClockText() });
  }

  renderBreadcrumbs(wrap, folderRel) {
    const bar = wrap.createDiv({ cls: 'vsh-breadcrumbs' });
    const homeCrumb = bar.createSpan({ cls: 'vsh-crumb' });
    renderIcon(homeCrumb, 'home', 'is-xs');
    const hubRel = '500.Hub';
    homeCrumb.createSpan({ text: hubRel });
    this.bindClickOpen(homeCrumb, hubRel + '/home.md', false);

    const parts = folderRel.split('/').filter(Boolean);
    let acc = '';
    parts.forEach((seg, idx) => {
      bar.createSpan({ cls: 'vsh-crumb-sep', text: '/' });
      acc = acc ? `${acc}/${seg}` : seg;
      const targetAcc = acc;
      const isLast = idx === parts.length - 1;
      const c = bar.createSpan({
        cls: 'vsh-crumb' + (isLast ? ' is-current' : ''),
        text: seg,
      });
      this.bindClickOpen(c, `${targetAcc}/${seg}.md`, false);
    });
  }

  renderBody(host, portal, folderRel) {
    this._resultsUpdater = null;
    const snap = this.plugin.getSnapshot();
    if (portal === 'home') {
      this.renderHomePortal(host, snap);
    } else if (portal === 'today') {
      this.renderTodayPortal(host, snap);
    } else if (portal === 'projects' || portal === 'university') {
      this.renderUniversityPortal(host, snap);
    } else if (portal === 'spaces') {
      this.renderSpacesPortal(host, snap);
    } else if (portal === 'knowledge') {
      this.renderKnowledgePortal(host, snap);
    } else {
      this.renderFolderPortal(host, snap, folderRel);
    }
  }

  /* ========================================================================
     PORTAL 1: 500.Hub/home.md (Architectural Command Center)
     ======================================================================== */
  renderHomePortal(host, snap) {
    const k = kstNowParts();
    const greet =
      k.hours < 6
        ? '고요한 새벽입니다'
        : k.hours < 12
        ? '좋은 아침입니다'
        : k.hours < 18
        ? '집중하기 좋은 오후입니다'
        : '오늘 하루도 수고 많았습니다';
    const curMin = k.hours * 60 + k.minutes;
    const dayPct = Math.max(0, Math.min(100, Math.round(((curMin - 420) / (1420 - 420)) * 100)));

    const hero = host.createDiv({ cls: 'vsh-hero' });
    const hLeft = hero.createDiv();
    const eye = hLeft.createDiv({ cls: 'vsh-hero-eyebrow' });
    eye.createSpan({ cls: 'vsh-status-dot' });
    eye.createSpan({ text: `VAULT COMMAND PORTAL · ${k.dateStr}` });

    const tRow = hLeft.createDiv({ cls: 'vsh-hero-title-row' });
    tRow.createEl('h2', { cls: 'vsh-hero-title', text: `${greet}` });
    hLeft.createEl('p', {
      cls: 'vsh-hero-sub',
      text: '전체 볼트 지식(100.Atlas) · 핵심 프로젝트 타임라인(200.Docket) · 검증 산출물(480.Publish) · 관심 스페이스(300.Field)를 단일 Bento 인터페이스로 제어합니다.',
    });

    const hRight = hero.createDiv({ cls: 'vsh-hero-actions' });
    const btnToday = hRight.createEl('button', { cls: 'vsh-btn is-primary' });
    renderIcon(btnToday, 'zap');
    btnToday.createSpan({ text: '오늘 루틴 실행기' });
    const hubRel = '500.Hub';
    this.bindClickOpen(btnToday, snap.todayRoutinePath || (hubRel + '/today.md'), true);

    const btnWiki = hRight.createEl('button', { cls: 'vsh-btn' });
    renderIcon(btnWiki, 'sparkles');
    btnWiki.createSpan({ text: '스페짱 AI 채팅' });
    btnWiki.addEventListener('click', () => this.runObsidianCommand('llm-wiki-chat:open-llm-wiki-readonly-chat'));

    const btnMedia = hRight.createEl('button', { cls: 'vsh-btn' });
    renderIcon(btnMedia, 'play-circle');
    btnMedia.createSpan({ text: 'Media Studio' });
    btnMedia.addEventListener('click', () => this.runObsidianCommand('media-studio:open-media-studio-hub'));

    // 6-KPI Telemetry Strip with Honest Visual Indicators
    const s = (this.plugin && this.plugin.settings) || DEFAULT_SETTINGS;
    const viewedCount = snap.recentContentFiles.filter((it) => it.viewCount > 0).length;
    const viewedPct = snap.totalContentMd ? Math.min(100, Math.round((viewedCount / Math.max(1, snap.totalContentMd)) * 100)) : 0;
    const todayTaskCount = snap.upcomingTasks.filter((t) => t.dDay === 0).length;
    const firstTask = snap.upcomingTasks[0] || null;
    const urgent7Count = snap.upcomingTasks.filter((t) => t.dDay <= 7).length;
    const urgent7Pct = snap.upcomingTasks.length
      ? Math.max(12, Math.min(100, Math.round((urgent7Count / snap.upcomingTasks.length) * 100)))
      : 0;
    const taskFoot = !firstTask
      ? '예정 마감 없음'
      : todayTaskCount > 0
      ? `오늘 ${todayTaskCount}건 · ${firstTask.timeHm ? firstTask.timeHm + ' ' : ''}${firstTask.subject}`
      : `최우선 D-${firstTask.dDay} · ${firstTask.subject}`;

    const kpiGrid = host.createDiv({ cls: 'vsh-kpi-grid' });
    const kpis = [
      {
        label: '정제 지식 노트',
        val: snap.totalContentMd.toLocaleString(),
        foot: `금일 수정 ${snap.modifiedTodayCount.toLocaleString()}건`,
        icon: 'book-open',
        color: '#38bdf8',
        hairline: true,
        go: hubRel + '/knowledge.md',
        isFile: false,
      },
      {
        label: '예정 마일스톤 · 일정',
        val: snap.upcomingTasks.length.toLocaleString(),
        foot: taskFoot,
        icon: 'target',
        color: '#fb7185',
        pct: urgent7Pct,
        hairline: false,
        go: hubRel + '/projects.md',
        isFile: false,
      },
      {
        label: '활성 작업지 (222)',
        val: snap.workpaperCount.toLocaleString(),
        foot: '222.Drafts 진행 중 작업지',
        icon: 'hammer',
        color: '#fbbf24',
        hairline: true,
        go: _folderNoteFromRel('200.Docket/220.Work/222.Drafts'),
        isFile: false,
      },
      {
        label: '최종 산출물 (480)',
        val: snap.outboxDeliverableCount.toLocaleString(),
        foot: '480.Publish 검증 완료',
        icon: 'package-check',
        color: '#34d399',
        hairline: true,
        go: _folderNoteFromRel('400.Archive/480.Publish'),
        isFile: false,
      },
      {
        label: '활성 열람 노트',
        val: viewedCount.toLocaleString(),
        foot: `전체 대비 ${viewedPct}% 조회됨`,
        icon: 'eye',
        color: '#f472b6',
        pct: viewedPct,
        hairline: viewedCount === 0,
        go: hubRel + '/spaces.md',
        isFile: false,
      },
      {
        label: '헌법 · 코어스킬',
        val: (snap.ruskillCount + snap.corskillCount).toLocaleString(),
        foot: `헌법 ${snap.ruskillCount.toLocaleString()} · 코어 ${snap.corskillCount.toLocaleString()}`,
        icon: 'shield-check',
        color: '#818cf8',
        hairline: true,
        go: '900.maintenance/AGENTS.md',
        isFile: true,
      },
    ];
    for (const kp of kpis) {
      const c = kpiGrid.createDiv({ cls: 'vsh-kpi-card' });
      c.style.setProperty('--kpi-color', kp.color);
      const top = c.createDiv({ cls: 'vsh-kpi-label' });
      top.createSpan({ text: kp.label });
      const iBox = top.createSpan({ cls: 'vsh-kpi-icon' });
      renderIcon(iBox, kp.icon, 'is-xs');
      c.createDiv({ cls: 'vsh-kpi-val', text: kp.val });
      c.createDiv({ cls: 'vsh-kpi-foot', text: kp.foot, attr: { title: kp.foot } });
      if (kp.hairline) {
        c.createDiv({ cls: 'vsh-kpi-meter is-hairline' });
      } else {
        const meter = c.createDiv({ cls: 'vsh-kpi-meter' });
        meter.createSpan({ attr: { style: `width:${kp.pct}%;` } });
      }
      this.bindClickOpen(c, kp.go, kp.isFile);
    }

    // Compact WeatherNext 3 Free Weather Strip (0ms cached paint + background SWR revalidation)
    if (s.weatherEnabled !== false) {
      this.renderHomeWeatherWidget(host);
    }

    // Asymmetric 2-Column Command Bento
    const bento = host.createDiv({ cls: 'vsh-command-bento' });

    const leftPanel = bento.createDiv({ cls: 'vsh-panel' });
    const lpHead = leftPanel.createDiv({ cls: 'vsh-panel-head' });
    const lpTitle = lpHead.createDiv({ cls: 'vsh-panel-title' });
    renderIcon(lpTitle, 'calendar-clock');
    lpTitle.createSpan({ text: '예정 마일스톤 · 마감 레일 (TaskNote)' });
    const lpBtn = lpHead.createEl('button', { cls: 'vsh-pill' });
    lpBtn.createSpan({ text: '전체 프로젝트 일정' });
    renderIcon(lpBtn, 'arrow-up-right', 'is-xs');
    this.bindClickOpen(lpBtn, hubRel + '/projects.md', false);

    const railList = leftPanel.createDiv({ cls: 'vsh-rail-list' });
    const topTasks = snap.upcomingTasks.slice(0, 5);
    if (!topTasks.length) {
      railList.createDiv({ cls: 'vsh-empty', text: '예정된 마감 일정이 없습니다.' });
    } else {
      for (const t of topTasks) {
        const meta = formatVshTaskRailMeta(t);
        const item = railList.createDiv({ cls: 'vsh-rail-item' + (t.dDay <= 5 ? ' is-urgent' : '') });
        const dot = item.createSpan({ cls: 'vsh-rail-dot' });
        if (t.dDay <= 3) {
          dot.style.setProperty('--rail-color', '#fb7185');
          dot.style.setProperty('--rail-ring', 'rgba(251,113,133,0.18)');
        } else if (t.dDay <= 10) {
          dot.style.setProperty('--rail-color', '#fbbf24');
          dot.style.setProperty('--rail-ring', 'rgba(251,191,36,0.16)');
        }
        const main = item.createDiv({ cls: 'vsh-rail-main' });
        const tr = main.createDiv({ cls: 'vsh-rail-title-row' });
        tr.createSpan({
          cls: 'vsh-tag-kind ' + meta.kindCls,
          text: meta.kind,
        });
        const courseChip = tr.createSpan({
          cls: 'vsh-rail-course-chip',
          text: meta.courseShort,
        });
        if (meta.courseColor) {
          courseChip.style.setProperty('--course-accent', meta.courseColor);
        }
        tr.createSpan({
          cls: 'vsh-rail-title-text',
          text: meta.cleanTitle,
          attr: { title: `[${t.subject}] ${meta.fullTitle}` },
        });
        const subText = `${t.date}${t.timeHm ? ' ' + t.timeHm : ''}${t.location ? ' · ' + t.location : ''}`;
        main.createDiv({
          cls: 'vsh-rail-sub',
          text: subText,
          attr: { title: subText },
        });
        item.createSpan({
          cls: 'vsh-badge ' + (t.dDay <= 3 ? 'is-urgent' : t.dDay <= 10 ? 'is-soon' : 'is-info'),
          text: t.dDay === 0 ? 'D-DAY' : `D-${t.dDay}`,
        });
        this.bindClickOpen(item, t.path, true);
      }
    }

    const rightPanel = bento.createDiv({ cls: 'vsh-panel' });
    const rpTop = rightPanel.createDiv({ cls: 'vsh-rp-top' });
    const rpHead = rpTop.createDiv({ cls: 'vsh-panel-head' });
    const rpTitle = rpHead.createDiv({ cls: 'vsh-panel-title' });
    renderIcon(rpTitle, 'activity');
    rpTitle.createSpan({ text: '일간 가동률 & 빠른 이동' });
    rpHead.createSpan({ cls: 'vsh-badge is-info', text: `${dayPct}% ELAPSED` });

    const track = rpTop.createDiv({ cls: 'vsh-progress-track' });
    track.createDiv({ cls: 'vsh-progress-fill', attr: { style: `width:${dayPct}%;` } });
    const ticks = rpTop.createDiv({ cls: 'vsh-time-ticks' });
    ticks.createSpan({ text: '07:00 WAKE' });
    ticks.createSpan({ text: '13:00 WORK' });
    ticks.createSpan({ text: '19:00 FOCUS' });
    ticks.createSpan({ text: '23:40 SLEEP' });


    const inboxRel = '000.Inbox';
    const vaultRel = '100.Atlas';
    const planRel = '200.Docket';
    const areasRel = '300.Field';
    const resRel = '400.Archive';
    const maintRel = '900.maintenance';
    const wpRel = '200.Docket/220.Work/222.Drafts';
    const outboxRel = '400.Archive/480.Publish';
    const wikiRel = '900.maintenance/940.llm-wiki/942.wiki';

    const qGrid = rightPanel.createDiv({ cls: 'vsh-quick-grid' });
    const quickItems = [
      { label: '000 · 수집함', icon: 'inbox', go: _folderNoteFromRel(inboxRel), isFile: false },
      { label: '222 · 작업지', icon: 'hammer', go: _folderNoteFromRel(wpRel), isFile: false },
      { label: '480 · 출고 정본', icon: 'package-check', go: _folderNoteFromRel(outboxRel), isFile: false },
      { label: '942 · 위키 허브', icon: 'git-branch', go: _folderNoteFromRel(wikiRel), isFile: false },
    ];
    for (const qi of quickItems) {
      const tile = qGrid.createDiv({ cls: 'vsh-quick-tile', attr: { title: qi.label } });
      const tl = tile.createSpan({ cls: 'vsh-quick-tile-left' });
      renderIcon(tl, qi.icon, 'is-xs');
      tl.createSpan({ cls: 'vsh-quick-tile-label', text: qi.label });
      renderIcon(tile, 'chevron-right', 'is-xs');
      this.bindClickOpen(tile, qi.go, qi.isFile);
    }

    // 6-Domain Architectural Bento Cards
    const dHead = host.createDiv({ cls: 'vsh-sec-head' });
    const dTitle = dHead.createDiv({ cls: 'vsh-sec-title' });
    renderIcon(dTitle, 'layout-grid');
    dTitle.createSpan({ text: '6대 코어 도메인 아키텍처 포털' });

    const dGrid = host.createDiv({ cls: 'vsh-card-grid' });
    const domains = [
      { idx: '01', icon: 'inbox', accent: '#e5be6a', title: '000.Inbox · 수집 게이트웨이', desc: '외부 인박스 · 초기 수집 및 분류 대기열', count: vshGetDomainCountCi(snap.domainCounts, inboxRel), path: _folderNoteFromRel(inboxRel), badge: 'INBOX', art: '', scene: '' },
      { idx: '02', icon: 'flask-conical', accent: '#818cf8', title: '100.Atlas · 영구 지식 아카이브', desc: '자연·형식·응용·사회과학 및 인문·실천 영구 지식고', count: vshGetDomainCountCi(snap.domainCounts, vaultRel), path: _folderNoteFromRel(vaultRel), badge: 'ATLAS', art: '', scene: '' },
      { idx: '03', icon: 'calendar-clock', accent: '#34d399', title: '200.Docket · 루틴 & 222.Drafts', desc: '데일리 루틴 · 건강/휴식 · TaskNote 타임라인 · 작업지', count: vshGetDomainCountCi(snap.domainCounts, planRel), path: _folderNoteFromRel(planRel), badge: 'DOCKET', art: '', scene: '' },
      { idx: '04', icon: 'compass', accent: '#fb7185', title: '300.Field · 프로젝트 & 라운지 스페이스', desc: '핵심 프로젝트(310.Focus) · 미디어·문화·취미·실천(320.Lounge)', count: vshGetDomainCountCi(snap.domainCounts, areasRel), path: _folderNoteFromRel(areasRel), badge: 'FIELD', art: '', scene: '' },
      { idx: '05', icon: 'archive', accent: '#fbbf24', title: '400.Archive & 480.Publish', desc: '라이브러리(410) · 비주얼(420) · 최종본(470) · 공개 출고(480)', count: vshGetDomainCountCi(snap.domainCounts, resRel), path: _folderNoteFromRel(resRel), badge: 'PUBLISH', art: '', scene: '' },
      { idx: '06', icon: 'cpu', accent: '#d8b56c', title: '900.maintenance · 엔진 & 스킬', desc: '자동화 스크립트 · 프롬프트 스킬 · LLM-Wiki 엔진', count: vshGetDomainCountCi(snap.domainCounts, maintRel), path: _folderNoteFromRel(maintRel), badge: 'SYSTEM', art: '', scene: '' },
    ];
    for (const dm of domains) {
      const card = dGrid.createDiv({ cls: 'vsh-card' });
      const artUrl = this.plugin.getHubAssetUrl(dm.art);
      if (artUrl) {
        const cov = card.createDiv({ cls: 'vsh-card-cover' });
        cov.style.backgroundImage = `url("${artUrl}")`;
        cov.createSpan({ cls: 'vsh-cover-idx', text: `${dm.idx} / ${dm.badge}` });
        if (dm.scene) cov.createSpan({ cls: 'vsh-cover-scene', text: dm.scene });
      }
      const top = card.createDiv({ cls: 'vsh-card-top' });
      const titleBox = top.createDiv({ cls: 'vsh-card-head-left' });
      renderIconWell(titleBox, dm.icon, dm.accent);
      const tb = titleBox.createDiv();
      tb.createDiv({ cls: 'vsh-card-title', text: dm.title });
      tb.createDiv({ cls: 'vsh-card-desc', text: dm.desc });
      if (!artUrl) {
        top.createSpan({ cls: 'vsh-badge is-info', text: dm.badge });
      }
      const meta = card.createDiv({ cls: 'vsh-card-meta' });
      meta.createSpan({ text: `수록 자산 ${dm.count.toLocaleString()}건` });
      const cue = meta.createSpan({ cls: 'vsh-link-cue' });
      cue.createSpan({ text: '포털 열기' });
      renderIcon(cue, 'arrow-up-right', 'is-xs');
      this.bindClickOpen(card, dm.path, false);
    }

    // Recent Stream with Zero-Flicker Mount + Full Sort/Filter/Scroll
    const rHead = host.createDiv({ cls: 'vsh-sec-head' });
    const rTitle = rHead.createDiv({ cls: 'vsh-sec-title' });
    renderIcon(rTitle, 'clock');
    rTitle.createSpan({ text: '실시간 최근 작업 스트림' });

    const tabs = rHead.createDiv({ cls: 'vsh-tabs' });
    const tabButtons = [];
    const resultsMount = host.createDiv({ cls: 'vsh-results-mount' });

    const renderStream = () => {
      resultsMount.empty();
      const curSnap = this.plugin.getSnapshot();
      let feed = filterHomeRecentFeed(curSnap.recentContentFiles);
      const preferRealMtime = this.activeTab === 'all';
      if (this.activeTab === 'workpaper') {
        feed = curSnap.allFiles.filter(
          (it) =>
            vshPathStartsWithCi(it.logical, '200.Docket/220.Work/222.Drafts/') &&
            !vshPathIncludesCi(it.logical, '/_superseded/') &&
            !it.structural
        );
      } else if (this.activeTab === 'outbox') {
        feed = curSnap.allFiles.filter(
          (it) => vshPathStartsWithCi(it.logical, '400.Archive/480.Publish/') && !it.structural
        );
      } else if (this.activeTab === 'topviews') {
        feed = curSnap.recentContentFiles.filter((it) => it.viewCount > 0);
      }
      this.renderFileTable(resultsMount, feed, {
        onControlChange: renderStream,
        policyLabel: this.policy.label,
        preferRealMtime,
      });
    };

    for (const [tid, tlabel, ticon] of [
      ['all', '최근 수정 노트', 'file-text'],
      ['workpaper', '활성 작업지 (222)', 'hammer'],
      ['outbox', '최종 출고 (480)', 'package-check'],
      ['topviews', '자주 본 노트', 'eye'],
    ]) {
      const b = tabs.createEl('button', {
        cls: 'vsh-tab' + (this.activeTab === tid ? ' is-active' : ''),
      });
      renderIcon(b, ticon, 'is-xs');
      b.createSpan({ text: tlabel });
      b.addEventListener('click', () => {
        this.activeTab = tid;
        if (tid === 'topviews') {
          this.sortBy = 'views';
          this.sortDir = 'desc';
        } else if (tid === 'workpaper' || tid === 'outbox') {
          this.sortBy = 'priority';
          this.sortDir = 'desc';
        } else if (tid === 'all') {
          this.sortBy = 'mtime';
          this.sortDir = 'desc';
        }
        for (const [id, btnEl] of tabButtons) {
          btnEl.toggleClass('is-active', id === tid);
        }
        renderStream();
      });
      tabButtons.push([tid, b]);
    }

    this._resultsUpdater = renderStream;
    renderStream();
  }

  _updateSearchJumpCount(count) {
    if (!this._searchJumpEl) return;
    if (this.searchQuery) {
      this._searchJumpEl.textContent = `${Number(count || 0).toLocaleString()}건 ↵`;
      this._searchJumpEl.addClass('is-visible');
    } else {
      this._searchJumpEl.removeClass('is-visible');
    }
  }

  renderHomeWeatherWidget(host) {
    const plugin = this.plugin;
    const s = (plugin && plugin.settings) || DEFAULT_SETTINGS;
    if (this._weatherOutsideClick && typeof document !== 'undefined' && typeof document.removeEventListener === 'function') {
      document.removeEventListener('click', this._weatherOutsideClick);
      this._weatherOutsideClick = null;
    }

    const bar = host.createDiv({ cls: 'vsh-weather-bar' });
    const head = bar.createDiv({ cls: 'vsh-w-head' });

    // 1. Korea 4 Quick Pills
    const krGroup = head.createDiv({ cls: 'vsh-w-kr-group' });
    const brandIcon = krGroup.createSpan({ cls: 'vsh-w-brand-icon', attr: { title: 'Google DeepMind WeatherNext 3' } });
    renderIcon(brandIcon, 'cloud-sun', 'is-xs');

    const pillButtons = new Map();
    for (const city of VSH_WEATHER_KR_CITIES) {
      const btn = krGroup.createEl('button', {
        cls: 'vsh-w-city-pill',
        attr: { title: `${city.name} (${city.region})`, 'data-city-id': city.id },
      });
      btn.createSpan({ text: city.name });
      btn.addEventListener('click', (ev) => {
        ev.preventDefault();
        selectCity(city, false);
      });
      pillButtons.set(city.id, btn);
    }

    head.createSpan({ cls: 'vsh-w-sep' });

    // 2. World Swap Deck (< [track] >)
    const worldDeckEl = head.createDiv({ cls: 'vsh-w-world-deck' });
    const prevBtn = worldDeckEl.createEl('button', {
      cls: 'vsh-w-nav-btn',
      attr: { 'aria-label': '이전 해외 도시', title: '이전 해외 도시' },
    });
    renderIcon(prevBtn, 'chevron-left', 'is-xs');

    const worldTrack = worldDeckEl.createDiv({ cls: 'vsh-w-world-track' });
    worldTrack.addEventListener('wheel', (ev) => {
      if (Math.abs(ev.deltaY) > Math.abs(ev.deltaX) && worldTrack.scrollWidth > worldTrack.clientWidth) {
        ev.preventDefault();
        worldTrack.scrollLeft += ev.deltaY;
      }
    }, { passive: false });

    const nextBtn = worldDeckEl.createEl('button', {
      cls: 'vsh-w-nav-btn',
      attr: { 'aria-label': '다음 해외 도시', title: '다음 해외 도시' },
    });
    renderIcon(nextBtn, 'chevron-right', 'is-xs');

    // 3. Global City Search + Refresh + Model Badge
    const tools = head.createDiv({ cls: 'vsh-w-tools' });
    const searchWrap = tools.createDiv({ cls: 'vsh-w-search-wrap' });
    const sIcon = searchWrap.createSpan({ cls: 'vsh-w-search-icon' });
    renderIcon(sIcon, 'search', 'is-xs');
    const searchInput = searchWrap.createEl('input', {
      cls: 'vsh-w-search-input',
      attr: { type: 'text', placeholder: '도시 검색...', 'aria-label': '전 세계 도시 날씨 검색' },
    });
    const dropdown = searchWrap.createDiv({ cls: 'vsh-w-search-dropdown' });

    const refreshBtn = tools.createEl('button', {
      cls: 'vsh-w-refresh-btn',
      attr: { 'aria-label': '날씨 새로고침', title: 'WeatherNext 3 최신 데이터 새로고침' },
    });
    renderIcon(refreshBtn, 'refresh-cw', 'is-xs');

    const modelBadge = tools.createSpan({
      cls: 'vsh-w-model-badge',
      text: 'WN3',
      attr: { title: 'Google DeepMind WeatherNext 3 Ensemble Mean' },
    });

    // Row 2: In-Place Patched Weather Body
    const bodyEl = bar.createDiv({ cls: 'vsh-weather-body' });

    const rebuildWorldTrack = () => {
      worldTrack.empty();
      for (const [id, el] of Array.from(pillButtons.entries())) {
        if (!VSH_WEATHER_KR_CITIES.some((c) => c.id === id)) pillButtons.delete(id);
      }
      const worldCities = plugin.getWeatherWorldDeckCities();
      for (const city of worldCities) {
        const isCustom = city.group === 'custom';
        const btn = worldTrack.createEl('button', {
          cls: 'vsh-w-city-pill is-world' + (isCustom ? ' is-pinned' : ''),
          attr: {
            title: `${city.name}${city.country ? ' (' + city.country + ')' : ''}`,
            'data-city-id': city.id,
          },
        });
        if (isCustom) renderIcon(btn, 'pin', 'is-xs');
        btn.createSpan({ text: city.name });
        btn.addEventListener('click', (ev) => {
          ev.preventDefault();
          selectCity(city, false);
        });
        pillButtons.set(city.id, btn);
      }
    };

    const syncActivePills = (cityId, shouldScrollTrack = true) => {
      for (const [id, el] of pillButtons.entries()) {
        el.toggleClass('is-active', id === cityId);
      }
      if (shouldScrollTrack) {
        const activeBtn = pillButtons.get(cityId);
        if (activeBtn && worldTrack.contains(activeBtn) && typeof activeBtn.scrollIntoView === 'function') {
          activeBtn.scrollIntoView({ inline: 'nearest', block: 'nearest', behavior: 'smooth' });
        }
      }
    };

    const updateModelBadge = (entry, staleOffline = false) => {
      if (!entry) {
        modelBadge.textContent = 'WN3';
        modelBadge.title = 'Google DeepMind WeatherNext 3 Ensemble Mean';
        modelBadge.removeClass('is-fallback');
        modelBadge.removeClass('is-offline');
        return;
      }
      const tag = entry.modelTag || 'WN3';
      modelBadge.textContent = tag;
      modelBadge.toggleClass('is-fallback', tag !== 'WN3');
      modelBadge.toggleClass('is-offline', Boolean(staleOffline));
      const fk = kstNowParts(entry.fetchedAt || Date.now());
      const updHm = `${String(fk.hours).padStart(2, '0')}:${String(fk.minutes).padStart(2, '0')} KST`;
      modelBadge.title = `${entry.modelLabel || tag} · 갱신 ${updHm}${staleOffline ? ' (오프라인 캐시)' : ''}`;
    };

    const skyToneClass = (iconName) => {
      if (iconName === 'sun' || iconName === 'cloud-sun') return 'is-sun';
      if (iconName === 'moon' || iconName === 'cloud-moon') return 'is-night';
      if (iconName === 'cloud-rain' || iconName === 'cloud-drizzle') return 'is-rain';
      if (iconName === 'cloud-snow' || iconName === 'snowflake') return 'is-snow';
      if (iconName === 'cloud-lightning') return 'is-storm';
      return 'is-cloud';
    };

    const patchBody = (city, entry, opts = {}) => {
      bodyEl.empty();
      const { loading = false, error = false, staleOffline = false } = opts;
      updateModelBadge(entry, staleOffline);

      if (!entry || !entry.current) {
        const stateBox = bodyEl.createDiv({ cls: 'vsh-w-state' });
        if (error) {
          renderIcon(stateBox, 'wifi-off', 'is-xs');
          stateBox.createSpan({ text: `${city.name} 날씨 데이터를 불러오지 못했습니다.` });
          const retry = stateBox.createEl('button', { cls: 'vsh-w-retry-btn', text: '다시 시도' });
          retry.addEventListener('click', (ev) => {
            ev.preventDefault();
            selectCity(city, true);
          });
        } else {
          renderIcon(stateBox, 'cloud-sun', 'is-xs');
          stateBox.createSpan({ text: loading ? `${city.name} · WeatherNext 3 기상 모델 불러오는 중...` : '날씨 데이터 준비 중...' });
        }
        return;
      }

      const cur = entry.current;
      // Left: Current Weather & Telemetry
      const nowBox = bodyEl.createDiv({ cls: 'vsh-w-now' });
      const skyWell = nowBox.createDiv({ cls: 'vsh-w-sky-well ' + skyToneClass(cur.icon) });
      renderIcon(skyWell, cur.icon, 'is-md');

      const nowInfo = nowBox.createDiv({ cls: 'vsh-w-now-info' });
      const nowTop = nowInfo.createDiv({ cls: 'vsh-w-now-top' });
      nowTop.createSpan({ cls: 'vsh-w-temp', text: `${cur.temp.toFixed(1)}°` });
      const statusText = city.countryCode && city.countryCode !== 'KR'
        ? `${city.name} · 현지 ${cur.localHm} · ${cur.label}`
        : `${city.name} · ${cur.label}`;
      nowTop.createSpan({ cls: 'vsh-w-city-status', text: statusText, attr: { title: `${city.name}${city.region ? ' (' + city.region + ')' : ''} · ${cur.label}` } });

      const isPreset = VSH_WEATHER_KR_CITIES.some((c) => c.id === city.id) || VSH_WEATHER_WORLD_CITIES.some((c) => c.id === city.id);
      if (!isPreset) {
        const pinned = plugin.isWeatherCityPinned(city.id);
        const pinBtn = nowTop.createEl('button', {
          cls: 'vsh-w-pin-btn' + (pinned ? ' is-pinned' : ''),
          attr: {
            title: pinned ? '해외 스왑 덱에서 고정 해제' : '해외 스왑 덱에 고정 (최대 6개)',
            'aria-label': pinned ? '고정 해제' : '스왑 덱에 고정',
          },
        });
        renderIcon(pinBtn, 'pin', 'is-xs');
        pinBtn.createSpan({ text: pinned ? '고정됨' : '고정' });
        pinBtn.addEventListener('click', (ev) => {
          ev.preventDefault();
          const res = plugin.togglePinWeatherCity(city);
          rebuildWorldTrack();
          syncActivePills(city.id, true);
          patchBody(city, entry, opts);
          if (res && res.notice) new obsidian.Notice(res.notice);
        });
      }

      const teleParts = [`체감 ${cur.apparent}°`, `최고 ${cur.todayMax}°/최저 ${cur.todayMin}°`];
      if (cur.humidity !== null) teleParts.push(`습도 ${cur.humidity}%`);
      if (cur.windMs !== null) teleParts.push(`풍속 ${cur.windMs}m/s`);
      if (cur.precip > 0) teleParts.push(`강수 ${cur.precip}mm`);
      if (staleOffline) teleParts.push('오프라인 캐시');
      const teleText = teleParts.join(' · ');
      nowInfo.createDiv({ cls: 'vsh-w-telemetry', text: teleText, attr: { title: teleText } });

      // Middle: Korean MOE Air Quality Pill
      if (entry.airQuality) {
        const aq = entry.airQuality;
        const aqBox = bodyEl.createDiv({
          cls: 'vsh-w-aqi is-' + (aq.worstGrade || 'good'),
          attr: { title: `대기질 (환경부 기준) · 초미세먼지(PM2.5) ${aq.pm25 != null ? aq.pm25 + '㎍/㎥ ' + aq.pm25Label : '-'} · 미세먼지(PM10) ${aq.pm10 != null ? aq.pm10 + '㎍/㎥ ' + aq.pm10Label : '-'}` },
        });
        if (aq.pm25 !== null) {
          const r1 = aqBox.createDiv({ cls: 'vsh-w-aqi-row' });
          r1.createSpan({ cls: 'vsh-w-aqi-dot is-' + aq.pm25Grade });
          r1.createSpan({ cls: 'vsh-w-aqi-k', text: '초미세' });
          r1.createSpan({ cls: 'vsh-w-aqi-v', text: String(aq.pm25) });
          r1.createSpan({ cls: 'vsh-w-aqi-g is-' + aq.pm25Grade, text: aq.pm25Label });
        }
        if (aq.pm10 !== null) {
          const r2 = aqBox.createDiv({ cls: 'vsh-w-aqi-row' });
          r2.createSpan({ cls: 'vsh-w-aqi-dot is-' + aq.pm10Grade });
          r2.createSpan({ cls: 'vsh-w-aqi-k', text: '미세' });
          r2.createSpan({ cls: 'vsh-w-aqi-v', text: String(aq.pm10) });
          r2.createSpan({ cls: 'vsh-w-aqi-g is-' + aq.pm10Grade, text: aq.pm10Label });
        }
      }

      // Right: Inline Hourly/5-Day Forecast Strip
      const fcBox = bodyEl.createDiv({ cls: 'vsh-w-forecast' });
      const curMode = s.weatherViewMode === 'daily' ? 'daily' : 'hourly';
      const modeToggle = fcBox.createDiv({ cls: 'vsh-w-mode-toggle' });
      for (const [mId, mLabel] of [['hourly', '시간'], ['daily', '5일']]) {
        const mBtn = modeToggle.createEl('button', {
          cls: 'vsh-w-mode-btn' + (curMode === mId ? ' is-active' : ''),
          text: mLabel,
        });
        mBtn.addEventListener('click', (ev) => {
          ev.preventDefault();
          if (s.weatherViewMode === mId) return;
          s.weatherViewMode = mId;
          plugin._scheduleWeatherSave();
          patchBody(city, entry, opts);
        });
      }

      const slotsWrap = fcBox.createDiv({ cls: 'vsh-w-slots' + (curMode === 'daily' ? ' is-daily' : '') });
      if (curMode === 'daily') {
        for (const d of (entry.daily5 || []).slice(0, 5)) {
          const slot = slotsWrap.createDiv({
            cls: 'vsh-w-slot',
            attr: { title: `${d.date} (${d.dayLabel}) · ${d.label} · 최고 ${d.max}° / 최저 ${d.min}°${d.precipSum > 0 ? ' · 강수 ' + d.precipSum + 'mm' : ''}` },
          });
          slot.createSpan({ cls: 'vsh-w-slot-time', text: d.dayLabel });
          const ic = slot.createSpan({ cls: 'vsh-w-slot-icon ' + skyToneClass(d.icon) });
          renderIcon(ic, d.icon, 'is-xs');
          const tSpan = slot.createSpan({ cls: 'vsh-w-slot-temp' });
          tSpan.createSpan({ text: `${d.max}°` });
          tSpan.createSpan({ cls: 'vsh-w-slot-low', text: `/${d.min}°` });
        }
      } else {
        for (const h of (entry.hourly6 || []).slice(0, 6)) {
          const slot = slotsWrap.createDiv({
            cls: 'vsh-w-slot',
            attr: { title: `${h.hourLabel} · ${h.label} · ${h.temp}°${h.precip > 0 ? ' · 강수 ' + h.precip + 'mm' : ''}` },
          });
          slot.createSpan({ cls: 'vsh-w-slot-time', text: h.hourLabel });
          const ic = slot.createSpan({ cls: 'vsh-w-slot-icon ' + skyToneClass(h.icon) });
          renderIcon(ic, h.icon, 'is-xs');
          slot.createSpan({ cls: 'vsh-w-slot-temp', text: `${h.temp}°` });
          if (h.precip > 0) {
            slot.createSpan({ cls: 'vsh-w-slot-rain', text: `${h.precip}mm` });
          }
        }
      }
    };

    const selectCity = (city, forceRefresh = false) => {
      if (!city) return;
      this._weatherActiveCity = city;
      plugin.setActiveWeatherCity(city);
      syncActivePills(city.id, true);

      const seq = ++this._weatherReqSeq;
      const cached = plugin.getCachedWeather(city.id);

      if (cached.entry && cached.isStaleUsable && !forceRefresh) {
        // 0ms instant paint from persisted SWR cache
        patchBody(city, cached.entry, { loading: false, staleOffline: false });
        if (cached.isFresh) {
          refreshBtn.removeClass('is-loading');
          return;
        }
      } else if (cached.entry && forceRefresh) {
        patchBody(city, cached.entry, { loading: true });
      } else {
        patchBody(city, null, { loading: true });
      }

      refreshBtn.addClass('is-loading');
      plugin.fetchWeatherForCity(city, forceRefresh).then((freshEntry) => {
        if (!this.containerEl || !this.containerEl.isConnected || seq !== this._weatherReqSeq) return;
        refreshBtn.removeClass('is-loading');
        if (freshEntry) {
          patchBody(city, freshEntry, { loading: false, staleOffline: false });
        } else if (cached.entry) {
          patchBody(city, cached.entry, { loading: false, staleOffline: true });
        } else {
          patchBody(city, null, { loading: false, error: true });
        }
      }).catch(() => {
        if (!this.containerEl || !this.containerEl.isConnected || seq !== this._weatherReqSeq) return;
        refreshBtn.removeClass('is-loading');
        if (cached.entry) {
          patchBody(city, cached.entry, { loading: false, staleOffline: true });
        } else {
          patchBody(city, null, { loading: false, error: true });
        }
      });
    };

    const swapWorldDeck = (dir) => {
      const worldCities = plugin.getWeatherWorldDeckCities();
      if (!worldCities.length) return;
      const curId = this._weatherActiveCity ? this._weatherActiveCity.id : '';
      const idx = worldCities.findIndex((c) => c.id === curId);
      let target;
      if (idx === -1) {
        target = dir > 0 ? worldCities[0] : worldCities[worldCities.length - 1];
      } else {
        target = worldCities[(idx + dir + worldCities.length) % worldCities.length];
      }
      selectCity(target, false);
    };

    const swapAllCities = (dir) => {
      const all = plugin.getWeatherAllSwapCities();
      if (!all.length) return;
      const curId = this._weatherActiveCity ? this._weatherActiveCity.id : '';
      const idx = all.findIndex((c) => c.id === curId);
      const nextIdx = idx === -1 ? 0 : (idx + dir + all.length) % all.length;
      selectCity(all[nextIdx], false);
    };

    prevBtn.addEventListener('click', (ev) => {
      ev.preventDefault();
      swapWorldDeck(-1);
    });
    nextBtn.addEventListener('click', (ev) => {
      ev.preventDefault();
      swapWorldDeck(1);
    });
    refreshBtn.addEventListener('click', (ev) => {
      ev.preventDefault();
      if (this._weatherActiveCity) selectCity(this._weatherActiveCity, true);
    });

    // Touch Swipe Gesture across cities
    let touchStartX = 0;
    let touchStartY = 0;
    let touchSkip = false;
    bar.addEventListener('touchstart', (ev) => {
      if (!ev.touches || ev.touches.length !== 1) return;
      touchSkip = Boolean(ev.target && typeof ev.target.closest === 'function' && ev.target.closest('.vsh-w-search-wrap'));
      touchStartX = ev.touches[0].clientX;
      touchStartY = ev.touches[0].clientY;
    }, { passive: true });
    bar.addEventListener('touchend', (ev) => {
      if (touchSkip || !ev.changedTouches || !ev.changedTouches.length) return;
      const dx = ev.changedTouches[0].clientX - touchStartX;
      const dy = ev.changedTouches[0].clientY - touchStartY;
      if (Math.abs(dx) > 42 && Math.abs(dx) > Math.abs(dy) * 1.4) {
        swapAllCities(dx < 0 ? 1 : -1);
      }
    }, { passive: true });

    // Global City Search (Open-Meteo Geocoding, 260ms debounced)
    const closeDropdown = () => {
      dropdown.removeClass('is-open');
      dropdown.empty();
    };

    searchInput.addEventListener('input', () => {
      const q = searchInput.value.trim();
      if (this._weatherSearchTimer) {
        window.clearTimeout(this._weatherSearchTimer);
        this._weatherSearchTimer = null;
      }
      if (q.length < 2) {
        closeDropdown();
        return;
      }
      const sSeq = ++this._weatherSearchSeq;
      this._weatherSearchTimer = window.setTimeout(async () => {
        this._weatherSearchTimer = null;
        if (!this.containerEl || !this.containerEl.isConnected || sSeq !== this._weatherSearchSeq) return;
        dropdown.empty();
        dropdown.createDiv({ cls: 'vsh-w-search-empty', text: '전 세계 도시 검색 중...' });
        dropdown.addClass('is-open');
        const list = await plugin.searchWeatherCities(q);
        if (!this.containerEl || !this.containerEl.isConnected || sSeq !== this._weatherSearchSeq) return;
        dropdown.empty();
        if (!list.length) {
          dropdown.createDiv({ cls: 'vsh-w-search-empty', text: '일치하는 도시가 없습니다.' });
          return;
        }
        for (const item of list.slice(0, 6)) {
          const optBtn = dropdown.createEl('button', { cls: 'vsh-w-search-item' });
          optBtn.createSpan({ cls: 'vsh-w-search-city', text: item.name });
          const subLabel = item.region && item.region !== item.name
            ? `${item.region}${item.country ? ', ' + item.country : ''}`
            : (item.country || item.countryCode);
          optBtn.createSpan({ cls: 'vsh-w-search-sub', text: subLabel });
          optBtn.addEventListener('click', (ev) => {
            ev.preventDefault();
            ev.stopPropagation();
            searchInput.value = '';
            closeDropdown();
            selectCity(item, false);
          });
        }
      }, 260);
    });

    searchInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') {
        ev.preventDefault();
        searchInput.value = '';
        closeDropdown();
        searchInput.blur();
      }
    });

    this._weatherOutsideClick = (ev) => {
      if (!searchWrap.contains(ev.target)) {
        closeDropdown();
      }
    };
    if (typeof document !== 'undefined' && typeof document.addEventListener === 'function') {
      document.addEventListener('click', this._weatherOutsideClick);
    }

    // Initial render
    rebuildWorldTrack();
    const initCity = plugin.getWeatherCityById(plugin.resolveInitialWeatherCityId()) || VSH_WEATHER_KR_CITIES[0];
    selectCity(initCity, false);
  }

  /* ========================================================================
     PORTAL 2: 500.Hub/today.md (Daily Time-Block & Routine Runner)
     ======================================================================== */
  renderTodayPortal(host, snap) {
    const k = kstNowParts();
    const curMin = k.hours * 60 + k.minutes;
    const dayStart = 7 * 60;
    const dayEnd = 23 * 60 + 40;
    const pct = Math.max(0, Math.min(100, Math.round(((curMin - dayStart) / (dayEnd - dayStart)) * 100)));

    const hero = host.createDiv({ cls: 'vsh-hero' });
    const hLeft = hero.createDiv();
    const eye = hLeft.createDiv({ cls: 'vsh-hero-eyebrow' });
    eye.createSpan({ cls: 'vsh-status-dot' });
    eye.createSpan({ text: `TODAY EXECUTION RUNNER · ${k.dateStr}` });
    hLeft.createEl('h2', { cls: 'vsh-hero-title', text: `오늘의 타임라인 & 가변 슬롯 실행기 (${pct}% 경과)` });
    hLeft.createEl('p', {
      cls: 'vsh-hero-sub',
      text: '핵심 생활 루틴(기상 07:00 · 집중 작업 · 휴식 · 취침 23:40)을 보존하면서 가변 슬롯에 최우선 과제를 배치합니다.',
    });
    const hRight = hero.createDiv({ cls: 'vsh-hero-actions' });
    const b1 = hRight.createEl('button', { cls: 'vsh-btn is-primary' });
    renderIcon(b1, 'play');
    b1.createSpan({ text: '오늘 루틴 문서 열기' });
    this.bindClickOpen(b1, snap.todayRoutinePath || _folderNoteFromRel('200.Docket/210.Routine/211.Rest'), true);

    const b2 = hRight.createEl('button', { cls: 'vsh-btn' });
    renderIcon(b2, 'calendar');
    b2.createSpan({ text: '루틴 허브 열기' });
    this.bindClickOpen(b2, _folderNoteFromRel('200.Docket/210.Routine'), false);

    const progPanel = host.createDiv({ cls: 'vsh-panel' });
    const pHead = progPanel.createDiv({ attr: { style: 'display:flex;justify-content:space-between;align-items:center;font-size:12px;font-weight:700;' } });
    const pStart = pHead.createSpan({ attr: { style: 'display:inline-flex;align-items:center;gap:6px;color:var(--vsh-muted);' } });
    renderIcon(pStart, 'sunrise', 'is-xs');
    pStart.createSpan({ text: '07:00 기상 · 출발' });

    pHead.createSpan({
      text: `KST ${String(k.hours).padStart(2, '0')}:${String(k.minutes).padStart(2, '0')} · ${pct}% 진행`,
      attr: { style: 'font-family:var(--vsh-mono);color:var(--vsh-accent-bright);' },
    });

    const pEnd = pHead.createSpan({ attr: { style: 'display:inline-flex;align-items:center;gap:6px;color:var(--vsh-muted);' } });
    renderIcon(pEnd, 'moon', 'is-xs');
    pEnd.createSpan({ text: '23:40 취침' });

    const track = progPanel.createDiv({ cls: 'vsh-progress-track' });
    track.createDiv({ cls: 'vsh-progress-fill', attr: { style: `width:${pct}%;` } });
    const ticks = progPanel.createDiv({ cls: 'vsh-time-ticks' });
    ticks.createSpan({ text: '07:00' });
    ticks.createSpan({ text: '11:00' });
    ticks.createSpan({ text: '15:00' });
    ticks.createSpan({ text: '19:00' });
    ticks.createSpan({ text: '23:40' });

    // 3-Card Daily Routine & Vitality Visual Strip
    const healthRel = '200.Docket/210.Routine/213.Health';
    const dailyRel = '200.Docket/210.Routine/211.Rest';
    const wpRel = '200.Docket/220.Work/222.Drafts';
    const vitGrid = host.createDiv({ cls: 'vsh-card-grid' });
    const vitCards = [
      { idx: '01', badge: 'HEALTH', scene: '', icon: 'heart-pulse', accent: '#34d399', title: '213.Health · 식단 & 건강 관리', desc: '식사 · 영양 · 운동 · 스트레칭 · 수면위생 루틴 허브', art: '', path: _folderNoteFromRel(healthRel), prefix: healthRel + '/' },
      { idx: '02', badge: 'ROUTINE', scene: '', icon: 'sun', accent: '#60a5fa', title: '211.Rest · 일간 휴식 & 루틴', desc: '핵심 일간 루틴 · 데일리 실행 체크리스트 아카이브', art: '', path: _folderNoteFromRel(dailyRel), prefix: dailyRel + '/' },
      { idx: '03', badge: 'FOCUS', scene: '', icon: 'hammer', accent: '#fbbf24', title: '222.Drafts · 집중 작업지', desc: '진행 중 핵심 프로젝트 작업지 및 산출물 스튜디오', art: '', path: _folderNoteFromRel(wpRel), prefix: wpRel + '/' },
    ];
    for (const vc of vitCards) {
      const cnt = snap.allFiles.filter((f) => !f.structural && vshPathStartsWithCi(f.logical, vc.prefix)).length;
      const card = vitGrid.createDiv({ cls: 'vsh-card' });
      const artUrl = this.plugin.getHubAssetUrl(vc.art);
      if (artUrl) {
        const cov = card.createDiv({ cls: 'vsh-card-cover' });
        cov.style.backgroundImage = `url("${artUrl}")`;
        cov.createSpan({ cls: 'vsh-cover-idx', text: `${vc.idx} / ${vc.badge}` });
        cov.createSpan({ cls: 'vsh-cover-scene', text: vc.scene });
      }
      const top = card.createDiv({ cls: 'vsh-card-top' });
      const left = top.createDiv({ cls: 'vsh-card-head-left' });
      renderIconWell(left, vc.icon, vc.accent);
      const tb = left.createDiv();
      tb.createDiv({ cls: 'vsh-card-title', text: vc.title });
      tb.createDiv({ cls: 'vsh-card-desc', text: vc.desc });
      const meta = card.createDiv({ cls: 'vsh-card-meta' });
      meta.createSpan({ text: cnt > 0 ? `수록 자산 ${cnt.toLocaleString()}건` : '전용 테마 허브' });
      const cue = meta.createSpan({ cls: 'vsh-link-cue' });
      cue.createSpan({ text: '포털 열기' });
      renderIcon(cue, 'arrow-up-right', 'is-xs');
      this.bindClickOpen(card, vc.path, false);
    }

    const split = host.createDiv({ cls: 'vsh-split-2' });
    const colLeft = split.createDiv({ cls: 'vsh-panel' });
    const clHead = colLeft.createDiv({ cls: 'vsh-panel-head' });
    const clTitle = clHead.createDiv({ cls: 'vsh-panel-title' });
    renderIcon(clTitle, 'target');
    clTitle.createSpan({ text: '최우선 마감 실행 큐 (D-Day 순)' });

    const urgent = snap.upcomingTasks.slice(0, 7);
    if (!urgent.length) {
      colLeft.createDiv({ cls: 'vsh-empty', text: '예정된 마감 일정이 없습니다.' });
    } else {
      for (const t of urgent) {
        const row = colLeft.createDiv({ cls: 'vsh-slot-item' + (t.dDay <= 3 ? ' is-now' : '') });
        const l = row.createDiv({ attr: { style: 'min-width:0;' } });
        const tr = l.createDiv({ cls: 'vsh-rail-title-row' });
        tr.createSpan({ cls: 'vsh-tag-kind' + (t.isExam ? ' is-exam' : ''), text: t.isExam ? 'EXAM' : 'TASK' });
        tr.createSpan({ text: `[${t.subject}] ${t.title}` });
        l.createDiv({
          cls: 'vsh-rail-sub',
          text: `${t.date}${t.timeHm ? ' ' + t.timeHm : ''}${t.location ? ' · ' + t.location : ''}`,
        });
        row.createSpan({
          cls: 'vsh-badge ' + (t.dDay <= 3 ? 'is-urgent' : t.dDay <= 10 ? 'is-soon' : 'is-info'),
          text: t.dDay === 0 ? 'D-DAY' : `D-${t.dDay}`,
        });
        this.bindClickOpen(row, t.path, true);
      }
    }

    const colRight = split.createDiv({ cls: 'vsh-panel' });
    const crHead = colRight.createDiv({ cls: 'vsh-panel-head' });
    const crTitle = crHead.createDiv({ cls: 'vsh-panel-title' });
    renderIcon(crTitle, 'compass');
    crTitle.createSpan({ text: '핵심 플래너 & 주기별 루틴 매트릭스' });

    const rawDir = '900.maintenance/940.llm-wiki/941.raw';
    const tasksRel = '200.Docket/220.Work';
    const timelineRel = '200.Docket/230.Timeline';
    const routineRel = '200.Docket/210.Routine';
    const quickLinks = [
      ['repeat', '일간 반복 업무 (Daily Tasks)', `${rawDir}/${tasksRel}/,tasks;;daily.md`],
      ['calendar-days', '주간 동기화 업무 (Weekly Review)', `${rawDir}/${tasksRel}/,tasks;;weekly.md`],
      ['milestone', '월간 목표 총괄 (Monthly Goals)', `${rawDir}/${tasksRel}/,tasks;;monthly.md`],
      ['clock', '주간 타임라인 (Weekly Schedule)', _folderNoteFromRel(timelineRel)],
      ['compass', '루틴 허브 (Routine Hub)', _folderNoteFromRel(routineRel)],
    ];
    for (const [ic, lbl, p] of quickLinks) {
      const row = colRight.createDiv({ cls: 'vsh-slot-item' });
      const leftSpan = row.createSpan({ attr: { style: 'display:inline-flex;align-items:center;gap:8px;font-weight:650;font-size:12.6px;' } });
      renderIcon(leftSpan, ic, 'is-xs');
      leftSpan.createSpan({ text: lbl });
      const cue = row.createSpan({ cls: 'vsh-badge' });
      cue.createSpan({ text: 'OPEN' });
      renderIcon(cue, 'arrow-up-right', 'is-xs');
      this.bindClickOpen(row, p, true);
    }

    const tHead = host.createDiv({ cls: 'vsh-sec-head' });
    const tTitle = tHead.createDiv({ cls: 'vsh-sec-title' });
    renderIcon(tTitle, 'file-check-2');
    tTitle.createSpan({ text: `금일(${k.dateStr}) 수정된 노트 (${snap.modifiedTodayFiles.length}건)` });

    const resultsMount = host.createDiv({ cls: 'vsh-results-mount' });
    const renderTodayTable = () => {
      resultsMount.empty();
      const s = this.plugin.getSnapshot();
      this.renderFileTable(resultsMount, s.modifiedTodayFiles.length ? s.modifiedTodayFiles : s.recentContentFiles, {
        onControlChange: renderTodayTable,
        policyLabel: this.policy.label,
      });
    };
    this._resultsUpdater = renderTodayTable;
    renderTodayTable();
  }

  /* ========================================================================
     PORTAL 3: 500.Hub/projects.md (6-Track Projects & Study Command Portal)
     ======================================================================== */
  renderUniversityPortal(host, snap) {
    const hero = host.createDiv({ cls: 'vsh-hero' });
    hero.style.setProperty('--vsh-hero-glow-1', 'rgba(99, 102, 241, 0.24)');
    const hLeft = hero.createDiv();
    const eye = hLeft.createDiv({ cls: 'vsh-hero-eyebrow' });
    eye.createSpan({ cls: 'vsh-status-dot' });
    eye.createSpan({ text: 'PROJECTS & STUDY TRACKS COMMAND' });
    hLeft.createEl('h2', { cls: 'vsh-hero-title', text: '핵심 프로젝트 · 학습 트랙 커맨드 센터' });
    hLeft.createEl('p', {
      cls: 'vsh-hero-sub',
      text: '원본 참고자료(410.Library) · 진행 중 작업지(222.Drafts) · 검증 최종 출고(480.Publish) 3-Tier 생애주기를 통합 제어합니다.',
    });
    const timelineRel = '200.Docket/230.Timeline';
    const outboxRel = '400.Archive/480.Publish';
    const wpRel = '200.Docket/220.Work/222.Drafts';
    const projRel = '300.Field/310.Focus/311.Projects';
    const hRight = hero.createDiv({ cls: 'vsh-hero-actions' });
    const bExam = hRight.createEl('button', { cls: 'vsh-btn is-primary' });
    renderIcon(bExam, 'calendar-clock');
    bExam.createSpan({ text: '타임라인 허브' });
    this.bindClickOpen(bExam, _folderNoteFromRel(timelineRel), false);

    const bOut = hRight.createEl('button', { cls: 'vsh-btn' });
    renderIcon(bOut, 'package-check');
    bOut.createSpan({ text: '480.Publish 출고' });
    this.bindClickOpen(bOut, _folderNoteFromRel(outboxRel), false);

    this.renderTaskCountdownSection(host, snap.upcomingTasks.slice(0, 8), '핵심 마일스톤 · 마감 실시간 카운트다운', 'timer');

    const cHead = host.createDiv({ cls: 'vsh-sec-head' });
    const cTitle = cHead.createDiv({ cls: 'vsh-sec-title' });
    renderIcon(cTitle, 'graduation-cap');
    cTitle.createSpan({ text: '프로젝트 · 학습 트랙 보드 (카드 클릭 시 하단 탐색기 필터)' });

    const cGrid = host.createDiv({ cls: 'vsh-card-grid' });
    const courseCards = [];

    const fHead = host.createDiv({ cls: 'vsh-sec-head' });
    const fTitle = fHead.createDiv({ cls: 'vsh-sec-title' });
    const resetMount = fHead.createDiv();
    const resultsMount = host.createDiv({ cls: 'vsh-results-mount' });

    const renderUniResults = () => {
      for (const [slug, cardEl] of courseCards) {
        cardEl.toggleClass('is-selected', this.activeTab === slug);
      }
      const selCourse = COURSES.find((x) => x.slug === this.activeTab);
      fTitle.empty();
      renderIcon(fTitle, 'folder-search');
      fTitle.createSpan({
        text: selCourse ? `[${selCourse.name}] 활성 작업지 & 최종 출고` : '전체 활성 작업지 (222.Drafts) & 최근 출고',
      });

      resetMount.empty();
      if (selCourse) {
        const resetBtn = resetMount.createEl('button', { cls: 'vsh-pill' });
        renderIcon(resetBtn, 'rotate-ccw', 'is-xs');
        resetBtn.createSpan({ text: '전체 트랙 보기' });
        resetBtn.addEventListener('click', () => {
          this.activeTab = 'all';
          renderUniResults();
        });
      }

      resultsMount.empty();
      const curSnap = this.plugin.getSnapshot();
      let uniPool = curSnap.allFiles.filter(
        (f) =>
          !f.structural &&
          vshPathStartsWithCi(f.logical, wpRel + '/', outboxRel + '/', projRel + '/')
      );
      if (selCourse) {
        uniPool = uniPool.filter(
          (f) =>
            vshPathIncludesCi(f.logical, `/${selCourse.slug}/`) ||
            selCourse.tokens.some((tk) => f.nameLow.includes(tk) || f.nameLow.includes(selCourse.name.toLowerCase()))
        );
      }
      this.renderFileTable(resultsMount, uniPool, {
        onControlChange: renderUniResults,
        policyLabel: this.policy.label,
      });
    };

    for (const c of COURSES) {
      const wpFiles = snap.allFiles.filter((f) => vshPathStartsWithCi(f.logical, `${wpRel}/${c.slug}/`) && !f.structural);
      const outFiles = snap.allFiles.filter(
        (f) =>
          vshPathStartsWithCi(f.logical, outboxRel + '/') &&
          !f.structural &&
          c.tokens.some((tk) => f.nameLow.includes(tk) || f.nameLow.includes(c.name.toLowerCase()))
      );
      const nextTask = snap.upcomingTasks.find((t) => t.subject === c.name);

      const card = cGrid.createDiv({ cls: 'vsh-card has-accent-bar' });
      card.style.setProperty('--card-accent', c.accent);

      const top = card.createDiv({ cls: 'vsh-card-top' });
      const left = top.createDiv({ cls: 'vsh-card-head-left' });
      renderIconWell(left, c.icon, c.accent);
      const tb = left.createDiv();
      const idxLine = tb.createDiv({ cls: 'vsh-mono-idx', text: `${c.code} · ${c.room}` });
      idxLine.style.marginBottom = '2px';
      tb.createDiv({ cls: 'vsh-card-title', text: c.name });
      tb.createDiv({ cls: 'vsh-card-desc', text: nextTask ? `다음 일정: ${nextTask.date} ${nextTask.title}` : c.desc });

      top.createSpan({
        cls: 'vsh-badge ' + (nextTask && nextTask.dDay <= 5 ? 'is-urgent' : 'is-info'),
        text: nextTask ? (nextTask.dDay === 0 ? 'D-DAY' : `D-${nextTask.dDay}`) : 'ACTIVE',
      });

      const meta = card.createDiv({ cls: 'vsh-card-meta' });
      meta.createSpan({ text: `작업지 ${wpFiles.length} · 산출물 ${outFiles.length}` });
      const actWrap = meta.createDiv({ attr: { style: 'display:flex;gap:5px;' } });

      const wpBtn = actWrap.createEl('button', { cls: 'vsh-pill' });
      wpBtn.createSpan({ text: '작업지' });
      wpBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        this.openVaultPath(`${wpRel}/${c.slug}/${c.slug}.md`, ev, false);
      });

      card.addEventListener('click', () => {
        this.activeTab = this.activeTab === c.slug ? 'all' : c.slug;
        renderUniResults();
      });
      courseCards.push([c.slug, card]);
    }

    this._resultsUpdater = renderUniResults;
    renderUniResults();
  }

  /* ========================================================================
     PORTAL 4: 500.Hub/spaces.md (Field & Creative Spaces Lounge)
     ======================================================================== */
  renderSpacesPortal(host, snap) {
    const hero = host.createDiv({ cls: 'vsh-hero' });
    hero.style.setProperty('--vsh-hero-glow-1', 'rgba(251, 113, 133, 0.22)');
    hero.style.setProperty('--vsh-hero-glow-2', 'rgba(192, 132, 252, 0.18)');
    const hLeft = hero.createDiv();
    const eye = hLeft.createDiv({ cls: 'vsh-hero-eyebrow' });
    eye.createSpan({ cls: 'vsh-status-dot' });
    eye.createSpan({ text: 'FIELD · CREATIVE · HOBBIES · LIFE SPACES' });
    hLeft.createEl('h2', { cls: 'vsh-hero-title', text: '관심 영역 · 창작 · 라이프 스페이스 라운지' });
    hLeft.createEl('p', {
      cls: 'vsh-hero-sub',
      text: '300.Field 하위 포커스 프로젝트(310.Focus)와 미디어·문화·취미·실천 라운지(320.Lounge)를 단일 허브에서 탐색합니다.',
    });
    const domainsRel = '300.Field/320.Lounge';
    const projectsRel = '300.Field/310.Focus/311.Projects';
    const healthRel = '200.Docket/210.Routine/213.Health';
    const mediaRel = '300.Field/320.Lounge/321.Media';
    const hobbiesRel = '300.Field/320.Lounge/323.Hobbies';
    const practiceRel = '300.Field/320.Lounge/324.Practice';

    const hRight = hero.createDiv({ cls: 'vsh-hero-actions' });
    const bProj = hRight.createEl('button', { cls: 'vsh-btn is-primary' });
    renderIcon(bProj, 'compass');
    bProj.createSpan({ text: '311.Projects 허브' });
    this.bindClickOpen(bProj, _folderNoteFromRel(projectsRel), false);

    const bSp = hRight.createEl('button', { cls: 'vsh-btn' });
    renderIcon(bSp, 'sparkles');
    bSp.createSpan({ text: '320.Lounge 전체' });
    this.bindClickOpen(bSp, _folderNoteFromRel(domainsRel), false);

    const spHead = host.createDiv({ cls: 'vsh-sec-head' });
    const spTitle = spHead.createDiv({ cls: 'vsh-sec-title' });
    renderIcon(spTitle, 'sparkles');
    spTitle.createSpan({ text: '테마별 라이프 · 도메인 포털 컬렉션' });

    const spGrid = host.createDiv({ cls: 'vsh-card-grid' });
    const spaceShowcase = [
      { idx: '01', badge: 'PROJECTS', icon: 'rocket', accent: '#818cf8', title: '311.Projects · 핵심 프로젝트', desc: '장기 목표, 사이드 프로젝트, 실천 트래킹 아카이브', path: _folderNoteFromRel(projectsRel), prefix: projectsRel + '/' },
      { idx: '02', badge: 'HEALTH', icon: 'heart-pulse', accent: '#34d399', title: '213.Health · 건강 & 루틴', desc: '식단 · 영양 · 운동 · 수면위생 및 컨디션 관리', path: _folderNoteFromRel(healthRel), prefix: healthRel + '/' },
      { idx: '03', badge: 'MEDIA', icon: 'film', accent: '#fb7185', title: '321.Media · 미디어 & 큐레이션', desc: '영상 · 아티클 · 다큐멘터리 · 여가 큐레이션 아카이브', path: _folderNoteFromRel(mediaRel), prefix: mediaRel + '/' },
      { idx: '04', badge: 'HOBBIES', icon: 'palette', accent: '#a78bfa', title: '323.Hobbies · 취미 & 관심사', desc: '음악, 독서, 크리에이티브 취미 및 개인 컬렉션', path: _folderNoteFromRel(hobbiesRel), prefix: hobbiesRel + '/' },
      { idx: '05', badge: 'PRACTICE', icon: 'flame', accent: '#60a5fa', title: '324.Practice · 실천 & 로그', desc: '데일리 실천 로그, 회고, 기술 연마 트래킹', path: _folderNoteFromRel(practiceRel), prefix: practiceRel + '/' },
      { idx: '06', badge: 'LOUNGE', icon: 'layers', accent: '#fbbf24', title: '320.Lounge · 전체 라운지', desc: '모든 관심사 및 지속 라운지 노트를 한눈에 탐색', path: _folderNoteFromRel(domainsRel), prefix: domainsRel + '/' },
    ];
    for (const sc of spaceShowcase) {
      const cnt = snap.allFiles.filter((f) => !f.structural && vshPathStartsWithCi(f.logical, sc.prefix)).length;
      const card = spGrid.createDiv({ cls: 'vsh-card' });
      const top = card.createDiv({ cls: 'vsh-card-top' });
      const left = top.createDiv({ cls: 'vsh-card-head-left' });
      renderIconWell(left, sc.icon, sc.accent);
      const tb = left.createDiv();
      tb.createDiv({ cls: 'vsh-card-title', text: sc.title });
      tb.createDiv({ cls: 'vsh-card-desc', text: sc.desc });
      top.createSpan({ cls: 'vsh-badge is-info', text: sc.badge });
      const meta = card.createDiv({ cls: 'vsh-card-meta' });
      meta.createSpan({ text: cnt > 0 ? `수록 자산 ${cnt.toLocaleString()}건` : '전용 테마 허브' });
      const cue = meta.createSpan({ cls: 'vsh-link-cue' });
      cue.createSpan({ text: '포털 열기' });
      renderIcon(cue, 'arrow-up-right', 'is-xs');
      this.bindClickOpen(card, sc.path, false);
    }

    const sHead = host.createDiv({ cls: 'vsh-sec-head' });
    const sTitle = sHead.createDiv({ cls: 'vsh-sec-title' });
    renderIcon(sTitle, 'layers');
    sTitle.createSpan({ text: '스페이스 카테고리별 탐색' });

    const tabs = sHead.createDiv({ cls: 'vsh-tabs' });
    const spaceCats = [
      ['all', '전체 Field', 'layout-grid'],
      ['310.Focus', 'Focus', 'rocket'],
      ['320.Lounge', 'Lounge', 'sparkles'],
    ];

    const tabBtns = [];
    const resultsMount = host.createDiv({ cls: 'vsh-results-mount' });

    const renderSpacesTable = () => {
      resultsMount.empty();
      const curSnap = this.plugin.getSnapshot();
      let pool = curSnap.allFiles.filter(
        (f) => !f.structural && vshPathStartsWithCi(f.logical, '300.Field/')
      );
      if (this.activeTab !== 'all') {
        pool = pool.filter((f) => vshPathIncludesCi(f.logical, `/${this.activeTab}/`));
      }
      this.renderFileTable(resultsMount, pool, {
        onControlChange: renderSpacesTable,
        policyLabel: this.policy.label,
      });
    };

    for (const [cid, clabel, cicon] of spaceCats) {
      const b = tabs.createEl('button', {
        cls: 'vsh-tab' + (this.activeTab === cid ? ' is-active' : ''),
      });
      renderIcon(b, cicon, 'is-xs');
      b.createSpan({ text: clabel });
      b.addEventListener('click', () => {
        this.activeTab = cid;
        for (const [id, elBtn] of tabBtns) elBtn.toggleClass('is-active', id === cid);
        renderSpacesTable();
      });
      tabBtns.push([cid, b]);
    }

    this._resultsUpdater = renderSpacesTable;
    renderSpacesTable();
  }

  /* ========================================================================
     PORTAL 5: 500.Hub/knowledge.md (46-Leaf Science & Knowledge Explorer)
     ======================================================================== */
  renderKnowledgePortal(host, snap) {
    const hero = host.createDiv({ cls: 'vsh-hero' });
    hero.style.setProperty('--vsh-hero-glow-1', 'rgba(56, 189, 248, 0.24)');
    const hLeft = hero.createDiv();
    const eye = hLeft.createDiv({ cls: 'vsh-hero-eyebrow' });
    eye.createSpan({ cls: 'vsh-status-dot' });
    eye.createSpan({ text: '100.ATLAS · PMEST V2 + UDC ACADEMIC TAXONOMY' });
    hLeft.createEl('h2', { cls: 'vsh-hero-title', text: '학문 · 지식 아카이브 탐색기 (46개 정규 과학 리프)' });
    hLeft.createEl('p', {
      cls: 'vsh-hero-sub',
      text: '110.Science(자연·형식·응용·사회) · 120.Humanities · 130.Protoscience · 140.Unproven · 150.Practice 전 영역을 패싯별로 조회합니다.',
    });

    const natSciRel = '100.Atlas/110.Science/111.Natural-science';
    const formSciRel = '100.Atlas/110.Science/112.Formal-science';
    const appSciRel = '100.Atlas/110.Science/113.Applied-science';
    const socSciRel = '100.Atlas/110.Science/114.Social-science';
    const humRel = '100.Atlas/120.Humanities';
    const occRel = '100.Atlas/150.Practice';
    const vaultRootRel = '100.Atlas';
    const _baseOf = (rel) => (rel ? rel.split('/').pop() : '');

    const pillars = [
      { idx: '01', id: _baseOf(natSciRel), icon: 'atom', accent: '#38bdf8', title: '111. 자연과학 (5분과)', desc: '천문 · 생물 · 화학 · 지구 · 물리학', path: _folderNoteFromRel(natSciRel) },
      { idx: '02', id: _baseOf(formSciRel), icon: 'binary', accent: '#818cf8', title: '112. 형식과학 (9분과)', desc: '컴퓨터과학 · 수학 · 통계 · 논리 · 시스템공학', path: _folderNoteFromRel(formSciRel) },
      { idx: '03', id: _baseOf(appSciRel), icon: 'wrench', accent: '#34d399', title: '113. 응용과학 (13분과)', desc: '공학 · 의학 · 시스템공학 · 경영과학 · 건축', path: _folderNoteFromRel(appSciRel) },
      { idx: '04', id: _baseOf(socSciRel), icon: 'landmark', accent: '#fbbf24', title: '114. 사회과학 (19분과)', desc: '경제 · 심리 · 사회 · 법학 · 정치 · 교육학', path: _folderNoteFromRel(socSciRel) },
      { idx: '05', id: _baseOf(humRel), icon: 'scroll-text', accent: '#fb7185', title: '120. 인문학', desc: '철학 · 역사 · 언어 · 문학 · 예술학', path: _folderNoteFromRel(humRel) },
      { idx: '06', id: _baseOf(occRel), icon: 'briefcase', accent: '#c084fc', title: '150. 실천 · 전문기술', desc: '151.Expertise(공학·CLI·Obsidian·연구) · 152.Career · 153.Living · 154.Peers', path: _folderNoteFromRel(occRel) },
    ];

    const cGrid = host.createDiv({ cls: 'vsh-card-grid' });
    const pillarCards = [];

    const nHead = host.createDiv({ cls: 'vsh-sec-head' });
    const nTitle = nHead.createDiv({ cls: 'vsh-sec-title' });
    const rstMount = nHead.createDiv();
    const resultsMount = host.createDiv({ cls: 'vsh-results-mount' });

    const renderKnowResults = () => {
      for (const [pid, cardEl, statusSpan] of pillarCards) {
        const act = this.activeTab === pid;
        cardEl.toggleClass('is-selected', act);
        statusSpan.textContent = act ? '현재 필터 적용 중' : '클릭하여 노트 필터';
      }
      nTitle.empty();
      renderIcon(nTitle, 'book-open');
      nTitle.createSpan({
        text: this.activeTab === 'all' ? '100.Atlas 전체 지식 노트' : `[${this.activeTab}] 수록 노트`,
      });
      rstMount.empty();
      if (this.activeTab !== 'all') {
        const rst = rstMount.createEl('button', { cls: 'vsh-pill' });
        renderIcon(rst, 'rotate-ccw', 'is-xs');
        rst.createSpan({ text: '필터 해제' });
        rst.addEventListener('click', () => {
          this.activeTab = 'all';
          renderKnowResults();
        });
      }
      resultsMount.empty();
      const curSnap = this.plugin.getSnapshot();
      let kPool = curSnap.allFiles.filter((f) => !f.structural && vshPathStartsWithCi(f.logical, vaultRootRel + '/'));
      if (this.activeTab !== 'all') {
        kPool = kPool.filter((f) => vshPathIncludesCi(f.logical, `/${this.activeTab}/`));
      }
      this.renderFileTable(resultsMount, kPool, {
        onControlChange: renderKnowResults,
        policyLabel: this.policy.label,
      });
    };

    for (const p of pillars) {
      const cnt = snap.allFiles.filter((f) => !f.structural && vshPathIncludesCi(f.logical, `/${p.id}/`)).length;
      const card = cGrid.createDiv({ cls: 'vsh-card has-accent-bar' });
      card.style.setProperty('--card-accent', p.accent);

      const top = card.createDiv({ cls: 'vsh-card-top' });
      const left = top.createDiv({ cls: 'vsh-card-head-left' });
      renderIconWell(left, p.icon, p.accent);
      const tb = left.createDiv();
      tb.createDiv({ cls: 'vsh-mono-idx', text: `PILLAR ${p.idx}` });
      tb.createDiv({ cls: 'vsh-card-title', text: p.title });
      tb.createDiv({ cls: 'vsh-card-desc', text: p.desc });
      top.createSpan({ cls: 'vsh-badge is-info', text: `${cnt}편` });

      const meta = card.createDiv({ cls: 'vsh-card-meta' });
      const statusSpan = meta.createSpan({ text: '클릭하여 노트 필터' });
      const openBtn = meta.createEl('button', { cls: 'vsh-pill' });
      openBtn.createSpan({ text: '폴더 포털' });
      renderIcon(openBtn, 'arrow-up-right', 'is-xs');
      openBtn.addEventListener('click', (ev) => {
        ev.stopPropagation();
        this.openVaultPath(p.path, ev, false);
      });
      card.addEventListener('click', () => {
        this.activeTab = this.activeTab === p.id ? 'all' : p.id;
        renderKnowResults();
      });
      pillarCards.push([p.id, card, statusSpan]);
    }

    this._resultsUpdater = renderKnowResults;
    renderKnowResults();
  }

  /* ========================================================================
     TAILORED PER-FOLDER ARCHITECTURAL PORTAL (mode: "folder")
     ======================================================================== */
  renderFolderPortal(host, snap, folderRel) {
    const theme = FOLDER_THEMES.find((t) => t.match.test(folderRel)) || {
      icon: 'folder-open',
      accent: '#38bdf8',
      badge: 'FOLDER PORTAL',
      glow1: 'rgba(56,189,248,0.18)',
      glow2: 'rgba(129,140,248,0.12)',
      desc: '폴더 맞춤형 실시간 하위 디렉터리 · 노트 · 첨부 자산 인터랙티브 탐색 포털',
    };

    const prefix = folderRel ? folderRel + '/' : '';
    const computeFolderData = (curSnap) => {
      const descFiles = curSnap.allFiles.filter((f) => !f.structural && f.logical.startsWith(prefix));
      const directFiles = descFiles.filter((f) => !f.logical.slice(prefix.length).includes('/'));
      const subMap = new Map();
      for (const f of curSnap.allFiles) {
        if (!f.logical.startsWith(prefix)) continue;
        const rest = f.logical.slice(prefix.length);
        const slash = rest.indexOf('/');
        if (slash > 0) {
          const subName = rest.slice(0, slash);
          if (subName.startsWith('.') || subName === '_superseded' || subName.endsWith('.log')) continue;
          const prev = subMap.get(subName) || { name: subName, count: 0, latestMtime: 0 };
          if (!f.structural) prev.count += 1;
          if (f.mtime > prev.latestMtime) prev.latestMtime = f.mtime;
          subMap.set(subName, prev);
        }
      }
      const subfolders = Array.from(subMap.values()).sort((a, b) => a.name.localeCompare(b.name, 'ko'));
      const extCounter = new Map();
      for (const f of descFiles) {
        if (!f.ext || f.ext === 'ini') continue;
        extCounter.set(f.ext, (extCounter.get(f.ext) || 0) + 1);
      }
      const extRank = (extName) => {
        const idx = EXTENSION_PRIORITY_ORDER.indexOf(extName);
        return idx >= 0 ? idx : 999;
      };
      const topExts = Array.from(extCounter.entries())
        .sort((a, b) => {
          const ra = extRank(a[0]);
          const rb = extRank(b[0]);
          if (ra !== rb) return ra - rb;
          return b[1] - a[1];
        })
        .slice(0, 8);
      return { descFiles, directFiles, subfolders, topExts };
    };

    const initData = computeFolderData(snap);
    const folderLeaf = folderRel.split('/').pop() || 'Root';
    const hero = host.createDiv({ cls: 'vsh-hero is-compact' });
    hero.style.setProperty('--vsh-hero-glow-1', theme.glow1);
    hero.style.setProperty('--vsh-hero-glow-2', theme.glow2);
    const folderArt = theme.art || resolveFolderHeroArt(folderRel);
    if (folderArt) {
      this.plugin.applyHeroArt(hero, folderArt);
    }

    const hLeft = hero.createDiv();
    const eye = hLeft.createDiv({ cls: 'vsh-hero-eyebrow' });
    eye.createSpan({ cls: 'vsh-status-dot' });
    eye.createSpan({ text: `${theme.badge} · ${folderRel}` });

    const tRow = hLeft.createDiv({ cls: 'vsh-hero-title-row' });
    renderIconWell(tRow, theme.icon, theme.accent);
    tRow.createEl('h2', { cls: 'vsh-hero-title', text: this.cfg.title || folderLeaf });
    const folderSubText = this.cfg.subtitle || theme.desc;
    if (folderSubText) {
      hLeft.createEl('p', { cls: 'vsh-hero-sub', text: folderSubText });
    }

    const hRight = hero.createDiv({ cls: 'vsh-hero-actions' });
    const slashParent = folderRel.lastIndexOf('/');
    if (slashParent > 0) {
      const parentRel = folderRel.slice(0, slashParent);
      const parentLeaf = parentRel.split('/').pop();
      const parentNote = `${parentRel}/${parentLeaf}.md`;
      if (this.plugin.app.vault.getAbstractFileByPath(parentNote)) {
        const bUp = hRight.createEl('button', { cls: 'vsh-btn' });
        renderIcon(bUp, 'arrow-up-left');
        bUp.createSpan({ text: parentLeaf });
        this.bindClickOpen(bUp, parentNote, false);
      }
    }

    // 4-KPI Folder Strip
    const dominantPct = initData.topExts[0] && initData.descFiles.length ? Math.round((initData.topExts[0][1] / initData.descFiles.length) * 100) : 0;
    const latestReadable =
      initData.descFiles.find((f) => f.isHumanFocus && !f.isAiArtifact) ||
      initData.descFiles.find((f) => !f.isBulkAutoMd && !f.isAiArtifact) ||
      initData.descFiles[0];
    const kpiSettings = (this.plugin && this.plugin.settings) || DEFAULT_SETTINGS;
    const latestKpiText = latestReadable
      ? (isVshAnyShortenActive(kpiSettings)
        ? formatVshItemDisplay(latestReadable, kpiSettings, { folderRel, portal: this.portal }).text
        : latestReadable.displayTitle)
      : '-';
    const kGrid = host.createDiv({ cls: 'vsh-kpi-grid is-4' });
    const fKpis = [
      { l: '전체 수록 파일', v: initData.descFiles.length.toLocaleString(), f: `직속 파일 ${initData.directFiles.length}건`, ic: 'files', col: theme.accent, pct: 100, go: '' },
      { l: '하위 디렉터리', v: `${initData.subfolders.length}`, f: initData.subfolders.length ? initData.subfolders.slice(0, 2).map((s) => s.name).join(' · ') : '리프 디렉터리', ic: 'folder-tree', col: '#818cf8', pct: initData.subfolders.length ? Math.min(100, initData.subfolders.length * 10) : 20, go: '' },
      { l: '주요 포맷 분포', v: initData.topExts[0] ? `.${initData.topExts[0][0]} (${initData.topExts[0][1]})` : '-', f: initData.topExts.slice(1, 4).map(([e, c]) => `.${e} ${c}`).join(' · ') || '단일 포맷', ic: 'pie-chart', col: '#34d399', pct: dominantPct || 35, go: '' },
      { l: '최근 업데이트', v: latestReadable ? (latestReadable.explicitDateStr || latestReadable.dateStr) : '-', f: latestKpiText.slice(0, 28), fTitle: latestReadable ? `${latestReadable.displayTitle}${latestReadable.explicitDateStr && latestReadable.dateStr && latestReadable.explicitDateStr !== latestReadable.dateStr ? ` (파일 날짜: ${latestReadable.explicitDateStr} · 실제 수정일: ${latestReadable.dateStr})` : ''}` : '', ic: 'clock', col: '#fbbf24', pct: 80, go: latestReadable ? latestReadable.path : '' },
    ];
    for (const fk of fKpis) {
      const c = kGrid.createDiv({ cls: 'vsh-kpi-card' + (fk.go ? '' : ' is-static') });
      c.style.setProperty('--kpi-color', fk.col);
      const top = c.createDiv({ cls: 'vsh-kpi-label' });
      top.createSpan({ text: fk.l });
      const iBox = top.createSpan({ cls: 'vsh-kpi-icon' });
      renderIcon(iBox, fk.ic, 'is-xs');
      c.createDiv({ cls: 'vsh-kpi-val', text: fk.v });
      const footEl = c.createDiv({ cls: 'vsh-kpi-foot', text: fk.f });
      if (fk.fTitle) footEl.title = fk.fTitle;
      const meter = c.createDiv({ cls: 'vsh-kpi-meter' });
      meter.createSpan({ attr: { style: `width:${fk.pct}%;` } });
      if (fk.go) {
        this.bindClickOpen(c, fk.go, true);
      }
    }

    const dynamicMount = host.createDiv({ cls: 'vsh-results-mount' });

    const renderFolderDynamic = () => {
      dynamicMount.empty();
      const curSnap = this.plugin.getSnapshot();
      const { descFiles, subfolders, topExts } = computeFolderData(curSnap);

      if (subfolders.length > 0) {
        const visibleSubs = this.searchQuery
          ? subfolders.filter((sf) => sf.name.toLowerCase().includes(this.searchQuery))
          : subfolders;
        if (visibleSubs.length > 0) {
          const sfHead = dynamicMount.createDiv({ cls: 'vsh-sec-head' });
          const sfTitle = sfHead.createDiv({ cls: 'vsh-sec-title' });
          renderIcon(sfTitle, 'folder');
          sfTitle.createSpan({ text: `하위 디렉터리 탐색 (${visibleSubs.length}개)` });

          const sfGrid = dynamicMount.createDiv({ cls: 'vsh-card-grid is-compact' });
          for (const sf of visibleSubs) {
            const card = sfGrid.createDiv({ cls: 'vsh-card' });
            const top = card.createDiv({ cls: 'vsh-card-top' });
            const left = top.createDiv({ attr: { style: 'display:inline-flex;align-items:center;gap:8px;min-width:0;' } });
            renderIcon(left, 'folder', 'is-md');
            left.createSpan({ cls: 'vsh-card-title', text: sf.name, attr: { style: 'margin:0;' } });
            top.createSpan({ cls: 'vsh-badge is-info', text: `${sf.count}` });
            const meta = card.createDiv({ cls: 'vsh-card-meta' });
            meta.createSpan({ text: sf.latestMtime ? formatEpochToKstDate(sf.latestMtime) : '' });
            const cue = meta.createSpan({ cls: 'vsh-link-cue' });
            cue.createSpan({ text: '열기' });
            renderIcon(cue, 'chevron-right', 'is-xs');
            this.bindClickOpen(card, `${folderRel}/${sf.name}/${sf.name}.md`, false);
          }
        }
      }

      const fHead = dynamicMount.createDiv({ cls: 'vsh-sec-head' });
      const fTitle = fHead.createDiv({ cls: 'vsh-sec-title' });
      renderIcon(fTitle, 'file-text');
      fTitle.createSpan({ text: `수록 문서 · 자산 탐색 (${descFiles.length.toLocaleString()}건)` });

      const fTabs = fHead.createDiv({ cls: 'vsh-tabs' });
      const allExtBtn = fTabs.createEl('button', {
        cls: 'vsh-tab' + (this.activeTab === 'all' ? ' is-active' : ''),
        text: 'ALL',
      });
      allExtBtn.addEventListener('click', () => {
        this.activeTab = 'all';
        renderFolderDynamic();
      });

      for (const [ext, cnt] of topExts) {
        const b = fTabs.createEl('button', {
          cls: 'vsh-tab' + (this.activeTab === ext ? ' is-active' : ''),
          text: `.${ext} (${cnt})`,
        });
        b.addEventListener('click', () => {
          this.activeTab = this.activeTab === ext ? 'all' : ext;
          renderFolderDynamic();
        });
      }

      let pool = descFiles;
      if (this.activeTab !== 'all') {
        pool = pool.filter((f) => f.ext === this.activeTab);
      }

      this.renderFileTable(dynamicMount, pool, {
        onControlChange: renderFolderDynamic,
        policyLabel: this.policy.label,
        explicitExt: this.activeTab !== 'all' ? this.activeTab : '',
      });
    };

    this._resultsUpdater = renderFolderDynamic;
    renderFolderDynamic();
  }

  /* ========================================================================
     SHARED COMPONENTS: Task Countdown Cards & Scrollable Interactive File Explorer
     ======================================================================== */
  renderTaskCountdownSection(host, tasks, headingText, iconName = 'calendar-clock') {
    if (!tasks || !tasks.length) return;
    const secHead = host.createDiv({ cls: 'vsh-sec-head' });
    const sTitle = secHead.createDiv({ cls: 'vsh-sec-title' });
    renderIcon(sTitle, iconName);
    sTitle.createSpan({ text: headingText });

    const grid = host.createDiv({ cls: 'vsh-card-grid is-compact' });
    for (const t of tasks) {
      if (this.searchQuery && !`${t.subject} ${t.title} ${t.date}`.toLowerCase().includes(this.searchQuery)) {
        continue;
      }
      const card = grid.createDiv({ cls: 'vsh-card' });
      const top = card.createDiv({ cls: 'vsh-card-top' });
      const leftTag = top.createDiv({ attr: { style: 'display:inline-flex;align-items:center;gap:6px;' } });
      leftTag.createSpan({
        cls: 'vsh-tag-kind' + (t.isExam ? ' is-exam' : ''),
        text: t.isExam ? 'EXAM' : 'TASK',
      });
      leftTag.createSpan({
        text: t.subject,
        attr: { style: 'font-size:11.2px;font-weight:700;color:var(--vsh-accent-bright);' },
      });
      top.createSpan({
        cls: 'vsh-badge ' + (t.dDay <= 3 ? 'is-urgent' : t.dDay <= 10 ? 'is-soon' : 'is-ok'),
        text: t.dDay === 0 ? 'D-DAY' : `D-${t.dDay}`,
      });
      card.createDiv({ cls: 'vsh-card-title', text: t.title });
      const meta = card.createDiv({ cls: 'vsh-card-meta' });
      meta.createSpan({
        text: `${t.date}${t.timeHm ? ' ' + t.timeHm : ''}`,
        attr: { style: 'font-family:var(--vsh-mono);' },
      });
      const locCue = meta.createSpan({ cls: 'vsh-link-cue' });
      locCue.createSpan({ text: t.location || '상세' });
      renderIcon(locCue, 'arrow-up-right', 'is-xs');
      this.bindClickOpen(card, t.path, true);
    }
  }

  openVshShortenMenu(ev, onControlChange) {
    const s = this.plugin.settings || DEFAULT_SETTINGS;
    const menu = new obsidian.Menu();
    const saveAndRefresh = () => {
      s.shortenPmestTitles = Boolean(s.pmestFilterEnabled);
      this.shortenPmest = Boolean(s.pmestFilterEnabled);
      this.plugin.saveSettings();
      onControlChange();
    };
    const masterOn = isVshShortenMasterEnabled(s);
    const pmestActive = isVshPmestShortenActive(s);
    const assetActive = isVshAssetShortenActive(s);
    const anyShortenActive = pmestActive || assetActive;
    const isCustomMode = pmestActive && s.pmestDisplayPreset === 'custom';

    const applyPreset = (presetId) => {
      s.shortenFilterMasterEnabled = true;
      s.pmestFilterEnabled = true;
      s.pmestDisplayPreset = presetId;
      s.pmestShowPersonality = false;
      s.pmestShowTarget = false;
      s.pmestShowSpace = false;
      s.pmestShowMatter = false;
      s.pmestShowEnergy = false;
      s.pmestShowMethod = false;
      s.pmestShowRole = false;
      saveAndRefresh();
    };
    const toggleCustomField = (fieldKey) => {
      s.shortenFilterMasterEnabled = true;
      s.pmestFilterEnabled = true;
      if (s.pmestDisplayPreset !== 'custom') {
        s.pmestDisplayPreset = 'custom';
        s.pmestShowPersonality = false;
        s.pmestShowTarget = false;
        s.pmestShowSpace = false;
        s.pmestShowMatter = false;
        s.pmestShowEnergy = false;
        s.pmestShowMethod = false;
        s.pmestShowRole = false;
        s[fieldKey] = true;
      } else {
        s[fieldKey] = !s[fieldKey];
        const anyLeft = Boolean(
          s.pmestShowTarget || s.pmestShowSpace || s.pmestShowMatter ||
          s.pmestShowEnergy || s.pmestShowMethod || s.pmestShowPersonality || s.pmestShowRole
        );
        if (!anyLeft) s.pmestDisplayPreset = 'facets-target';
      }
      saveAndRefresh();
    };

    const presetMeta = [
      ['facets-target', 'Core ({target} ~ ; !)', 'Core'],
      ['target-matter', 'Compact ({target} ;)', 'Compact'],
      ['all-facets', 'All Facets (@)', 'All'],
      ['target-only', 'Target First ({target})', 'Target'],
      ['alias-first', 'Alias First', 'Alias'],
    ];
    const activePresetEntry = pmestActive ? presetMeta.find(([pid]) => s.pmestDisplayPreset === pid) : null;
    const presetHint = isCustomMode ? 'Custom' : (activePresetEntry ? activePresetEntry[2] : 'Off');

    // 0. Master ON/OFF
    menu.addItem((item) => {
      item.setTitle(anyShortenActive ? 'Shorten Filter: ON' : 'Shorten Filter: OFF');
      applyVshMenuCheck(item, anyShortenActive);
      item.onClick(() => {
        if (anyShortenActive) {
          s.shortenFilterMasterEnabled = false;
        } else {
          s.shortenFilterMasterEnabled = true;
          if (!s.pmestFilterEnabled && !s.shortenPmestTitles && s.assetFilterEnabled === false) {
            s.pmestFilterEnabled = true;
            s.assetFilterEnabled = true;
          }
        }
        saveAndRefresh();
      });
    });

    // 1. Scope toggles
    menu.addSeparator();
    menu.addItem((item) => {
      item.setTitle('PMEST Notes (.md)');
      applyVshMenuCheck(item, pmestActive);
      item.onClick(() => {
        if (!masterOn) {
          s.shortenFilterMasterEnabled = true;
          s.pmestFilterEnabled = true;
        } else {
          s.pmestFilterEnabled = !pmestActive;
        }
        saveAndRefresh();
      });
    });
    menu.addItem((item) => {
      item.setTitle('PDF & Assets');
      applyVshMenuCheck(item, assetActive);
      item.onClick(() => {
        if (!masterOn) {
          s.shortenFilterMasterEnabled = true;
          s.assetFilterEnabled = true;
        } else {
          s.assetFilterEnabled = !assetActive;
        }
        saveAndRefresh();
      });
    });

    // 2. Original 7 PMEST multi-check facets
    menu.addSeparator();
    const facetItems = [
      ['pmestShowTarget', '{target} Target'],
      ['pmestShowSpace', '~space Space'],
      ['pmestShowMatter', ';matter Matter'],
      ['pmestShowEnergy', '!energy Energy'],
      ['pmestShowMethod', '@method Method'],
      ['pmestShowPersonality', ',domain Personality'],
      ['pmestShowRole', '.role Role'],
    ];
    for (const [key, label] of facetItems) {
      menu.addItem((item) => {
        item.setTitle(label);
        applyVshMenuCheck(item, isCustomMode && Boolean(s[key]));
        item.onClick(() => toggleCustomField(key));
      });
    }

    // 3. Submenus: Presets & Display Style
    menu.addSeparator();
    const addPresets = (target) => {
      for (const [pid, label] of presetMeta) {
        target.addItem((subItem) => {
          subItem.setTitle(label);
          applyVshMenuCheck(subItem, pmestActive && s.pmestDisplayPreset === pid);
          subItem.onClick(() => applyPreset(pid));
        });
      }
    };
    const addDisplay = (target) => {
      target.addItem((subItem) => {
        subItem.setTitle('Show Symbols ({ } ~ ; ! @)');
        applyVshMenuCheck(subItem, s.pmestShowSymbols !== false);
        subItem.onClick(() => {
          s.pmestShowSymbols = !(s.pmestShowSymbols !== false);
          saveAndRefresh();
        });
      });
      target.addItem((subItem) => {
        subItem.setTitle('Colorize Facets');
        applyVshMenuCheck(subItem, s.pmestColorizeFacets !== false);
        subItem.onClick(() => {
          s.pmestColorizeFacets = !(s.pmestColorizeFacets !== false);
          saveAndRefresh();
        });
      });
      target.addItem((subItem) => {
        subItem.setTitle('Clean Underscores (_)');
        applyVshMenuCheck(subItem, Boolean(s.pmestCleanUnderscores));
        subItem.onClick(() => {
          s.pmestCleanUnderscores = !s.pmestCleanUnderscores;
          saveAndRefresh();
        });
      });
      target.addItem((subItem) => {
        subItem.setTitle('Auto-Elide Redundant Facets');
        applyVshMenuCheck(subItem, s.pmestAutoElideRedundant !== false);
        subItem.onClick(() => {
          s.pmestAutoElideRedundant = !(s.pmestAutoElideRedundant !== false);
          saveAndRefresh();
        });
      });
    };

    let usedPresetSub = false;
    menu.addItem((item) => {
      item.setTitle(`Presets (${presetHint})`).setIcon('sliders-horizontal');
      if (typeof item.setSubmenu === 'function') {
        usedPresetSub = true;
        addPresets(item.setSubmenu());
      }
    });
    if (!usedPresetSub) addPresets(menu);

    let usedStyleSub = false;
    menu.addItem((item) => {
      item.setTitle('Display Style').setIcon('palette');
      if (typeof item.setSubmenu === 'function') {
        usedStyleSub = true;
        addDisplay(item.setSubmenu());
      }
    });
    if (!usedStyleSub) addDisplay(menu);

    if (ev && typeof menu.showAtMouseEvent === 'function' && typeof MouseEvent !== 'undefined' && ev instanceof MouseEvent) {
      menu.showAtMouseEvent(ev);
    } else if (ev && typeof menu.showAtPosition === 'function') {
      menu.showAtPosition({ x: ev.pageX || 120, y: ev.pageY || 120 });
    }
    return menu;
  }

  openVshFilterMenu(ev, ctx) {
    const {
      effectiveState,
      hiddenByViewFilter,
      isAiDiscoveryMode,
      aiDiscovery,
      triggerAiReroll,
      triggerAiCuration,
      onControlChange,
    } = ctx;
    const s = this.plugin.settings || DEFAULT_SETTINGS;
    const menu = new obsidian.Menu();
    const enabled = s.flexibleFolderFilterEnabled !== false;
    const folderAutoOn = s.autoFolderFilterEnabled !== false;
    const aiAutoOn = s.aiAutoFilterEnabled !== false;
    const minViews = s.minActiveViewCount || 1;
    const checks = Array.isArray(effectiveState && effectiveState.checks) ? effectiveState.checks : [];
    const activePresetId = (effectiveState && effectiveState.preset) || 'all';
    const aiStats = aiDiscovery ? aiDiscovery.stats : null;

    const saveAndRefresh = () => {
      this.plugin.saveSettings();
      onControlChange();
    };
    const formatFilterLabel = (fid) => {
      const fdef = FILTER_DEFS[fid];
      if (!fdef) return fid;
      return fid === 'viewed' ? `Viewed (≥${minViews})` : fdef.label;
    };
    const isFilterChecked = (fid) => {
      if (!enabled) return false;
      if (AI_FILTER_IDS.has(fid) && !aiAutoOn) return false;
      return checks.includes(fid);
    };
    const summarizeCategory = (fids, emptyLabel = 'All') => {
      const active = fids.filter((fid) => isFilterChecked(fid));
      if (active.length === 0) return emptyLabel;
      if (active.length === 1) return formatFilterLabel(active[0]);
      return `${active.length} active`;
    };

    // 0. 3 Consistent ON/OFF Automation Switches (identical to file-tree-alternative)
    menu.addItem((item) => {
      item.setTitle(enabled ? 'File Filter: ON' : 'File Filter: OFF');
      applyVshMenuCheck(item, enabled);
      item.onClick(() => {
        s.flexibleFolderFilterEnabled = !enabled;
        saveAndRefresh();
      });
    });
    menu.addItem((item) => {
      item.setTitle(folderAutoOn ? 'Folder Auto Filter: ON' : 'Folder Auto Filter: OFF');
      applyVshMenuCheck(item, enabled && folderAutoOn);
      item.onClick(() => {
        const nextVal = !folderAutoOn;
        s.autoFolderFilterEnabled = nextVal;
        if (nextVal && !enabled) s.flexibleFolderFilterEnabled = true;
        saveAndRefresh();
      });
    });
    menu.addItem((item) => {
      item.setTitle(aiAutoOn ? 'AI Auto Filter: ON' : 'AI Auto Filter: OFF');
      applyVshMenuCheck(item, enabled && aiAutoOn);
      item.onClick(() => {
        const nextVal = !aiAutoOn;
        s.aiAutoFilterEnabled = nextVal;
        if (nextVal && !enabled) s.flexibleFolderFilterEnabled = true;
        if (nextVal) this.isManualAllRaw = false;
        saveAndRefresh();
      });
    });

    // 1. Quick Reset & Folder Recommended Preset
    menu.addSeparator();
    const isAllActive = enabled && checks.length === 0 && (activePresetId === 'all' || (activePresetId === 'ai-explore' && !aiAutoOn));
    menu.addItem((item) => {
      item.setTitle('All (No Filter)');
      applyVshMenuCheck(item, isAllActive && Boolean(this.isManualAllRaw || !aiAutoOn));
      item.onClick(() => {
        if (!enabled) {
          s.flexibleFolderFilterEnabled = true;
          this.plugin.saveSettings();
        }
        this.isManualFilter = true;
        this.isManualAllRaw = true;
        this.filterState = applyVshFilterPreset('all');
        onControlChange();
      });
    });
    const folderPresets = (this.policy && Array.isArray(this.policy.presets) ? this.policy.presets : [])
      .filter((p) => p.id !== 'all' && p.mode !== 'ai-discovery');
    for (const pdef of folderPresets) {
      const isAct = enabled && activePresetId === pdef.id && checks.length === 0;
      let title = `Folder Preset: ${pdef.label}`;
      if (isAct && hiddenByViewFilter > 0) title += ` (-${hiddenByViewFilter})`;
      menu.addItem((item) => {
        item.setTitle(title);
        applyVshMenuCheck(item, isAct);
        item.onClick(() => {
          if (!enabled) {
            s.flexibleFolderFilterEnabled = true;
            this.plugin.saveSettings();
          }
          this.isManualFilter = true;
          this.isManualAllRaw = false;
          this.filterState = applyVshFilterPreset(pdef.id);
          onControlChange();
        });
      });
    }

    // 2. Consistent 4-Category Filter Submenus (Type / Time / Activity / AI & Smart)
    menu.addSeparator();
    const addFilterCheckItem = (target, fid) => {
      const isAi = AI_FILTER_IDS.has(fid);
      target.addItem((subItem) => {
        subItem.setTitle(formatFilterLabel(fid));
        applyVshMenuCheck(subItem, isFilterChecked(fid));
        subItem.onClick(() => {
          let dirty = false;
          if (!enabled) {
            s.flexibleFolderFilterEnabled = true;
            dirty = true;
          }
          if (isAi && !aiAutoOn) {
            s.aiAutoFilterEnabled = true;
            dirty = true;
          }
          if (dirty) this.plugin.saveSettings();
          this.isManualFilter = true;
          this.filterState = toggleVshMultiFilter(effectiveState, fid);
          onControlChange();
        });
      });
    };
    const addCatSub = (title, icon, populateFn) => {
      let usedSub = false;
      menu.addItem((item) => {
        item.setTitle(title).setIcon(icon);
        if (typeof item.setSubmenu === 'function') {
          usedSub = true;
          populateFn(item.setSubmenu());
        }
      });
      if (!usedSub) populateFn(menu);
    };

    for (const cat of FILTER_CATEGORIES) {
      if (cat.id !== 'smart') {
        const hint = summarizeCategory(cat.filters, 'All');
        addCatSub(`${cat.label} (${hint})`, cat.icon, (sub) => {
          for (const fid of cat.filters) addFilterCheckItem(sub, fid);
          if (cat.id === 'activity') {
            sub.addSeparator();
            sub.addItem((subItem) => {
              subItem.setTitle('Show View Count Badge');
              applyVshMenuCheck(subItem, s.showViewCountBadge !== false);
              subItem.onClick(() => {
                s.showViewCountBadge = !(s.showViewCountBadge !== false);
                saveAndRefresh();
              });
            });
          }
        });
      } else {
        const aiActiveCount = cat.aiFilters.filter((fid) => isFilterChecked(fid)).length + (isAiDiscoveryMode ? 1 : 0);
        const ctxActive = cat.contextFilters.filter((fid) => isFilterChecked(fid));
        let smartHint = 'Off';
        if (isAiDiscoveryMode) {
          smartHint = aiStats && aiStats.aiCuratedCount > 0 ? `AI Curated ${aiStats.aiCuratedCount}` : 'AI Explore';
        } else if (aiActiveCount + ctxActive.length === 1) {
          const oneId = cat.aiFilters.find((fid) => isFilterChecked(fid)) || ctxActive[0];
          smartHint = formatFilterLabel(oneId);
        } else if (aiActiveCount + ctxActive.length > 1) {
          smartHint = `${aiActiveCount + ctxActive.length} active`;
        } else if (!aiAutoOn) {
          smartHint = 'AI Off';
        }
        addCatSub(`${cat.label} (${smartHint})`, cat.icon, (sub) => {
          let aiTitle = 'AI Explore (Low-View)';
          if (isAiDiscoveryMode && aiStats) {
            aiTitle += aiStats.aiCuratedCount > 0 ? ` (${aiStats.aiCuratedCount} curated)` : ` (${aiStats.uniqueFields} fields)`;
          }
          sub.addItem((subItem) => {
            subItem.setTitle(aiTitle);
            applyVshMenuCheck(subItem, isAiDiscoveryMode, 'sparkles');
            subItem.onClick(() => {
              let dirty = false;
              if (!enabled) {
                s.flexibleFolderFilterEnabled = true;
                dirty = true;
              }
              if (!aiAutoOn) {
                s.aiAutoFilterEnabled = true;
                dirty = true;
              }
              if (dirty) this.plugin.saveSettings();
              this.isManualFilter = true;
              if (isAiDiscoveryMode) {
                triggerAiReroll();
              } else {
                this.filterState = applyVshFilterPreset('ai-explore');
                onControlChange();
              }
            });
          });
          for (const fid of cat.aiFilters) addFilterCheckItem(sub, fid);
          if (isAiDiscoveryMode) {
            sub.addSeparator();
            sub.addItem((subItem) => {
              subItem.setTitle('Shuffle AI Picks').setIcon('shuffle').onClick(() => triggerAiReroll());
            });
            sub.addItem((subItem) => {
              const curateTitle = this.aiCurating
                ? 'AI Curating...'
                : (aiStats && aiStats.aiCuratedCount > 0 ? `Re-Curate with Ollama (${this.aiModelUsed || 'AI'})` : 'AI Curate (Ollama)');
              subItem.setTitle(curateTitle).setIcon('sparkles').onClick(() => triggerAiCuration());
            });
          }
          sub.addSeparator();
          for (const fid of cat.contextFilters) addFilterCheckItem(sub, fid);
        });
      }
    }

    if (isAiDiscoveryMode) {
      menu.addSeparator();
      menu.addItem((item) => {
        item.setTitle('Shuffle AI Picks').setIcon('shuffle').onClick(() => triggerAiReroll());
      });
      menu.addItem((item) => {
        const curateTitle = this.aiCurating
          ? 'AI Curating...'
          : (aiStats && aiStats.aiCuratedCount > 0 ? `Re-Curate with Ollama (${this.aiModelUsed || 'AI'})` : 'AI Curate (Ollama)');
        item.setTitle(curateTitle).setIcon('sparkles').onClick(() => triggerAiCuration());
      });
    }

    if (ev && typeof menu.showAtMouseEvent === 'function' && typeof MouseEvent !== 'undefined' && ev instanceof MouseEvent) {
      menu.showAtMouseEvent(ev);
    } else if (ev && typeof menu.showAtPosition === 'function') {
      menu.showAtPosition({ x: ev.pageX || 140, y: ev.pageY || 120 });
    }
    return menu;
  }

  openVshSortMenu(ev, effectiveSortBy, onControlChange) {
    const s = this.plugin.settings || DEFAULT_SETTINGS;
    const menu = new obsidian.Menu();
    const currentSort = effectiveSortBy || this.sortBy || 'mtime';
    const isRev = (currentSort === 'name' || currentSort === 'ext') ? this.sortDir === 'desc' : this.sortDir === 'asc';

    for (const opt of SORT_OPTIONS) {
      menu.addItem((item) => {
        const order = isRev ? `${opt.high} to ${opt.low}` : `${opt.low} to ${opt.high}`;
        item.setTitle(`${opt.label} (${order})`);
        applyVshMenuCheck(item, opt.id === currentSort);
        item.onClick(() => {
          this.isManualSort = true;
          this.sortBy = opt.id;
          this.sortDir = opt.id === 'name' || opt.id === 'ext' ? 'asc' : 'desc';
          s.defaultSortBy = opt.id;
          this.plugin.saveSettings();
          onControlChange();
        });
      });
    }
    menu.addSeparator();
    const autoSortOn = s.folderAutoSortEnabled !== false;
    menu.addItem((item) => {
      item.setTitle(autoSortOn ? 'Auto Folder Sort: ON' : 'Auto Folder Sort: OFF');
      applyVshMenuCheck(item, autoSortOn);
      item.onClick(() => {
        s.folderAutoSortEnabled = !autoSortOn;
        this.isManualSort = false;
        this.sortBy = s.folderAutoSortEnabled ? (this.policy.defaultSortBy || 'mtime') : (s.defaultSortBy || 'mtime');
        this.sortDir = s.folderAutoSortEnabled ? (this.policy.defaultSortDir || 'desc') : (this.sortBy === 'name' || this.sortBy === 'ext' ? 'asc' : 'desc');
        this.plugin.saveSettings();
        onControlChange();
      });
    });
    const groupCourseOn = s.groupByCourseEnabled !== false;
    menu.addItem((item) => {
      item.setTitle(groupCourseOn ? 'Group by Course: ON' : 'Group by Course: OFF');
      applyVshMenuCheck(item, groupCourseOn);
      item.onClick(() => {
        s.groupByCourseEnabled = !groupCourseOn;
        this.plugin.saveSettings();
        onControlChange();
      });
    });
    const curGroupMode = this.groupModeOverride || 'auto';
    const curGroupMeta = VSH_GROUP_MODES.find((m) => m.id === curGroupMode) || VSH_GROUP_MODES[0];
    const addGroupModes = (target) => {
      for (const gm of VSH_GROUP_MODES) {
        target.addItem((subItem) => {
          subItem.setTitle(gm.label);
          applyVshMenuCheck(subItem, groupCourseOn && curGroupMode === gm.id);
          subItem.onClick(() => {
            s.groupByCourseEnabled = gm.id !== 'none';
            this.groupModeOverride = gm.id;
            vshActiveAiSortPlan = null;
            if (this.folderRel) {
              recordVshGroupingManualPreference(
                this.plugin && this.plugin.app,
                this.folderRel,
                gm.id,
                this._lastRenderedItems || [],
                this.policy
              );
            }
            this.plugin.saveSettings();
            onControlChange();
          });
        });
      }
    };
    let usedGroupSub = false;
    menu.addItem((item) => {
      const hint = !groupCourseOn ? 'Off' : curGroupMeta.label.split(' ')[0];
      item.setTitle(`Group Mode (${hint})`).setIcon('layers');
      if (typeof item.setSubmenu === 'function') {
        usedGroupSub = true;
        addGroupModes(item.setSubmenu());
      }
    });
    if (!usedGroupSub) addGroupModes(menu);
    menu.addItem((item) => {
      item.setTitle('Reverse Order');
      applyVshMenuCheck(item, isRev);
      item.onClick(() => {
        this.isManualSort = true;
        this.sortDir = this.sortDir === 'desc' ? 'asc' : 'desc';
        onControlChange();
      });
    });
    menu.addSeparator();
    menu.addItem((item) => {
      item.setTitle('AI Chat Recommend Sort (스페짱)').setIcon('sparkles');
      item.onClick(() => {
        window.dispatchEvent(new CustomEvent('vault-smart-sort:request-chat', {
          detail: {
            folderPath: this.folderRel || '',
            logicalFolder: this.folderRel || '',
            portal: this.portal || '',
            prompt: '현재 사이트 폴더 파일들을 최적의 접고 피는 그룹과 우선순위로 AI 추천 정렬해줘',
          },
        }));
      });
    });
    if (vshActiveAiSortPlan) {
      menu.addItem((item) => {
        item.setTitle(`AI Sort: ${vshActiveAiSortPlan.title || 'Active'} (클릭 시 해제)`);
        applyVshMenuCheck(item, true);
        item.onClick(() => {
          window.dispatchEvent(new CustomEvent('vault-smart-sort:reset', {}));
        });
      });
    }

    if (ev && typeof menu.showAtMouseEvent === 'function' && typeof MouseEvent !== 'undefined' && ev instanceof MouseEvent) {
      menu.showAtMouseEvent(ev);
    } else if (ev && typeof menu.showAtPosition === 'function') {
      menu.showAtPosition({ x: ev.pageX || 160, y: ev.pageY || 120 });
    }
    return menu;
  }

  renderFileTable(host, items, opts = {}) {
    const s = this.plugin.settings || DEFAULT_SETTINGS;
    const onControlChange = typeof opts.onControlChange === 'function' ? opts.onControlChange : () => {};
    const nowMs = Date.now();
    const currentSemWeek = getVshCurrentSemesterWeek(nowMs);

    // 1. Apply search query first
    let searched = items;
    if (this.searchQuery) {
      const q = this.searchQuery;
      searched = searched.filter(
        (f) =>
          f.nameLow.includes(q) ||
          f.displayTitleLow.includes(q) ||
          f.shortTitleLow.includes(q) ||
          f.logicalLow.includes(q) ||
          (isVshAnyShortenActive(s) && formatVshItemDisplay(f, s).text.toLowerCase().includes(q)) ||
          f.chips.some((c) => c.toLowerCase().includes(q))
      );
    }

    // 2. Unified Filter & Sort Resolution (1:1 parity with file-tree-alternative)
    const flexFilterEnabled = s.flexibleFolderFilterEnabled !== false;
    const folderAutoEnabled = s.autoFolderFilterEnabled !== false;
    const aiAutoEnabled = s.aiAutoFilterEnabled !== false;
    const effectiveFilterState = (!folderAutoEnabled && !this.isManualFilter)
      ? { preset: 'all', checks: [] }
      : this.filterState;
    const effectiveSortBy = (!this.isManualSort && s.folderAutoSortEnabled !== false)
      ? (this.policy.defaultSortBy || this.sortBy || 'mtime')
      : (this.sortBy || s.defaultSortBy || 'mtime');

    const filterOpts = {
      minActiveViewCount: s.minActiveViewCount || 1,
      recentGraceDays: s.recentGraceDays != null ? s.recentGraceDays : 7,
      nowMs,
      explicitExt: opts.explicitExt || '',
      aiAutoFilterEnabled: aiAutoEnabled,
    };
    const presetsList = Array.isArray(this.policy && this.policy.presets) && this.policy.presets.length
      ? this.policy.presets
      : [{ id: 'all', label: '전체', filters: [] }];
    const activePresetDef =
      effectiveFilterState.checks.length === 0
        ? presetsList.find((p) => p.id === effectiveFilterState.preset) || null
        : null;
    const isAiDiscoveryMode = Boolean(
      flexFilterEnabled &&
      aiAutoEnabled &&
      effectiveFilterState.checks.length === 0 &&
      (effectiveFilterState.preset === 'ai-explore' || (activePresetDef && activePresetDef.mode === 'ai-discovery'))
    );

    const effectiveFilterIds = flexFilterEnabled
      ? getEffectiveVshFilterIds(effectiveFilterState, this.policy, {
          autoFolderFilterEnabled: folderAutoEnabled,
          aiAutoFilterEnabled: aiAutoEnabled,
          isManualOverride: this.isManualFilter,
        })
      : [];

    let aiDiscovery = null;
    let sorted = [];
    let hiddenByViewFilter = 0;
    let speChanAutoHidden = 0;

    if (isAiDiscoveryMode) {
      aiDiscovery = computeAiDiscoveryPicks(searched, {
        seed: this.aiSeed,
        curatedMap: this.aiCuratedMap,
        allPool: items,
        nowMs,
      });
      sorted = aiDiscovery.items;
      hiddenByViewFilter = Math.max(0, searched.length - sorted.length);
    } else {
      let filtered = effectiveFilterIds.length
        ? searched.filter((it) => effectiveFilterIds.every((fid) => matchesViewFilter(it, fid, filterOpts)))
        : searched;
      // Global Spe-Chan Adaptive Noise Guard: automatically hides high-confidence pipeline/scaffold/log noise
      // across ALL user folders whenever File Filter ON + AI Auto Filter ON (1-click toggleable OFF or via All!)
      const allowSpeChanAutoClean = Boolean(
        flexFilterEnabled &&
        aiAutoEnabled &&
        !this.isManualAllRaw &&
        (!this.policy || this.policy.id !== 'system-maint') &&
        !effectiveFilterIds.includes('noAiNoise')
      );
      if (allowSpeChanAutoClean) {
        const beforeClean = filtered.length;
        filtered = filtered.filter((it) => !(it.isAiArtifact && !it.isPinned && !(Number(it.viewCount || 0) >= 1)));
        speChanAutoHidden = Math.max(0, beforeClean - filtered.length);
      }
      hiddenByViewFilter = Math.max(0, searched.length - filtered.length);
      sorted = sortFileItems(filtered, effectiveSortBy, this.sortDir, isVshPmestShortenActive(s), {
        nowMs,
        groupByCourseEnabled: s.groupByCourseEnabled !== false,
        settings: s,
        isManualSort: this.isManualSort,
        folderAutoSortEnabled: s.folderAutoSortEnabled !== false,
        preferRealMtime: Boolean(opts.preferRealMtime),
      });
    }
    this._updateSearchJumpCount(sorted.length);

    const triggerAiReroll = () => {
      this.aiSeed += 1;
      this.aiCuratedMap = new Map();
      this.aiModelUsed = '';
      onControlChange();
    };
    const triggerAiCuration = async () => {
      if (this.aiCurating || !sorted.length) return;
      this.aiCurating = true;
      onControlChange();
      try {
        const topViewed = items
          .filter((it) => it.ext === 'md' && Number(it.viewCount || 0) >= 2)
          .slice()
          .sort((a, b) => (b.viewCount || 0) - (a.viewCount || 0))
          .slice(0, 8);
        const res = await runLocalOllamaCuration(sorted.slice(0, 24), topViewed);
        this.aiCuratedMap = res.map;
        this.aiModelUsed = res.modelUsed;
        new obsidian.Notice(`로컬 AI(${res.modelUsed})가 저조회 탐구 노트 ${res.map.size}건을 선별했습니다.`);
      } catch (_) {
        new obsidian.Notice('로컬 Ollama(127.0.0.1:11434)에 연결할 수 없어 기본 소외 분야 랜덤 추천을 유지합니다.');
      } finally {
        this.aiCurating = false;
        if (this.containerEl.isConnected) onControlChange();
      }
    };

    // 4. Ultra-Clean Single-Row Toolbar (1:1 Native Popup Menus matching file-tree-alternative — ZERO weird inline checkboxes!)
    const toolbar = host.createDiv({ cls: 'vsh-table-toolbar is-unified' });
    const tbLeft = toolbar.createDiv({ cls: 'vsh-tb-group' });

    const shortenActive = isVshAnyShortenActive(s);
    const pmestActive = isVshPmestShortenActive(s);
    const assetActive = isVshAssetShortenActive(s);
    const shortenLabel = !shortenActive
      ? '축약 OFF'
      : (pmestActive && assetActive ? '축약 ON' : (pmestActive ? '축약 · PMEST' : '축약 · 자료'));
    const shortenBtn = tbLeft.createEl('button', {
      cls: 'vsh-menu-btn' + (shortenActive ? ' is-active' : ' is-off'),
      attr: { title: '파일명 축약 필터 (PMEST & PDF/자료) · 클릭하여 메뉴 열기' },
    });
    renderIcon(shortenBtn, 'filter', 'is-xs');
    shortenBtn.createSpan({ text: shortenLabel });
    renderIcon(shortenBtn, 'chevron-down', 'is-xs');
    shortenBtn.addEventListener('click', (ev) => {
      ev.preventDefault();
      this.openVshShortenMenu(ev, onControlChange);
    });

    const isFileFilterActive = Boolean(flexFilterEnabled && (isAiDiscoveryMode || effectiveFilterIds.length > 0 || speChanAutoHidden > 0));
    let filterLabel = '필터 · 전체';
    if (!flexFilterEnabled) {
      filterLabel = '필터 OFF';
    } else if (isAiDiscoveryMode) {
      filterLabel = '필터 · AI Explore';
    } else if (effectiveFilterState.checks.length > 0) {
      filterLabel = effectiveFilterState.checks.length === 1
        ? `필터 · ${(FILTER_DEFS[effectiveFilterState.checks[0]] || {}).label || effectiveFilterState.checks[0]}`
        : `필터 · ${effectiveFilterState.checks.length}개`;
    } else if (activePresetDef && activePresetDef.id !== 'all') {
      filterLabel = `필터 · ${activePresetDef.label}`;
    } else if (speChanAutoHidden > 0) {
      filterLabel = '필터 · AI 정제';
    }
    if (isFileFilterActive && hiddenByViewFilter > 0 && !isAiDiscoveryMode) {
      filterLabel += ` (-${hiddenByViewFilter.toLocaleString()})`;
    }
    const filterBtn = tbLeft.createEl('button', {
      cls: 'vsh-menu-btn' + (!flexFilterEnabled ? ' is-off' : (isAiDiscoveryMode ? ' is-ai-active' : (isFileFilterActive ? ' is-active' : ''))),
      attr: { title: '파일 목록 필터링 (File / Folder Auto / AI Auto ON·OFF · Type / Time / Activity / AI & Smart)' },
    });
    renderIcon(filterBtn, 'sliders-horizontal', 'is-xs');
    filterBtn.createSpan({ text: filterLabel });
    renderIcon(filterBtn, 'chevron-down', 'is-xs');
    filterBtn.addEventListener('click', (ev) => {
      ev.preventDefault();
      this.openVshFilterMenu(ev, {
        effectiveState: effectiveFilterState,
        hiddenByViewFilter,
        isAiDiscoveryMode,
        aiDiscovery,
        triggerAiReroll,
        triggerAiCuration,
        onControlChange,
      });
    });

    const sortOptMeta = SORT_OPTIONS.find((o) => o.id === effectiveSortBy) || SORT_OPTIONS[0];
    const sortBtn = tbLeft.createEl('button', {
      cls: 'vsh-menu-btn',
      attr: { title: '정렬 옵션 (Smart Priority · 수업요일/최신주차 과목별 구분 · Auto Folder Sort)' },
    });
    renderIcon(sortBtn, 'arrow-up-down', 'is-xs');
    sortBtn.createSpan({ text: sortOptMeta.label });
    renderIcon(sortBtn, 'chevron-down', 'is-xs');
    sortBtn.addEventListener('click', (ev) => {
      ev.preventDefault();
      this.openVshSortMenu(ev, effectiveSortBy, onControlChange);
    });

    if (isFileFilterActive) {
      const clearBtn = tbLeft.createEl('button', {
        cls: 'vsh-pill vsh-clear-filter-btn',
        attr: { title: '현재 적용된 파일 필터를 해제하고 전체 목록 보기' },
      });
      renderIcon(clearBtn, 'x', 'is-xs');
      clearBtn.createSpan({ text: '초기화' });
      clearBtn.addEventListener('click', () => {
        this.isManualFilter = true;
        this.filterState = applyVshFilterPreset('all');
        onControlChange();
      });
    }

    const foldSlot = tbLeft.createDiv({ cls: 'vsh-group-fold-wrap' });

    const tbRight = toolbar.createDiv({ cls: 'vsh-tb-group' });

    const statusTags = [];
    if (!folderAutoEnabled) statusTags.push('Auto OFF');
    if (!aiAutoEnabled) statusTags.push('AI OFF');
    if (statusTags.length > 0) {
      tbRight.createSpan({ cls: 'vsh-policy-tag', text: statusTags.join(' · ') });
    } else if (opts.policyLabel) {
      tbRight.createSpan({ cls: 'vsh-policy-tag', text: opts.policyLabel });
    }

    const newTabBtn = tbRight.createEl('button', {
      cls: 'vsh-pill' + (s.openFilesInNewTab !== false ? ' is-on' : ''),
      attr: { title: '파일 클릭 시 기본 새 탭으로 열기 (Alt+클릭 시 현재 탭)' },
    });
    renderIcon(newTabBtn, 'external-link', 'is-xs');
    newTabBtn.createSpan({ text: s.openFilesInNewTab !== false ? '새 탭 ON' : '현재 탭' });
    newTabBtn.addEventListener('click', () => {
      this.plugin.settings.openFilesInNewTab = !(this.plugin.settings.openFilesInNewTab !== false);
      this.plugin.saveSettings();
      onControlChange();
    });

    // 4b. Hybrid AI Random Discovery Control Strip (Only when AI Explore is active)
    if (isAiDiscoveryMode && aiDiscovery) {
      const dBar = host.createDiv({ cls: 'vsh-ai-discovery-bar' });
      const dLeft = dBar.createDiv({ cls: 'vsh-ai-discovery-info' });
      renderIcon(dLeft, 'sparkles', 'is-xs');
      const dStats = aiDiscovery.stats;
      const summaryText =
        dStats.aiCuratedCount > 0
          ? `로컬 AI 정밀 큐레이션 (${dStats.aiCuratedCount}건 · ${this.aiModelUsed || 'Ollama'}) · ${dStats.uniqueFields}개 분야`
          : `소외 분야 AI 탐구 · 저조회 ${dStats.totalLowView.toLocaleString()}건 · ${dStats.uniqueFields}개 분야 균형 배분`;
      dLeft.createSpan({ cls: 'vsh-ai-discovery-text', text: summaryText });

      const dRight = dBar.createDiv({ cls: 'vsh-ai-discovery-actions' });
      const rerollBtn = dRight.createEl('button', { cls: 'vsh-pill' });
      renderIcon(rerollBtn, 'shuffle', 'is-xs');
      rerollBtn.createSpan({ text: '다시 추천' });
      rerollBtn.addEventListener('click', () => triggerAiReroll());

      const curateBtn = dRight.createEl('button', { cls: 'vsh-pill is-ai-action' + (this.aiCurating ? ' is-busy' : '') });
      if (this.aiCurating) curateBtn.disabled = true;
      renderIcon(curateBtn, this.aiCurating ? 'loader' : 'sparkles', 'is-xs');
      curateBtn.createSpan({ text: this.aiCurating ? 'AI 큐레이션 중...' : 'AI 정밀 큐레이션' });
      curateBtn.addEventListener('click', () => triggerAiCuration());
    }

    // 5. Scrollable Table Container with Sticky Sortable Column Headers
    const wrap = host.createDiv({ cls: 'vsh-table-wrap' });
    const scrollBox = wrap.createDiv({ cls: 'vsh-table-scroll' });
    const maxH = Math.max(240, Number(s.tableScrollMaxHeight || 540));
    scrollBox.style.maxHeight = `${maxH}px`;

    const hdr = scrollBox.createDiv({ cls: 'vsh-table-row is-header' });
    const makeSortCol = (parent, colKey, label, extraCls = '') => {
      const col = parent.createDiv({ cls: ('vsh-sort-col ' + extraCls).trim() });
      col.createSpan({ text: label });
      if (effectiveSortBy === colKey) {
        renderIcon(col, this.sortDir === 'desc' ? 'chevron-down' : 'chevron-up', 'is-xs');
        col.addClass('is-sorted');
      }
      col.addEventListener('click', () => {
        this.isManualSort = true;
        if (effectiveSortBy === colKey) {
          this.sortDir = this.sortDir === 'desc' ? 'asc' : 'desc';
        } else {
          this.sortBy = colKey;
          this.sortDir = colKey === 'name' || colKey === 'ext' ? 'asc' : 'desc';
        }
        onControlChange();
      });
      return col;
    };

    makeSortCol(hdr, 'name', `DOCUMENT / ASSET (${sorted.length.toLocaleString()})`);
    hdr.createDiv({ cls: 'vsh-row-facets', text: 'DOMAIN · FACETS' });
    makeSortCol(hdr, 'views', 'VIEWS', 'vsh-row-views');
    makeSortCol(hdr, 'ext', 'FORMAT', 'vsh-row-ext');
    makeSortCol(
      hdr,
      effectiveSortBy === 'ctime' ? 'ctime' : effectiveSortBy === 'lastViewed' ? 'lastViewed' : effectiveSortBy === 'size' ? 'size' : 'mtime',
      effectiveSortBy === 'ctime' ? 'CREATED' : effectiveSortBy === 'lastViewed' ? 'VIEWED' : effectiveSortBy === 'size' ? 'SIZE' : 'MODIFIED',
      'vsh-row-date is-right'
    );

    if (!sorted.length) {
      const emptyBox = scrollBox.createDiv({ cls: 'vsh-empty' });
      emptyBox.createDiv({ text: '조건에 일치하는 파일이 없습니다.' });
      if (effectiveFilterIds.length > 0 && searched.length > 0) {
        const showAllBtn = emptyBox.createEl('button', { cls: 'vsh-pill', attr: { style: 'margin-top:8px;' } });
        showAllBtn.createSpan({ text: `숨겨진 ${searched.length.toLocaleString()}건 전체 보기` });
        showAllBtn.addEventListener('click', () => {
          this.isManualFilter = true;
          this.filterState = applyVshFilterPreset('all');
          onControlChange();
        });
      }
      return;
    }

    // 6. Universal Per-Folder Optimal Collapsible Grouping + AI Chat Custom Groups
    this._lastRenderedItems = sorted;
    const uniGroups = groupVshItemsByCourse(sorted, nowMs);
    const realCourseCount = uniGroups.filter((g) => g.id !== 'other').length;
    const isMultiCourseList = realCourseCount >= 2;
    const activeAiPlan = (
      vshActiveAiSortPlan &&
      (!vshActiveAiSortPlan.folderScope || String(vshActiveAiSortPlan.folderScope).replace(/^\/+|\/+$/g, '') === this.folderRel)
    ) ? vshActiveAiSortPlan : null;
    const allowSmartGroup = Boolean(
      !isAiDiscoveryMode &&
      (activeAiPlan || (s.groupByCourseEnabled !== false && ((this.groupModeOverride && this.groupModeOverride !== 'auto') || effectiveSortBy === 'priority' || s.folderAutoSortEnabled !== false)))
    );
    const resolvedGroupMode = allowSmartGroup
      ? resolveVshOptimalGroupMode(this.folderRel, sorted, this.policy, this.groupModeOverride || 'auto', activeAiPlan)
      : 'none';
    const smartGroups = allowSmartGroup
      ? buildVshSmartGroups(sorted, resolvedGroupMode, nowMs, activeAiPlan, this.folderRel, { sortBy: effectiveSortBy, isManualSort: this.isManualSort })
      : [];
    const shouldRenderGroups = Boolean(
      allowSmartGroup &&
      (smartGroups.length >= 2 || (resolvedGroupMode === 'ai-custom' && smartGroups.length >= 1))
    );

    if (shouldRenderGroups) {
      const foldStats = computeVshGroupFoldStats(this.collapsedCourses, smartGroups);
      const expandAllBtn = foldSlot.createEl('button', {
        cls: 'vsh-pill vsh-group-fold-btn' + (foldStats.allExpanded ? ' is-muted' : ''),
        attr: { title: `모든 파일 테마 펼치기 (${foldStats.expandedCount}/${foldStats.total})` },
      });
      renderIcon(expandAllBtn, 'chevrons-down', 'is-xs');
      expandAllBtn.createSpan({ text: '모두 펼치기' });
      expandAllBtn.addEventListener('click', () => {
        this.collapsedCourses = setAllVshGroupsCollapsed(this.collapsedCourses, smartGroups, false);
        onControlChange();
      });

      const collapseAllBtn = foldSlot.createEl('button', {
        cls: 'vsh-pill vsh-group-fold-btn' + (foldStats.allCollapsed ? ' is-muted' : ''),
        attr: { title: `모든 파일 테마 접기 (${foldStats.collapsedCount}/${foldStats.total})` },
      });
      renderIcon(collapseAllBtn, 'chevrons-up', 'is-xs');
      collapseAllBtn.createSpan({ text: '모두 접기' });
      collapseAllBtn.addEventListener('click', () => {
        this.collapsedCourses = setAllVshGroupsCollapsed(this.collapsedCourses, smartGroups, true);
        onControlChange();
      });
    } else {
      foldSlot.remove();
    }

    const rowsHost = scrollBox.createDiv({ cls: 'vsh-table-rows' });
    const chunkSize = Math.max(30, Number(s.tableChunkSize || 80));
    const showSym = s.pmestShowSymbols !== false;
    const colorizeFacets = s.pmestColorizeFacets !== false;
    const showViewBadge = s.showViewCountBadge !== false;

    const buildRowElement = (item, showInlineCourse, elideCtx = null, rowState = null) => {
      const aiMeta = isAiDiscoveryMode && aiDiscovery ? aiDiscovery.metaMap.get(item.path) : null;
      const row = document.createElement('div');
      row.className = 'vsh-table-row' + (aiMeta && aiMeta.isAiCurated ? ' is-ai-pick' : '');
      const effCtx = elideCtx
        ? Object.assign({}, elideCtx, { prevLogicalParts: rowState ? rowState.prevLogicalParts : null })
        : null;
      const disp = formatVshItemDisplay(item, s, effCtx);
      if (rowState) rowState.prevLogicalParts = disp.logicalParts || null;
      const expDateStr = item.explicitDateStr || extractVshCanonicalFileDateInfo(item.basename || item.displayTitle || item.name).dateStr;
      const semanticDateNote = expDateStr && item.dateStr && expDateStr !== item.dateStr
        ? ` · 파일 날짜: ${expDateStr} (실제 수정일: ${item.dateStr})`
        : '';
      const aiTooltipLine = aiMeta ? `\n추천 이유: [${aiMeta.fieldLabel}] ${aiMeta.reason}` : '';
      row.title = `${item.displayTitle}\n경로: ${item.logical}\n조회수: ${item.viewCount}회${item.lastViewedStr ? ` (최근 열람 ${item.lastViewedStr})` : ''} · 크기: ${formatFileSize(item.size)}${semanticDateNote}${aiTooltipLine}`;

      const nameCol = document.createElement('div');
      nameCol.className = 'vsh-row-name';
      renderIcon(nameCol, fileExtIconName(item.ext));

      if (showInlineCourse) {
        const detCourse = detectVshUniversityCourse(item);
        if (detCourse) {
          const pill = document.createElement('span');
          pill.className = 'vsh-course-inline-pill';
          pill.style.setProperty('--vsh-course-accent', detCourse.color);
          pill.textContent = detCourse.short;
          pill.title = detCourse.name;
          nameCol.appendChild(pill);
        }
      }

      const fileWeek = extractVshItemWeekInfo(item).week;
      const isCurWeek = fileWeek > 0 && fileWeek >= currentSemWeek;
      const nameSpan = document.createElement('span');
      nameSpan.className = 'vsh-row-name-text';
      if (disp.isFiltered && Array.isArray(disp.parts) && colorizeFacets) {
        disp.parts.forEach((part, idx) => {
          if (idx > 0) {
            const sep = document.createElement('span');
            sep.className = 'vsh-pmest-sep';
            const prevIsCont = disp.parts[idx - 1] && disp.parts[idx - 1].kind === 'elided-cont';
            sep.textContent = (showSym || prevIsCont) ? ' ' : ' · ';
            nameSpan.appendChild(sep);
          }
          const ps = document.createElement('span');
          ps.className = `vsh-pmest-part vsh-pmest-${part.kind}` + (part.kind === 'asset-badge' && isCurWeek ? ' is-current-week' : '');
          ps.textContent = part.text;
          nameSpan.appendChild(ps);
        });
      } else {
        nameSpan.textContent = disp.text;
      }
      nameCol.appendChild(nameSpan);
      row.appendChild(nameCol);

      const facetCol = document.createElement('div');
      facetCol.className = 'vsh-row-facets';
      if (aiMeta) {
        const reasonChip = document.createElement('span');
        reasonChip.className = 'vsh-chip ' + (aiMeta.isAiCurated ? 'is-ai' : 'is-discovery');
        reasonChip.textContent = aiMeta.isAiCurated ? `AI: ${aiMeta.reason}` : aiMeta.reason;
        reasonChip.title = aiMeta.reason;
        facetCol.appendChild(reasonChip);

        const fieldChip = document.createElement('span');
        fieldChip.className = 'vsh-chip';
        fieldChip.textContent = aiMeta.fieldLabel;
        facetCol.appendChild(fieldChip);
      } else {
        let chipsToShow = item.chips.slice(0, 3);
        if (effCtx && s.pmestAutoElideRedundant !== false) {
          const prevChipSig = rowState ? rowState.prevChipSig : '';
          const chipRes = filterVshRedundantChips(item, disp, effCtx, prevChipSig);
          chipsToShow = chipRes.chips;
          if (rowState) rowState.prevChipSig = chipRes.chipSig;
        } else if (rowState) {
          rowState.prevChipSig = '';
        }
        for (const ch of chipsToShow) {
          const chip = document.createElement('span');
          chip.className = 'vsh-chip';
          chip.textContent = ch;
          facetCol.appendChild(chip);
        }
      }
      row.appendChild(facetCol);

      const viewCol = document.createElement('div');
      viewCol.className = 'vsh-row-views';
      if (showViewBadge && item.viewCount > 0) {
        const vBadge = document.createElement('span');
        vBadge.className = 'vsh-view-badge' + (item.viewCount >= 5 ? ' is-hot' : '');
        renderIcon(vBadge, 'eye', 'is-xs');
        const vNum = document.createElement('span');
        vNum.textContent = String(item.viewCount);
        vBadge.appendChild(vNum);
        viewCol.appendChild(vBadge);
      } else {
        const vZero = document.createElement('span');
        vZero.className = 'vsh-view-zero';
        vZero.textContent = '-';
        viewCol.appendChild(vZero);
      }
      row.appendChild(viewCol);

      const extCol = document.createElement('div');
      extCol.className = 'vsh-row-ext';
      const extBadge = document.createElement('span');
      extBadge.className = 'vsh-badge';
      extBadge.textContent = (item.ext || 'file').toUpperCase();
      extCol.appendChild(extBadge);
      row.appendChild(extCol);

      const dateCol = document.createElement('div');
      dateCol.className = 'vsh-row-date';
      if (effectiveSortBy === 'ctime') dateCol.textContent = item.ctimeDateStr || item.dateStr;
      else if (effectiveSortBy === 'lastViewed') dateCol.textContent = item.lastViewedStr ? item.lastViewedStr.slice(0, 10) : '-';
      else if (effectiveSortBy === 'size') dateCol.textContent = formatFileSize(item.size);
      else if (opts.preferRealMtime && effectiveSortBy === 'mtime') {
        dateCol.textContent = item.dateStr;
        if (expDateStr && expDateStr !== item.dateStr) {
          dateCol.title = `실제 수정일: ${item.dateStr} · 파일 날짜: ${expDateStr}`;
        }
      } else if (expDateStr) {
        dateCol.textContent = expDateStr;
        dateCol.title = `파일 날짜: ${expDateStr}${item.dateStr ? ` · 실제 수정일: ${item.dateStr}` : ''}`;
      } else {
        dateCol.textContent = item.dateStr;
      }
      row.appendChild(dateCol);

      row.addEventListener('click', (ev) => this.openVaultPath(item.path, ev, true));
      row.addEventListener('auxclick', (ev) => {
        if (ev.button === 1) {
          ev.preventDefault();
          this.openVaultPath(item.path, true, true);
        }
      });
      row.addEventListener('contextmenu', (ev) => this.openRowContextMenu(ev, item));
      return row;
    };

    const footer = wrap.createDiv({ cls: 'vsh-table-footer' });
    const footerStatus = footer.createSpan({ cls: 'vsh-footer-status' });
    const footerActions = footer.createDiv({ cls: 'vsh-footer-actions' });
    const moreBtn = footerActions.createEl('button', { cls: 'vsh-pill' });
    moreBtn.createSpan({ text: '+200 더 보기' });
    const allBtn = footerActions.createEl('button', { cls: 'vsh-pill' });
    allBtn.createSpan({ text: '전체 로드' });

    if (shouldRenderGroups) {
      // Build flat virtual sequence of group headers + uncollapsed items for instant rendering
      const renderEntries = [];
      for (const grp of smartGroups) {
        renderEntries.push({ kind: 'header', grp });
        const isCol = isVshGroupCollapsed(this.collapsedCourses, grp);
        if (!isCol) {
          const gMeta = computeVshGroupElideMeta(grp.items);
          const grpElideCtx = {
            folderRel: this.folderRel,
            portal: this.portal,
            activeGroup: grp,
            groupConstantTargets: gMeta.constantTargets,
            groupConstantSpaces: gMeta.constantSpaces,
          };
          for (const it of grp.items) renderEntries.push({ kind: 'item', item: it, elideCtx: grpElideCtx });
        }
      }
      let renderedEntries = 0;
      const grpRowState = { prevLogicalParts: null, prevChipSig: '' };
      const modeTitleMap = {
        course: '과목별 · 수업요일/최신주차순',
        week: '주차별 (최신 wN 우선)',
        'code-domain': '코드 12대 매크로 도메인별',
        'skill-domain': '스킬 도메인별',
        discipline: '학문 분과별',
        target: '타겟 ({target})별',
        space: '공간 · 소속 (~space)별',
        'matter-topic': '주제 · 개념 (;matter)별',
        'energy-action': '행위 · 이슈 (!energy)별',
        'method-role': '방법론 · 유형 (@method)별',
        artist: '아티스트별',
        'time-period': '기간 (=T · 월별)',
        month: '월별',
        'plan-kind': '역할 · 일정 상태별',
        recency: '최근 시점별',
        ext: '파일 형식별',
        'maint-kind': '스킬 · 도구 유형별',
        'ai-custom': activeAiPlan ? `AI 추천: ${activeAiPlan.title || '맞춤 그룹'}` : 'AI 추천 그룹',
      };
      const groupModeDesc = modeTitleMap[resolvedGroupMode] || '그룹별 정렬';
      const updateGroupFooter = () => {
        const suffix = hiddenByViewFilter > 0 ? ` · 필터 숨김 ${hiddenByViewFilter.toLocaleString()}건` : '';
        if (renderedEntries >= renderEntries.length) {
          footerStatus.textContent = `${groupModeDesc} · 총 ${sorted.length.toLocaleString()}건 (${smartGroups.length}개 그룹)${suffix}`;
          moreBtn.style.display = 'none';
          allBtn.style.display = 'none';
        } else {
          footerStatus.textContent = `${groupModeDesc} · ${renderedEntries.toLocaleString()} / ${renderEntries.length.toLocaleString()}행 표시 중`;
          moreBtn.style.display = '';
          allBtn.style.display = '';
        }
      };
      const appendGroupChunk = (countToAdd) => {
        if (renderedEntries >= renderEntries.length) return;
        const end = Math.min(renderEntries.length, renderedEntries + countToAdd);
        const frag = document.createDocumentFragment();
        for (let i = renderedEntries; i < end; i++) {
          const ent = renderEntries[i];
          if (ent.kind === 'header') {
            const grp = ent.grp;
            const isCollapsed = isVshGroupCollapsed(this.collapsedCourses, grp);
            const isCurWk = grp.maxWeek > 0 && grp.maxWeek >= currentSemWeek;
            const gh = document.createElement('div');
            gh.className = 'vsh-course-group-row' + (grp.isToday ? ' is-today' : '') + (isCollapsed ? ' is-collapsed' : '');
            gh.style.setProperty('--vsh-course-accent', grp.color);
            gh.title = `${grp.name}${grp.dayBadge ? ` (${grp.dayBadge})` : ''}${grp.maxWeek > 0 ? ` · 최신 w${grp.maxWeek}` : ''} · ${grp.items.length}건 (클릭 접기/펼치기 · Alt+클릭 단독 펼치기 · 우클릭 메뉴)`;
            renderIcon(gh, isCollapsed ? 'chevron-right' : 'chevron-down', 'is-xs');
            const dot = document.createElement('span');
            dot.className = 'vsh-course-group-dot';
            gh.appendChild(dot);
            const titleEl = document.createElement('span');
            titleEl.className = 'vsh-course-group-name';
            titleEl.textContent = grp.name;
            gh.appendChild(titleEl);
            if (grp.dayBadge) {
              const dayEl = document.createElement('span');
              dayEl.className = 'vsh-course-group-day' + (grp.isToday ? ' is-today' : (grp.isTomorrow ? ' is-tomorrow' : ''));
              dayEl.textContent = grp.dayBadge;
              gh.appendChild(dayEl);
            }
            if (grp.maxWeek > 0) {
              const wkEl = document.createElement('span');
              wkEl.className = 'vsh-course-group-week' + (isCurWk ? ' is-current' : '');
              wkEl.textContent = `w${grp.maxWeek}`;
              gh.appendChild(wkEl);
            }
            const cntEl = document.createElement('span');
            cntEl.className = 'vsh-course-group-count';
            cntEl.textContent = `${grp.items.length}`;
            gh.appendChild(cntEl);
            gh.addEventListener('click', (ev) => {
              if (ev && ev.altKey) {
                this.collapsedCourses = soloExpandVshGroup(this.collapsedCourses, smartGroups, grp.id);
              } else {
                this.collapsedCourses[grp.id] = !isCollapsed;
              }
              onControlChange();
            });
            gh.addEventListener('contextmenu', (ev) => {
              ev.preventDefault();
              ev.stopPropagation();
              const menu = new obsidian.Menu();
              menu.addItem((mi) =>
                mi
                  .setTitle('이 테마만 펼치기 (Alt+클릭)')
                  .setIcon('minimize-2')
                  .onClick(() => {
                    this.collapsedCourses = soloExpandVshGroup(this.collapsedCourses, smartGroups, grp.id);
                    onControlChange();
                  })
              );
              menu.addItem((mi) =>
                mi
                  .setTitle('모든 파일 테마 펼치기')
                  .setIcon('chevrons-down')
                  .onClick(() => {
                    this.collapsedCourses = setAllVshGroupsCollapsed(this.collapsedCourses, smartGroups, false);
                    onControlChange();
                  })
              );
              menu.addItem((mi) =>
                mi
                  .setTitle('모든 파일 테마 접기')
                  .setIcon('chevrons-up')
                  .onClick(() => {
                    this.collapsedCourses = setAllVshGroupsCollapsed(this.collapsedCourses, smartGroups, true);
                    onControlChange();
                  })
              );
              menu.showAtMouseEvent(ev);
            });
            frag.appendChild(gh);
            grpRowState.prevLogicalParts = null;
            grpRowState.prevChipSig = '';
          } else {
            frag.appendChild(buildRowElement(ent.item, resolvedGroupMode !== 'course' && isMultiCourseList, ent.elideCtx, grpRowState));
          }
        }
        rowsHost.appendChild(frag);
        renderedEntries = end;
        updateGroupFooter();
      };
      appendGroupChunk(Math.max(chunkSize, 120));
      scrollBox.addEventListener('scroll', () => {
        if (renderedEntries >= renderEntries.length) return;
        if (scrollBox.scrollTop + scrollBox.clientHeight >= scrollBox.scrollHeight - 180) {
          appendGroupChunk(chunkSize);
        }
      }, { passive: true });
      moreBtn.addEventListener('click', () => appendGroupChunk(200));
      allBtn.addEventListener('click', () => appendGroupChunk(renderEntries.length - renderedEntries));
      return;
    }

    let renderedCount = 0;
    const flatElideMeta = computeVshGroupElideMeta(sorted);
    const flatElideCtx = {
      folderRel: this.folderRel,
      portal: this.portal,
      activeGroup: null,
      groupConstantTargets: flatElideMeta.constantTargets,
      groupConstantSpaces: flatElideMeta.constantSpaces,
    };
    const flatRowState = { prevLogicalParts: null, prevChipSig: '' };
    const updateFooter = () => {
      const modePrefix = isAiDiscoveryMode ? 'AI 탐구 추천순 · ' : '';
      if (renderedCount >= sorted.length) {
        footerStatus.textContent = modePrefix + `총 ${sorted.length.toLocaleString()}건 모두 표시됨` + (!isAiDiscoveryMode && hiddenByViewFilter > 0 ? ` · 필터 숨김 ${hiddenByViewFilter.toLocaleString()}건` : '');
        moreBtn.style.display = 'none';
        allBtn.style.display = 'none';
      } else {
        footerStatus.textContent = modePrefix + `${renderedCount.toLocaleString()} / ${sorted.length.toLocaleString()}건 표시 중 (스크롤하면 자동으로 더 불러옵니다)`;
        moreBtn.style.display = '';
        allBtn.style.display = '';
      }
    };

    const appendChunk = (countToAdd) => {
      if (renderedCount >= sorted.length) return;
      const end = Math.min(sorted.length, renderedCount + countToAdd);
      const frag = document.createDocumentFragment();
      for (let i = renderedCount; i < end; i++) {
        frag.appendChild(buildRowElement(sorted[i], isMultiCourseList, flatElideCtx, flatRowState));
      }
      rowsHost.appendChild(frag);
      renderedCount = end;
      updateFooter();
    };

    appendChunk(chunkSize);

    scrollBox.addEventListener('scroll', () => {
      if (renderedCount >= sorted.length) return;
      if (scrollBox.scrollTop + scrollBox.clientHeight >= scrollBox.scrollHeight - 180) {
        appendChunk(chunkSize);
      }
    }, { passive: true });

    moreBtn.addEventListener('click', () => appendChunk(200));
    allBtn.addEventListener('click', () => appendChunk(sorted.length - renderedCount));
  }
}

class VaultSiteHubSettingTab extends obsidian.PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    const s = this.plugin.settings;

    containerEl.createEl('h2', { text: 'Space Website Hub & 자동 조회수 엔진 설정' });

    new obsidian.Setting(containerEl)
      .setName('파일 클릭 시 기본 새 탭으로 열기')
      .setDesc('500.Hub 및 폴더 포털에서 파일/노트를 누르면 현재 허브 탭을 유지한 채 새 탭으로 엽니다. (Alt+클릭은 현재 탭, Ctrl/휠클릭은 항상 새 탭)')
      .addToggle((t) =>
        t.setValue(s.openFilesInNewTab !== false).onChange((v) => {
          s.openFilesInNewTab = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('홈페이지 · 폴더 파일 열 때 기본 읽기 화면 (Reading View)')
      .setDesc('500.Hub 홈페이지 및 각 폴더 노트({folder}.md)를 열 때 기본적으로 읽기 화면(Preview)으로 표시합니다. 편집 버튼(Ctrl+E)으로 언제든 편집 전환 가능합니다.')
      .addToggle((t) =>
        t.setValue(s.autoReadingModeForHubAndFolders !== false).onChange((v) => {
          s.autoReadingModeForHubAndFolders = v;
          this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('파일명 축약 필터 마스터 ON/OFF (PMEST & PDF/자료)')
      .setDesc('파일 목록에서 PMEST 및 PDF/자산 파일명 축약 필터의 전체 작동을 한 번에 켜거나 끕니다.')
      .addToggle((t) =>
        t.setValue(s.shortenFilterMasterEnabled !== false).onChange((v) => {
          s.shortenFilterMasterEnabled = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('테이블 PMEST 파일명 축약 표시')
      .setDesc('파일 목록에서 긴 PMEST 파일명 앞 도메인(,P,,subP)과 끝 역할(.note)을 숨기고 타겟·핵심 패싯 위주로 표시합니다.')
      .addToggle((t) =>
        t.setValue(Boolean(s.pmestFilterEnabled || s.shortenPmestTitles)).onChange((v) => {
          if (v) s.shortenFilterMasterEnabled = true;
          s.pmestFilterEnabled = v;
          s.shortenPmestTitles = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('파일 목록 필터링 ON/OFF (마스터)')
      .setDesc('홈페이지 및 폴더 사이트의 파일 목록 필터링(Type / Time / Activity / AI & Smart)을 전체 켜거나 끕니다.')
      .addToggle((t) =>
        t.setValue(s.flexibleFolderFilterEnabled !== false).onChange((v) => {
          s.flexibleFolderFilterEnabled = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('폴더별 자동 필터링 ON/OFF')
      .setDesc('폴더별 기본 추천 프리셋 자동 적용 여부를 제어합니다. OFF 시 항상 전체 보기로 시작합니다.')
      .addToggle((t) =>
        t.setValue(s.autoFolderFilterEnabled !== false).onChange((v) => {
          s.autoFolderFilterEnabled = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('AI 자동화 필터링 ON/OFF (AI Explore · AI 노이즈 제외)')
      .setDesc('AI 탐구 추천, Ollama 큐레이션, AI 아티팩트 자동 제외 기능을 켜거나 끕니다.')
      .addToggle((t) =>
        t.setValue(s.aiAutoFilterEnabled !== false).onChange((v) => {
          s.aiAutoFilterEnabled = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('폴더별 자동 정렬 & 과목별 구분 ON/OFF')
      .setDesc('다과목 대학 폴더에서 오늘 수업 요일 우선 + 최신 wN 주차 내림차순 과목별 자동 구분을 적용합니다.')
      .addToggle((t) =>
        t.setValue(s.groupByCourseEnabled !== false).onChange((v) => {
          s.groupByCourseEnabled = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('스크롤 테이블 최대 높이 (px)')
      .setDesc('파일 목록 스크롤 영역의 최대 높이입니다. 스크롤하면 전체 파일을 랙 없이 계속 불러옵니다. (기본 540px)')
      .addSlider((sl) =>
        sl.setLimits(300, 960, 40).setValue(Number(s.tableScrollMaxHeight || 540)).setDynamicTooltip().onChange((v) => {
          s.tableScrollMaxHeight = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    containerEl.createEl('h3', { text: '옵시디언 엔진 기반 무랙(Zero-Lag) YAML 조회수 자동 기록' });

    new obsidian.Setting(containerEl)
      .setName('파일 조회수 YAML 자동 기록 켜기')
      .setDesc('노트를 일정 시간 이상 열람하면 유휴 시간에 옵시디언 내장 fileManager.processFrontMatter 엔진으로 view_count / last_viewed 를 안전하게 기록합니다. (시스템·로그·실수저장소 제외)')
      .addToggle((t) =>
        t.setValue(s.trackViewCount !== false).onChange((v) => {
          s.trackViewCount = v;
          this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('조회 인정 체류 시간 (초)')
      .setDesc('탭을 빠르게 스쳐 지나가는 클릭은 무시하고, 이 시간 이상 머물렀을 때만 조회수 +1로 인정합니다. (기본 3초)')
      .addSlider((sl) =>
        sl.setLimits(1, 15, 1).setValue(Math.round(Number(s.viewDwellMs || 3000) / 1000)).setDynamicTooltip().onChange((v) => {
          s.viewDwellMs = v * 1000;
          this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('동일 파일 재집계 쿨다운 (분)')
      .setDesc('같은 노트를 짧은 시간 안에 왔다 갔다 할 때 중복 카운트와 디스크 쓰기를 방지합니다. (기본 10분)')
      .addSlider((sl) =>
        sl.setLimits(1, 60, 1).setValue(Number(s.viewCooldownMin || 10)).setDynamicTooltip().onChange((v) => {
          s.viewCooldownMin = v;
          this.plugin.saveSettings();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('저조회 MD 숨김 최소 조회수 기준')
      .setDesc('"저조회 MD 숨김" 및 "조회됨만" 필터에서 자주 조회한 노트로 인정할 최소 view_count 값입니다. (기본 1회)')
      .addSlider((sl) =>
        sl.setLimits(1, 10, 1).setValue(Number(s.minActiveViewCount || 1)).setDynamicTooltip().onChange((v) => {
          s.minActiveViewCount = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('신규/최근 수정 MD 유예 기간 (일)')
      .setDesc('"저조회 MD 숨김" 필터 사용 시 방금 생성·수정한 일반 MD 노트를 바로 숨기지 않고 유지할 일수입니다. (자동생성 추천·완료된 tasknote 제외, 기본 7일)')
      .addSlider((sl) =>
        sl.setLimits(0, 30, 1).setValue(Number(s.recentGraceDays != null ? s.recentGraceDays : 7)).setDynamicTooltip().onChange((v) => {
          s.recentGraceDays = v;
          this.plugin.saveSettings();
          this.plugin.refreshMountedViews();
        })
      );

    const pendingCount = Object.keys(this.plugin._pendingViews || {}).length;
    new obsidian.Setting(containerEl)
      .setName('대기 중인 YAML 조회수 즉시 플러시')
      .setDesc(`현재 메모리에 대기 중인 미기록 항목: ${pendingCount}건 (보통 탭 전환 후 또는 유휴 시 자동 기록됩니다)`)
      .addButton((btn) =>
        btn.setButtonText('지금 모두 YAML 기록').onClick(async () => {
          const flushed = await this.plugin.flushAllPendingViews(true);
          new obsidian.Notice(`YAML 조회수 기록 완료: ${flushed}개 파일`);
          this.display();
        })
      );

    containerEl.createEl('h3', { text: '홈페이지 WeatherNext 3 날씨 위젯' });

    new obsidian.Setting(containerEl)
      .setName('홈페이지 날씨 위젯 표시 (WeatherNext 3)')
      .setDesc('500.Hub/home.md 상단 KPI 스트립 아래에 Google DeepMind WeatherNext 3 무료 날씨·대기질 위젯을 표시합니다.')
      .addToggle((t) =>
        t.setValue(s.weatherEnabled !== false).onChange((v) => {
          s.weatherEnabled = v;
          this.plugin.saveSettings();
          this.plugin.rerenderHomeViews();
        })
      );

    new obsidian.Setting(containerEl)
      .setName('기본 시작 도시')
      .setDesc('홈페이지를 열 때 기본으로 표시할 도시를 선택합니다.')
      .addDropdown((dd) =>
        dd
          .addOption('last', '마지막 선택 도시 기억')
          .addOption('global-seoul', 'Seoul')
          .addOption('global-tokyo', 'Tokyo')
          .addOption('global-newyork', 'New York')
          .addOption('global-london', 'London')
          .addOption('world-paris', 'Paris')
          .addOption('world-sydney', 'Sydney')
          .addOption('world-singapore', 'Singapore')
          .addOption('world-berlin', 'Berlin')
          .addOption('world-sf', 'San Francisco')
          .addOption('world-taipei', 'Taipei')
          .setValue(s.weatherDefaultCityId || 'last')
          .onChange((v) => {
            s.weatherDefaultCityId = v;
            if (v !== 'last') {
              this.plugin._sessionWeatherCityId = v;
            }
            this.plugin.saveSettings();
            this.plugin.rerenderHomeViews();
          })
      );

    new obsidian.Setting(containerEl)
      .setName('날씨 캐시 유지 시간 (분)')
      .setDesc('디스크 캐시(data.json)를 신선한 상태로 유지할 시간입니다. 캐시 히트 시 0ms 즉시 렌더링됩니다. (기본 20분)')
      .addSlider((sl) =>
        sl.setLimits(10, 60, 5).setValue(Number(s.weatherCacheTtlMin || 20)).setDynamicTooltip().onChange((v) => {
          s.weatherCacheTtlMin = v;
          this.plugin.saveSettings();
        })
      );
  }
}

class VaultSiteHubPlugin extends obsidian.Plugin {
  async onload() {
    this._cache = null;
    this._cacheTs = 0;
    this._dirty = true;
    this._mountedChildren = new Set();

    // Zero-Lag View-Count Engine State
    this._dwellTimer = null;
    this._flushTimer = null;
    this._savePendingTimer = null;
    this._flushing = false;
    this._lastOpenPath = '';
    this._lastCountedAt = new Map();
    this._liveViewOverlay = new Map();
    this._selfWritingPaths = new Set();

    // WeatherNext 3 Free Weather SWR Engine State
    this._weatherInFlight = new Map();
    this._weatherSaveTimer = null;
    this._ephemeralWeatherCities = new Map();
    this._sessionWeatherCityId = '';

    await this.loadSettings();
    this._pendingViews = Object.assign({}, this.settings.pendingViews || {});
    this.addSettingTab(new VaultSiteHubSettingTab(this.app, this));

    const markDirtyIfRelevant = (file) => {
      const p = file && file.path ? String(file.path) : '';
      if (isIgnoredChurnPath(p)) return;
      if (this._selfWritingPaths.has(p)) return; // Ignore our own YAML view_count flush!
      this._dirty = true;
    };

    this.registerEvent(this.app.vault.on('create', markDirtyIfRelevant));
    this.registerEvent(this.app.vault.on('delete', markDirtyIfRelevant));
    this.registerEvent(
      this.app.vault.on('rename', (file, oldPath) => {
        if (oldPath && this._pendingViews[oldPath] && file && file.path) {
          this._pendingViews[file.path] = this._pendingViews[oldPath];
          delete this._pendingViews[oldPath];
        }
        if (!isIgnoredChurnPath(file && file.path) || !isIgnoredChurnPath(oldPath)) {
          this._dirty = true;
        }
      })
    );
    this.registerEvent(this.app.vault.on('modify', markDirtyIfRelevant));

    // Obsidian Native Engine Hook: Track real note opens + enforce default Reading View for 500.Hub & folder notes
    this._unloaded = false;
    this._autoPreviewAppliedLeafKey = new WeakMap();
    this._autoPreviewInFlight = new WeakMap();
    this._autoPreviewTimers = new WeakMap();
    this._readingModeLayoutTimer = null;
    this._readingModeStartupTimers = [];
    this._installOpenFileReadingModeHook();

    this.registerEvent(
      this.app.workspace.on('file-open', (file) => {
        this._handleFileOpenForViews(file);
        this.ensureReadingModeForFile(file);
      })
    );
    this.registerEvent(
      this.app.workspace.on('active-leaf-change', (leaf) => {
        this._handleActiveLeafChangeForReadingMode(leaf);
      })
    );
    this.registerEvent(
      this.app.workspace.on('layout-change', () => {
        this._scheduleLayoutReadingModeSweep();
      })
    );

    // Flush any pending views cleanly when Obsidian window loses focus
    this._onWindowBlur = () => {
      if (Object.keys(this._pendingViews).length > 0) {
        this._scheduleIdleFlush(2000);
      }
    };
    window.addEventListener('blur', this._onWindowBlur);

    this._onExternalAiSortApply = (ev) => {
      const d = ev && ev.detail;
      if (!d || (Array.isArray(d._handledBy) && d._handledBy.includes('vsh'))) return;
      this.applyAiSortPlan(d);
    };
    this._onExternalAiSortReset = (ev) => {
      const d = ev && ev.detail;
      if (d && Array.isArray(d._handledBy) && d._handledBy.includes('vsh')) return;
      this.resetAiSortPlan();
    };
    loadVshSpeChanFilterModel(this.app);
    loadVshSpeChanGroupingModel(this.app);
    this._onSpeChanModelUpdated = () => {
      loadVshSpeChanFilterModel(this.app);
      this.forceRefreshCache();
      this.refreshMountedViews();
    };
    this._onSpeChanGroupingModelUpdated = () => {
      loadVshSpeChanGroupingModel(this.app);
      this.forceRefreshCache();
      this.refreshMountedViews();
    };
    window.addEventListener('vault-smart-sort:apply', this._onExternalAiSortApply);
    window.addEventListener('vault-smart-sort:reset', this._onExternalAiSortReset);
    window.addEventListener('vault-smart-filter:model-updated', this._onSpeChanModelUpdated);
    window.addEventListener('vault-smart-group:model-updated', this._onSpeChanGroupingModelUpdated);

    this.registerMarkdownCodeBlockProcessor('site-hub', (source, el, ctx) => {
      const cfg = parseSimpleConfig(source);
      const child = new SiteHubRenderChild(el, this, cfg, ctx.sourcePath || '');
      ctx.addChild(child);
    });

    // On layout ready (MUST run AFTER registerMarkdownCodeBlockProcessor('site-hub') so preview renders portal blocks!)
    this.app.workspace.onLayoutReady(() => {
      if (this._unloaded) return;
      if (Object.keys(this._pendingViews).length > 0) {
        this._scheduleIdleFlush(8000);
      }
      this._installOpenFileReadingModeHook();
      this.enforceReadingModeAcrossWorkspace({ rerenderPortal: true });
      if (typeof window !== 'undefined' && typeof window.setTimeout === 'function') {
        for (const delay of [150, 500, 1200, 2500]) {
          const tid = window.setTimeout(() => {
            if (!this._unloaded) {
              this.enforceReadingModeAcrossWorkspace({ rerenderPortal: true });
            }
          }, delay);
          this._readingModeStartupTimers.push(tid);
        }
      }
    });

    const openHubInReadingMode = (relPath) => {
      const f = vshGetAbstractFileByPathCi(this.app.vault, relPath);
      if (f instanceof obsidian.TFile) {
        const leaf = this.app.workspace.getLeaf(false);
        const autoRead = !this.settings || this.settings.autoReadingModeForHubAndFolders !== false;
        const openOpts = autoRead ? { active: true, state: { mode: 'preview' } } : { active: true };
        const p = leaf.openFile(f, openOpts);
        if (autoRead) {
          Promise.resolve(p)
            .then(() => this.ensureReadingModeForLeaf(leaf, f))
            .catch(() => {});
        }
      }
    };

    const hubRel = '500.Hub';
    this.addCommand({
      id: 'open-space-site-home',
      name: 'Open Space Website Hub (500.Hub/home.md)',
      callback: () => openHubInReadingMode(hubRel + '/home.md'),
    });

    const extraHubPages = [
      { id: 'open-space-site-today', name: 'Open Hub: Today (500.Hub/today.md)', path: hubRel + '/today.md' },
      { id: 'open-space-site-projects', name: 'Open Hub: Projects (500.Hub/projects.md)', path: hubRel + '/projects.md' },
      { id: 'open-space-site-spaces', name: 'Open Hub: Spaces (500.Hub/spaces.md)', path: hubRel + '/spaces.md' },
      { id: 'open-space-site-knowledge', name: 'Open Hub: Knowledge (500.Hub/knowledge.md)', path: hubRel + '/knowledge.md' },
    ];
    for (const hub of extraHubPages) {
      this.addCommand({
        id: hub.id,
        name: hub.name,
        callback: () => openHubInReadingMode(hub.path),
      });
    }

    this.addCommand({
      id: 'flush-pending-view-counts',
      name: 'Flush Pending Note View Counts to YAML Now',
      callback: async () => {
        const n = await this.flushAllPendingViews(true);
        new obsidian.Notice(`조회수 YAML 기록 완료: ${n}개 파일`);
      },
    });
  }

  onunload() {
    this._unloaded = true;
    this._uninstallOpenFileReadingModeHook();
    if (this._readingModeLayoutTimer) {
      window.clearTimeout(this._readingModeLayoutTimer);
      this._readingModeLayoutTimer = null;
    }
    if (Array.isArray(this._readingModeStartupTimers)) {
      for (const tid of this._readingModeStartupTimers) {
        window.clearTimeout(tid);
      }
      this._readingModeStartupTimers = [];
    }
    if (this._dwellTimer) {
      window.clearTimeout(this._dwellTimer);
      this._dwellTimer = null;
    }
    if (this._flushTimer) {
      window.clearTimeout(this._flushTimer);
      this._flushTimer = null;
    }
    if (this._savePendingTimer) {
      window.clearTimeout(this._savePendingTimer);
      this._savePendingTimer = null;
    }
    if (this._weatherSaveTimer) {
      window.clearTimeout(this._weatherSaveTimer);
      this._weatherSaveTimer = null;
    }
    if (this._onWindowBlur) {
      window.removeEventListener('blur', this._onWindowBlur);
      this._onWindowBlur = null;
    }
    if (this._onExternalAiSortApply) {
      window.removeEventListener('vault-smart-sort:apply', this._onExternalAiSortApply);
      this._onExternalAiSortApply = null;
    }
    if (this._onExternalAiSortReset) {
      window.removeEventListener('vault-smart-sort:reset', this._onExternalAiSortReset);
      this._onExternalAiSortReset = null;
    }
    if (this._onSpeChanModelUpdated) {
      window.removeEventListener('vault-smart-filter:model-updated', this._onSpeChanModelUpdated);
      this._onSpeChanModelUpdated = null;
    }
    if (this._onSpeChanGroupingModelUpdated) {
      window.removeEventListener('vault-smart-group:model-updated', this._onSpeChanGroupingModelUpdated);
      this._onSpeChanGroupingModelUpdated = null;
    }
    // Blank-Page Root Guard (R-VSH-BLANK-GUARD-01): strip host/block classes on plugin unload
    // so open notes immediately recover standard Markdown rendering without ever going blank.
    if (typeof document !== 'undefined' && typeof document.querySelectorAll === 'function') {
      try {
        for (const el of document.querySelectorAll('.vsh-hosted-page')) {
          el.classList.remove('vsh-hosted-page');
        }
        for (const blk of document.querySelectorAll('.vsh-portal-block')) {
          blk.classList.remove('vsh-portal-block');
        }
      } catch (_e) { /* ignore */ }
    }
    // Persist any unflushed pending views to data.json synchronously/best-effort
    if (this.settings) {
      this.settings.pendingViews = this._pendingViews || {};
      this.saveSettings();
    }
  }

  async loadSettings() {
    const raw = await this.loadData();
    this.settings = Object.assign({}, DEFAULT_SETTINGS, raw || {});
    this.settings.weatherPinnedCities = Array.isArray(this.settings.weatherPinnedCities)
      ? this.settings.weatherPinnedCities.slice(0, 6)
      : [];
    this.settings.weatherCache = this.settings.weatherCache && typeof this.settings.weatherCache === 'object'
      ? pruneVshWeatherCache(this.settings.weatherCache, 14)
      : {};
  }

  async saveSettings() {
    if (this.settings) {
      this.settings.pendingViews = this._pendingViews || {};
      this.settings.weatherCache = pruneVshWeatherCache(this.settings.weatherCache || {}, 14);
      await this.saveData(this.settings);
    }
  }

  _scheduleWeatherSave() {
    if (this._weatherSaveTimer) window.clearTimeout(this._weatherSaveTimer);
    this._weatherSaveTimer = window.setTimeout(() => {
      this._weatherSaveTimer = null;
      this.saveSettings();
    }, 1500);
  }

  rerenderHomeViews() {
    if (!this._mountedChildren) return;
    for (const child of this._mountedChildren) {
      try {
        if (child && child.portal === 'home' && child.containerEl && child.containerEl.isConnected) {
          child.render();
        }
      } catch (_e) { /* ignore */ }
    }
  }

  getWeatherWorldDeckCities() {
    const out = VSH_WEATHER_WORLD_CITIES.slice();
    const seen = new Set(out.map((c) => c.id));
    for (const c of VSH_WEATHER_KR_CITIES) seen.add(c.id);
    const pinned = Array.isArray(this.settings && this.settings.weatherPinnedCities)
      ? this.settings.weatherPinnedCities
      : [];
    for (const c of pinned.slice(0, 6)) {
      if (!c || !c.id || seen.has(c.id)) continue;
      seen.add(c.id);
      out.push(Object.assign({}, c, { group: 'custom' }));
    }
    return out;
  }

  getWeatherAllSwapCities() {
    return VSH_WEATHER_KR_CITIES.concat(this.getWeatherWorldDeckCities());
  }

  getWeatherCityById(cityId) {
    if (!cityId) return null;
    const kr = VSH_WEATHER_KR_CITIES.find((c) => c.id === cityId);
    if (kr) return kr;
    const world = VSH_WEATHER_WORLD_CITIES.find((c) => c.id === cityId);
    if (world) return world;
    const pinned = Array.isArray(this.settings && this.settings.weatherPinnedCities)
      ? this.settings.weatherPinnedCities.find((c) => c && c.id === cityId)
      : null;
    if (pinned) return Object.assign({}, pinned, { group: 'custom' });
    if (this._ephemeralWeatherCities && this._ephemeralWeatherCities.has(cityId)) {
      return this._ephemeralWeatherCities.get(cityId);
    }
    const cached = this.settings && this.settings.weatherCache && this.settings.weatherCache[cityId];
    if (cached && cached.city && cached.city.id) {
      return cached.city;
    }
    return null;
  }

  resolveInitialWeatherCityId() {
    const s = this.settings || DEFAULT_SETTINGS;
    if (this._sessionWeatherCityId && this.getWeatherCityById(this._sessionWeatherCityId)) {
      return this._sessionWeatherCityId;
    }
    if (s.weatherDefaultCityId && s.weatherDefaultCityId !== 'last' && this.getWeatherCityById(s.weatherDefaultCityId)) {
      return s.weatherDefaultCityId;
    }
    if (s.weatherActiveCityId && this.getWeatherCityById(s.weatherActiveCityId)) {
      return s.weatherActiveCityId;
    }
    return 'global-seoul';
  }

  setActiveWeatherCity(city) {
    if (!city || !city.id) return;
    if (!this._ephemeralWeatherCities) this._ephemeralWeatherCities = new Map();
    if (city.group === 'custom') {
      this._ephemeralWeatherCities.set(city.id, city);
    }
    this._sessionWeatherCityId = city.id;
    if (this.settings && this.settings.weatherActiveCityId !== city.id) {
      this.settings.weatherActiveCityId = city.id;
      this._scheduleWeatherSave();
    }
  }

  isWeatherCityPinned(cityId) {
    const pinned = Array.isArray(this.settings && this.settings.weatherPinnedCities)
      ? this.settings.weatherPinnedCities
      : [];
    return pinned.some((c) => c && c.id === cityId);
  }

  togglePinWeatherCity(city) {
    if (!city || !city.id || !this.settings) return { pinned: false, notice: '' };
    if (!Array.isArray(this.settings.weatherPinnedCities)) this.settings.weatherPinnedCities = [];
    const idx = this.settings.weatherPinnedCities.findIndex((c) => c && c.id === city.id);
    if (idx >= 0) {
      this.settings.weatherPinnedCities.splice(idx, 1);
      this._scheduleWeatherSave();
      return { pinned: false, notice: `${city.name} 고정을 해제했습니다.` };
    }
    if (this.settings.weatherPinnedCities.length >= 6) {
      return { pinned: false, notice: '고정 도시는 최대 6개까지 추가할 수 있습니다.' };
    }
    this.settings.weatherPinnedCities.push({
      id: city.id,
      name: city.name,
      region: city.region || '',
      country: city.country || '',
      countryCode: city.countryCode || '',
      lat: Number(city.lat),
      lon: Number(city.lon),
      tz: city.tz || 'auto',
      group: 'custom',
    });
    this._scheduleWeatherSave();
    return { pinned: true, notice: `${city.name}을(를) 해외 스왑 덱에 고정했습니다.` };
  }

  getCachedWeather(cityId, nowMs = Date.now()) {
    const s = this.settings || DEFAULT_SETTINGS;
    const cache = (s && s.weatherCache) || {};
    const entry = cityId ? cache[cityId] || null : null;
    if (!entry || !entry.current || !Number.isFinite(Number(entry.fetchedAt))) {
      return { entry: null, isFresh: false, isStaleUsable: false };
    }
    const ttlMs = Math.max(5, Number(s.weatherCacheTtlMin || 20)) * 60000;
    const maxStaleMs = 6 * 3600000;
    const age = nowMs - Number(entry.fetchedAt);
    return {
      entry,
      isFresh: age >= 0 && age < ttlMs,
      isStaleUsable: age >= 0 && age < maxStaleMs,
    };
  }

  async fetchWeatherForCity(city, forceRefresh = false) {
    if (!city || !city.id) return null;
    if (!this._weatherInFlight) this._weatherInFlight = new Map();

    if (!forceRefresh) {
      const cached = this.getCachedWeather(city.id);
      if (cached.isFresh) return cached.entry;
      if (this._weatherInFlight.has(city.id)) {
        return this._weatherInFlight.get(city.id);
      }
    }

    const work = (async () => {
      const airPromise = vshFetchJson(buildAirQualityUrl(city.lat, city.lon), 7000).catch(() => null);
      const urls = buildWeatherNextUrls(city.lat, city.lon);
      let parsedForecast = null;
      let chosenMeta = null;
      let chosenRaw = null;

      for (const spec of urls) {
        const raw = await vshFetchJson(spec.url, 9000);
        if (!raw) continue;
        const testParsed = parseWeatherNextPayload(raw, null, spec, Date.now());
        if (testParsed) {
          chosenRaw = raw;
          chosenMeta = spec;
          parsedForecast = testParsed;
          break;
        }
      }
      if (!parsedForecast || !chosenRaw) return null;

      const airJson = await airPromise;
      const finalEntry = parseWeatherNextPayload(chosenRaw, airJson, chosenMeta, Date.now());
      if (!finalEntry) return null;

      finalEntry.city = {
        id: city.id,
        name: city.name,
        region: city.region || '',
        country: city.country || '',
        countryCode: city.countryCode || '',
        lat: Number(city.lat),
        lon: Number(city.lon),
        tz: city.tz || finalEntry.tz || 'auto',
        group: city.group || 'custom',
      };

      if (this.settings) {
        const nextCache = Object.assign({}, this.settings.weatherCache || {});
        nextCache[city.id] = finalEntry;
        this.settings.weatherCache = pruneVshWeatherCache(nextCache, 14);
        this._scheduleWeatherSave();
      }
      return finalEntry;
    })();

    this._weatherInFlight.set(city.id, work);
    try {
      return await work;
    } finally {
      if (this._weatherInFlight.get(city.id) === work) {
        this._weatherInFlight.delete(city.id);
      }
    }
  }

  async searchWeatherCities(query) {
    const q = String(query || '').trim();
    if (q.length < 2) return [];
    const geoJson = await vshFetchJson(buildGeocodingSearchUrl(q), 7000);
    return normalizeGeocodingResults(geoJson);
  }

  _scheduleSavePending() {
    if (this._savePendingTimer) window.clearTimeout(this._savePendingTimer);
    this._savePendingTimer = window.setTimeout(() => {
      this._savePendingTimer = null;
      this.saveSettings();
    }, 3000);
  }

  registerMountedChild(child) {
    this._mountedChildren.add(child);
  }

  unregisterMountedChild(child) {
    this._mountedChildren.delete(child);
  }

  refreshMountedViews() {
    for (const child of this._mountedChildren) {
      try {
        child.refreshResultsOnly();
      } catch (_e) { /* ignore */ }
    }
  }

  applyAiSortPlan(plan) {
    if (!plan || typeof plan !== 'object') return { ok: false };
    vshActiveAiSortPlan = Object.assign({}, plan, { appliedAt: Date.now() });
    if (plan.groupMode && plan.groupMode !== 'none' && this.settings) {
      this.settings.groupByCourseEnabled = true;
    }
    for (const child of this._mountedChildren) {
      try {
        if (plan.sortBy) {
          const mapped = plan.sortBy === 'last-update' ? 'mtime' : (plan.sortBy === 'created' ? 'ctime' : (plan.sortBy === 'last-viewed' ? 'lastViewed' : (plan.sortBy === 'file-size' ? 'size' : plan.sortBy)));
          child.sortBy = mapped;
          child.isManualSort = true;
        }
        if (plan.sortDir) child.sortDir = plan.sortDir;
        if (plan.groupMode) child.groupModeOverride = plan.groupMode;
        child.collapsedCourses = {};
        child.refreshResultsOnly();
      } catch (_e) { /* ignore */ }
    }
    return { ok: true, title: plan.title || 'AI 추천 정렬', groupMode: plan.groupMode || 'auto' };
  }

  resetAiSortPlan() {
    vshActiveAiSortPlan = null;
    for (const child of this._mountedChildren) {
      try {
        child.groupModeOverride = 'auto';
        child.isManualSort = false;
        child.collapsedCourses = {};
        child.refreshResultsOnly();
      } catch (_e) { /* ignore */ }
    }
    return { ok: true };
  }

  getActiveHubContext() {
    const activeFile = this.app && this.app.workspace && typeof this.app.workspace.getActiveFile === 'function'
      ? this.app.workspace.getActiveFile()
      : null;
    const activePath = activeFile ? String(activeFile.path || '') : '';
    let fallbackChild = null;
    for (const child of this._mountedChildren) {
      if (!child || !child.containerEl || !child.containerEl.isConnected) continue;
      if (activePath && child.sourcePath === activePath) {
        return {
          folderPath: child.folderRel || '',
          logicalFolder: child.folderRel || '',
          portal: child.portal || '',
          files: Array.isArray(child._lastRenderedItems) ? child._lastRenderedItems : [],
          aiSortPlan: vshActiveAiSortPlan,
        };
      }
      if (!fallbackChild || ((child._lastRenderedItems || []).length > (fallbackChild._lastRenderedItems || []).length)) {
        fallbackChild = child;
      }
    }
    if (fallbackChild) {
      return {
        folderPath: fallbackChild.folderRel || '',
        logicalFolder: fallbackChild.folderRel || '',
        portal: fallbackChild.portal || '',
        files: Array.isArray(fallbackChild._lastRenderedItems) ? fallbackChild._lastRenderedItems : [],
        aiSortPlan: vshActiveAiSortPlan,
      };
    }
    return { folderPath: '', logicalFolder: '', portal: '', files: [], aiSortPlan: vshActiveAiSortPlan };
  }

  _getWorkspaceLeafPrototype() {
    if (obsidian && obsidian.WorkspaceLeaf && obsidian.WorkspaceLeaf.prototype && typeof obsidian.WorkspaceLeaf.prototype.openFile === 'function') {
      return obsidian.WorkspaceLeaf.prototype;
    }
    try {
      const ws = this.app && this.app.workspace;
      let sample = ws && (ws.activeLeaf || (typeof ws.getMostRecentLeaf === 'function' ? ws.getMostRecentLeaf() : null));
      if (!sample && ws && typeof ws.iterateAllLeaves === 'function') {
        ws.iterateAllLeaves((l) => {
          if (!sample && l) sample = l;
        });
      }
      if (sample) {
        const proto = Object.getPrototypeOf(sample);
        if (proto && typeof proto.openFile === 'function') return proto;
      }
    } catch (_e) { /* ignore */ }
    return null;
  }

  _installOpenFileReadingModeHook() {
    const proto = this._getWorkspaceLeafPrototype();
    if (!proto || typeof proto.openFile !== 'function') return false;
    if (this._wrappedOpenFileFn && proto.openFile === this._wrappedOpenFileFn) return true;
    // Unwind any stale wrapper from an earlier instance of this plugin
    if (proto.openFile.__vshAutoReadWrapper && typeof proto.openFile.__vshOrigOpenFile === 'function') {
      proto.openFile = proto.openFile.__vshOrigOpenFile;
    }
    const origOpenFile = proto.openFile;
    const plugin = this;
    const wrapped = function vshAutoReadingOpenFile(file, openState) {
      let effectiveOpenState = openState;
      let shouldEnforcePreview = false;
      try {
        if (
          !plugin._unloaded &&
          plugin.settings &&
          plugin.settings.autoReadingModeForHubAndFolders !== false &&
          file &&
          file.path &&
          isHubOrFolderPortalFile(file, plugin.app)
        ) {
          const sameFileAlreadyConfirmed =
            this &&
            this.view &&
            this.view.file &&
            this.view.file.path === file.path &&
            plugin._autoPreviewAppliedLeafKey &&
            plugin._autoPreviewAppliedLeafKey.get(this) === file.path;
          const explicitMode =
            openState &&
            openState.state &&
            typeof openState.state.mode === 'string' &&
            openState.state.mode.length > 0;
          if (!sameFileAlreadyConfirmed && !explicitMode) {
            shouldEnforcePreview = true;
            effectiveOpenState = Object.assign({}, openState || {}, {
              state: Object.assign({}, (openState && openState.state) || {}, { mode: 'preview' }),
            });
          }
        }
      } catch (_e) { /* never break core openFile */ }

      const ret = origOpenFile.call(this, file, effectiveOpenState);
      if (shouldEnforcePreview && !plugin._unloaded) {
        const leafRef = this;
        if (ret && typeof ret.then === 'function') {
          return ret.then(
            (val) => {
              try {
                if (!plugin._unloaded) {
                  plugin.ensureReadingModeForLeaf(leafRef, file);
                }
              } catch (_e) { /* ignore */ }
              return val;
            },
            (err) => {
              throw err;
            }
          );
        }
        try {
          plugin.ensureReadingModeForLeaf(leafRef, file);
        } catch (_e) { /* ignore */ }
      }
      return ret;
    };
    wrapped.__vshAutoReadWrapper = true;
    wrapped.__vshOrigOpenFile = origOpenFile;
    proto.openFile = wrapped;
    this._wrappedOpenFileFn = wrapped;
    this._origLeafOpenFile = origOpenFile;
    this._patchedLeafProto = proto;
    return true;
  }

  _uninstallOpenFileReadingModeHook() {
    try {
      const proto = this._patchedLeafProto || this._getWorkspaceLeafPrototype();
      if (
        proto &&
        this._wrappedOpenFileFn &&
        proto.openFile === this._wrappedOpenFileFn &&
        typeof this._origLeafOpenFile === 'function'
      ) {
        proto.openFile = this._origLeafOpenFile;
      }
    } catch (_e) { /* ignore */ }
    this._wrappedOpenFileFn = null;
    this._origLeafOpenFile = null;
    this._patchedLeafProto = null;
  }

  _clearLeafReadingTimers(leaf) {
    if (!leaf || !this._autoPreviewTimers) return;
    const arr = this._autoPreviewTimers.get(leaf);
    if (Array.isArray(arr) && typeof window !== 'undefined' && typeof window.clearTimeout === 'function') {
      for (const tid of arr) {
        window.clearTimeout(tid);
      }
    }
    this._autoPreviewTimers.delete(leaf);
  }

  _scheduleLayoutReadingModeSweep() {
    if (this._unloaded) return;
    if (!this.settings || this.settings.autoReadingModeForHubAndFolders === false) return;
    if (typeof window === 'undefined' || typeof window.setTimeout !== 'function') {
      this.enforceReadingModeAcrossWorkspace({ rerenderPortal: false });
      return;
    }
    if (this._readingModeLayoutTimer) {
      window.clearTimeout(this._readingModeLayoutTimer);
    }
    this._readingModeLayoutTimer = window.setTimeout(() => {
      this._readingModeLayoutTimer = null;
      if (!this._unloaded) {
        this.enforceReadingModeAcrossWorkspace({ rerenderPortal: false });
      }
    }, 65);
  }

  _handleActiveLeafChangeForReadingMode(leaf) {
    if (!leaf || this._unloaded) return false;
    if (!this.settings || this.settings.autoReadingModeForHubAndFolders === false) return false;
    const st = typeof leaf.getViewState === 'function' ? leaf.getViewState() : null;
    const directFile = leaf.view && leaf.view.file ? leaf.view.file : null;
    const stateFilePath = st && st.state && typeof st.state.file === 'string' ? st.state.file : '';

    // Handle Obsidian 1.7+ DeferredView tabs when user clicks an inactive restored tab
    if (leaf.isDeferred || (!directFile && stateFilePath && st && st.type === 'markdown')) {
      if (stateFilePath && isHubOrFolderPortalFile(stateFilePath, this.app)) {
        if (typeof leaf.loadIfDeferred === 'function') {
          Promise.resolve(leaf.loadIfDeferred())
            .then(() => {
              if (!this._unloaded) {
                const hydratedFile = (leaf.view && leaf.view.file) || (this.app.vault && this.app.vault.getAbstractFileByPath(stateFilePath));
                this.ensureReadingModeForLeaf(leaf, hydratedFile || { path: stateFilePath });
                this._ensurePortalRenderedInLeaf(leaf, true);
              }
            })
            .catch(() => {});
        }
        if (typeof window !== 'undefined' && typeof window.setTimeout === 'function') {
          for (const delay of [60, 200, 450]) {
            window.setTimeout(() => {
              if (!this._unloaded && leaf && !leaf.isDeferred && leaf.view && leaf.view.file) {
                this.ensureReadingModeForLeaf(leaf, leaf.view.file);
                this._ensurePortalRenderedInLeaf(leaf, true);
              }
            }, delay);
          }
        }
        return true;
      }
      return false;
    }
    return this.ensureReadingModeForLeaf(leaf, directFile);
  }

  ensureReadingModeForFile(file) {
    if (this._unloaded || !file || !file.path) return false;
    if (!this.settings || this.settings.autoReadingModeForHubAndFolders === false) return false;
    const isPortal = isHubOrFolderPortalFile(file, this.app);
    const ws = this.app && this.app.workspace;
    if (!ws) return false;

    const candidates = new Set();
    if (typeof ws.getLeavesOfType === 'function') {
      for (const l of ws.getLeavesOfType('markdown')) {
        if (l) candidates.add(l);
      }
    }
    if (ws.activeLeaf) candidates.add(ws.activeLeaf);
    if (typeof ws.getMostRecentLeaf === 'function') {
      const mrl = ws.getMostRecentLeaf();
      if (mrl) candidates.add(mrl);
    }

    let matchedAny = false;
    for (const leaf of candidates) {
      const lf = leaf && leaf.view && leaf.view.file ? leaf.view.file : null;
      const st = !lf && leaf && typeof leaf.getViewState === 'function' ? leaf.getViewState() : null;
      const lp = (lf && lf.path) || (st && st.state && st.state.file) || '';
      if (lp === file.path) {
        if (isPortal) {
          if (this.ensureReadingModeForLeaf(leaf, file)) matchedAny = true;
        } else {
          this._clearStaleHostClassesInLeaf(leaf);
          if (this._autoPreviewAppliedLeafKey) {
            this._autoPreviewAppliedLeafKey.delete(leaf);
            this._clearLeafReadingTimers(leaf);
          }
        }
      }
    }

    // If new tab was still transitioning empty -> markdown during file-open, sweep briefly after
    if (isPortal && typeof window !== 'undefined' && typeof window.setTimeout === 'function') {
      for (const delay of [55, 180]) {
        window.setTimeout(() => {
          if (this._unloaded) return;
          if (typeof ws.getLeavesOfType === 'function') {
            for (const leaf of ws.getLeavesOfType('markdown')) {
              if (leaf && !leaf.isDeferred && leaf.view && leaf.view.file && leaf.view.file.path === file.path) {
                this.ensureReadingModeForLeaf(leaf, file);
              }
            }
          }
        }, delay);
      }
    }
    return matchedAny;
  }

  _clearStaleHostClassesInLeaf(leaf) {
    // Blank-Page Root Guard (R-VSH-BLANK-GUARD-01): remove stale portal host classes on non-portal leaves.
    try {
      if (!leaf || !leaf.view) return;
      const container = leaf.view.containerEl || (leaf.view.previewMode && leaf.view.previewMode.containerEl) || null;
      if (!container || typeof container.querySelectorAll !== 'function') return;
      if (container.querySelector('.vsh-root')) return;
      for (const el of container.querySelectorAll('.vsh-hosted-page')) {
        el.classList.remove('vsh-hosted-page');
      }
      for (const blk of container.querySelectorAll('.vsh-portal-block')) {
        blk.classList.remove('vsh-portal-block');
      }
    } catch (_e) { /* ignore */ }
  }

  _ensurePortalRenderedInLeaf(leaf, allowRerender) {
    try {
      if (!leaf || leaf.isDeferred || !leaf.view) return false;
      const container = leaf.view.containerEl || (leaf.view.previewMode && leaf.view.previewMode.containerEl) || null;
      const mountedRoot = container && typeof container.querySelector === 'function'
        ? container.querySelector('.markdown-preview-view .vsh-root')
        : null;
      if (mountedRoot) {
        // Portal already mounted — self-heal block BEFORE host class atomically without destructive rerender(true)!
        let blk = mountedRoot;
        while (blk && blk.parentElement && !blk.parentElement.classList.contains('markdown-preview-sizer')) {
          blk = blk.parentElement;
        }
        if (blk && blk.parentElement && blk.parentElement.classList.contains('markdown-preview-sizer')) {
          if (!blk.classList.contains('vsh-portal-block')) {
            blk.classList.add('vsh-portal-block');
          }
        }
        const pv = typeof mountedRoot.closest === 'function' ? mountedRoot.closest('.markdown-preview-view') : null;
        if (pv && pv.classList && !pv.classList.contains('vsh-hosted-page')) {
          pv.classList.add('vsh-hosted-page');
        }
        return false;
      }
      if (allowRerender && leaf.view.previewMode && typeof leaf.view.previewMode.rerender === 'function') {
        leaf.view.previewMode.rerender(true);
        return true;
      }
    } catch (_e) { /* ignore */ }
    return false;
  }

  enforceReadingModeAcrossWorkspace(opts) {
    if (this._unloaded) return 0;
    const ws = this.app && this.app.workspace;
    if (!ws || typeof ws.getLeavesOfType !== 'function') return 0;
    const rerenderPortal = Boolean(opts && opts.rerenderPortal);
    const autoRead = !this.settings || this.settings.autoReadingModeForHubAndFolders !== false;
    let applied = 0;

    for (const leaf of ws.getLeavesOfType('markdown')) {
      if (!leaf || leaf.isDeferred) continue;
      const f = leaf.view && leaf.view.file ? leaf.view.file : null;
      if (!f || !f.path) continue;
      if (isHubOrFolderPortalFile(f, this.app)) {
        if (autoRead && this.ensureReadingModeForLeaf(leaf, f)) {
          applied += 1;
        }
        this._ensurePortalRenderedInLeaf(leaf, rerenderPortal);
      } else {
        this._clearStaleHostClassesInLeaf(leaf);
        if (this._autoPreviewAppliedLeafKey) {
          this._autoPreviewAppliedLeafKey.delete(leaf);
        }
      }
    }
    return applied;
  }

  ensureReadingModeForLeaf(leaf, file) {
    if (this._unloaded) return false;
    if (!this.settings || this.settings.autoReadingModeForHubAndFolders === false) return false;
    if (!leaf || !leaf.view || leaf.isDeferred) return false;
    if (!this._autoPreviewAppliedLeafKey) this._autoPreviewAppliedLeafKey = new WeakMap();
    if (!this._autoPreviewInFlight) this._autoPreviewInFlight = new WeakMap();
    if (!this._autoPreviewTimers) this._autoPreviewTimers = new WeakMap();

    const viewType = typeof leaf.view.getViewType === 'function' ? leaf.view.getViewType() : '';
    if (viewType !== 'markdown') return false;

    const targetFile = file || leaf.view.file;
    if (!targetFile || !targetFile.path || !isHubOrFolderPortalFile(targetFile, this.app)) {
      this._autoPreviewAppliedLeafKey.delete(leaf);
      this._clearLeafReadingTimers(leaf);
      return false;
    }

    const targetPath = targetFile.path;
    if (this._autoPreviewAppliedLeafKey.get(leaf) === targetPath) {
      // Already confirmed in Reading View once for this (leaf, file) — respect manual Edit toggle (Ctrl+E)!
      return false;
    }

    const confirmApplied = () => {
      this._autoPreviewAppliedLeafKey.set(leaf, targetPath);
      this._autoPreviewInFlight.delete(leaf);
      this._clearLeafReadingTimers(leaf);
    };

    const applyPreview = () => {
      try {
        if (this._unloaded || !leaf || leaf.isDeferred || !leaf.view || !leaf.view.file) return false;
        if (leaf.view.file.path !== targetPath) return false;
        if (this._autoPreviewAppliedLeafKey.get(leaf) === targetPath) return true;

        const curMode = typeof leaf.view.getMode === 'function' ? leaf.view.getMode() : '';
        if (curMode === 'preview') {
          confirmApplied();
          return true;
        }
        if (typeof leaf.getViewState === 'function' && typeof leaf.setViewState === 'function') {
          const st = leaf.getViewState();
          if (st && st.type === 'markdown' && (!st.state || st.state.mode !== 'preview')) {
            const nextState = Object.assign({}, st, {
              state: Object.assign({}, st.state || {}, { mode: 'preview' }),
            });
            this._autoPreviewInFlight.set(leaf, targetPath);
            const res = leaf.setViewState(nextState);
            if (res && typeof res.then === 'function') {
              res
                .then(() => {
                  try {
                    if (
                      !this._unloaded &&
                      leaf &&
                      leaf.view &&
                      leaf.view.file &&
                      leaf.view.file.path === targetPath &&
                      typeof leaf.view.getMode === 'function' &&
                      leaf.view.getMode() === 'preview'
                    ) {
                      confirmApplied();
                    }
                  } catch (_e) { /* ignore */ }
                })
                .catch(() => {
                  this._autoPreviewInFlight.delete(leaf);
                });
              return true;
            }
            const afterMode = typeof leaf.view.getMode === 'function' ? leaf.view.getMode() : '';
            if (afterMode === 'preview') {
              confirmApplied();
            }
            return true;
          }
        }
      } catch (_e) { /* ignore */ }
      return false;
    };

    const triggered = applyPreview();
    if (
      this._autoPreviewAppliedLeafKey.get(leaf) !== targetPath &&
      typeof window !== 'undefined' &&
      typeof window.setTimeout === 'function'
    ) {
      this._clearLeafReadingTimers(leaf);
      const timers = [];
      for (const delay of [55, 175, 420]) {
        const tid = window.setTimeout(() => {
          if (this._unloaded) return;
          if (this._autoPreviewAppliedLeafKey.get(leaf) === targetPath) return;
          applyPreview();
        }, delay);
        timers.push(tid);
      }
      this._autoPreviewTimers.set(leaf, timers);
    }
    return triggered;
  }

  forceRefreshCache() {
    this._dirty = true;
    this._cacheTs = 0;
  }

  /* ========================================================================
     ZERO-LAG OBSIDIAN ENGINE AUTO VIEW-COUNT RECORDER
     ======================================================================== */
  _handleFileOpenForViews(file) {
    if (this._dwellTimer) {
      window.clearTimeout(this._dwellTimer);
      this._dwellTimer = null;
    }
    const prevPath = this._lastOpenPath;
    const nextPath = file && file.path ? file.path : '';
    this._lastOpenPath = nextPath;

    // Switching away from a file with pending view -> safe idle moment to write YAML
    if (prevPath && prevPath !== nextPath && this._pendingViews[prevPath]) {
      this._scheduleIdleFlush(2200);
    }

    if (!this.settings || this.settings.trackViewCount === false) return;
    if (!file || !(file instanceof obsidian.TFile)) return;
    const ext = (file.extension || '').toLowerCase();
    const size = file.stat ? file.stat.size : 0;
    if (!isViewTrackablePath(file.path, file.name, ext, isStructuralFile(file), size)) return;

    const nowMs = Date.now();
    const cooldownMs = Math.max(1, Number(this.settings.viewCooldownMin || 10)) * 60000;
    const lastTs = this._lastCountedAt.get(file.path) || 0;
    if (nowMs - lastTs < cooldownMs) return;

    const dwellMs = Math.max(800, Number(this.settings.viewDwellMs || 3000));
    const targetPath = file.path;
    this._dwellTimer = window.setTimeout(() => {
      this._dwellTimer = null;
      if (typeof document !== 'undefined' && document.hidden) return;
      const curActive = this.app.workspace.getActiveFile();
      if (!curActive || curActive.path !== targetPath) return;
      this._recordInMemoryView(curActive);
    }, dwellMs);
  }

  _recordInMemoryView(file) {
    const nowMs = Date.now();
    const isoMin = kstNowParts(nowMs).isoMinute;
    this._lastCountedAt.set(file.path, nowMs);

    const prevPending = this._pendingViews[file.path];
    const nextDelta = (prevPending ? Number(prevPending.delta || 0) : 0) + 1;
    this._pendingViews[file.path] = { delta: nextDelta, lastViewed: isoMin };

    const fc = this.app.metadataCache ? this.app.metadataCache.getFileCache(file) : null;
    const fm = fc ? fc.frontmatter : null;
    const baseFmCount = fm && Number.isFinite(Number(fm.view_count)) ? Math.max(0, Math.floor(Number(fm.view_count))) : 0;
    const liveTotal = baseFmCount + nextDelta;
    this._liveViewOverlay.set(file.path, { count: liveTotal, lastViewed: isoMin, lastViewedMs: nowMs });

    // O(1) live cache update — zero snapshot rebuild!
    if (this._cache && this._cache.byPath) {
      const entry = this._cache.byPath.get(file.path);
      if (entry) {
        entry.viewCount = liveTotal;
        entry.lastViewedStr = isoMin;
        entry.lastViewedMs = nowMs;
      }
    }

    this._scheduleSavePending();
    this._scheduleIdleFlush(Math.max(5000, Number(this.settings.viewFlushIdleMs || 12000)));
    this._emitMediaWatchDwellEvent(file, fm, isoMin, nowMs);
  }

  _emitMediaWatchDwellEvent(file, fm, isoMin, nowMs) {
    try {
      if (!file || !file.path) return;
      const pLow = String(file.path).toLowerCase();
      const isMediaRec =
        pLow.includes('321.media/') ||
        pLow.endsWith('.recommend.md');
      const fmUrl = fm && typeof fm.url === 'string' ? fm.url.trim() : '';
      const isMediaUrl = /(?:youtube\.com|youtu\.be|vimeo\.com|twitch\.tv)/i.test(fmUrl);
      if (!isMediaRec && !isMediaUrl) return;

      const adapter = this.app && this.app.vault && this.app.vault.adapter;
      const basePath = adapter && typeof adapter.getBasePath === 'function' ? adapter.getBasePath() : '';
      if (!basePath) return;

      const platform = 'youtube';
      const rec = {
        ts: isoMin,
        epoch_ms: nowMs,
        source: 'note-dwell',
        weight: 0.7,
        platform,
        video_id: fm && fm.video_id ? String(fm.video_id) : String(file.basename || '').slice(0, 64),
        url: fmUrl,
        file_path: file.path,
        title: fm && fm.title ? String(fm.title).slice(0, 180) : String(file.basename || '').slice(0, 180),
        channel: fm && fm.channel ? String(fm.channel).slice(0, 100) : '',
        channel_handle: fm && fm.channel_handle ? String(fm.channel_handle).slice(0, 80) : '',
        channel_id: fm && fm.channel_id ? String(fm.channel_id).slice(0, 64) : '',
        account: fm && fm.account ? String(fm.account).slice(0, 48) : '',
        cluster: fm && fm.cluster ? String(fm.cluster).slice(0, 80) : '',
        program: fm && fm.program ? String(fm.program).slice(0, 100) : '',
        media_type: fm && fm.media_type ? String(fm.media_type).slice(0, 32) : 'video',
        games: fm && fm.games ? String(fm.games).slice(0, 140) : '',
        collab_partners: fm && fm.collab_partners ? String(fm.collab_partners).slice(0, 140) : '',
        tier: fm && fm.tier ? String(fm.tier).slice(0, 48) : '',
        routine_slot: fm && fm.routine_slot ? String(fm.routine_slot).slice(0, 64) : '',
      };

      const fs = require('fs');
      const path = require('path');
      const jsonDirRel = '900.maintenance/910.codey/912.vein/912-008.json';
      const fullPath = path.join(
        basePath,
        ...jsonDirRel.split('/'),
        ',.json.media-watch-events.jsonl'
      );
      const line = JSON.stringify(rec) + '\n';
      fs.promises
        .mkdir(path.dirname(fullPath), { recursive: true })
        .then(() => fs.promises.appendFile(fullPath, line, 'utf8'))
        .catch(() => { /* silent zero-lag guard */ });
    } catch (_e) { /* ignore */ }
  }

  _scheduleIdleFlush(delayMs) {
    if (this._flushTimer) window.clearTimeout(this._flushTimer);
    this._flushTimer = window.setTimeout(() => {
      this._flushTimer = null;
      if (typeof window.requestIdleCallback === 'function') {
        window.requestIdleCallback(() => this._flushOnePendingView(false), { timeout: 4000 });
      } else {
        this._flushOnePendingView(false);
      }
    }, delayMs);
  }

  async _flushOnePendingView(forceActive = false) {
    if (this._flushing) return false;
    const keys = Object.keys(this._pendingViews);
    if (!keys.length) return false;

    const activeFile = this.app.workspace ? this.app.workspace.getActiveFile() : null;
    const activePath = activeFile ? activeFile.path : '';

    // Prefer flushing files the user already switched away from (zero cursor/typing disruption)
    let pickPath = keys.find((k) => k !== activePath);
    if (!pickPath) {
      if (!forceActive && typeof document !== 'undefined' && document.hasFocus && document.hasFocus()) {
        // Still editing active file; reschedule quietly until switch or idle
        this._scheduleIdleFlush(Math.max(12000, Number(this.settings.viewFlushIdleMs || 12000)));
        return false;
      }
      pickPath = keys[0];
    }

    const payload = this._pendingViews[pickPath];
    if (!payload || !payload.delta) {
      delete this._pendingViews[pickPath];
      return false;
    }

    const file = this.app.vault.getAbstractFileByPath(pickPath);
    if (!file || !(file instanceof obsidian.TFile) || !file.stat || file.stat.size <= 0) {
      delete this._pendingViews[pickPath];
      this._scheduleSavePending();
      return false;
    }

    this._flushing = true;
    this._selfWritingPaths.add(pickPath);
    try {
      await this.app.fileManager.processFrontMatter(file, (fm) => {
        const prev = Number(fm.view_count);
        const base = Number.isFinite(prev) && prev >= 0 ? Math.floor(prev) : 0;
        fm.view_count = base + Number(payload.delta || 1);
        fm.last_viewed = payload.lastViewed;
      });
      // Subtract only the flushed delta in case another view arrived mid-flush
      if (this._pendingViews[pickPath]) {
        const rem = Number(this._pendingViews[pickPath].delta || 0) - Number(payload.delta || 0);
        if (rem <= 0) delete this._pendingViews[pickPath];
        else this._pendingViews[pickPath].delta = rem;
      }
      this._scheduleSavePending();
      return true;
    } catch (_err) {
      // Never block or throw to user; keep pending entry for retry or drop if unparseable
      return false;
    } finally {
      this._flushing = false;
      window.setTimeout(() => this._selfWritingPaths.delete(pickPath), 1200);
      if (Object.keys(this._pendingViews).length > 0 && !forceActive) {
        this._scheduleIdleFlush(1800);
      }
    }
  }

  async flushAllPendingViews(forceActive = true) {
    let count = 0;
    const maxLoops = Object.keys(this._pendingViews).length + 2;
    for (let i = 0; i < maxLoops; i++) {
      if (!Object.keys(this._pendingViews).length) break;
      const ok = await this._flushOnePendingView(forceActive);
      if (!ok) break;
      count += 1;
    }
    return count;
  }

  getHubAssetUrl(fileName) {
    if (!fileName) return '';
    const rel = `400.Archive/420.Visuals/422.Ui-assets/${fileName}`;
    const af = vshGetAbstractFileByPathCi(this.app.vault, rel);
    if (af) {
      const base = this.app.vault.adapter.getResourcePath(af.path || rel);
      const ver = (af.stat && af.stat.mtime) || 1;
      return base + (base.includes('?') ? '&' : '?') + 'v=' + ver;
    }
    return '';
  }

  applyHeroArt(heroEl, fileName) {
    const url = this.getHubAssetUrl(fileName);
    if (url) {
      heroEl.addClass('has-bg-art');
      heroEl.style.backgroundImage = `url("${url}")`;
    }
  }

  getSnapshot() {
    const nowMs = Date.now();
    // Coalesce burst rebuilds (at least 6s TTL even when dirty; 60s TTL when clean)
    if (this._cache && this._cacheTs > 0) {
      const age = nowMs - this._cacheTs;
      if (!this._dirty && age < 60000) return this._cache;
      if (this._dirty && age < 6000) return this._cache;
    }

    const k = kstNowParts(nowMs);
    const todayStr = k.dateStr;
    const todayUtc = k.todayUtcMs;
    const todayDowToken = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'][k.day];

    const files = this.app.vault.getFiles();
    const mcache = this.app.metadataCache;

    const allFiles = [];
    const byPath = new Map();
    const domainCounts = {};
    const upcomingTasks = [];

    let totalContentMd = 0;
    let modifiedTodayCount = 0;
    let workpaperCount = 0;
    let outboxDeliverableCount = 0;
    let ruskillCount = 0;
    let corskillCount = 0;
    let todayRoutinePath = '';
    let todayRoutineExact = false;

    for (let i = 0; i < files.length; i++) {
      const f = files[i];
      const p = f.path;
      if (isIgnoredChurnPath(p)) continue;

      const logical = logicalRelPath(p);
      const slashIdx = logical.indexOf('/');
      const topDom = slashIdx > 0 ? logical.slice(0, slashIdx) : logical;
      const structural = isStructuralFile(f);
      const ext = (f.extension || '').toLowerCase();
      const mtime = f.stat ? f.stat.mtime : 0;
      const ctime = f.stat ? f.stat.ctime : mtime;
      const size = f.stat ? f.stat.size : 0;
      const mDate = formatEpochToKstDate(mtime);
      const cDate = formatEpochToKstDate(ctime);

      if (!structural) {
        domainCounts[topDom] = (domainCounts[topDom] || 0) + 1;
      }

      if (vshPathIncludesCi(p, '210.Routine/,routine;;00-') && p.toLowerCase().endsWith('-today.md')) {
        if (p.toLowerCase().includes(`00-${todayDowToken}-today.md`)) {
          todayRoutinePath = p;
          todayRoutineExact = true;
        } else if (!todayRoutineExact) {
          todayRoutinePath = p;
        }
      }
      if (ext === 'md' && !structural) {
        if (vshPathStartsWithCi(p, '900.maintenance/920.prompt/921.skill/921-800.ruskill/')) {
          ruskillCount += 1;
        } else if (vshPathStartsWithCi(p, '900.maintenance/920.prompt/921.skill/921-300.corskill/')) {
          corskillCount += 1;
        }
      }
      if (!structural) {
        if (vshPathStartsWithCi(logical, '200.Docket/220.Work/222.Drafts/') && !vshPathIncludesCi(logical, '/_superseded/')) {
          workpaperCount += 1;
        } else if (vshPathStartsWithCi(logical, '400.Archive/480.Publish/')) {
          outboxDeliverableCount += 1;
        }
      }

      let fm = null;
      if (ext === 'md') {
        const fc = mcache.getFileCache(f);
        fm = fc ? fc.frontmatter : null;
        if (!structural && !p.startsWith('900.maintenance/910.codey/') && !p.startsWith('900.maintenance/930.agent/')) {
          totalContentMd += 1;
          if (mDate === todayStr) modifiedTodayCount += 1;
        }
      }

      // View count resolution: YAML frontmatter + live pending overlay
      let viewCount = fm && Number.isFinite(Number(fm.view_count)) ? Math.max(0, Math.floor(Number(fm.view_count))) : 0;
      let lastViewedStr = fm && fm.last_viewed ? String(fm.last_viewed).trim() : '';
      let lastViewedMs = parseKstIsoToMs(lastViewedStr);
      const pending = this._pendingViews && this._pendingViews[p];
      if (pending && pending.delta) {
        viewCount += Number(pending.delta || 0);
        if (pending.lastViewed) {
          lastViewedStr = pending.lastViewed;
          lastViewedMs = Math.max(lastViewedMs, parseKstIsoToMs(pending.lastViewed));
        }
      }
      const liveOv = this._liveViewOverlay && this._liveViewOverlay.get(p);
      if (liveOv && liveOv.count > viewCount) {
        viewCount = liveOv.count;
        if (liveOv.lastViewed) {
          lastViewedStr = liveOv.lastViewed;
          lastViewedMs = Math.max(lastViewedMs, liveOv.lastViewedMs || 0);
        }
      }

      const chips = [];
      if (fm) {
        for (const key of ['target', 'space', 'matter', 'method']) {
          const v = fm[key];
          if (Array.isArray(v)) {
            const clean = v.map(String).find((s) => s && s !== '∩');
            if (clean) chips.push(clean);
          } else if (typeof v === 'string' && v && v !== '∩') {
            chips.push(v);
          }
        }
      }
      if (!chips.length && slashIdx > 0) {
        const rest = logical.slice(slashIdx + 1);
        const nextSlash = rest.indexOf('/');
        const seg2 = nextSlash > 0 ? rest.slice(0, nextSlash) : rest;
        if (seg2) chips.push(seg2);
      }

      const displayTitle = prettyNoteTitle(f, fm);
      const shortTitle = shortenPmestTitle(displayTitle);
      let firstAlias = '';
      if (fm) {
        const al = fm.aliases || fm.alias;
        if (typeof al === 'string' && al.trim()) firstAlias = al.trim();
        else if (Array.isArray(al)) {
          const foundAl = al.find((x) => typeof x === 'string' && x.trim());
          if (foundAl) firstAlias = foundAl.trim();
        }
      }
      const isPinned = Boolean(fm && (fm.pinned === true || String(fm.pinned).toLowerCase() === 'true'));
      const statusStr = fm && fm.status ? String(fm.status).toLowerCase() : '';
      const archivedStr = fm && fm.archived ? String(fm.archived).toLowerCase() : '';
      const isClosed = ['done', 'closed', 'cancelled', 'complete', 'completed'].includes(statusStr) || archivedStr === 'true';
      const hasTarget = Boolean(
        f.name.includes('{') ||
        (fm && fm.target && ((Array.isArray(fm.target) && fm.target.some((x) => x && x !== '∩')) || (typeof fm.target === 'string' && fm.target !== '∩')))
      );
      const lowName = f.name.toLowerCase();
      const isDailyLog = lowName.includes('daily') || lowName.includes('log');
      const isExamPrep = /exam|시험|기말|중간|쪽지|이론|요약|전략|기억술|단어/.test(lowName + ' ' + displayTitle.toLowerCase());
      const mDueRaw = (fm && fm.due ? String(fm.due).slice(0, 10) : '') || ((f.name.match(/[~;](\d{4}-\d{2}-\d{2})/) || [])[1] || '');
      let isUpcomingDue = false;
      if (/^\d{4}-\d{2}-\d{2}$/.test(mDueRaw) && !isClosed) {
        const dueUtc = Date.UTC(Number(mDueRaw.slice(0, 4)), Number(mDueRaw.slice(5, 7)) - 1, Number(mDueRaw.slice(8, 10)));
        if (dueUtc >= todayUtc) isUpcomingDue = true;
      }
      const bulkAuto = ext === 'md' ? isBulkAutoMd(logical, f.name, fm, todayUtc) : false;
      const hasFileId = Boolean(fm && fm.file_id);
      const fmAiFlag = Boolean(
        fm && (
          fm.ai_generated === true ||
          String(fm.ai_generated || '').toLowerCase() === 'true' ||
          fm.ai_artifact === true ||
          fm.generated_by
        )
      );
      const natureInfo = classifyFileNature(logical, f.name, ext, fm, viewCount, isPinned, bulkAuto, mtime, nowMs, null, size);
      const explicitDateInfo = extractVshCanonicalFileDateInfo(f.basename || f.name);
      const calenderMs = extractVshFmCalenderMs(fm);
      const effectiveDateMs = explicitDateInfo.ms > 0 ? explicitDateInfo.ms : mtime;
      const itemObj = {
        path: p,
        name: f.name,
        basename: f.basename,
        firstAlias,
        logical,
        logicalLow: logical.toLowerCase(),
        ext,
        mtime,
        ctime,
        size,
        dateStr: mDate,
        ctimeDateStr: cDate,
        explicitDateMs: explicitDateInfo.ms,
        explicitDateStr: explicitDateInfo.dateStr,
        calenderMs,
        effectiveDateMs,
        structural,
        nameLow: lowName,
        displayTitle,
        displayTitleLow: displayTitle.toLowerCase(),
        shortTitle,
        shortTitleLow: shortTitle.toLowerCase(),
        chips,
        viewCount,
        lastViewedStr,
        lastViewedMs,
        isPinned,
        hasFileId,
        fmAiFlag,
        hasTarget,
        isDailyLog,
        isExamPrep,
        isUpcomingDue,
        isOpenWork: !isClosed && !lowName.includes('archive') && !lowName.includes('완료'),
        isCorePlan: isCorePlanLogicalPath(logical, f.name),
        isBulkAutoMd: bulkAuto,
        fileNature: natureInfo.fileNature,
        natureTier: natureInfo.natureTier,
        priorityScore: natureInfo.priorityScore,
        isAiArtifact: natureInfo.isAiArtifact,
        isVisualNoise: natureInfo.isVisualNoise,
        isHumanFocus: natureInfo.isHumanFocus,
        noiseProb: natureInfo.noiseProb,
        noiseReasons: natureInfo.noiseReasons,
        isSpeChanNoise: natureInfo.isSpeChanNoise,
      };
      allFiles.push(itemObj);
      byPath.set(p, itemObj);

      if (ext === 'md' && f.name.startsWith(',tasknote;') && vshPathStartsWithCi(logical, '200.Docket/230.Timeline/')) {
        const status = fm && fm.status ? String(fm.status).toLowerCase() : 'open';
        const archived = fm && fm.archived ? String(fm.archived).toLowerCase() : 'false';
        const lowN = f.name.toLowerCase();
        const isRegClass = ['.class.md', '.class-mon.md', '.class-tue.md', '.class-wed.md', '.class-thu.md', '.class-fri.md'].some((s) => lowN.endsWith(s));
        const titleStr = fm && fm.title ? String(fm.title) : f.basename;
        const isSpecialMilestone = isRegClass && /최종|발표|종강|낙하|기말/.test(titleStr);

        if (!['cancelled', 'done', 'closed'].includes(status) && archived !== 'true' && (!isRegClass || isSpecialMilestone) && !lowN.endsWith('.cancelled.md')) {
          const mDue = (fm && fm.due ? String(fm.due).slice(0, 10) : '') || ((f.name.match(/[~;](\d{4}-\d{2}-\d{2})/) || [])[1] || '');
          if (/^\d{4}-\d{2}-\d{2}$/.test(mDue)) {
            const yy = Number(mDue.slice(0, 4));
            const mm = Number(mDue.slice(5, 7));
            const dd = Number(mDue.slice(8, 10));
            const dDay = Math.floor((Date.UTC(yy, mm - 1, dd) - todayUtc) / DAY_MS);
            if (dDay >= 0) {
              const sched = fm && fm.scheduled ? String(fm.scheduled) : '';
              const timeHm = sched.includes('T') ? sched.slice(11, 16) : '';
              const cMatch = COURSES.find((c) => c.tokens.some((tk) => lowN.includes(tk) || titleStr.toLowerCase().includes(tk)));
              const locStr = fm && fm.location ? String(fm.location) : '';
              const hasExamKw = /기말고사|중간고사|쪽지시험|퀴즈|이론시험|final[-_\s]?exam|midterm|\bexam\b/i.test(`${lowN} ${titleStr}`);
              const isNonExamMilestone = /자체\s*목표|리허설|팀\s*프로젝트|팀프로젝트|팀플|과제/i.test(`${titleStr} ${locStr}`);
              const isExam = Boolean(hasExamKw && !isNonExamMilestone);
              upcomingTasks.push({
                path: p,
                title: titleStr,
                subject: cMatch ? cMatch.name : '일정',
                date: mDue,
                dDay,
                timeHm,
                location: locStr,
                isExam,
              });
            }
          }
        }
      }

    }

    // Second O(N) pass: enrich every item with unsupervised per-folder PMEST ratio & sibling burst signals
    const speFolderStats = computeVshSpeChanFolderStats(allFiles);
    for (const it of allFiles) {
      if (it.structural) continue;
      const userEng = Boolean(it.isPinned || Number(it.viewCount || 0) >= 1);
      if (userEng) continue;
      const ctx = detectFolderNatureContext(it.logical);
      if (ctx === 'maintenance') continue;
      const sc = scoreVshSpeChanNoise(it, speFolderStats, vshSpeChanFilterModel, nowMs);
      const prevPen = it.noiseProb >= (vshSpeChanFilterModel.demote_threshold || 0.38) ? Math.round(it.noiseProb * 1800) : 0;
      const nextPen = sc.isDemoted ? Math.round(sc.prob * 1800) : 0;
      it.noiseProb = sc.prob;
      it.noiseReasons = sc.reasons;
      it.isSpeChanNoise = sc.isNoise;
      if (sc.isNoise) {
        it.isAiArtifact = true;
        it.isHumanFocus = false;
      }
      it.priorityScore = it.priorityScore + prevPen - nextPen;
    }

    {
      const snapDateMeta = new Map();
      for (const it of allFiles) snapDateMeta.set(it, vshBuildRecencyMeta(it));
      allFiles.sort((a, b) => compareVshCanonicalRecency(b, a, snapDateMeta) || vshNaturalTitleCompare(a, b));
    }
    upcomingTasks.sort((a, b) =>
      a.dDay - b.dDay ||
      a.date.localeCompare(b.date) ||
      (a.timeHm || '23:59').localeCompare(b.timeHm || '23:59') ||
      a.title.localeCompare(b.title)
    );

    const recentContentFiles = allFiles.filter(
      (f) => !f.structural && f.ext === 'md' && !f.path.startsWith('900.maintenance/910.codey/') && !f.path.startsWith('900.maintenance/930.agent/')
    );
    const modifiedTodayFiles = recentContentFiles.filter((f) => f.dateStr === todayStr);

    this._cache = {
      allFiles,
      byPath,
      recentContentFiles,
      modifiedTodayFiles,
      domainCounts,
      upcomingTasks,
      totalContentMd,
      modifiedTodayCount,
      workpaperCount,
      outboxDeliverableCount,
      ruskillCount,
      corskillCount,
      todayRoutinePath,
    };
    this._cacheTs = nowMs;
    this._dirty = false;
    return this._cache;
  }
}

VaultSiteHubPlugin.__vshTestHelpers = {
  DEFAULT_SETTINGS,
  SORT_OPTIONS,
  FILTER_DEFS,
  FILTER_CATEGORIES,
  AI_FILTER_IDS,
  FOLDER_POLICIES,
  VSH_UNI_COURSES,
  EXTENSION_PRIORITY_ORDER,
  isVshShortenMasterEnabled,
  isVshPmestShortenActive,
  isVshAssetShortenActive,
  isVshAnyShortenActive,
  getVshCurrentSemesterWeek,
  detectVshUniversityCourse,
  getVshCourseScheduleMeta,
  extractVshItemWeekInfo,
  groupVshItemsByCourse,
  VSH_GROUP_MODES,
  VSH_CODE_MACRO_DOMAINS,
  VSH_SPE_CHAN_DEFAULT_GROUPING_MODEL,
  mapVshCodeDomainMacro,
  evaluateVshFolderGrouping,
  loadVshSpeChanGroupingModel,
  recordVshGroupingManualPreference,
  parseVshPmestFileName,
  resolveVshOptimalGroupMode,
  buildVshSmartGroups,
  isVshGroupCollapsed,
  computeVshGroupFoldStats,
  setAllVshGroupsCollapsed,
  soloExpandVshGroup,
  formatVshItemDisplay,
  computeVshGroupElideMeta,
  filterVshRedundantChips,
  SiteHubRenderChild,
  isIgnoredChurnPath,
  isHubOrFolderPortalFile,
  SPE_CHAN_DEFAULT_FILTER_MODEL,
  loadVshSpeChanFilterModel,
  computeVshSpeChanFolderStats,
  scoreVshSpeChanNoise,
  classifyFileNature,
  resolveFolderPolicy,
  createVshFilterState,
  applyVshFilterPreset,
  toggleVshMultiFilter,
  getEffectiveVshFilterIds,
  matchesViewFilter,
  sortFileItems,
  isViewTrackablePath,
  isCorePlanLogicalPath,
  isBulkAutoMd,
  shortenPmestTitle,
  parseKstIsoToMs,
  extractCanonicalFileDateMs: extractVshCanonicalFileDateMs,
  extractVshCanonicalFileDateInfo,
  extractVshFmCalenderMs,
  compareVshCanonicalRecency,
  vshIsSequentialName,
  vshIsSequentialFolder,
  vshExtractExplicitTimePeriod,
  formatFileSize,
  mulberry32,
  extractVaultDiscipline,
  getVaultDisciplineLabel,
  FOLDER_THEMES,
  resolveFolderHeroArt,
  computeAiDiscoveryPicks,
  parseOllamaJsonPicks,
  VSH_WEATHER_KR_CITIES,
  VSH_WEATHER_WORLD_CITIES,
  buildWeatherNextUrls,
  buildAirQualityUrl,
  buildGeocodingSearchUrl,
  mapWmoWeatherCode,
  gradeKoreanAirQuality,
  parseWeatherNextPayload,
  normalizeGeocodingResults,
  pruneVshWeatherCache,
  vshFetchJson,
  formatVshTaskRailMeta,
  filterHomeRecentFeed,
};

module.exports = VaultSiteHubPlugin;
