"use strict";

const fs = require("fs");
const path = require("path");

let obsidian;
try {
  obsidian = require("obsidian");
} catch (_) {
  obsidian = {
    Plugin: class Plugin {
      constructor(app, manifest) {
        this.app = app;
        this.manifest = manifest;
      }
      addCommand() {}
      registerEvent() {}
      registerInterval(id) {
        return id;
      }
    },
    Notice: class Notice {
      constructor(msg) {
        this.message = msg;
      }
    },
  };
}

const { Plugin, Notice } = obsidian;

/**
 * Tier-C upstream plugins that carry small surgical vault patches.
 * Kept on official Community Registry IDs so they receive upstream updates,
 * while this sentinel verifies after every boot whether an update wiped
 * any local patch marker.
 */
const TIER_C_PATCH_SPECS = [
  {
    id: "vscode-editor",
    file: "main.js",
    markers: ["initial-load-save-guard", "windowsHide", "openPath"],
    note: "Initial-load empty-save guard + hidden child process + openPath",
  },
  {
    id: "various-complements",
    file: "main.js",
    markers: ["_vcBgFmTimer", "inProgressTaskCount"],
    note: "Debounce background metadataCache dictionary rebuilds during indexing",
  },
  {
    id: "rpg-manager",
    file: "main.js",
    markers: ["_isRpgCandidateFile", 'file.path.toLowerCase().startsWith("900.maintenance/")'],
    note: "Skip non-RPG / 900.maintenance files during link resolution",
  },
];

/**
 * Promoted Tier-B independent forks (R-PLUGIN-FORK-01) and the retired
 * official upstream IDs that must NEVER coexist with them.
 */
const PROMOTED_TIER_B_PAIRS = [
  { promoted: "vault-file-tree", retired: "file-tree-alternative" },
  { promoted: "vault-chronology", retired: "chronology" },
  { promoted: "vault-freedraw-pdf", retired: "freedraw-pdf" },
];

const COMPOSITOR_SNIPPET_NAME = "plugin.perf-compositor-guard";
const PATCH_CACHE_FILENAME = ".patch-cache.json";
const SENTINEL_REPORT_REL =
  "900.maintenance/910.codey/919.logs/,.json.plugin-patch-sentinel.json";

function safeReadJson(filePath) {
  try {
    if (!fs.existsSync(filePath)) return null;
    const raw = fs.readFileSync(filePath, "utf8").replace(/^\uFEFF/, "");
    return JSON.parse(raw);
  } catch (_) {
    return null;
  }
}

function safeWriteJsonAtomic(filePath, payload) {
  let tmpPath = null;
  try {
    const dir = path.dirname(filePath);
    if (!fs.existsSync(dir)) return false;
    tmpPath = `${filePath}.tmp.${process.pid}`;
    fs.writeFileSync(tmpPath, JSON.stringify(payload, null, 2) + "\n", "utf8");
    fs.renameSync(tmpPath, filePath);
    return true;
  } catch (_) {
    if (tmpPath) {
      try {
        if (fs.existsSync(tmpPath)) fs.unlinkSync(tmpPath);
      } catch (_u) {}
    }
    return false;
  }
}

/**
 * Pure filesystem audit for Tier-C patch survival, Tier-B fork collision,
 * and external CSS compositor snippet guard.
 * Uses lightweight (mtimeMs, size) stat cache in .patch-cache.json so normal
 * startups skip reading ~53 MB of upstream plugin bundles (0 MB read on hit)
 * while still immediately re-verifying whenever any plugin updates.
 */
