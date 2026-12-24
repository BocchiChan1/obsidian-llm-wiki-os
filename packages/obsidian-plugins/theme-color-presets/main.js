'use strict';

const fs = require('fs');
const path = require('path');
const http = require('http');

let obsidian;
try {
  obsidian = require('obsidian');
} catch (_err) {
  obsidian = {
    Plugin: class Plugin {
      constructor(app, manifest) {
        this.app = app;
        this.manifest = manifest;
      }
      async loadData() {
        return {};
      }
      async saveData(_data) {}
      addSettingTab(_tab) {}
      addCommand(_cmd) {}
      register(_cb) {}
    },
    PluginSettingTab: class PluginSettingTab {
      constructor(app, plugin) {
        this.app = app;
        this.plugin = plugin;
        this.containerEl = null;
      }
    },
    Notice: class Notice {
      constructor(_message) {}
    },
  };
}

const { Plugin, PluginSettingTab, Notice } = obsidian;

const BRIDGE_HOST = '127.0.0.1';
const BRIDGE_PORT = 27131;
const TONE_SNIPPET_NAME = 'theme.color-tone.preset';
const LIVE_STYLE_ID = 'tcp-live-tone-style';

const ACCENT_PRESETS_REL = '900.maintenance/910.codey/914.data/presets/accent-color-presets';
const BUNDLE_PRESETS_REL = '900.maintenance/910.codey/914.data/presets/anup-theme-bundle-presets';
const FOLDER_PROFILE_PRESETS_REL = '900.maintenance/910.codey/914.data/presets/folder-profile-presets';
const STYLE_SETTINGS_DATA_REL = '.obsidian/plugins/obsidian-style-settings/data.json';

function normalizeHex(input, fallback = '#e5be5c') {
  if (typeof input !== 'string') return fallback;
  const trimmed = input.trim();
  if (/^#[0-9a-fA-F]{6}$/.test(trimmed)) {
    return trimmed.toLowerCase();
  }
  if (/^#[0-9a-fA-F]{3}$/.test(trimmed)) {
    const r = trimmed[1];
    const g = trimmed[2];
    const b = trimmed[3];
    return `#${r}${r}${g}${g}${b}${b}`.toLowerCase();
  }
  return fallback;
}

function hexToRgb(hex) {
  const clean = normalizeHex(hex, '#000000').slice(1);
  return {
    r: parseInt(clean.slice(0, 2), 16),
    g: parseInt(clean.slice(2, 4), 16),
    b: parseInt(clean.slice(4, 6), 16),
  };
}

function clampByte(n) {
  return Math.max(0, Math.min(255, Math.round(n)));
}

function rgbToHex(r, g, b) {
  const to2 = (v) => clampByte(v).toString(16).padStart(2, '0');
  return `#${to2(r)}${to2(g)}${to2(b)}`;
}

function mixHex(hexA, hexB, weightB = 0.5) {
  const a = hexToRgb(hexA);
  const b = hexToRgb(hexB);
  const w = Math.max(0, Math.min(1, weightB));
  return rgbToHex(
    a.r * (1 - w) + b.r * w,
    a.g * (1 - w) + b.g * w,
    a.b * (1 - w) + b.b * w
  );
}

function hexToHsl(hex) {
  const { r: r255, g: g255, b: b255 } = hexToRgb(hex);
  const r = r255 / 255;
  const g = g255 / 255;
  const b = b255 / 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const d = max - min;
  let h = 0;
  const l = (max + min) / 2;
  let s = 0;
  if (d !== 0) {
    s = d / (1 - Math.abs(2 * l - 1));
    switch (max) {
      case r:
        h = ((g - b) / d + (g < b ? 6 : 0)) * 60;
        break;
      case g:
        h = ((b - r) / d + 2) * 60;
        break;
      default:
        h = ((r - g) / d + 4) * 60;
        break;
    }
  }
  return {
    h: Math.round(h) % 360,
    s: Math.round(s * 100),
    l: Math.round(l * 100),
  };
}

function idealTextOnAccent(hex) {
  const { r, g, b } = hexToRgb(hex);
  const yiq = (r * 299 + g * 587 + b * 114) / 1000;
  return yiq >= 145 ? '#1b160d' : '#ffffff';
}

function deriveHeadingsDark(preset) {
  if (Array.isArray(preset.headingsDark) && preset.headingsDark.length === 6) {
    return preset.headingsDark.map((c) => normalizeHex(c, '#ebd078'));
  }
  const base = normalizeHex(preset.headingColor || preset.accentColor, '#ebd078');
  return [
    mixHex(base, '#ffffff', 0.14),
    mixHex(base, '#ffffff', 0.05),
    base,
    mixHex(base, '#8c7a5b', 0.14),
    mixHex(base, '#8c7a5b', 0.25),
    mixHex(base, '#8c7a5b', 0.36),
  ];
}

function deriveHeadingsLight(preset) {
  if (Array.isArray(preset.headingsLight) && preset.headingsLight.length === 6) {
    return preset.headingsLight.map((c) => normalizeHex(c, '#b88214'));
  }
  const base = mixHex(normalizeHex(preset.headingColor || preset.accentColor, '#ebd078'), '#5a3d05', 0.42);
  return [
    base,
    base,
    base,
    mixHex(base, '#2c2214', 0.12),
    mixHex(base, '#2c2214', 0.22),
    mixHex(base, '#2c2214', 0.32),
  ];
}

function slugifyPresetName(name) {
  const raw = String(name || '').trim().toLowerCase();
  const cleaned = raw
    .replace(/[^a-z0-9가-힣\s_-]+/g, '')
    .replace(/[\s_]+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '');
  if (cleaned) return cleaned;
  return `custom-preset-${Date.now().toString(36)}`;
}

function writeUtf8Lf(filePath, content) {
  fs.mkdirSync(path.dirname(filePath), { recursive: true });
  const normalized = String(content).replace(/\r\n/g, '\n').replace(/\r/g, '\n');
  fs.writeFileSync(filePath, Buffer.from(normalized, 'utf8'));
}

const BUILT_IN_PRESETS = [
  {
    id: 'slate-cool-blue',
    name: 'Slate Cool Blue (Default)',
    colorName: 'Slate Cool Blue',
    accentColor: '#97b2be',
    primaryBg: '#1e1e1e',
    sidebarBg: '#18191c',
    altBg: '#25272b',
    borderColor: '#2c2f36',
    headingColor: '#6dbbb7',
    toneEnabled: false,
    bannerSnippet: '',
    bannerLabel: 'Optional Banner Snippet',
    headingsDark: ['#6dbbb7', '#6dbbb7', '#6dbbb7', '#6dbbb7', '#6dbbb7', '#6dbbb7'],
    headingsLight: ['#70d2be', '#70d2be', '#70d2be', '#70d2be', '#70d2be', '#70d2be'],
    minimalTx2Dark: '#D2EEE8C9',
    created: '2026-11-27T13:20:00',
    builtIn: true,
  },
  {
    id: 'warm-amber',
    name: 'Warm Amber · Classic Gold',
    colorName: 'Warm Amber',
    accentColor: '#e5be5c',
    primaryBg: '#1d1a15',
    sidebarBg: '#171410',
    altBg: '#25211a',
    secondaryAltBg: '#13100c',
    titlebarBg: '#13100c',
    ribbonBg: '#14110d',
    tabContainerBg: '#15120e',
    borderColor: '#352e22',
    borderHoverColor: '#4a402e',
    headingColor: '#ebd078',
    textNormal: '#f3ede0',
    textMuted: '#b6ab95',
    textFaint: '#7d7462',
    textOnAccent: '#1b160d',
    toneEnabled: true,
    bannerSnippet: '',
    bannerLabel: 'Optional Banner Snippet',
    headingsDark: ['#f4d57e', '#ecc868', '#e5be5c', '#d9b45b', '#ceb068', '#bfa66b'],
    headingsLight: ['#b88214', '#b88214', '#b88214', '#a87612', '#9a6b10', '#8b6010'],
    lightPalette: {
      primaryBg: '#fcf8ef',
      altBg: '#f3ebd9',
      sidebarBg: '#f3ebd9',
      secondaryAltBg: '#ebe0c8',
      borderColor: '#dfd2b7',
      borderHoverColor: '#cbb996',
      textNormal: '#2a2317',
      textMuted: '#6c604b',
      textFaint: '#968870',
      accentColor: '#b88214',
      textOnAccent: '#fffdf8',
    },
    minimalTx2Dark: '#b6ab95',
    created: '2026-11-27T13:20:00',
    builtIn: true,
  },
];

const LEGACY_DUPLICATE_PRESET_IDS = new Set(['dusty-sage']);

function clonePreset(p) {
  return JSON.parse(JSON.stringify(p));
}

