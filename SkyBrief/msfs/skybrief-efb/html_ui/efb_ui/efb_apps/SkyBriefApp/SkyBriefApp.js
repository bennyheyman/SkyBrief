/**
 * SkyBrief EFB app for MSFS 2024.
 * Shows the SkyBrief app running on this PC (http://localhost:5180) on the EFB tablet.
 * Plain script, no build step. Registration pattern follows the MIT-licensed
 * msfs2024-sim-rate-panel by mmeyer2k.
 */
(function () {
  "use strict";
  if (typeof window === "undefined" || !window.EFB_API || typeof msfssdk === "undefined") return;

  var FSComponent = msfssdk.FSComponent;
  var ROOT = "coui://html_ui/efb_ui/efb_apps/SkyBriefApp/";
  var EFB_API_VERSION = "1.0.3";
  var BASE = "http://localhost:5180";

  class SkyBriefView extends msfssdk.DisplayComponent {
    constructor(props) {
      super(props);
      this.rootRef = FSComponent.createRef();
      this.frameRef = FSComponent.createRef();
      this.online = false;
      this.timer = null;
    }
    render() {
      return FSComponent.buildComponent("div", { class: "skybrief-efb", ref: this.rootRef },
        FSComponent.buildComponent("div", { class: "sb-offline" },
          FSComponent.buildComponent("div", { class: "sb-logo" },
            FSComponent.buildComponent("span", { class: "g" }, "SKY"),
            FSComponent.buildComponent("span", { class: "m" }, "BRIEF")),
          FSComponent.buildComponent("div", null, "SkyBrief isn't running."),
          FSComponent.buildComponent("div", { class: "sb-dim" },
            "Start it on your PC, or turn on auto-start. This page connects by itself.")),
        FSComponent.buildComponent("iframe", { ref: this.frameRef }));
    }
    onAfterRender() { this.check(); this.startTimer(); }
    onResume() { this.check(); this.startTimer(); }
    onPause() { clearInterval(this.timer); this.timer = null; }
    onUpdate() { }
    routeGamepadInteractionEvent() { }
    handlePageKeyAction() { }
    startTimer() {
      var self = this;
      if (!this.timer) this.timer = setInterval(function () { self.check(); }, 5000);
    }
    check() {
      var self = this;
      var xhr = new XMLHttpRequest();
      xhr.open("GET", BASE + "/api/ping", true);
      xhr.timeout = 3000;
      xhr.onload = function () { self.setOnline(xhr.status === 200); };
      xhr.onerror = xhr.ontimeout = function () { self.setOnline(false); };
      xhr.send();
    }
    setOnline(ok) {
      if (ok === this.online) return;
      this.online = ok;
      this.rootRef.instance.classList.toggle("online", ok);
      if (ok) this.frameRef.instance.src = BASE + "/?mode=efb&t=" + Date.now();
    }
    destroy() { this.onPause(); if (super.destroy) super.destroy(); }
  }

  class SkyBriefApp {
    constructor() {
      this.available = msfssdk.Subject.create(true);
      this.BootMode = 0;    // cold boot
      this.SuspendMode = 0; // sleep when hidden
      this.options = {};
      this._favoriteIndex = -1;
      this._isInstalled = false;
      this._isReady = false;
    }
    get internalName() { return "SkyBriefApp"; }
    get name() { return "SkyBrief"; }
    get icon() { return ROOT + "Assets/icon.svg"; }
    get compatibleAircraftModels() { return undefined; }
    get isReady() { return this._isReady; }
    get favoriteIndex() { return this._favoriteIndex; }
    set favoriteIndex(i) { this._favoriteIndex = i; }
    get unitsSettingsManager() { return this._unitsSettingsManager; }
    get efbSettingsManager() { return this._efbSettingsManager; }
    get notificationManager() { return this._notificationManager; }
    get onboardingManager() { return this._onboardingManager; }
    getVersion() { return "0.2.0"; }
    getIsSearchable() { return true; }
    getIsFavoritable() { return true; }
    install() {
      return window.EFB_API.loadCss(ROOT + "SkyBriefApp.css").catch(function (e) {
        console.warn("SkyBrief: couldn't load CSS", e);
      });
    }
    _install(props) {
      if (this._isInstalled) return Promise.reject("App already installed.");
      this._isInstalled = true;
      this.bus = props.bus;
      this._unitsSettingsManager = props.unitsSettingManager;
      this._efbSettingsManager = props.efbSettingsManager;
      this._notificationManager = props.notificationManager;
      this._onboardingManager = props.onboardingManager;
      this._favoriteIndex = props.favoriteIndex === undefined ? -1 : props.favoriteIndex;
      this.options = props.options || {};
      var self = this;
      return Promise.resolve(this.install(props)).then(function () {
        self._isReady = true;
        Coherent.trigger("EFB_APP_INSTALLED", self.name, self.internalName, EFB_API_VERSION, self.getVersion());
      });
    }
    render() { return FSComponent.buildComponent(SkyBriefView, { bus: this.bus }); }
  }

  window.EFB_API.use(SkyBriefApp);
})();
