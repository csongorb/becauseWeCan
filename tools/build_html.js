// build_html.js -- wrap output/<game>/puzzlebitsy.txt into a standalone playable HTML,
// exactly the way the Bitsy editor's "export game" does (same template, same
// engine resources from the bitsy repo).  Run:  node tools/build_html.js [output/<game>]
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ROOT = path.join(__dirname, "..");
// which game build to wrap: argv[2] (e.g. output/my_game) or the default sokoban build
const OUT = process.argv[2] ? path.resolve(process.argv[2]) : path.join(ROOT, "output", "sokoban_basic");
const RES = path.join(ROOT, "research", "bitsy", "editor", "script", "generated", "resources.js");

global.window = {};
vm.runInThisContext(fs.readFileSync(RES, "utf8"), { filename: "resources.js" });
const R = (typeof Resources !== "undefined") ? Resources : global.window.Resources;
if (!R) throw new Error("could not load Resources");

const bitsyFile = fs.readdirSync(OUT).find(f => f.endsWith(".bitsy"));
if (!bitsyFile) throw new Error("no .bitsy file in " + OUT);
const gameData = fs.readFileSync(path.join(OUT, bitsyFile), "utf8");
let title = "PuzzleScript in Bitsy";
try {
  const meta = JSON.parse(fs.readFileSync(path.join(OUT, "summary.json"), "utf8")).meta;
  if (meta && meta.title) title = String(meta.title) + " - Bitsy";
} catch (e) {}
title = title.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const pageColor = "#0b0b12";

function replaceMarker(template, marker, text) {
  const i = template.indexOf(marker);
  if (i === -1) throw new Error("marker not found: " + marker);
  return template.substr(0, i) + text + template.substr(i + marker.length);
}

let html = R["exportTemplate.html"].substr();
html = replaceMarker(html, "@@T", title);
html = replaceMarker(html, "@@C", R["exportStyleFull.css"]);
html = replaceMarker(html, "@@B", pageColor);
html = replaceMarker(html, "@@I", R["input.js"]);
html = replaceMarker(html, "@@P", R["soundchip.js"]);
html = replaceMarker(html, "@@G", R["graphics.js"]);
html = replaceMarker(html, "@@Y", R["system.js"]);
html = replaceMarker(html, "@@W", R["world.js"]);
html = replaceMarker(html, "@@O", R["sound.js"]);
html = replaceMarker(html, "@@F", R["font.js"]);
html = replaceMarker(html, "@@X", R["transition.js"]);
html = replaceMarker(html, "@@S", R["script.js"]);
html = replaceMarker(html, "@@L", R["dialog.js"]);
html = replaceMarker(html, "@@R", R["renderer.js"]);
html = replaceMarker(html, "@@E", R["bitsy.js"]);
html = replaceMarker(html, "@@N", "ascii_small");
html = replaceMarker(html, "@@M", R["ascii_small.bitsyfont"]);
html = replaceMarker(html, "@@D", gameData);

if (html.indexOf("@@") !== -1) throw new Error("unreplaced marker remains");
const out = path.join(OUT, "index.html");  // GitHub Pages serves index.html per folder
fs.writeFileSync(out, html);
console.log("wrote " + out + " (" + html.length + " bytes)");