function auditUpstreamPatches(vaultRoot, options = {}) {
  const specs = options.specs || TIER_C_PATCH_SPECS;
  const pairs = options.pairs || PROMOTED_TIER_B_PAIRS;
  const pluginsDir = path.join(vaultRoot, ".obsidian", "plugins");
  const useCache = options.useCache !== false && !options.force;
  const cachePath =
    options.cachePath || path.join(pluginsDir, "vault-upstream-patches", PATCH_CACHE_FILENAME);
  const rawCache = safeReadJson(cachePath);
  const cacheEntries =
    rawCache && rawCache.schemaVersion === 1 && rawCache.entries && typeof rawCache.entries === "object"
      ? Object.assign({}, rawCache.entries)
      : {};
  let cacheDirty = false;
  let cacheHits = 0;
  let cacheMisses = 0;
  let bytesRead = 0;

  const enabledList = safeReadJson(path.join(vaultRoot, ".obsidian", "community-plugins.json")) || [];
  const enabledSet = new Set(Array.isArray(enabledList) ? enabledList : []);
  const appearance = safeReadJson(path.join(vaultRoot, ".obsidian", "appearance.json")) || {};
  const enabledSnippets = Array.isArray(appearance.enabledCssSnippets)
    ? appearance.enabledCssSnippets
    : [];

  const checked = [];
  const drifted = [];
  const collisions = [];
  const missingEnabled = [];

  // 1. Check Tier-C patched upstream plugins
  for (const spec of specs) {
    const pluginDir = path.join(pluginsDir, spec.id);
    const manifestPath = path.join(pluginDir, "manifest.json");
    const targetPath = path.join(pluginDir, spec.file);
    if (!enabledSet.has(spec.id) && !fs.existsSync(pluginDir)) {
      continue;
    }
    const manifest = safeReadJson(manifestPath) || {};
    const version = String(manifest.version || "unknown");
    let stat = null;
    try {
      stat = fs.statSync(targetPath);
    } catch (_) {
      stat = null;
    }
    if (!stat || !stat.isFile()) {
      const item = {
        id: spec.id,
        version,
        file: spec.file,
        missingMarkers: [...spec.markers],
        repatcher: spec.repatcher || null,
        note: spec.note || "",
        reason: "target-file-missing",
      };
      checked.push({ id: spec.id, version, ok: false, cached: false });
      drifted.push(item);
      continue;
    }

    const cacheKey = `${spec.id}:${spec.file}`;
    const markersKey = spec.markers.join("\0");
    const cached = cacheEntries[cacheKey];
    let missingMarkers;
    let fromCache = false;

    if (
      useCache &&
      cached &&
      cached.mtimeMs === stat.mtimeMs &&
      cached.size === stat.size &&
      cached.markersKey === markersKey &&
      Array.isArray(cached.missingMarkers)
    ) {
      missingMarkers = cached.missingMarkers.slice();
      fromCache = true;
      cacheHits += 1;
    } else {
      let content = null;
      try {
        content = fs.readFileSync(targetPath, "utf8");
      } catch (_) {
        content = null;
      }
      if (content === null) {
        checked.push({ id: spec.id, version, ok: false, cached: false });
        drifted.push({
          id: spec.id,
          version,
          file: spec.file,
          missingMarkers: [...spec.markers],
          repatcher: spec.repatcher || null,
          note: spec.note || "",
          reason: "target-file-read-error",
        });
        continue;
      }
      bytesRead += stat.size;
      cacheMisses += 1;
      missingMarkers = spec.markers.filter((m) => !content.includes(m));
      cacheEntries[cacheKey] = {
        mtimeMs: stat.mtimeMs,
        size: stat.size,
        version,
        markersKey,
        ok: missingMarkers.length === 0,
        missingMarkers,
      };
      cacheDirty = true;
    }

    const ok = missingMarkers.length === 0;
    checked.push({ id: spec.id, version, ok, cached: fromCache });
    if (!ok) {
      drifted.push({
        id: spec.id,
        version,
        file: spec.file,
        missingMarkers,
        repatcher: spec.repatcher || null,
        note: spec.note || "",
        reason: "upstream-update-overwrote-markers",
      });
    }
  }

  if (cacheDirty && options.writeCache !== false) {
    safeWriteJsonAtomic(cachePath, {
      schemaVersion: 1,
      updatedAt: new Date().toISOString(),
      entries: cacheEntries,
    });
  }

  // 2. Check Tier-B promoted forks vs retired official IDs
  for (const pair of pairs) {
    const promotedExists = fs.existsSync(path.join(pluginsDir, pair.promoted, "manifest.json"));
    const retiredDirExists = fs.existsSync(path.join(pluginsDir, pair.retired, "manifest.json"));
    const retiredEnabled = enabledSet.has(pair.retired);
    if (promotedExists && (retiredDirExists || retiredEnabled)) {
      collisions.push({
        promoted: pair.promoted,
        retired: pair.retired,
        retiredDirExists,
        retiredEnabled,
      });
    }
  }

  // 3. Check ghost entries in community-plugins.json
  for (const pid of enabledSet) {
    if (!fs.existsSync(path.join(pluginsDir, pid, "manifest.json"))) {
      missingEnabled.push(pid);
    }
  }

  // 4. Check external CSS compositor guard snippet
  const snippetPath = path.join(
    vaultRoot,
    ".obsidian",
    "snippets",
    `${COMPOSITOR_SNIPPET_NAME}.css`
  );
  const compositorGuardOk =
    fs.existsSync(snippetPath) && enabledSnippets.includes(COMPOSITOR_SNIPPET_NAME);

  const ok =
    drifted.length === 0 &&
    collisions.length === 0 &&
    missingEnabled.length === 0 &&
    compositorGuardOk;

  return {
    timestamp: new Date().toISOString(),
    ok,
    checkedCount: checked.length,
    checked,
    drifted,
    collisions,
    missingEnabled,
    compositorGuardOk,
    cacheStats: {
      hits: cacheHits,
      misses: cacheMisses,
      bytesRead,
    },
  };
}

