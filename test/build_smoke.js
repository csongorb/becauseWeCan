// build_smoke.js -- generate test/browser_smoke.html: a page that boots the
// exported game in a real browser, plays the solution with synthetic key
// events, and writes engine state into the DOM for reading.
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");
// which game build to test: env PWB_OUT or the default sokoban build
const OUT = process.env.PWB_OUT || path.join(ROOT, "output", "sokoban_basic");
const RES = path.join(ROOT, "research", "bitsy", "editor", "script", "generated", "resources.js");
global.window = {};
vm.runInThisContext(fs.readFileSync(RES, "utf8"), { filename: "resources.js" });
const R = (typeof Resources !== "undefined") ? Resources : global.window.Resources;

const bitsyFile = fs.readdirSync(OUT).find(f => f.endsWith(".bitsy"));
if (!bitsyFile) throw new Error("no .bitsy file in " + OUT);
const gameData = fs.readFileSync(path.join(OUT, bitsyFile), "utf8");
const summary = JSON.parse(fs.readFileSync(path.join(OUT, "summary.json"), "utf8"));
const LEVELS = summary.levels.map(lv => ({ name: lv.name, start_room: lv.start_room, keys: lv.trace.map(t => t.key) }));
const KEYCODE = { up: 38, down: 40, left: 37, right: 39 };

function replaceMarker(t, marker, text) {
  const i = t.indexOf(marker);
  if (i === -1) throw new Error("missing " + marker);
  return t.substr(0, i) + text + t.substr(i + marker.length);
}

let html = R["exportTemplate.html"].substr();
html = replaceMarker(html, "@@T", "smoke test");
html = replaceMarker(html, "@@C", R["exportStyleFull.css"]);
html = replaceMarker(html, "@@B", "#000000");
for (const [marker, key] of [["@@I","input.js"],["@@P","soundchip.js"],["@@G","graphics.js"],["@@Y","system.js"],["@@W","world.js"],["@@O","sound.js"],["@@F","font.js"],["@@X","transition.js"],["@@S","script.js"],["@@L","dialog.js"],["@@R","renderer.js"],["@@E","bitsy.js"]]) {
  html = replaceMarker(html, marker, R[key]);
}
html = replaceMarker(html, "@@N", "ascii_small");
html = replaceMarker(html, "@@M", R["ascii_small.bitsyfont"]);
html = replaceMarker(html, "@@D", gameData);

// replace the body with canvas + result node + driver
const driver = `
<body>
<canvas id="game"></canvas>
<pre id="result">PENDING</pre>
<script>
window.errors = [];
window.onerror = function(m){ window.errors.push(String(m)); return false; };
var canvas = document.getElementById('game');
var gameData = document.getElementById('exportedGameData').text.slice(1);
var fontData = document.getElementById('ascii_small').text.slice(1);
loadGame(canvas, gameData, fontData);
function step(){ try { prevTime = Date.now(); updateSystem(); } catch(e){ window.errors.push('step: '+e); } }
function press(code){
  var d = new Event('keydown'); d.keyCode = code; d.preventDefault = function(){}; d.getModifierState = function(){return false;};
  document.dispatchEvent(d); step();
  var u = new Event('keyup'); u.keyCode = code; document.dispatchEvent(u); step();
}
function dismissTitle() { for (var i = 0; i < 100 && (isNarrating || (dialogBuffer && dialogBuffer.IsActive())); i++) press(32); return !isNarrating; }
var KEYCODE = { up: 38, down: 40, left: 37, right: 39 };
var log = [];
try {
  step(); step();
  log.push('loaded=' + isGameLoaded + ' narrating=' + isNarrating);
  log.push('title dismissed=' + dismissTitle());
  log.push('after title: narrating=' + isNarrating + ' room=' + state.room + ' player=' + player().x + ',' + player().y);
  // walk-by check: step next to crate (right), then walk away (up) -> no push, still same room
  var START = ${JSON.stringify(summary.levels[0].start_room)};
  press(39); log.push('stand-next-to-crate: room=' + state.room + ' (start was ' + START + ') player=' + player().x + ',' + player().y);
  press(38); log.push('walked-away: room=' + state.room + ' player=' + player().x + ',' + player().y);
  // reload to the start position, then play every level's solution (unrolled)
  loadGame(canvas, gameData, fontData); isGameLoaded = false; step(); step();
  dismissTitle();
  log.push('reloaded: narrating=' + isNarrating + ' room=' + state.room + ' player=' + player().x + ',' + player().y);
  var LEVELS = ${JSON.stringify(LEVELS)};
  for (var li = 0; li < LEVELS.length; li++) {
    log.push('level ' + LEVELS[li].name + ' start room=' + state.room + ' (want ' + LEVELS[li].start_room + ')');
    var keys = LEVELS[li].keys;
    for (var ki = 0; ki < keys.length; ki++) {
      press(KEYCODE[keys[ki]]);
      if (ki === keys.length - 1) log.push('level ' + LEVELS[li].name + ' done: room=' + state.room + ' player=' + player().x + ',' + player().y + ' ending=' + isEnding + ' narrating=' + isNarrating);
    }
    if (li + 1 < LEVELS.length) dismissTitle();
  }
  press(32); press(32); press(32); // ending -> restart -> title
  log.push('after ending: gameOver=' + isGameOver + ' ending=' + isEnding + ' narrating=' + isNarrating);
  log.push('title again dismissed=' + dismissTitle() + ' room=' + state.room);
} catch(e) { log.push('driver error: ' + e + '\\n' + (e.stack||'')); }
log.push('errors=' + JSON.stringify(window.errors));
document.getElementById('result').textContent = log.join('\\n');
document.title = 'SMOKE-DONE';
try { fetch('/__smoke?d=' + encodeURIComponent(log.join('\\n'))); } catch(e) {}
try { navigator.sendBeacon('/__smoke-beacon', log.join('\\n')); } catch(e) {}
</script>
</body>
`;
html = html.replace(/<body[\s\S]*<\/body>/, driver);

fs.writeFileSync(path.join(__dirname, "browser_smoke.html"), html);
console.log("wrote test/browser_smoke.html");
