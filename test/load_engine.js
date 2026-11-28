// load_engine.js -- shared headless environment: browser stubs + the REAL
// Bitsy engine (v8.15, vendored in research/bitsy) loaded into the global
// scope via vm.runInThisContext, plus key-press/step helpers.
// Usage:  require("./load_engine")(ROOT);  then use globals: player(), state,
//         isEnding, isNarrating, pressKey("right"), step(), dismissDialogs()...
const fs = require("fs");
const path = require("path");
const vm = require("vm");

module.exports = function loadEngine(ROOT) {
  const RES = path.join(ROOT, "research", "bitsy", "editor", "script", "generated", "resources.js");

  function makeAudioNode() {
    return {
      connect() {}, disconnect() {}, start() {}, stop() {},
      gain: { value: 0, setValueAtTime() {}, linearRampToValueAtTime() {}, cancelScheduledValues() {} },
      frequency: { value: 0, setValueAtTime() {}, linearRampToValueAtTime() {} },
      detune: { value: 0 }, type: "", playbackRate: { value: 1 },
    };
  }
  global.AudioContext = class {
    constructor() {
      const self = this;
      this.destination = makeAudioNode();
      this.currentTime = 0; this.sampleRate = 44100; this.state = "running";
      return new Proxy(this, {
        get(t, p) {
          if (p in t) return t[p];
          if (p === "createBuffer") return (ch, len) => ({ getChannelData() { return new Float32Array(len); }, length: len, numberOfChannels: ch });
          if (p === "resume" || p === "suspend") return () => Promise.resolve();
          return (...a) => makeAudioNode();
        },
        set(t, p, v) { t[p] = v; return true; },
      });
    }
  };

  function makeCtx(canvas) {
    const target = { canvas: canvas || null };
    return new Proxy(target, {
      get(t, p) {
        if (p in t) return t[p];
        if (p === "createImageData" || p === "getImageData") {
          return (a, b) => {
            let w, h;
            if (typeof a === "number") { w = a; h = b; } else { w = a.width; h = a.height; }
            return { data: new Uint8ClampedArray(w * h * 4), width: w, height: h };
          };
        }
        if (p === "measureText") return () => ({ width: 8 });
        return () => {};
      },
      set(t, p, v) { t[p] = v; return true; },
    });
  }

  function makeCanvas() {
    const c = {
      width: 128, height: 128, style: {},
      getContext() { if (!c._ctx) c._ctx = makeCtx(c); return c._ctx; },
      addEventListener() {}, removeEventListener() {},
      getBoundingClientRect() { return { left: 0, top: 0, scrollLeft: 0, scrollTop: 0, width: 128, height: 128 }; },
      focus() {}, setAttribute() {},
    };
    return c;
  }

  global.window = global;
  global.navigator = { userAgent: "node-harness" };
  const docHandlers = {};
  global.document = {
    createElement: () => makeCanvas(),
    addEventListener(type, fn) { docHandlers[type] = fn; },
    removeEventListener() {},
    getElementById: () => null,
    querySelector: () => null,
    body: { appendChild() {}, removeChild() {} }, documentElement: {},
  };
  global.location = { href: "http://localhost/", hash: "" };
  global.Image = class {};

  global.__dispatchKey = function (type, keyCode) {
    const h = docHandlers[type];
    if (!h) throw new Error("no " + type + " handler registered");
    h({ keyCode, preventDefault() {}, stopPropagation() {}, getModifierState() { return false; } });
  };

  vm.runInThisContext(fs.readFileSync(RES, "utf8"), { filename: "resources.js" });
  const R = global.Resources;
  const engineFiles = ["input.js", "soundchip.js", "graphics.js", "system.js",
    "world.js", "sound.js", "font.js", "transition.js", "script.js",
    "dialog.js", "renderer.js", "bitsy.js"];
  for (const f of engineFiles) {
    if (!R[f]) throw new Error("missing resource " + f);
    vm.runInThisContext(R[f], { filename: f });
  }

  // helpers attached to global for convenience
  global.fontData = R["ascii_small.bitsyfont"];
  global.step = function () {
    // the stub AudioContext has no running clock, so a played blip would leave
    // isBlipPlaying() true forever, which blocks dialog input/update -- force it off
    if (typeof soundPlayer !== "undefined" && soundPlayer) soundPlayer.isBlipPlaying = function () { return false; };
    prevTime = Date.now(); updateSystem();
  };
  global.KEY = { up: 38, down: 40, left: 37, right: 39, ok: 32 };
  global.press = function (keyCode) {
    global.__dispatchKey("keydown", keyCode); global.step();
    global.__dispatchKey("keyup", keyCode); global.step();
  };
  global.pressKey = function (name) { global.press(global.KEY[name] !== undefined ? global.KEY[name] : global.KEY.ok); };
  global.dismissDialogs = function (max) {
    for (let i = 0; i < (max || 40); i++) {
      if (!isNarrating && !isEnding && !(dialogBuffer && dialogBuffer.IsActive())) return true;
      global.press(global.KEY.ok);
    }
    return !isNarrating && !isEnding;
  };
  global.playerPos = function () { return [player().x, player().y]; };
  global.freshGame = function (data) {
    const canvas = makeCanvas();
    loadGame(canvas, data, global.fontData);
    isGameLoaded = false; isGameOver = false; isEnding = false; isNarrating = false; isDialogMode = false;
    global.step(); global.step();
  };
  global.makeCanvas = makeCanvas;
  return R;
};
