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
      this.msgRef = FSComponent.createRef();
      this.subRef = FSComponent.createRef();
      this.errRef = FSComponent.createRef();
      this.retryRef = FSComponent.createRef();
      this.online = false;
      this.ready = false;
      this.timer = null;
      this.waitTimer = null;
      this.lastError = "";
      this.onMessage = this.onMessage.bind(this);
    }
    render() {
      return FSComponent.buildComponent("div", { class: "skybrief-efb", ref: this.rootRef },
        FSComponent.buildComponent("iframe", { ref: this.frameRef }),
        FSComponent.buildComponent("div", { class: "sb-offline" },
          FSComponent.buildComponent("div", { class: "sb-logo" },
            FSComponent.buildComponent("span", { class: "g" }, "SKY"),
            FSComponent.buildComponent("span", { class: "m" }, "BRIEF")),
          FSComponent.buildComponent("div", { ref: this.msgRef }, "SkyBrief isn't running."),
          FSComponent.buildComponent("div", { class: "sb-dim", ref: this.subRef },
            "Start it on your PC, or turn on auto-start. This page connects by itself."),
          FSComponent.buildComponent("div", { class: "sb-err", ref: this.errRef }),
          FSComponent.buildComponent("button", { class: "sb-retry", ref: this.retryRef }, "Try again")));
    }
    onAfterRender() {
      var self = this;
      window.addEventListener("message", this.onMessage);
      this.retryRef.instance.addEventListener("click", function () { self.load(); });
      this.check();
      this.startTimer();
    }
    onResume() { this.check(); this.startTimer(); }
    onPause() { clearInterval(this.timer); this.timer = null; }
    onUpdate() { }
    routeGamepadInteractionEvent() { }
    handlePageKeyAction() { }
    startTimer() {
      var self = this;
      if (!this.timer) this.timer = setInterval(function () { self.check(); }, 5000);
    }
    say(main, sub) {
      this.msgRef.instance.textContent = main;
      this.subRef.instance.textContent = sub;
    }
    onMessage(e) {
      var d = e && e.data;
      if (!d || typeof d !== "object" || !d.skybrief) return;
      if (d.skybrief === "ready") {
        this.ready = true;
        clearTimeout(this.waitTimer);
        this.rootRef.instance.classList.remove("failed");
        this.rootRef.instance.classList.add("ready");
      } else if (d.skybrief === "error") {
        this.lastError = (this.lastError ? this.lastError + "\n" : "") + d.message;
        this.errRef.instance.textContent = this.lastError;
        if (!this.ready) this.fail();
      }
    }
    fail() {
      this.rootRef.instance.classList.remove("ready");
      this.rootRef.instance.classList.add("failed");
      this.say("SkyBrief couldn't start on the EFB.",
        "It's running on your PC, but the sim's tablet couldn't show it. Please send a photo of this screen to #help on the SkyBrief Discord. Meanwhile, open SkyBrief on your PC or a tablet.");
      if (!this.lastError) this.errRef.instance.textContent = "No error was reported. The page didn't finish loading within 20 seconds.";
    }
    load() {
      var self = this;
      this.ready = false;
      this.lastError = "";
      this.rootRef.instance.classList.remove("ready"); this.rootRef.instance.classList.remove("failed");
      this.say("Connecting to SkyBrief…", "One moment.");
      this.frameRef.instance.src = BASE + "/?mode=efb&t=" + Date.now();
      clearTimeout(this.waitTimer);
      this.waitTimer = setTimeout(function () { if (!self.ready) self.fail(); }, 20000);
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
      if (ok) {
        this.load();
      } else {
        clearTimeout(this.waitTimer);
        this.ready = false;
        this.rootRef.instance.classList.remove("ready"); this.rootRef.instance.classList.remove("failed");
        this.frameRef.instance.src = "about:blank";
        this.say("SkyBrief isn't running.", "Start it on your PC, or turn on auto-start. This page connects by itself.");
      }
    }
    destroy() {
      this.onPause();
      clearTimeout(this.waitTimer);
      window.removeEventListener("message", this.onMessage);
      if (super.destroy) super.destroy();
    }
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
    getVersion() { return "0.6.1"; }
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