function generateTonePresetCss(preset) {
  if (!preset || !preset.toneEnabled) {
    return (
      `/* Theme & Background Color Presets (${preset ? preset.id : 'inactive'}) — Custom tone disabled (native Minimal slate active) */\n`
    );
  }

  const accent = normalizeHex(preset.accentColor, '#e5be5c');
  const hsl = hexToHsl(accent);
  const rgb = hexToRgb(accent);
  const textOnAccent = preset.textOnAccent
    ? normalizeHex(preset.textOnAccent, '#1b160d')
    : idealTextOnAccent(accent);

  const primaryBg = normalizeHex(preset.primaryBg, '#1d1a15');
  const altBg = normalizeHex(preset.altBg, mixHex(primaryBg, '#ffffff', 0.04));
  const sidebarBg = normalizeHex(preset.sidebarBg, mixHex(primaryBg, '#000000', 0.22));
  const secondaryAltBg = normalizeHex(
    preset.secondaryAltBg,
    mixHex(sidebarBg, '#000000', 0.22)
  );
  const titlebarBg = normalizeHex(preset.titlebarBg, secondaryAltBg);
  const ribbonBg = normalizeHex(preset.ribbonBg, mixHex(sidebarBg, secondaryAltBg, 0.72));
  const tabContainerBg = normalizeHex(preset.tabContainerBg, mixHex(sidebarBg, secondaryAltBg, 0.45));
  const borderColor = normalizeHex(preset.borderColor, mixHex(primaryBg, accent, 0.14));
  const borderHoverColor = normalizeHex(
    preset.borderHoverColor,
    mixHex(borderColor, accent, 0.18)
  );
  const textNormal = normalizeHex(preset.textNormal, '#f3ede0');
  const textMuted = normalizeHex(preset.textMuted, '#b6ab95');
  const textFaint = normalizeHex(preset.textFaint, '#7d7462');
  const headingsDark = deriveHeadingsDark(preset);
  const headingsLight = deriveHeadingsLight(preset);

  const accentBright = mixHex(accent, '#ffffff', 0.22);
  const accentDeep = mixHex(accent, '#000000', 0.12);
  const ftaListBg = mixHex(primaryBg, sidebarBg, 0.5);
  const vshBgDark = mixHex(sidebarBg, secondaryAltBg, 0.35);
  const vshHoverDark = mixHex(altBg, accent, 0.08);

  const lp = preset.lightPalette || {};
  const lPrimary = normalizeHex(lp.primaryBg, '#fcf8ef');
  const lAlt = normalizeHex(lp.altBg, '#f3ebd9');
  const lSidebar = normalizeHex(lp.sidebarBg, '#f3ebd9');
  const lSecAlt = normalizeHex(lp.secondaryAltBg, '#ebe0c8');
  const lBorder = normalizeHex(lp.borderColor, '#dfd2b7');
  const lBorderHover = normalizeHex(lp.borderHoverColor, '#cbb996');
  const lText = normalizeHex(lp.textNormal, '#2a2317');
  const lMuted = normalizeHex(lp.textMuted, '#6c604b');
  const lFaint = normalizeHex(lp.textFaint, '#968870');
  const lAccent = normalizeHex(lp.accentColor, '#b88214');
  const lHsl = hexToHsl(lAccent);
  const lRgb = hexToRgb(lAccent);
  const lOnAccent = normalizeHex(lp.textOnAccent, '#fffdf8');

  return `/* Auto-generated by theme-color-presets plugin — Active Preset: ${preset.id} (${preset.name || preset.id}) */
body.theme-dark,
body.theme-dark.minimal-default-dark,
body.theme-dark.css-settings-manager {
  --accent-h: ${hsl.h};
  --accent-s: ${hsl.s}%;
  --accent-l: ${hsl.l}%;
  --color-accent: ${accent};
  --color-accent-1: ${accentBright};
  --color-accent-2: ${accentDeep};
  --interactive-accent: ${accent};
  --interactive-accent-hover: ${accentBright};
  --text-accent: ${accent};
  --text-accent-hover: ${accentBright};
  --text-on-accent: ${textOnAccent};

  --bg1: ${primaryBg};
  --bg2: ${sidebarBg};
  --bg3: rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.09);
  --ui1: ${borderColor};
  --ui2: ${borderHoverColor};
  --ui3: ${mixHex(borderHoverColor, accent, 0.2)};
  --tx1: ${textNormal};
  --tx2: ${textMuted};
  --tx3: ${textFaint};
  --ax1: ${accent};
  --ax2: ${accentBright};
  --ax3: ${accent};
  --sp1: ${textOnAccent};

  --background-primary: ${primaryBg};
  --background-primary-alt: ${altBg};
  --background-secondary: ${sidebarBg};
  --background-secondary-alt: ${secondaryAltBg};
  --titlebar-background: ${titlebarBg};
  --titlebar-background-focused: ${titlebarBg};
  --ribbon-background: ${ribbonBg};
  --tab-container-background: ${tabContainerBg};
  --background-modifier-border: ${borderColor};
  --background-modifier-border-hover: ${borderHoverColor};
  --background-modifier-hover: rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.09);

  --text-normal: ${textNormal};
  --text-muted: ${textMuted};
  --text-faint: ${textFaint};

  --h1-color: ${headingsDark[0]};
  --h2-color: ${headingsDark[1]};
  --h3-color: ${headingsDark[2]};
  --h4-color: ${headingsDark[3]};
  --h5-color: ${headingsDark[4]};
  --h6-color: ${headingsDark[5]};
}

body.theme-dark .oz-folder-pane {
  background-color: ${sidebarBg};
  border-right-color: ${borderColor};
}

body.theme-dark .oz-file-list-pane {
  background-color: ${ftaListBg};
}

body.theme-dark .vsh-root {
  --vsh-bg: ${vshBgDark};
  --vsh-surface: ${primaryBg};
  --vsh-surface-2: ${altBg};
  --vsh-surface-hover: ${vshHoverDark};
  --vsh-border: rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.16);
  --vsh-border-strong: rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.34);
  --vsh-text: ${textNormal};
  --vsh-muted: ${textMuted};
  --vsh-subtle: ${textFaint};
  --vsh-accent: ${accent};
  --vsh-accent-bright: ${headingsDark[0]};
  --vsh-accent-soft: rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.13);
}

body.theme-dark .home-bento {
  --hb-bg: ${vshBgDark};
  --hb-card: ${primaryBg};
  --hb-card-hover: ${altBg};
  --hb-border: rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.16);
  --hb-border-strong: rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, 0.34);
  --hb-accent: ${accent};
  --hb-text: ${textNormal};
  --hb-muted: ${textMuted};
}

body.theme-light,
body.theme-light.minimal-default-light,
body.theme-light.css-settings-manager {
  --accent-h: ${lHsl.h};
  --accent-s: ${lHsl.s}%;
  --accent-l: ${lHsl.l}%;
  --color-accent: ${lAccent};
  --interactive-accent: ${lAccent};
  --interactive-accent-hover: ${mixHex(lAccent, '#000000', 0.1)};
  --text-accent: ${lAccent};
  --text-accent-hover: ${mixHex(lAccent, '#000000', 0.16)};
  --text-on-accent: ${lOnAccent};

  --bg1: ${lPrimary};
  --bg2: ${lSidebar};
  --bg3: rgba(${lRgb.r}, ${lRgb.g}, ${lRgb.b}, 0.10);
  --ui1: ${lBorder};
  --ui2: ${lBorderHover};
  --ui3: ${mixHex(lBorderHover, '#000000', 0.14)};
  --tx1: ${lText};
  --tx2: ${lMuted};
  --tx3: ${lFaint};
  --ax1: ${lAccent};
  --ax2: ${mixHex(lAccent, '#000000', 0.12)};
  --ax3: ${lAccent};
  --sp1: ${lOnAccent};

  --background-primary: ${lPrimary};
  --background-primary-alt: ${lAlt};
  --background-secondary: ${lSidebar};
  --background-secondary-alt: ${lSecAlt};
  --titlebar-background: ${lSecAlt};
  --titlebar-background-focused: ${lSecAlt};
  --ribbon-background: ${lSidebar};
  --tab-container-background: ${lSecAlt};
  --background-modifier-border: ${lBorder};
  --background-modifier-border-hover: ${lBorderHover};
  --background-modifier-hover: rgba(${lRgb.r}, ${lRgb.g}, ${lRgb.b}, 0.09);

  --text-normal: ${lText};
  --text-muted: ${lMuted};
  --text-faint: ${lFaint};

  --h1-color: ${headingsLight[0]};
  --h2-color: ${headingsLight[1]};
  --h3-color: ${headingsLight[2]};
  --h4-color: ${headingsLight[3]};
  --h5-color: ${headingsLight[4]};
  --h6-color: ${headingsLight[5]};
}

body.theme-light .oz-folder-pane {
  background-color: ${lSidebar};
  border-right-color: ${lBorder};
}

body.theme-light .oz-file-list-pane {
  background-color: ${mixHex(lPrimary, lSidebar, 0.45)};
}

body.theme-light .vsh-root {
  --vsh-bg: ${lAlt};
  --vsh-surface: ${lPrimary};
  --vsh-surface-2: ${lSidebar};
  --vsh-surface-hover: ${lSecAlt};
  --vsh-border: rgba(${lRgb.r}, ${lRgb.g}, ${lRgb.b}, 0.18);
  --vsh-border-strong: rgba(${lRgb.r}, ${lRgb.g}, ${lRgb.b}, 0.34);
  --vsh-text: ${lText};
  --vsh-muted: ${lMuted};
  --vsh-subtle: ${lFaint};
  --vsh-accent: ${lAccent};
  --vsh-accent-bright: ${lAccent};
  --vsh-accent-soft: rgba(${lRgb.r}, ${lRgb.g}, ${lRgb.b}, 0.12);
}

body.theme-light .home-bento {
  --hb-bg: ${lAlt};
  --hb-card: ${lPrimary};
  --hb-card-hover: ${lSidebar};
  --hb-border: rgba(${lRgb.r}, ${lRgb.g}, ${lRgb.b}, 0.18);
  --hb-border-strong: rgba(${lRgb.r}, ${lRgb.g}, ${lRgb.b}, 0.34);
  --hb-accent: ${lAccent};
  --hb-text: ${lText};
  --hb-muted: ${lMuted};
}
`;
}