function writeSentinelReport(vaultRoot, report) {
  let tmpPath = null;
  try {
    const outPath = path.join(vaultRoot, ...SENTINEL_REPORT_REL.split("/"));
    fs.mkdirSync(path.dirname(outPath), { recursive: true });
    tmpPath = `${outPath}.tmp.${process.pid}`;
    fs.writeFileSync(tmpPath, JSON.stringify(report, null, 2) + "\n", "utf8");
    fs.renameSync(tmpPath, outPath);
    return outPath;
  } catch (_) {
    if (tmpPath) {
      try {
        if (fs.existsSync(tmpPath)) fs.unlinkSync(tmpPath);
      } catch (_u) {}
    }
    return null;
  }
}

function detachRedundantRightSidebarTimeline(workspace) {
  if (!workspace || typeof workspace.getLeavesOfType !== "function") {
    return { detachedTimeline: 0 };
  }
  const rightSplit = workspace.rightSplit;
  if (!rightSplit) return { detachedTimeline: 0 };

  const chronoLeaves = workspace.getLeavesOfType("chronology-calendar-view") || [];
  const hasRightChrono = chronoLeaves.some(
    (leaf) => leaf && typeof leaf.getRoot === "function" && leaf.getRoot() === rightSplit
  );
  if (!hasRightChrono) {
    // Only detach redundant tasks_timeline_view when unified Chronology is active in right sidebar
    return { detachedTimeline: 0 };
  }

  const timelineLeaves = [
    ...(workspace.getLeavesOfType("tasks_timeline_view") || []),
    ...(workspace.getLeavesOfType("tasks-timeline-view") || []),
  ];
  let detachedTimeline = 0;
  for (const leaf of timelineLeaves) {
    try {
      if (leaf && typeof leaf.getRoot === "function" && leaf.getRoot() === rightSplit) {
        if (typeof leaf.detach === "function") {
          leaf.detach();
          detachedTimeline += 1;
        }
      }
    } catch (_) {}
  }
  if (detachedTimeline > 0 && typeof workspace.requestSaveLayout === "function") {
    try {
      workspace.requestSaveLayout();
    } catch (_) {}
  }
  return { detachedTimeline };
}

class VaultUpstreamPatchesPlugin extends Plugin {
  async onload() {
    this._unloaded = false;
    this._lateTimers = [];

    this.addCommand({
      id: "audit-upstream-patches",
      name: "Audit upstream plugin patches & fork collisions",
      callback: () => this.runAudit({ verboseNotice: true }),
    });

    if (this.app && this.app.workspace && typeof this.app.workspace.onLayoutReady === "function") {
      this.app.workspace.onLayoutReady(() => {
        if (this._unloaded) return;
        // Right-sidebar timeline consolidation belongs solely to Schedule Axis (vault-chronology).
        const t2 = setTimeout(() => {
          if (this._unloaded) return;
          this.runAudit({ verboseNotice: false });
        }, 2500);
        this._lateTimers.push(t2);
      });
    }
  }

  onunload() {
    this._unloaded = true;
    if (Array.isArray(this._lateTimers)) {
      for (const t of this._lateTimers) {
        clearTimeout(t);
      }
      this._lateTimers = [];
    }
  }

  getVaultBasePath() {
    const adapter = this.app && this.app.vault && this.app.vault.adapter;
    if (adapter && typeof adapter.getBasePath === "function") {
      return adapter.getBasePath();
    }
    return null;
  }

  runAudit({ verboseNotice = false } = {}) {
    const basePath = this.getVaultBasePath();
    if (!basePath) return null;
    const report = auditUpstreamPatches(basePath, { force: Boolean(verboseNotice) });
    writeSentinelReport(basePath, report);

    if (!report.ok) {
      const parts = [];
      if (report.drifted.length > 0) {
        parts.push(
          `패치 유실 ${report.drifted.length}건(${report.drifted.map((d) => d.id).join(", ")})`
        );
      }
      if (report.collisions.length > 0) {
        parts.push(
          `공식/포크 중복 ${report.collisions.length}건(${report.collisions
            .map((c) => `${c.retired}<->${c.promoted}`)
            .join(", ")})`
        );
      }
      if (report.missingEnabled.length > 0) {
        parts.push(`누락 플러그인(${report.missingEnabled.join(", ")})`);
      }
      if (!report.compositorGuardOk) {
        parts.push(`CSS 가드(${COMPOSITOR_SNIPPET_NAME}) 비활성`);
      }
      new Notice(`[Vault Sentinel] 주의: ${parts.join(" · ")}`, 10000);
    } else if (verboseNotice) {
      new Notice(
        `[Vault Sentinel] 정상: Tier-C ${report.checkedCount}종 패치 보존 · 포크 충돌 0건 · CSS 가드 활성`,
        5000
      );
    }
    return report;
  }
}

module.exports = VaultUpstreamPatchesPlugin;
module.exports.default = VaultUpstreamPatchesPlugin;
module.exports._internals = {
  TIER_C_PATCH_SPECS,
  PROMOTED_TIER_B_PAIRS,
  COMPOSITOR_SNIPPET_NAME,
  SENTINEL_REPORT_REL,
  auditUpstreamPatches,
  writeSentinelReport,
  detachRedundantRightSidebarTimeline,
};
