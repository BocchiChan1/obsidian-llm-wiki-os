const { Modal, Notice, Plugin, PluginSettingTab, Setting } = require("obsidian");

const DEFAULT_SETTINGS = {
  speeds: [0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 3.5, 4, 4.5, 5],
  currentSpeed: 1,
  step: 0.25,
  minSpeed: 0.25,
  maxSpeed: 5,
  rememberSpeed: true,
  showFloatingControl: true,
  preservePitch: true,
  rememberPosition: true,
  resumeOffsetSeconds: 0,
  resumeMinSeconds: 3,
  nearEndResetSeconds: 15,
  positionSaveIntervalMs: 1500,
  positions: {}
};

function clamp(value, min, max) {
  return Math.min(max, Math.max(min, value));
}

function normalizeRate(value, min, max) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 1;
  return Math.round(clamp(parsed, min, max) * 100) / 100;
}

function formatRate(value) {
  return `${Number(value.toFixed(2)).toString()}x`;
}

function parseSpeeds(value, min, max) {
  const parts = String(value)
    .split(",")
    .map((part) => normalizeRate(part.trim(), min, max))
    .filter((rate) => Number.isFinite(rate));
  return Array.from(new Set(parts)).sort((a, b) => a - b);
}

module.exports = class MediaSpeedControllerPlugin extends Plugin {
  async onload() {
    const savedSettings = (await this.loadData()) || {};
    this.settings = Object.assign({}, DEFAULT_SETTINGS, savedSettings);
    this.settings.positions = Object.assign({}, savedSettings.positions || {});
    this.normalizeSettings();
    this.activeMedia = null;
    this.isApplyingRate = false;
    this.pendingPositionSave = false;
    this._mediaCount = 0;
    this._rafPending = false;

    this.createFloatingControl();
    this.createStatusBar();
    this.addSettingTab(new MediaSpeedSettingTab(this.app, this));
    this.addCommands();

    this.registerDomEvent(document, "play", (event) => this.handleMediaEvent(event), true);
    this.registerDomEvent(document, "focusin", (event) => this.handleMediaEvent(event), true);
    this.registerDomEvent(document, "loadedmetadata", (event) => this.handleMediaEvent(event), true);
    this.registerDomEvent(document, "ratechange", (event) => this.handleRateChange(event), true);
    this.registerDomEvent(window, "resize", () => this.scheduleFloatingUpdate());
    this.registerDomEvent(window, "scroll", () => this.scheduleFloatingUpdate(), true);

    this.registerEvent(this.app.workspace.on("layout-change", () => this.scheduleScan()));
    this.registerEvent(this.app.workspace.on("active-leaf-change", () => this.scheduleScan()));

    // Filtered observer: ONLY trigger media scan when <audio>/<video> nodes are actually added or removed
    const hasMediaNode = (nodes) => {
      if (!nodes || !nodes.length) return false;
      for (let i = 0; i < nodes.length; i++) {
        const n = nodes[i];
        if (!n || n.nodeType !== 1) continue;
        const tag = n.tagName;
        if (tag === "AUDIO" || tag === "VIDEO") return true;
        if (n.childElementCount > 0 && typeof n.querySelector === "function" && n.querySelector("audio, video")) {
          return true;
        }
      }
      return false;
    };
    this.observer = new MutationObserver((mutations) => {
      for (let i = 0; i < mutations.length; i++) {
        const m = mutations[i];
        if (hasMediaNode(m.addedNodes) || (this._mediaCount > 0 && hasMediaNode(m.removedNodes))) {
          this.scheduleScan();
          return;
        }
      }
    });
    this.observer.observe(document.body, { childList: true, subtree: true });
    this.register(() => this.observer.disconnect());

    this.scheduleScan();
  }

  onunload() {
    window.clearTimeout(this.scanTimer);
    window.clearTimeout(this.positionSaveTimer);
    for (const media of this.getMediaElements()) {
      this.savePosition(media, true);
    }
    if (this.controlEl) this.controlEl.remove();
  }

  normalizeSettings() {
    this.settings.minSpeed = normalizeRate(this.settings.minSpeed, 0.1, 1);
    this.settings.maxSpeed = normalizeRate(this.settings.maxSpeed, this.settings.minSpeed, 5);
    this.settings.step = normalizeRate(this.settings.step, 0.05, 1);
    this.settings.currentSpeed = normalizeRate(
      this.settings.currentSpeed,
      this.settings.minSpeed,
      this.settings.maxSpeed
    );

    const speeds = parseSpeeds(this.settings.speeds, this.settings.minSpeed, this.settings.maxSpeed);
    const required = [1, 1.5, 2, 3, 4, 5]
      .map((rate) => normalizeRate(rate, this.settings.minSpeed, this.settings.maxSpeed))
      .filter((rate) => rate >= this.settings.minSpeed && rate <= this.settings.maxSpeed);
    this.settings.speeds = Array.from(new Set([...speeds, ...required])).sort((a, b) => a - b);
    this.settings.resumeOffsetSeconds = clamp(Number(this.settings.resumeOffsetSeconds) || 0, 0, 30);
    this.settings.resumeMinSeconds = clamp(Number(this.settings.resumeMinSeconds) || 3, 0, 60);
    this.settings.nearEndResetSeconds = clamp(Number(this.settings.nearEndResetSeconds) || 15, 0, 120);
    this.settings.positionSaveIntervalMs = clamp(Number(this.settings.positionSaveIntervalMs) || 1500, 500, 10000);
    if (!this.settings.positions || typeof this.settings.positions !== "object" || Array.isArray(this.settings.positions)) {
      this.settings.positions = {};
    }
  }

  async saveSettings() {
    this.normalizeSettings();
    await this.saveData(this.settings);
    this.rebuildSpeedSelect();
    this.updateUi();
  }

  addCommands() {
    this.addCommand({
      id: "set-custom-media-speed",
      name: "Set audio/video speed (custom, up to 5x)",
      callback: () => new SpeedModal(this.app, this).open()
    });

    this.addCommand({
      id: "increase-media-speed",
      name: "Increase audio/video speed",
      callback: () => this.adjustSpeed(this.settings.step)
    });

    this.addCommand({
      id: "decrease-media-speed",
      name: "Decrease audio/video speed",
      callback: () => this.adjustSpeed(-this.settings.step)
    });

    this.addCommand({
      id: "reset-media-speed",
      name: "Reset audio/video speed to 1x",
      callback: () => this.setSpeed(1)
    });

    this.addCommand({
      id: "clear-current-media-position",
      name: "Clear saved position for current audio/video",
      callback: () => this.clearCurrentMediaPosition()
    });

    for (const rate of [1, 1.25, 1.5, 1.75, 2, 2.5, 3, 3.5, 4, 4.5, 5]) {
      this.addCommand({
        id: `set-media-speed-${String(rate).replace(".", "-")}`,
        name: `Set audio/video speed to ${formatRate(rate)}`,
        callback: () => this.setSpeed(rate)
      });
    }
  }

  createStatusBar() {
    this.statusEl = this.addStatusBarItem();
    this.statusEl.addClass("media-speed-status");
    this.statusEl.setAttribute("aria-label", "Set media playback speed");
    this.statusEl.addEventListener("click", () => new SpeedModal(this.app, this).open());
    this.updateStatus();
  }

  createFloatingControl() {
    this.controlEl = document.createElement("div");
    this.controlEl.className = "media-speed-controller";
    this.controlEl.setAttribute("aria-label", "Media speed controller");

    const label = document.createElement("span");
    label.className = "media-speed-controller__label";
    label.textContent = "Speed";
    this.controlEl.appendChild(label);

    this.selectEl = document.createElement("select");
    this.selectEl.className = "media-speed-controller__select";
    this.selectEl.addEventListener("change", () => {
      if (this.selectEl.value === "custom") {
        new SpeedModal(this.app, this).open();
        this.updateSelectValue();
        return;
      }
      this.setSpeed(Number(this.selectEl.value));
    });
    this.controlEl.appendChild(this.selectEl);

    const minus = this.createButton("-", "Decrease speed", () => this.adjustSpeed(-this.settings.step));
    const plus = this.createButton("+", "Increase speed", () => this.adjustSpeed(this.settings.step));
    const reset = this.createButton("1x", "Reset speed", () => this.setSpeed(1), true);
    this.controlEl.appendChild(minus);
    this.controlEl.appendChild(plus);
    this.controlEl.appendChild(reset);

    document.body.appendChild(this.controlEl);
    this.register(() => this.controlEl.remove());
    this.rebuildSpeedSelect();
  }

  createButton(text, title, callback, strong = false) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "media-speed-controller__button";
    if (strong) button.classList.add("mod-strong");
    button.textContent = text;
    button.title = title;
    button.addEventListener("click", callback);
    return button;
  }

  rebuildSpeedSelect() {
    if (!this.selectEl) return;
    this.selectEl.replaceChildren();
    for (const rate of this.settings.speeds) {
      const option = document.createElement("option");
      option.value = String(rate);
      option.textContent = formatRate(rate);
      this.selectEl.appendChild(option);
    }
    const custom = document.createElement("option");
    custom.value = "custom";
    custom.textContent = "Custom...";
    this.selectEl.appendChild(custom);
    this.updateSelectValue();
  }

  updateSelectValue() {
    if (!this.selectEl) return;
    const value = String(this.settings.currentSpeed);
    const option = Array.from(this.selectEl.options).find((entry) => entry.value === value);
    this.selectEl.value = option ? value : "custom";
  }

  handleMediaEvent(event) {
    const media = this.asMedia(event.target);
    if (!media) return;
    this.activeMedia = media;
    this.setupMedia(media);
    this.restorePosition(media);
    this.applyRateToMedia(media, this.settings.currentSpeed);
    this.updateFloatingControl();
  }

  handleRateChange(event) {
    const media = this.asMedia(event.target);
    if (!media || this.isApplyingRate) return;
    const rate = normalizeRate(media.playbackRate, this.settings.minSpeed, this.settings.maxSpeed);
    this.activeMedia = media;
    this.settings.currentSpeed = rate;
    this.applyRateToAllMedia(rate, media);
    if (this.settings.rememberSpeed) this.saveData(this.settings);
    this.updateUi();
  }

  asMedia(target) {
    if (!target || !(target instanceof HTMLMediaElement)) return null;
    if (target.tagName !== "AUDIO" && target.tagName !== "VIDEO") return null;
    if (target.dataset && target.dataset.msManaged === "1") return null;
    if (typeof target.closest === "function" && target.closest(".ms-view")) return null;
    return target;
  }

  scheduleScan() {
    window.clearTimeout(this.scanTimer);
    this.scanTimer = window.setTimeout(() => this.scanMedia(), 100);
  }

  scanMedia() {
    const mediaElements = this.getMediaElements();
    this._mediaCount = mediaElements.length;
    for (const media of mediaElements) {
      this.setupMedia(media);
    }
    if (!this.activeMedia || !this.activeMedia.isConnected) {
      this.activeMedia = mediaElements.find((media) => this.isVisible(media)) || null;
    }
    this.updateFloatingControl();
  }

  scheduleFloatingUpdate() {
    if (this._mediaCount === 0 && !this.activeMedia) return;
    if (this._rafPending) return;
    this._rafPending = true;
    window.requestAnimationFrame(() => {
      this._rafPending = false;
      this.updateFloatingControl();
    });
  }

  setupMedia(media) {
    if (media.dataset.mediaSpeedController === this.manifest.id) {
      this.restorePosition(media);
      return;
    }
    media.dataset.mediaSpeedController = this.manifest.id;
    this.applyRateToMedia(media, this.settings.currentSpeed);
    this.restorePosition(media);
    this.registerDomEvent(media, "mouseenter", () => {
      this.activeMedia = media;
      this.updateFloatingControl();
    });
    this.registerDomEvent(media, "play", () => {
      this.activeMedia = media;
      this.applyRateToMedia(media, this.settings.currentSpeed);
      this.restorePosition(media);
      this.updateFloatingControl();
    });
    this.registerDomEvent(media, "loadedmetadata", () => this.restorePosition(media));
    this.registerDomEvent(media, "timeupdate", () => this.savePosition(media));
    this.registerDomEvent(media, "pause", () => this.savePosition(media, true));
    this.registerDomEvent(media, "seeked", () => this.savePosition(media));
    this.registerDomEvent(media, "ended", () => this.clearPosition(media, true));
  }

  getMediaElements() {
    return Array.from(document.querySelectorAll("audio, video")).filter(
      (media) =>
        media.isConnected &&
        !(media.dataset && media.dataset.msManaged === "1") &&
        !(typeof media.closest === "function" && media.closest(".ms-view"))
    );
  }

  isVisible(media) {
    const rect = media.getBoundingClientRect();
    return rect.width > 20 && rect.height > 20 && rect.bottom > 0 && rect.right > 0;
  }

  getTargetMedia() {
    if (this.activeMedia && this.activeMedia.isConnected && this.isVisible(this.activeMedia)) {
      return this.activeMedia;
    }
    const activeLeafMedia = document.querySelector(".workspace-leaf.mod-active audio, .workspace-leaf.mod-active video");
    if (activeLeafMedia) return activeLeafMedia;
    return this.getMediaElements().find((media) => this.isVisible(media)) || null;
  }

  adjustSpeed(delta) {
    this.setSpeed(this.settings.currentSpeed + delta);
  }

  setSpeed(rate, options = {}) {
    const nextRate = normalizeRate(rate, this.settings.minSpeed, this.settings.maxSpeed);
    this.settings.currentSpeed = nextRate;
    this.applyRateToAllMedia(nextRate);
    if (this.settings.rememberSpeed) this.saveData(this.settings);
    this.updateUi();
    if (!options.silent) {
      new Notice(`Media speed ${formatRate(nextRate)} applied`);
    }
  }

  applyRateToAllMedia(rate, except = null) {
    this.isApplyingRate = true;
    for (const media of this.getMediaElements()) {
      if (media !== except) this.applyRateToMedia(media, rate);
    }
    window.setTimeout(() => {
      this.isApplyingRate = false;
    }, 0);
  }

  applyRateToMedia(media, rate) {
    try {
      media.defaultPlaybackRate = rate;
      media.playbackRate = rate;
      if ("preservesPitch" in media) media.preservesPitch = this.settings.preservePitch;
      if ("mozPreservesPitch" in media) media.mozPreservesPitch = this.settings.preservePitch;
      if ("webkitPreservesPitch" in media) media.webkitPreservesPitch = this.settings.preservePitch;
    } catch (error) {
      console.warn("Media Speed Controller failed to set playbackRate", error);
    }
  }

  getMediaKey(media) {
    const candidates = [];
    const host = media.closest("[data-path], [data-src], .internal-embed, .media-embed");
    if (host) {
      candidates.push(host.getAttribute("data-path"));
      candidates.push(host.getAttribute("data-src"));
      candidates.push(host.getAttribute("src"));
    }
    candidates.push(media.getAttribute("src"));
    candidates.push(media.currentSrc);
    candidates.push(media.src);
    const source = media.querySelector("source[src]");
    if (source) candidates.push(source.getAttribute("src"));

    for (const value of candidates) {
      const key = this.normalizeMediaKey(value);
      if (key) return key;
    }
    return "";
  }

  normalizeMediaKey(value) {
    if (!value) return "";
    const raw = String(value).trim();
    if (!raw) return "";
    try {
      const url = new URL(raw, window.location.href);
      url.hash = "";
      url.search = "";
      if (url.protocol === "file:" || url.protocol === "app:") {
        let path = decodeURIComponent(url.pathname || raw);
        path = path.replace(/^\/([A-Za-z]:\/)/, "$1");
        return path.replace(/\\/g, "/").toLowerCase();
      }
      return decodeURIComponent(url.href).replace(/\\/g, "/").toLowerCase();
    } catch (error) {
      return raw.split("#")[0].split("?")[0].replace(/\\/g, "/").toLowerCase();
    }
  }

  restorePosition(media) {
    if (!this.settings.rememberPosition || !media || media.readyState < 1) return;
    const key = this.getMediaKey(media);
    if (!key || media.dataset.mediaSpeedRestoredKey === key) return;
    const entry = this.settings.positions[key];
    if (!entry || !Number.isFinite(entry.time)) return;

    const duration = Number.isFinite(media.duration) ? media.duration : Number(entry.duration);
    if (Number.isFinite(duration) && duration > 0 && duration - entry.time <= this.settings.nearEndResetSeconds) {
      delete this.settings.positions[key];
      this.persistPositions();
      media.dataset.mediaSpeedRestoredKey = key;
      return;
    }

    const target = Math.max(0, entry.time - this.settings.resumeOffsetSeconds);
    if (target < this.settings.resumeMinSeconds) {
      media.dataset.mediaSpeedRestoredKey = key;
      return;
    }

    try {
      media.currentTime = Number.isFinite(duration) && duration > 0 ? Math.min(target, Math.max(0, duration - 1)) : target;
      media.dataset.mediaSpeedRestoredKey = key;
    } catch (error) {
      console.warn("Media Speed Controller failed to restore playback position", error);
    }
  }

  savePosition(media, immediate = false) {
    if (!this.settings.rememberPosition || !media || media.readyState < 1) return;
    const key = this.getMediaKey(media);
    if (!key) return;
    const time = Number(media.currentTime);
    const duration = Number(media.duration);
    if (!Number.isFinite(time)) return;

    if (time < this.settings.resumeMinSeconds) {
      if (this.settings.positions[key]) {
        delete this.settings.positions[key];
        this.persistPositions(immediate);
      }
      return;
    }

    if (Number.isFinite(duration) && duration > 0 && duration - time <= this.settings.nearEndResetSeconds) {
      this.clearPosition(media, immediate);
      return;
    }

    this.settings.positions[key] = {
      time: Math.round(time * 10) / 10,
      duration: Number.isFinite(duration) ? Math.round(duration * 10) / 10 : null,
      updatedAt: new Date().toISOString()
    };
    this.persistPositions(immediate);
  }

  clearPosition(media, immediate = false) {
    const key = this.getMediaKey(media);
    if (!key || !this.settings.positions[key]) return;
    delete this.settings.positions[key];
    if (media) delete media.dataset.mediaSpeedRestoredKey;
    this.persistPositions(immediate);
  }

  clearCurrentMediaPosition() {
    const media = this.getTargetMedia();
    if (!media) {
      new Notice("No active audio/video found");
      return;
    }
    this.clearPosition(media, true);
    new Notice("Saved media position cleared");
  }

  persistPositions(immediate = false) {
    if (immediate) {
      window.clearTimeout(this.positionSaveTimer);
      this.pendingPositionSave = false;
      this.saveData(this.settings);
      return;
    }
    if (this.pendingPositionSave) return;
    this.pendingPositionSave = true;
    window.clearTimeout(this.positionSaveTimer);
    this.positionSaveTimer = window.setTimeout(() => {
      this.pendingPositionSave = false;
      this.saveData(this.settings);
    }, this.settings.positionSaveIntervalMs);
  }

  updateUi() {
    this.updateStatus();
    this.updateSelectValue();
    this.updateFloatingControl();
  }

  updateStatus() {
    if (!this.statusEl) return;
    this.statusEl.textContent = `Speed ${formatRate(this.settings.currentSpeed)}`;
  }

  updateFloatingControl() {
    if (!this.controlEl) return;
    if (this._mediaCount === 0 && !this.activeMedia) {
      if (this.controlEl.classList.contains("is-visible")) {
        this.controlEl.classList.remove("is-visible");
      }
      return;
    }
    const mediaElements = this.getMediaElements();
    this._mediaCount = mediaElements.length;
    const target = this.getTargetMedia();
    const shouldShow = this.settings.showFloatingControl && mediaElements.length > 0 && target;
    this.controlEl.classList.toggle("is-visible", Boolean(shouldShow));
    if (!shouldShow) return;

    const rect = target.getBoundingClientRect();
    const panelWidth = this.controlEl.offsetWidth || 260;
    const panelHeight = this.controlEl.offsetHeight || 42;
    const left = clamp(rect.right - panelWidth - 10, 8, window.innerWidth - panelWidth - 8);

    const isAudio = target.tagName.toLowerCase() === "audio" || rect.height < 100;
    this.controlEl.classList.add("is-repositioned");
    this.controlEl.classList.toggle("is-audio", isAudio);

    let top;
    if (isAudio) {
      if (rect.bottom + panelHeight + 10 <= window.innerHeight - 34) {
        top = rect.bottom + 10;
      } else if (rect.top - panelHeight - 10 >= 8) {
        top = rect.top - panelHeight - 10;
      } else {
        top = clamp(rect.bottom + 10, 8, window.innerHeight - panelHeight - 34);
      }
    } else {
      top = clamp(rect.top + 10, 8, window.innerHeight - panelHeight - 34);
    }

    this.controlEl.style.left = `${left}px`;
    this.controlEl.style.top = `${top}px`;
  }
};