class PresetStore {
  constructor(vaultRoot) {
    this.vaultRoot = vaultRoot;
  }

  get accentPresetsDir() {
    return path.join(this.vaultRoot, ACCENT_PRESETS_REL);
  }

  get bundlePresetsDir() {
    return path.join(this.vaultRoot, BUNDLE_PRESETS_REL);
  }

  get folderProfilePresetsDir() {
    return path.join(this.vaultRoot, FOLDER_PROFILE_PRESETS_REL);
  }

  get snippetsDir() {
    return path.join(this.vaultRoot, '.obsidian/snippets');
  }

  get styleSettingsPath() {
    return path.join(this.vaultRoot, STYLE_SETTINGS_DATA_REL);
  }

  discoverExternalPresets(existingPresets = [], deletedIds = []) {
    const deletedSet = new Set([...(deletedIds || []), ...LEGACY_DUPLICATE_PRESET_IDS]);
    const byId = new Map();
    for (const p of existingPresets) {
      if (p && p.id && !deletedSet.has(p.id)) {
        byId.set(p.id, clonePreset(p));
      }
    }
    for (const builtin of BUILT_IN_PRESETS) {
      if (!byId.has(builtin.id) && !deletedSet.has(builtin.id)) {
        byId.set(builtin.id, clonePreset(builtin));
      }
    }

    if (fs.existsSync(this.accentPresetsDir)) {
      const files = fs
        .readdirSync(this.accentPresetsDir)
        .filter((f) => f.toLowerCase().endsWith('.json'))
        .sort();
      for (const fileName of files) {
        try {
          const full = path.join(this.accentPresetsDir, fileName);
          const raw = JSON.parse(fs.readFileSync(full, 'utf8'));
          const id = raw.name || path.basename(fileName, '.json');
          if (!id || deletedSet.has(id) || byId.has(id)) continue;
          const pal = raw.palette || {};
          const accent = normalizeHex(pal.accentColor || raw.color, '#97b2be');
          const friendlyTitle = raw.display_name || raw.color_name || id;
          byId.set(id, {
            id,
            name: friendlyTitle,
            colorName: raw.color_name || friendlyTitle,
            accentColor: accent,
            primaryBg: normalizeHex(pal.primaryBg, '#1e1e1e'),
            sidebarBg: normalizeHex(pal.sidebarBg, '#18191c'),
            altBg: normalizeHex(pal.altBg, '#25272b'),
            borderColor: normalizeHex(pal.borderColor, '#2c2f36'),
            headingColor: normalizeHex(pal.headingColor, accent),
            toneEnabled: Boolean(raw.tone_enabled),
            bannerSnippet: raw.banner_snippet || null,
            created: raw.created || new Date().toISOString(),
            builtIn: false,
          });
        } catch (_err) {
          // Ignore malformed external JSON files
        }
      }
    }
    return Array.from(byId.values());
  }

  writePresetDiskFiles(preset) {
    const created = preset.created || new Date().toISOString();
    const accentJson = {
      name: preset.id,
      color: normalizeHex(preset.accentColor, '#e5be5c'),
      color_name: preset.colorName || preset.name || preset.id,
      created,
      display_name: preset.name || preset.id,
      tone_enabled: Boolean(preset.toneEnabled),
      banner_snippet: preset.bannerSnippet || null,
      palette: {
        accentColor: normalizeHex(preset.accentColor, '#e5be5c'),
        primaryBg: normalizeHex(preset.primaryBg, '#1d1a15'),
        sidebarBg: normalizeHex(preset.sidebarBg, '#171410'),
        altBg: normalizeHex(preset.altBg, '#25211a'),
        borderColor: normalizeHex(preset.borderColor, '#352e22'),
        headingColor: normalizeHex(preset.headingColor, '#ebd078'),
      },
    };
    writeUtf8Lf(
      path.join(this.accentPresetsDir, `${preset.id}.json`),
      JSON.stringify(accentJson, null, 2) + '\n'
    );

    let styleData = {};
    if (fs.existsSync(this.styleSettingsPath)) {
      try {
        styleData = JSON.parse(fs.readFileSync(this.styleSettingsPath, 'utf8'));
      } catch (_err) {
        styleData = {};
      }
    }
    const headingsDark = deriveHeadingsDark(preset);
    const headingsLight = deriveHeadingsLight(preset);
    const dataJsonColor = {};
    const dataJsonBackground = {};
    for (const [k, v] of Object.entries(styleData)) {
      if (k.startsWith('anuppuccin-custom-background@@')) {
        dataJsonBackground[k] = v;
      } else if (
        k.startsWith('anuppuccin-theme-settings') ||
        k.startsWith('anp-custom-rainbow-colors') ||
        k.startsWith('file-banner-color-settings') ||
        k.startsWith('minimal-style@@') ||
        k.startsWith('floating-toc-styles@@')
      ) {
        dataJsonColor[k] = v;
      }
    }
    for (let i = 0; i < 6; i++) {
      dataJsonColor[`minimal-style@@h${i + 1}-color@@dark`] = headingsDark[i];
      dataJsonColor[`minimal-style@@h${i + 1}-color@@light`] = headingsLight[i];
    }

    const bundleJson = {
      name: preset.id,
      kind: 'theme-bundle',
      color: normalizeHex(preset.accentColor, '#e5be5c'),
      color_name: preset.colorName || preset.name || preset.id,
      created,
      display_name: preset.name || preset.id,
      appearance_accent: normalizeHex(preset.accentColor, '#e5be5c'),
      tone_enabled: Boolean(preset.toneEnabled),
      banner_snippet: preset.bannerSnippet || null,
      palette: accentJson.palette,
      data_json_color: dataJsonColor,
      data_json_background: dataJsonBackground,
    };
    writeUtf8Lf(
      path.join(this.bundlePresetsDir, `${preset.id}.json`),
      JSON.stringify(bundleJson, null, 2) + '\n'
    );
  }

  writeToneSnippetCss(preset) {
    const css = generateTonePresetCss(preset);
    const outPath = path.join(this.snippetsDir, `${TONE_SNIPPET_NAME}.css`);
    writeUtf8Lf(outPath, css);
    return { css, outPath };
  }

  hasBannerSnippet(bannerSnippet) {
    if (!bannerSnippet) return false;
    const inSnippets = path.join(this.snippetsDir, `${bannerSnippet}.css`);
    const inArchive = path.join(this.folderProfilePresetsDir, `${bannerSnippet}.css`);
    return fs.existsSync(inSnippets) || fs.existsSync(inArchive);
  }

  ensureBannerSnippetInObsidian(bannerSnippet) {
    if (!bannerSnippet) return false;
    const dst = path.join(this.snippetsDir, `${bannerSnippet}.css`);
    if (fs.existsSync(dst)) return true;
    const src = path.join(this.folderProfilePresetsDir, `${bannerSnippet}.css`);
    if (fs.existsSync(src)) {
      const content = fs.readFileSync(src, 'utf8');
      writeUtf8Lf(dst, content);
      return true;
    }
    return false;
  }

  pruneInactiveBannerSnippets(activeBannerSnippet) {
    if (!activeBannerSnippet || !fs.existsSync(this.snippetsDir)) return [];
    fs.mkdirSync(this.folderProfilePresetsDir, { recursive: true });
    const keepFile = `${activeBannerSnippet}.css`;
    const archived = [];
    for (const fname of fs.readdirSync(this.snippetsDir)) {
      if (fname.startsWith('banner.file.') && fname.endsWith('.css') && fname !== keepFile) {
        const src = path.join(this.snippetsDir, fname);
        const dst = path.join(this.folderProfilePresetsDir, fname);
        try {
          fs.renameSync(src, dst);
          archived.push(fname.replace(/\.css$/, ''));
        } catch (_err) {
          try {
            const content = fs.readFileSync(src, 'utf8');
            writeUtf8Lf(dst, content);
            fs.unlinkSync(src);
            archived.push(fname.replace(/\.css$/, ''));
          } catch (_err2) {}
        }
      }
    }
    return archived;
  }

  updateStyleSettingsHeadings(preset) {
    if (!fs.existsSync(this.styleSettingsPath)) return null;
    try {
      const data = JSON.parse(fs.readFileSync(this.styleSettingsPath, 'utf8'));
      const headingsDark = deriveHeadingsDark(preset);
      const headingsLight = deriveHeadingsLight(preset);
      for (let i = 0; i < 6; i++) {
        data[`minimal-style@@h${i + 1}-color@@dark`] = headingsDark[i];
        data[`minimal-style@@h${i + 1}-color@@light`] = headingsLight[i];
      }
      if (preset.minimalTx2Dark) {
        data['minimal-style@@tx2@@dark'] = preset.minimalTx2Dark;
      } else if (preset.toneEnabled) {
        data['minimal-style@@tx2@@dark'] = normalizeHex(preset.textMuted, '#b6ab95');
      }
      writeUtf8Lf(this.styleSettingsPath, JSON.stringify(data, null, 2) + '\n');
      return data;
    } catch (_err) {
      return null;
    }
  }
}

class ThemeColorPresetsSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
  }

  display() {
    const { containerEl } = this;
    if (!containerEl) return;
    containerEl.empty();
    this.plugin.mountPresetsCard(containerEl, { standalone: true });
  }
}

class ThemeColorPresetsPlugin extends Plugin {
  constructor(app, manifest) {
    super(app, manifest);
    this.settings = null;
    this.draft = null;
    this.store = null;
    this._bridgeServer = null;
    this._origOpenTabById = null;
    this._origOpenTab = null;
    this._patchedAppearanceTab = null;
    this._origAppearanceDisplay = null;
    this._mountedCards = new Set();
  }

  getVaultBasePath() {
    const adapter = this.app && this.app.vault && this.app.vault.adapter;
    if (adapter && typeof adapter.getBasePath === 'function') {
      return adapter.getBasePath();
    }
    if (adapter && typeof adapter.basePath === 'string') {
      return adapter.basePath;
    }
    return process.cwd();
  }

  async onload() {
    this.store = new PresetStore(this.getVaultBasePath());
    await this.loadSettings();

    this.addSettingTab(new ThemeColorPresetsSettingTab(this.app, this));

    this.addCommand({
      id: 'apply-warm-amber',
      name: 'Apply Warm Amber Preset',
      callback: () => this.applyPreset('warm-amber', { includeBanner: true }),
    });

    this.addCommand({
      id: 'apply-slate-cool-blue',
      name: 'Restore Slate Cool Blue Preset',
      callback: () => this.applyPreset('slate-cool-blue', { includeBanner: true }),
    });

    this.addCommand({
      id: 'open-appearance-color-presets',
      name: '설정 → 모양 탭의 테마 색상 프리셋 열기',
      callback: () => this.openAppearancePresetsPanel(),
    });

    this.patchAppearanceSettingsTab();
    if (this.settings.enableLocalBridge === true) this.startBridgeServer();

    const runInitialSync = async () => {
      this.patchAppearanceSettingsTab();
      if (this.settings.autoSyncOnLoad !== false) {
        const targetId = this.settings.activePresetId || 'warm-amber';
        await this.applyPreset(targetId, { includeBanner: true, silent: true });
      }
    };

    if (this.app && this.app.workspace && typeof this.app.workspace.onLayoutReady === 'function') {
      this.app.workspace.onLayoutReady(() => {
        runInitialSync();
      });
    } else {
      await runInitialSync();
    }
  }

  onunload() {
    this.stopBridgeServer();
    this.unpatchAppearanceSettingsTab();
    for (const card of this._mountedCards) {
      if (card && card.parentNode) {
        card.parentNode.removeChild(card);
      }
    }
    this._mountedCards.clear();
    if (typeof document !== 'undefined') {
      const liveEl = document.getElementById(LIVE_STYLE_ID);
      if (liveEl && liveEl.parentNode) {
        liveEl.parentNode.removeChild(liveEl);
      }
    }
  }

  async loadSettings() {
    const raw = (await this.loadData()) || {};
    const deletedPresetIds = Array.isArray(raw.deletedPresetIds) ? raw.deletedPresetIds : [];
    const presets = this.store.discoverExternalPresets(
      Array.isArray(raw.presets) ? raw.presets : [],
      deletedPresetIds
    );
    const activePresetId = raw.activePresetId || 'warm-amber';
    this.settings = {
      activePresetId,
      autoSyncOnLoad: raw.autoSyncOnLoad !== false,
      enableLocalBridge: raw.enableLocalBridge === true,
      includeBannerOnSave: raw.includeBannerOnSave !== false,
      panelExpanded: false,
      pickersExpanded: false,
      deletedPresetIds,
      presets,
    };
    const active = this.getPresetById(activePresetId) || presets[0] || clonePreset(BUILT_IN_PRESETS[1]);
    this.syncDraftFromPreset(active);
    await this.saveSettings();
  }

  async setPanelState(opts = {}) {
    let changed = false;
    if (typeof opts.expanded === 'boolean' && this.settings.panelExpanded !== opts.expanded) {
      this.settings.panelExpanded = opts.expanded;
      changed = true;
    }
    if (
      typeof opts.pickersExpanded === 'boolean' &&
      this.settings.pickersExpanded !== opts.pickersExpanded
    ) {
      this.settings.pickersExpanded = opts.pickersExpanded;
      changed = true;
    }
    if (changed) {
      await this.saveSettings();
    }
    this.refreshMountedCards();
    return {
      panelExpanded: this.settings.panelExpanded,
      pickersExpanded: this.settings.pickersExpanded,
    };
  }

  async togglePanelExpanded() {
    return this.setPanelState({ expanded: !this.settings.panelExpanded });
  }

  async togglePickersExpanded() {
    return this.setPanelState({ pickersExpanded: !this.settings.pickersExpanded });
  }

  async saveSettings() {
    await this.saveData(this.settings);
  }

  syncDraftFromPreset(preset) {
    if (!preset) return;
    this.draft = {
      accentColor: normalizeHex(preset.accentColor, '#e5be5c'),
      primaryBg: normalizeHex(preset.primaryBg, '#1d1a15'),
      sidebarBg: normalizeHex(preset.sidebarBg, '#171410'),
      altBg: normalizeHex(preset.altBg, '#25211a'),
      borderColor: normalizeHex(preset.borderColor, '#352e22'),
      headingColor: normalizeHex(preset.headingColor, '#ebd078'),
      toneEnabled: Boolean(preset.toneEnabled),
    };
  }

  getPresetById(id) {
    if (!this.settings || !Array.isArray(this.settings.presets)) return null;
    return this.settings.presets.find((p) => p.id === id) || null;
  }

  getActiveBannerSnippet() {
    const enabled = this.getEnabledSnippets();
    const found = enabled.find((s) => typeof s === 'string' && s.startsWith('banner.file.'));
    if (found) return found;
    const active = this.getPresetById(this.settings && this.settings.activePresetId);
    return (active && active.bannerSnippet) || '';
  }

  getEnabledSnippets() {
    const customCss = this.app && this.app.customCss;
    if (!customCss) return [];
    if (customCss.enabledSnippets instanceof Set) {
      return Array.from(customCss.enabledSnippets);
    }
    if (Array.isArray(customCss.enabledSnippets)) {
      return customCss.enabledSnippets.slice();
    }
    return [];
  }

  getVaultAccentColor() {
    if (this.app && this.app.vault && typeof this.app.vault.getConfig === 'function') {
      return this.app.vault.getConfig('accentColor') || '';
    }
    if (this.app && this.app.vault && this.app.vault.config) {
      return this.app.vault.config.accentColor || '';
    }
    return '';
  }

  updateLiveStyleTag(css, enabled) {
    if (typeof document === 'undefined' || !document.head) return;
    let styleEl = document.getElementById(LIVE_STYLE_ID);
    if (!enabled) {
      if (styleEl) styleEl.textContent = '';
      return;
    }
    if (!styleEl) {
      styleEl = document.createElement('style');
      styleEl.id = LIVE_STYLE_ID;
      document.head.appendChild(styleEl);
    }
    styleEl.textContent = css;
  }

  async applyLiveDraftPreview() {
    const tempPreset = {
      id: 'live-draft',
      name: 'Live Draft',
      ...this.draft,
    };
    if (this.app && this.app.vault && typeof this.app.vault.setConfig === 'function') {
      this.app.vault.setConfig('accentColor', tempPreset.accentColor);
    }
    if (this.app && this.app.customCss && typeof this.app.customCss.setAccentColor === 'function') {
      try {
        this.app.customCss.setAccentColor(tempPreset.accentColor);
      } catch (_err) {}
    }
    const { css } = this.store.writeToneSnippetCss(tempPreset);
    this.updateLiveStyleTag(css, Boolean(tempPreset.toneEnabled));
    if (this.app && this.app.customCss) {
      if (typeof this.app.customCss.readSnippets === 'function') {
        await this.app.customCss.readSnippets();
      }
      if (typeof this.app.customCss.setCssEnabledStatus === 'function') {
        this.app.customCss.setCssEnabledStatus(TONE_SNIPPET_NAME, Boolean(tempPreset.toneEnabled));
      }
    }
    this.syncStyleSettingsPlugin(tempPreset);
  }

  syncStyleSettingsPlugin(preset) {
    const updatedData = this.store.updateStyleSettingsHeadings(preset);
    const pluginsMap = this.app && this.app.plugins && this.app.plugins.plugins;
    const ss = pluginsMap && pluginsMap['obsidian-style-settings'];
    if (ss && updatedData) {
      try {
        const headingsDark = deriveHeadingsDark(preset);
        const headingsLight = deriveHeadingsLight(preset);
        if (ss.settingsManager && ss.settingsManager.settings) {
          for (let i = 0; i < 6; i++) {
            ss.settingsManager.settings[`minimal-style@@h${i + 1}-color@@dark`] = headingsDark[i];
            ss.settingsManager.settings[`minimal-style@@h${i + 1}-color@@light`] = headingsLight[i];
          }
          if (preset.minimalTx2Dark) {
            ss.settingsManager.settings['minimal-style@@tx2@@dark'] = preset.minimalTx2Dark;
          } else if (preset.toneEnabled) {
            ss.settingsManager.settings['minimal-style@@tx2@@dark'] = normalizeHex(
              preset.textMuted,
              '#b6ab95'
            );
          }
          if (typeof ss.settingsManager.initClasses === 'function') {
            ss.settingsManager.initClasses();
          }
          if (typeof ss.settingsManager.setSettings === 'function') {
            ss.settingsManager.setSettings(ss.settingsManager.settings);
          }
        }
      } catch (_err) {}
    }
    if (this.app && this.app.workspace && typeof this.app.workspace.trigger === 'function') {
      this.app.workspace.trigger('css-change');
    }
  }

  async applyPreset(presetOrId, opts = {}) {
    const includeBanner = Boolean(opts.includeBanner);
    const silent = Boolean(opts.silent);
    const preset =
      typeof presetOrId === 'string' ? this.getPresetById(presetOrId) : presetOrId;
    if (!preset) {
      throw new Error(`Preset not found: ${String(presetOrId)}`);
    }

    const accent = normalizeHex(preset.accentColor, '#e5be5c');
    if (this.app && this.app.vault && typeof this.app.vault.setConfig === 'function') {
      this.app.vault.setConfig('accentColor', accent);
    }
    if (this.app && this.app.customCss && typeof this.app.customCss.setAccentColor === 'function') {
      try {
        this.app.customCss.setAccentColor(accent);
      } catch (_err) {}
    }

    const { css } = this.store.writeToneSnippetCss(preset);
    this.updateLiveStyleTag(css, Boolean(preset.toneEnabled));

    let bannerChanged = false;
    if (includeBanner && preset.bannerSnippet) {
      bannerChanged = this.store.ensureBannerSnippetInObsidian(preset.bannerSnippet);
      if (bannerChanged) {
        this.store.pruneInactiveBannerSnippets(preset.bannerSnippet);
      }
    }

    const customCss = this.app && this.app.customCss;
    if (customCss) {
      if (typeof customCss.readSnippets === 'function') {
        await customCss.readSnippets();
      }
      if (typeof customCss.setCssEnabledStatus === 'function') {
        if (Array.isArray(customCss.snippets) && customCss.snippets.length > 0) {
          const onDiskSet = new Set(customCss.snippets);
          let pruned = false;
          for (const snip of this.getEnabledSnippets()) {
            if (typeof snip === 'string' && !onDiskSet.has(snip)) {
              customCss.setCssEnabledStatus(snip, false);
              pruned = true;
            }
          }
          if (pruned && this.app && this.app.vault && typeof this.app.vault.setConfig === 'function') {
            this.app.vault.setConfig('enabledCssSnippets', this.getEnabledSnippets());
          }
        }
        customCss.setCssEnabledStatus(TONE_SNIPPET_NAME, Boolean(preset.toneEnabled));
        if (includeBanner && preset.bannerSnippet && bannerChanged) {
          const allKnown = new Set([
            ...this.getEnabledSnippets(),
            ...(Array.isArray(customCss.snippets) ? customCss.snippets : []),
          ]);
          for (const snip of allKnown) {
            if (typeof snip === 'string' && snip.startsWith('banner.file.') && snip !== preset.bannerSnippet) {
              customCss.setCssEnabledStatus(snip, false);
            }
          }
          customCss.setCssEnabledStatus(preset.bannerSnippet, false);
          customCss.setCssEnabledStatus(preset.bannerSnippet, true);
        }
      }
      if (typeof customCss.loadSnippets === 'function') {
        try {
          customCss.loadSnippets();
        } catch (_err) {}
      } else if (typeof customCss.requestLoadSnippets === 'function') {
        try {
          customCss.requestLoadSnippets();
        } catch (_err) {}
      }
    }

    this.syncStyleSettingsPlugin(preset);
    this.settings.activePresetId = preset.id;
    this.syncDraftFromPreset(preset);
    await this.saveSettings();
    this.refreshMountedCards();

    if (!silent) {
      const modeDesc = includeBanner && preset.bannerSnippet ? '색상 + 폴더 배너' : '색상';
      new Notice(`프리셋 적용 완료: ${preset.name} (${modeDesc})`);
    }
    return preset;
  }

  async saveNewPreset(rawName, opts = {}) {
    const trimmed = String(rawName || '').trim();
    if (!trimmed) {
      new Notice('프리셋 이름을 입력해 주세요.');
      return null;
    }
    const baseSlug = slugifyPresetName(trimmed);
    let slug = baseSlug;
    let seq = 2;
    while (this.getPresetById(slug)) {
      slug = `${baseSlug}-${seq++}`;
    }

    const includeBanner =
      opts.includeBanner !== undefined
        ? Boolean(opts.includeBanner)
        : Boolean(this.settings.includeBannerOnSave);
    const activeBanner = includeBanner ? this.getActiveBannerSnippet() : null;

    const newPreset = {
      id: slug,
      name: trimmed,
      colorName: trimmed,
      accentColor: normalizeHex(this.draft.accentColor, '#e5be5c'),
      primaryBg: normalizeHex(this.draft.primaryBg, '#1d1a15'),
      sidebarBg: normalizeHex(this.draft.sidebarBg, '#171410'),
      altBg: normalizeHex(this.draft.altBg, '#25211a'),
      borderColor: normalizeHex(this.draft.borderColor, '#352e22'),
      headingColor: normalizeHex(this.draft.headingColor, '#ebd078'),
      toneEnabled: Boolean(this.draft.toneEnabled),
      bannerSnippet: activeBanner,
      created: new Date().toISOString(),
      builtIn: false,
    };

    this.settings.deletedPresetIds = (this.settings.deletedPresetIds || []).filter(
      (x) => x !== slug
    );
    this.settings.presets.push(newPreset);
    this.settings.activePresetId = newPreset.id;
    this.store.writePresetDiskFiles(newPreset);
    await this.applyPreset(newPreset, { includeBanner, silent: true });
    new Notice(`새 프리셋 저장 완료: ${newPreset.name}`);
    return newPreset;
  }

  async overwritePreset(id) {
    const preset = this.getPresetById(id);
    if (!preset) return null;
    preset.accentColor = normalizeHex(this.draft.accentColor, preset.accentColor);
    preset.primaryBg = normalizeHex(this.draft.primaryBg, preset.primaryBg);
    preset.sidebarBg = normalizeHex(this.draft.sidebarBg, preset.sidebarBg);
    preset.altBg = normalizeHex(this.draft.altBg, preset.altBg);
    preset.borderColor = normalizeHex(this.draft.borderColor, preset.borderColor);
    preset.headingColor = normalizeHex(this.draft.headingColor, preset.headingColor);
    preset.toneEnabled = Boolean(this.draft.toneEnabled);
    // Clear hardcoded overrides so updated picker values drive the generated palette
    delete preset.headingsDark;
    delete preset.headingsLight;
    delete preset.secondaryAltBg;
    delete preset.titlebarBg;
    delete preset.ribbonBg;
    delete preset.tabContainerBg;
    delete preset.borderHoverColor;

    this.store.writePresetDiskFiles(preset);
    await this.applyPreset(preset, { includeBanner: false, silent: true });
    new Notice(`프리셋 덮어쓰기 완료: ${preset.name}`);
    return preset;
  }

  async deletePreset(id) {
    const idx = this.settings.presets.findIndex((p) => p.id === id);
    if (idx === -1) return false;
    const [removed] = this.settings.presets.splice(idx, 1);
    if (!this.settings.deletedPresetIds.includes(id)) {
      this.settings.deletedPresetIds.push(id);
    }
    if (this.settings.activePresetId === id && this.settings.presets.length > 0) {
      this.settings.activePresetId = this.settings.presets[0].id;
    }
    await this.saveSettings();
    this.refreshMountedCards();
    new Notice(`프리셋 목록에서 제거됨 (디스크 백업 보존): ${removed.name}`);
    return true;
  }

  formatPresetBadge(preset) {
    const isActive = this.settings && this.settings.activePresetId === preset.id;
    let bannerText = preset.bannerLabel || null;
    if (!bannerText && preset.bannerSnippet) {
      bannerText = `${preset.bannerSnippet} 연동`;
    }
    if (isActive) {
      return bannerText ? `현재 적용 중 · ${bannerText}` : '현재 적용 중';
    }
    return bannerText ? `보관됨 · ${bannerText}` : '색상 프리셋';
  }

  findAccentSettingItem(containerEl) {
    if (!containerEl || typeof containerEl.querySelectorAll !== 'function') return null;
    const items = Array.from(containerEl.querySelectorAll('.setting-item'));
    for (const item of items) {
      const nameEl = item.querySelector('.setting-item-name');
      const txt = nameEl && nameEl.textContent ? nameEl.textContent.trim() : '';
      if (/강조\s*색상|강조색|Accent\s*color/i.test(txt)) {
        return item;
      }
    }
    for (const item of items) {
      if (item.querySelector('input[type="color"]')) {
        return item;
      }
    }
    return null;
  }