class SpeedModal extends Modal {
  constructor(app, plugin) {
    super(app);
    this.plugin = plugin;
  }

  onOpen() {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.createEl("h2", { text: "Media speed" });

    let value = String(this.plugin.settings.currentSpeed);
    new Setting(contentEl)
      .setName("Speed")
      .setDesc(`Enter a value from ${formatRate(this.plugin.settings.minSpeed)} to ${formatRate(this.plugin.settings.maxSpeed)}.`)
      .addText((text) => {
        text.setValue(value);
        text.inputEl.type = "number";
        text.inputEl.min = String(this.plugin.settings.minSpeed);
        text.inputEl.max = String(this.plugin.settings.maxSpeed);
        text.inputEl.step = String(this.plugin.settings.step);
        text.onChange((next) => {
          value = next;
        });
        text.inputEl.addEventListener("keydown", (event) => {
          if (event.key === "Enter") this.apply(value);
        });
      });

    new Setting(contentEl)
      .addButton((button) => {
        button.setButtonText("Apply");
        button.setCta();
        button.onClick(() => this.apply(value));
      })
      .addButton((button) => {
        button.setButtonText("Reset 1x");
        button.onClick(() => this.apply("1"));
      });
  }

  apply(value) {
    this.plugin.setSpeed(value);
    this.close();
  }