  patchAppearanceSettingsTab() {
    const setting = this.app && this.app.setting;
    if (!setting) return;

    const wrapAppearanceTabInstance = (tab) => {
      if (!tab || tab.id !== 'appearance' || tab.__tcpWrapped) return;
      this._patchedAppearanceTab = tab;
      this._origAppearanceDisplay = tab.display;
      const plugin = this;
      tab.display = function (...args) {
        const res = plugin._origAppearanceDisplay.apply(this, args);
        plugin.mountPresetsCard(this.containerEl, { standalone: false });
        return res;
      };
      tab.__tcpWrapped = true;
      if (tab.containerEl && tab.containerEl.childElementCount > 0) {
        this.mountPresetsCard(tab.containerEl, { standalone: false });
      }
    };

    if (Array.isArray(setting.settingTabs)) {
      const appTab = setting.settingTabs.find((t) => t && t.id === 'appearance');
      if (appTab) wrapAppearanceTabInstance(appTab);
    }

    if (typeof setting.openTabById === 'function' && !this._origOpenTabById) {
      this._origOpenTabById = setting.openTabById;
      const plugin = this;
      setting.openTabById = function (id, ...rest) {
        if (Array.isArray(this.settingTabs)) {
          const appTab = this.settingTabs.find((t) => t && t.id === 'appearance');
          if (appTab) wrapAppearanceTabInstance(appTab);
        }
        const out = plugin._origOpenTabById.call(this, id, ...rest);
        if (id === 'appearance' && this.activeTab && this.activeTab.containerEl) {
          plugin.mountPresetsCard(this.activeTab.containerEl, { standalone: false });
        }
        return out;
      };
    }

    if (typeof setting.openTab === 'function' && !this._origOpenTab) {
      this._origOpenTab = setting.openTab;
      const plugin = this;
      setting.openTab = function (tab, ...rest) {
        if (tab && tab.id === 'appearance') {
          wrapAppearanceTabInstance(tab);
        }
        const out = plugin._origOpenTab.call(this, tab, ...rest);
        if (tab && tab.id === 'appearance' && tab.containerEl) {
          plugin.mountPresetsCard(tab.containerEl, { standalone: false });
        }
        return out;
      };
    }
  }

  unpatchAppearanceSettingsTab() {
    const setting = this.app && this.app.setting;
    if (setting) {
      if (this._origOpenTabById) {
        setting.openTabById = this._origOpenTabById;
        this._origOpenTabById = null;
      }
      if (this._origOpenTab) {
        setting.openTab = this._origOpenTab;
        this._origOpenTab = null;
      }
    }
    if (this._patchedAppearanceTab && this._origAppearanceDisplay) {
      this._patchedAppearanceTab.display = this._origAppearanceDisplay;
      delete this._patchedAppearanceTab.__tcpWrapped;
      this._patchedAppearanceTab = null;
      this._origAppearanceDisplay = null;
    }
  }

  refreshMountedCards() {
    for (const card of Array.from(this._mountedCards)) {
      if (!card || !card.isConnected) {
        this._mountedCards.delete(card);
        continue;
      }
      this.renderCardContents(card);
    }
  }

  mountPresetsCard(containerEl, opts = {}) {
    if (!containerEl || typeof document === 'undefined') return null;
    const existing = containerEl.querySelector('.tcp-presets-card');
    if (existing) {
      this._mountedCards.add(existing);
      this.renderCardContents(existing);
      return existing;
    }

    const card = document.createElement('div');
    card.className = 'tcp-presets-card';
    card.dataset.tcpStandalone = opts.standalone ? '1' : '0';

    if (!opts.standalone) {
      const accentItem = this.findAccentSettingItem(containerEl);
      if (accentItem && accentItem.parentNode) {
        accentItem.insertAdjacentElement('afterend', card);
      } else {
        containerEl.appendChild(card);
      }
    } else {
      containerEl.appendChild(card);
    }

    this._mountedCards.add(card);
    this.renderCardContents(card);
    return card;
  }