  onClose() {
    this.contentEl.empty();
  }
}

class MediaSpeedSettingTab extends PluginSettingTab {
  constructor(app, plugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display() {
    const { containerEl } = this;
    containerEl.empty();
    containerEl.createEl("h2", { text: "Media Speed Controller" });

    new Setting(containerEl)
      .setName("Speed choices")
      .setDesc("Comma-separated playback rates. Values are clamped to 5x.")
      .addText((text) => {
        text.setPlaceholder("0.5, 0.75, 1, 1.5, 2, 3, 4, 5");
        text.setValue(this.plugin.settings.speeds.join(", "));
        text.onChange(async (value) => {
          const speeds = parseSpeeds(value, this.plugin.settings.minSpeed, this.plugin.settings.maxSpeed);
          if (speeds.length > 0) {
            this.plugin.settings.speeds = speeds;
            await this.plugin.saveSettings();
          }
        });
      });

    new Setting(containerEl)
      .setName("Step")
      .setDesc("Speed change used by increase/decrease commands.")
      .addText((text) => {
        text.inputEl.type = "number";
        text.inputEl.min = "0.05";
        text.inputEl.max = "1";
        text.inputEl.step = "0.05";
        text.setValue(String(this.plugin.settings.step));
        text.onChange(async (value) => {
          this.plugin.settings.step = normalizeRate(value, 0.05, 1);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName("Maximum speed")
      .setDesc("The hard cap is 5x.")
      .addText((text) => {
        text.inputEl.type = "number";
        text.inputEl.min = "1";
        text.inputEl.max = "5";
        text.inputEl.step = "0.25";
        text.setValue(String(this.plugin.settings.maxSpeed));
        text.onChange(async (value) => {
          this.plugin.settings.maxSpeed = normalizeRate(value, 1, 5);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName("Remember speed")
      .setDesc("Apply the last chosen speed to newly opened audio and video files.")
      .addToggle((toggle) => {
        toggle.setValue(this.plugin.settings.rememberSpeed);
        toggle.onChange(async (value) => {
          this.plugin.settings.rememberSpeed = value;
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName("Remember playback position")
      .setDesc("Resume each audio/video file from the last saved timeline position.")
      .addToggle((toggle) => {
        toggle.setValue(this.plugin.settings.rememberPosition);
        toggle.onChange(async (value) => {
          this.plugin.settings.rememberPosition = value;
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName("Resume offset")
      .setDesc("Seconds to rewind when restoring a saved position.")
      .addText((text) => {
        text.inputEl.type = "number";
        text.inputEl.min = "0";
        text.inputEl.max = "30";
        text.inputEl.step = "1";
        text.setValue(String(this.plugin.settings.resumeOffsetSeconds));
        text.onChange(async (value) => {
          this.plugin.settings.resumeOffsetSeconds = clamp(Number(value) || 0, 0, 30);
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName("Clear saved positions")
      .setDesc("Remove all saved audio/video timeline positions.")
      .addButton((button) => {
        button.setButtonText("Clear");
        button.onClick(async () => {
          this.plugin.settings.positions = {};
          await this.plugin.saveSettings();
          new Notice("All saved media positions cleared");
        });
      });

    new Setting(containerEl)
      .setName("Floating control")
      .setDesc("Show a small speed selector over the active media view.")
      .addToggle((toggle) => {
        toggle.setValue(this.plugin.settings.showFloatingControl);
        toggle.onChange(async (value) => {
          this.plugin.settings.showFloatingControl = value;
          await this.plugin.saveSettings();
        });
      });

    new Setting(containerEl)
      .setName("Preserve pitch")
      .setDesc("Keep voices closer to the original pitch when speeding up.")
      .addToggle((toggle) => {
        toggle.setValue(this.plugin.settings.preservePitch);
        toggle.onChange(async (value) => {
          this.plugin.settings.preservePitch = value;
          this.plugin.applyRateToAllMedia(this.plugin.settings.currentSpeed);
          await this.plugin.saveSettings();
        });
      });
  }
}