  renderCardContents(card) {
    while (card.firstChild) card.removeChild(card.firstChild);

    const isExpanded = Boolean(this.settings.panelExpanded);
    const isPickersExpanded = Boolean(this.settings.pickersExpanded);
    card.className = `tcp-presets-card${isExpanded ? ' is-expanded' : ''}`;
    card.dataset.expanded = isExpanded ? '1' : '0';

    const activePreset = this.getPresetById(this.settings.activePresetId);

    // 1. Compact Native-Style Header Row (Always visible, 1 clean row when collapsed)
    const headerRow = document.createElement('div');
    headerRow.className = 'tcp-header-row';

    const headerLeft = document.createElement('div');
    headerLeft.className = 'tcp-header-left';
    headerLeft.addEventListener('click', () => {
      this.togglePanelExpanded();
    });

    const titleLine = document.createElement('div');
    titleLine.className = 'tcp-title-line';
    const chevron = document.createElement('span');
    chevron.className = 'tcp-chevron';
    chevron.textContent = isExpanded ? '▾' : '▸';

    const title = document.createElement('span');
    title.className = 'tcp-card-title';
    title.textContent = '테마 & 배경 색상 프리셋';

    titleLine.appendChild(chevron);
    titleLine.appendChild(title);

    const subtitle = document.createElement('div');
    subtitle.className = 'tcp-card-subtitle';
    subtitle.textContent = '색상·배경·배너 프리셋 빠른 전환 및 관리';

    headerLeft.appendChild(titleLine);
    headerLeft.appendChild(subtitle);

    const headerControls = document.createElement('div');
    headerControls.className = 'tcp-header-controls';

    const miniDots = document.createElement('div');
    miniDots.className = 'tcp-mini-dots';
    const dotColors = [
      normalizeHex((activePreset && activePreset.accentColor) || this.draft.accentColor, '#e5be5c'),
      normalizeHex((activePreset && activePreset.primaryBg) || this.draft.primaryBg, '#1d1a15'),
      normalizeHex((activePreset && activePreset.sidebarBg) || this.draft.sidebarBg, '#171410'),
    ];
    for (const dc of dotColors) {
      const dot = document.createElement('span');
      dot.className = 'tcp-mini-dot';
      dot.style.backgroundColor = dc;
      dot.title = dc;
      miniDots.appendChild(dot);
    }

    const quickSelect = document.createElement('select');
    quickSelect.className = 'dropdown tcp-quick-select';
    for (const preset of this.settings.presets) {
      const opt = document.createElement('option');
      opt.value = preset.id;
      opt.textContent = preset.name;
      if (preset.id === this.settings.activePresetId) {
        opt.selected = true;
      }
      quickSelect.appendChild(opt);
    }
    quickSelect.addEventListener('change', (ev) => {
      const targetId = ev.target && ev.target.value ? ev.target.value : quickSelect.value;
      const targetPreset = this.getPresetById(targetId);
      if (targetPreset) {
        this.applyPreset(targetPreset.id, {
          includeBanner: Boolean(targetPreset.bannerSnippet && this.store.hasBannerSnippet(targetPreset.bannerSnippet)),
        });
      }
    });

    const collapseBtn = document.createElement('button');
    collapseBtn.type = 'button';
    collapseBtn.className = 'tcp-btn tcp-collapse-btn';
    collapseBtn.textContent = isExpanded ? '접기 ▾' : '관리 ▸';
    collapseBtn.addEventListener('click', (ev) => {
      if (ev && typeof ev.stopPropagation === 'function') ev.stopPropagation();
      this.togglePanelExpanded();
    });

    headerControls.appendChild(miniDots);
    headerControls.appendChild(quickSelect);
    headerControls.appendChild(collapseBtn);

    headerRow.appendChild(headerLeft);
    headerRow.appendChild(headerControls);
    card.appendChild(headerRow);

    // Stop here when collapsed so Appearance settings stays 100% uncluttered!
    if (!isExpanded) {
      return;
    }

    // 2. Expanded Body
    const body = document.createElement('div');
    body.className = 'tcp-collapsible-body';

    // a) Quick Save Bar (1 compact single line)
    const saveRow = document.createElement('div');
    saveRow.className = 'tcp-save-row';

    const nameInput = document.createElement('input');
    nameInput.type = 'text';
    nameInput.className = 'tcp-name-input';
    nameInput.placeholder = '프리셋 이름 입력...';

    const bannerToggleLabel = document.createElement('label');
    bannerToggleLabel.className = 'tcp-inline-check';
    const bannerToggleInput = document.createElement('input');
    bannerToggleInput.type = 'checkbox';
    bannerToggleInput.checked = Boolean(this.settings.includeBannerOnSave);
    bannerToggleInput.addEventListener('change', () => {
      this.settings.includeBannerOnSave = Boolean(bannerToggleInput.checked);
      this.saveSettings();
    });
    const bannerToggleSpan = document.createElement('span');
    bannerToggleSpan.textContent = '배너 포함';
    bannerToggleLabel.appendChild(bannerToggleInput);
    bannerToggleLabel.appendChild(bannerToggleSpan);

    const saveBtn = document.createElement('button');
    saveBtn.type = 'button';
    saveBtn.className = 'tcp-btn tcp-btn-primary';
    saveBtn.textContent = '+ 프리셋 저장';
    saveBtn.addEventListener('click', async () => {
      const created = await this.saveNewPreset(nameInput.value, {
        includeBanner: bannerToggleInput.checked,
      });
      if (created) {
        nameInput.value = '';
      }
    });

    nameInput.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') {
        if (typeof ev.preventDefault === 'function') ev.preventDefault();
        saveBtn.click();
      }
    });

    saveRow.appendChild(nameInput);
    saveRow.appendChild(bannerToggleLabel);
    saveRow.appendChild(saveBtn);
    body.appendChild(saveRow);

    // b) Saved Presets Compact List
    const listWrap = document.createElement('div');
    listWrap.className = 'tcp-preset-list';

    for (const preset of this.settings.presets) {
      const isActive = this.settings.activePresetId === preset.id;
      const row = document.createElement('div');
      row.className = `tcp-preset-row${isActive ? ' is-active' : ''}`;
      row.dataset.presetId = preset.id;

      const left = document.createElement('div');
      left.className = 'tcp-preset-left';

      const swatches = document.createElement('div');
      swatches.className = 'tcp-swatches';
      const swatchHexes = [
        normalizeHex(preset.accentColor, '#e5be5c'),
        normalizeHex(preset.primaryBg, '#1e1e1e'),
        normalizeHex(preset.sidebarBg, '#18191c'),
        normalizeHex(preset.headingColor, '#6dbbb7'),
      ];
      for (const hx of swatchHexes) {
        const sw = document.createElement('span');
        sw.className = 'tcp-swatch';
        sw.style.backgroundColor = hx;
        sw.title = hx;
        swatches.appendChild(sw);
      }

      const pTitleLine = document.createElement('div');
      pTitleLine.className = 'tcp-preset-title-line';
      const pName = document.createElement('span');
      pName.className = 'tcp-preset-name';
      pName.textContent = preset.name;
      const badge = document.createElement('span');
      badge.className = `tcp-badge${isActive ? ' is-active' : ''}`;
      badge.textContent = this.formatPresetBadge(preset);
      pTitleLine.appendChild(pName);
      pTitleLine.appendChild(badge);

      left.appendChild(swatches);
      left.appendChild(pTitleLine);

      const actions = document.createElement('div');
      actions.className = 'tcp-preset-actions';

      const applyColorBtn = document.createElement('button');
      applyColorBtn.type = 'button';
      applyColorBtn.className = 'tcp-btn';
      applyColorBtn.textContent = '색상';
      applyColorBtn.addEventListener('click', () => {
        this.applyPreset(preset.id, { includeBanner: false });
      });
      actions.appendChild(applyColorBtn);

      if (preset.bannerSnippet && this.store.hasBannerSnippet(preset.bannerSnippet)) {
        const applyBothBtn = document.createElement('button');
        applyBothBtn.type = 'button';
        applyBothBtn.className = 'tcp-btn tcp-btn-accent-soft';
        applyBothBtn.textContent = '색상+배너';
        applyBothBtn.addEventListener('click', () => {
          this.applyPreset(preset.id, { includeBanner: true });
        });
        actions.appendChild(applyBothBtn);
      }

      const overwriteBtn = document.createElement('button');
      overwriteBtn.type = 'button';
      overwriteBtn.className = 'tcp-btn';
      overwriteBtn.textContent = '덮어쓰기';
      overwriteBtn.addEventListener('click', () => {
        this.overwritePreset(preset.id);
      });
      actions.appendChild(overwriteBtn);

      const deleteBtn = document.createElement('button');
      deleteBtn.type = 'button';
      deleteBtn.className = 'tcp-btn tcp-btn-danger';
      deleteBtn.textContent = '삭제';
      deleteBtn.addEventListener('click', () => {
        this.deletePreset(preset.id);
      });
      actions.appendChild(deleteBtn);

      row.appendChild(left);
      row.appendChild(actions);
      listWrap.appendChild(row);
    }
    body.appendChild(listWrap);

    // c) Secondary Collapsible Sub-Drawer (6 Color Pickers + Background Tone Toggle, default collapsed!)
    const subdrawer = document.createElement('div');
    subdrawer.className = 'tcp-subdrawer';

    const subToggle = document.createElement('div');
    subToggle.className = 'tcp-subdrawer-toggle';
    const subTitle = document.createElement('span');
    subTitle.textContent = `${isPickersExpanded ? '▾' : '▸'} 세부 색상 직접 편집 · 6종 컬러 피커 & 배경 색조 토글`;
    const subMeta = document.createElement('span');
    subMeta.className = 'tcp-subdrawer-meta';
    subMeta.textContent = `${this.draft.accentColor} · 톤 ${this.draft.toneEnabled ? 'ON' : 'OFF'}`;
    subToggle.appendChild(subTitle);
    subToggle.appendChild(subMeta);
    subToggle.addEventListener('click', () => {
      this.togglePickersExpanded();
    });
    subdrawer.appendChild(subToggle);

    if (isPickersExpanded) {
      const subBody = document.createElement('div');
      subBody.className = 'tcp-subdrawer-body';

      const pickersGrid = document.createElement('div');
      pickersGrid.className = 'tcp-pickers-grid';

      const pickerDefs = [
        { key: 'accentColor', label: '강조색 (Accent)' },
        { key: 'primaryBg', label: '메인 배경 (Primary)' },
        { key: 'sidebarBg', label: '사이드바 (Sidebar)' },
        { key: 'altBg', label: '보조 배경 (Alt)' },
        { key: 'borderColor', label: '테두리 (Border)' },
        { key: 'headingColor', label: '헤딩 (Heading)' },
      ];

      let toneCheckboxRef = null;
      for (const def of pickerDefs) {
        const item = document.createElement('div');
        item.className = 'tcp-picker-item';

        const meta = document.createElement('div');
        meta.className = 'tcp-picker-meta';
        const nameSpan = document.createElement('span');
        nameSpan.className = 'tcp-picker-name';
        nameSpan.textContent = def.label;
        const hexSpan = document.createElement('span');
        hexSpan.className = 'tcp-picker-hex';
        hexSpan.textContent = this.draft[def.key];
        meta.appendChild(nameSpan);
        meta.appendChild(hexSpan);

        const input = document.createElement('input');
        input.type = 'color';
        input.className = 'tcp-color-input';
        input.value = normalizeHex(this.draft[def.key], '#e5be5c');
        input.addEventListener('input', (ev) => {
          const val = normalizeHex(ev.target.value, this.draft[def.key]);
          this.draft[def.key] = val;
          hexSpan.textContent = val;
          if (def.key !== 'accentColor' && !this.draft.toneEnabled) {
            this.draft.toneEnabled = true;
            if (toneCheckboxRef) toneCheckboxRef.checked = true;
          }
          subMeta.textContent = `${this.draft.accentColor} · 톤 ${this.draft.toneEnabled ? 'ON' : 'OFF'}`;
          this.applyLiveDraftPreview();
        });

        item.appendChild(meta);
        item.appendChild(input);
        pickersGrid.appendChild(item);
      }
      subBody.appendChild(pickersGrid);

      const toneBar = document.createElement('div');
      toneBar.className = 'tcp-tone-toggle-bar';
      const toneLabelText = document.createElement('span');
      toneLabelText.textContent = '배경 색조 톤 적용 (Warm/Custom Tone · 끄면 Minimal 순정 다크)';

      const toneCheckLabel = document.createElement('label');
      toneCheckLabel.className = 'tcp-inline-check';
      const toneCheckbox = document.createElement('input');
      toneCheckbox.type = 'checkbox';
      toneCheckbox.checked = Boolean(this.draft.toneEnabled);
      toneCheckboxRef = toneCheckbox;
      toneCheckbox.addEventListener('change', () => {
        this.draft.toneEnabled = Boolean(toneCheckbox.checked);
        subMeta.textContent = `${this.draft.accentColor} · 톤 ${this.draft.toneEnabled ? 'ON' : 'OFF'}`;
        this.applyLiveDraftPreview();
      });
      const toneStateSpan = document.createElement('span');
      toneStateSpan.textContent = '활성화';
      toneCheckLabel.appendChild(toneCheckbox);
      toneCheckLabel.appendChild(toneStateSpan);

      toneBar.appendChild(toneLabelText);
      toneBar.appendChild(toneCheckLabel);
      subBody.appendChild(toneBar);

      subdrawer.appendChild(subBody);
    }

    body.appendChild(subdrawer);
    card.appendChild(body);
  }

  async openAppearancePresetsPanel(opts = {}) {
    const setting = this.app && this.app.setting;
    if (!setting) return { ok: false, error: 'app.setting unavailable' };
    if (typeof opts.expanded === 'boolean' || typeof opts.pickersExpanded === 'boolean') {
      await this.setPanelState({
        expanded: opts.expanded,
        pickersExpanded: opts.pickersExpanded,
      });
    }
    this.patchAppearanceSettingsTab();
    if (typeof setting.open === 'function') {
      setting.open();
    }
    if (typeof setting.openTabById === 'function') {
      setting.openTabById('appearance');
    }
    await new Promise((resolve) => setTimeout(resolve, 60));

    let card = null;
    if (typeof document !== 'undefined') {
      const modalContent = document.querySelector('.modal-container .mod-settings .vertical-tab-content');
      if (modalContent) {
        card =
          modalContent.querySelector('.tcp-presets-card') ||
          this.mountPresetsCard(modalContent, { standalone: false });
        if (card) {
          this.renderCardContents(card);
          const topOffset = Math.max(0, card.offsetTop - 28);
          modalContent.scrollTop = topOffset;
        }
      }
    }
    return {
      ok: true,
      settingsOpen: Boolean(
        typeof document !== 'undefined' && document.querySelector('.modal-container .mod-settings')
      ),
      cardMounted: Boolean(card),
      panelExpanded: Boolean(this.settings.panelExpanded),
      pickersExpanded: Boolean(this.settings.pickersExpanded),
    };
  }

  closeSettingsPanel() {
    const setting = this.app && this.app.setting;
    if (setting && typeof setting.close === 'function') {
      setting.close();
    }
    return { ok: true, closed: true };
  }

  sampleComputedStyles() {
    if (typeof window === 'undefined' || typeof document === 'undefined' || !document.body) {
      return null;
    }
    try {
      const cs = window.getComputedStyle(document.body);
      const bannerEl = document.querySelector('div[data-path="-ㅤㅤ"]');
      const bannerCs = bannerEl ? window.getComputedStyle(bannerEl) : null;
      const bannerRect =
        bannerEl && typeof bannerEl.getBoundingClientRect === 'function'
          ? bannerEl.getBoundingClientRect()
          : null;
      const paneEl = document.querySelector('.oz-folder-pane');
      const wrapEl = document.querySelector('.oz-folders-tree-wrapper');
      return {
        backgroundPrimary: cs.getPropertyValue('--background-primary').trim(),
        backgroundSecondary: cs.getPropertyValue('--background-secondary').trim(),
        textNormal: cs.getPropertyValue('--text-normal').trim(),
        h1Color: cs.getPropertyValue('--h1-color').trim(),
        h3Color: cs.getPropertyValue('--h3-color').trim(),
        accentH: cs.getPropertyValue('--accent-h').trim(),
        bannerFound: Boolean(bannerEl),
        bannerBgImageLen: bannerCs ? (bannerCs.backgroundImage || '').length : 0,
        bannerBgColor: bannerCs ? bannerCs.backgroundColor : null,
        bannerBorderRadius: bannerCs ? bannerCs.borderRadius : null,
        bannerRect: bannerRect
          ? {
              x: Math.round(bannerRect.x * 100) / 100,
              y: Math.round(bannerRect.y * 100) / 100,
              width: Math.round(bannerRect.width * 100) / 100,
              height: Math.round(bannerRect.height * 100) / 100,
            }
          : null,
        folderScrollMetrics: {
          paneOffsetW: paneEl ? paneEl.offsetWidth : null,
          paneClientW: paneEl ? paneEl.clientWidth : null,
          paneScrollH: paneEl ? paneEl.scrollHeight : null,
          paneClientH: paneEl ? paneEl.clientHeight : null,
          wrapOffsetW: wrapEl ? wrapEl.offsetWidth : null,
          wrapClientW: wrapEl ? wrapEl.clientWidth : null,
          wrapScrollH: wrapEl ? wrapEl.scrollHeight : null,
          wrapClientH: wrapEl ? wrapEl.clientHeight : null,
        },
      };
    } catch (_err) {
      return null;
    }
  }

  buildBridgeStatus() {
    const active = this.getPresetById(this.settings && this.settings.activePresetId);
    return {
      ok: true,
      pluginId: 'theme-color-presets',
      activePresetId: this.settings ? this.settings.activePresetId : null,
      activePresetName: active ? active.name : null,
      accentColor: this.getVaultAccentColor(),
      toneEnabled: active ? Boolean(active.toneEnabled) : false,
      panelExpanded: Boolean(this.settings && this.settings.panelExpanded),
      pickersExpanded: Boolean(this.settings && this.settings.pickersExpanded),
      enabledSnippets: this.getEnabledSnippets(),
      presetsCount: this.settings && Array.isArray(this.settings.presets) ? this.settings.presets.length : 0,
      presets:
        this.settings && Array.isArray(this.settings.presets)
          ? this.settings.presets.map((p) => ({
              id: p.id,
              name: p.name,
              accentColor: p.accentColor,
              primaryBg: p.primaryBg,
              sidebarBg: p.sidebarBg,
              headingColor: p.headingColor,
              toneEnabled: Boolean(p.toneEnabled),
              bannerSnippet: p.bannerSnippet || null,
            }))
          : [],
      settingsOpen: Boolean(
        typeof document !== 'undefined' && document.querySelector('.modal-container .mod-settings')
      ),
      cardMounted: Boolean(
        typeof document !== 'undefined' && document.querySelector('.tcp-presets-card')
      ),
      computedStyles: this.sampleComputedStyles(),
    };
  }

  startBridgeServer() {
    if (typeof window !== 'undefined' && window.__tcpBridgeServer) {
      try {
        window.__tcpBridgeServer.close();
      } catch (_err) {}
      window.__tcpBridgeServer = null;
    }

    const server = http.createServer((req, res) => {
      const sendJson = (code, payload) => {
        const bodyStr = JSON.stringify(payload);
        res.writeHead(code, {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': 'no-store',
        });
        res.end(bodyStr);
      };

      if (req.method === 'GET') {
        return sendJson(200, this.buildBridgeStatus());
      }

      if (req.method !== 'POST') {
        return sendJson(405, { ok: false, error: 'Method Not Allowed' });
      }

      let rawBody = '';
      req.on('data', (chunk) => {
        rawBody += chunk.toString('utf8');
      });
      req.on('end', async () => {
        try {
          const body = rawBody ? JSON.parse(rawBody) : {};
          const action = body.action || 'status';
          if (action === 'status') {
            return sendJson(200, this.buildBridgeStatus());
          }
          if (action === 'apply-preset') {
            const targetId = body.id || 'warm-amber';
            const includeBanner = body.includeBanner !== false;
            await this.applyPreset(targetId, { includeBanner, silent: Boolean(body.silent) });
            return sendJson(200, {
              ok: true,
              applied: targetId,
              includeBanner,
              status: this.buildBridgeStatus(),
            });
          }
          if (action === 'set-panel-state') {
            const panelState = await this.setPanelState({
              expanded: body.expanded,
              pickersExpanded: body.pickersExpanded,
            });
            return sendJson(200, { ok: true, ...panelState, status: this.buildBridgeStatus() });
          }
          if (action === 'open-appearance-presets') {
            const result = await this.openAppearancePresetsPanel({
              expanded: body.expanded,
              pickersExpanded: body.pickersExpanded,
            });
            return sendJson(200, { ...result, status: this.buildBridgeStatus() });
          }
          if (action === 'close-settings') {
            const result = this.closeSettingsPanel();
            return sendJson(200, { ...result, status: this.buildBridgeStatus() });
          }
          if (action === 'reload-snippet') {
            const snippetId = String(body.id || 'style.hide-file-explorer');
            const customCss = this.app && this.app.customCss;
            const cssMethods = customCss
              ? Object.getOwnPropertyNames(Object.getPrototypeOf(customCss))
              : [];
            if (customCss) {
              if (typeof customCss.readCssFolders === 'function') {
                await customCss.readCssFolders();
              } else if (typeof customCss.readSnippets === 'function') {
                await customCss.readSnippets();
              }
              if (typeof customCss.setCssEnabledStatus === 'function') {
                customCss.setCssEnabledStatus(snippetId, false);
                customCss.setCssEnabledStatus(snippetId, true);
              }
              if (typeof customCss.loadSnippets === 'function') {
                customCss.loadSnippets();
              } else if (typeof customCss.requestLoadSnippets === 'function') {
                customCss.requestLoadSnippets();
              }
            }
            return sendJson(200, {
              ok: true,
              reloaded: snippetId,
              cssMethods,
              status: this.buildBridgeStatus(),
            });
          }
          if (action === 'toggle-folder-collapse') {
            const folderPath = String(body.folderPath || '900.maintenance');
            let toggled = false;
            if (typeof document !== 'undefined') {
              const folderEl = document.querySelector(`div.oz-folder-element[data-path="${folderPath}"]`);
              const toggleSvg = folderEl ? folderEl.querySelector('.oz-folder-toggle') : null;
              if (toggleSvg) {
                toggleSvg.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
                toggled = true;
              }
            }
            return sendJson(200, { ok: true, toggled, folderPath, status: this.buildBridgeStatus() });
          }
          return sendJson(400, { ok: false, error: `Unknown action: ${action}` });
        } catch (err) {
          return sendJson(500, { ok: false, error: String((err && err.message) || err) });
        }
      });
    });

    server.on('error', (_err) => {
      // Fail gracefully without interrupting Obsidian startup if port is busy
    });

    server.listen(BRIDGE_PORT, BRIDGE_HOST, () => {
      if (typeof server.unref === 'function') {
        // Keep server active inside Electron while allowing clean Node exit in tests
      }
    });

    this._bridgeServer = server;
    if (typeof window !== 'undefined') {
      window.__tcpBridgeServer = server;
    }
  }

  stopBridgeServer() {
    if (this._bridgeServer) {
      try {
        this._bridgeServer.close();
      } catch (_err) {}
      this._bridgeServer = null;
    }
    if (typeof window !== 'undefined' && window.__tcpBridgeServer) {
      try {
        window.__tcpBridgeServer.close();
      } catch (_err) {}
      window.__tcpBridgeServer = null;
    }
  }
}

ThemeColorPresetsPlugin.helpers = {
  TONE_SNIPPET_NAME,
  LIVE_STYLE_ID,
  BRIDGE_HOST,
  BRIDGE_PORT,
  BUILT_IN_PRESETS,
  PresetStore,
  normalizeHex,
  hexToRgb,
  rgbToHex,
  mixHex,
  hexToHsl,
  idealTextOnAccent,
  deriveHeadingsDark,
  deriveHeadingsLight,
  slugifyPresetName,
  generateTonePresetCss,
  writeUtf8Lf,
};

module.exports = ThemeColorPresetsPlugin;
