// p5-fallback.js — minimal p5-compatible shim covering only what sketch.js
// uses (canvas 2d). Loaded ONLY when the p5 CDN is unreachable, so the sketch
// still renders offline / from file://.
(function () {
  if (window.p5 || window.__p5shim) return;
  window.__p5shim = true;
  var canvas, ctx, W = 0, H = 0;
  var fillOn = true, strokeOn = true, fillCol = "#000", strokeCol = "#000", weight = 1, size = 12;
  function paint() {
    if (fillOn) { ctx.fillStyle = fillCol; ctx.fill(); }
    if (strokeOn) { ctx.lineWidth = weight; ctx.strokeStyle = strokeCol; ctx.stroke(); }
  }
  window.createCanvas = function (w, h) {
    W = w; H = h; window.width = w; window.height = h;
    canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    (document.getElementById("wrap") || document.body).appendChild(canvas);
    ctx = canvas.getContext("2d");
    window.drawingContext = ctx;
    canvas.addEventListener("mousemove", function (e) {
      var r = canvas.getBoundingClientRect();
      window.mouseX = e.clientX - r.left; window.mouseY = e.clientY - r.top;
    });
    canvas.addEventListener("mousedown", function (e) {
      var r = canvas.getBoundingClientRect();
      window.mouseX = e.clientX - r.left; window.mouseY = e.clientY - r.top;
      if (window.mousePressed) window.mousePressed();
    });
    window.keyCode = 0; window.key = "";
    window.LEFT_ARROW = 37; window.RIGHT_ARROW = 39; window.UP_ARROW = 38; window.DOWN_ARROW = 40;
    window.addEventListener("keydown", function (e) {
      window.keyCode = e.keyCode; window.key = e.key;
      if (window.keyPressed) window.keyPressed();
    });
    return { parent: function () {} };
  };
  window.textFont = function () {};
  window.noLoop = function () {};
  window.redraw = function () { if (window.draw) window.draw(); };
  window.background = function (c) { ctx.globalAlpha = 1; ctx.fillStyle = c; ctx.fillRect(0, 0, W, H); };
  window.noStroke = function () { strokeOn = false; };
  window.noFill = function () { fillOn = false; };
  window.fill = function (c) { fillOn = true; fillCol = c; };
  window.stroke = function (c) { strokeOn = true; strokeCol = c; };
  window.strokeWeight = function (w) { weight = w; };
  window.textSize = function (s) { size = s; ctx.font = s + "px monospace"; };
  window.circle = function (x, y, d) { ctx.beginPath(); ctx.arc(x, y, d / 2, 0, 7); paint(); };
  window.line = function (x1, y1, x2, y2) {
    ctx.beginPath(); ctx.moveTo(x1, y1); ctx.lineTo(x2, y2);
    ctx.lineWidth = weight; ctx.strokeStyle = strokeCol; if (strokeOn) ctx.stroke();
  };
  window.rect = function (x, y, w, h) {
    if (fillOn) { ctx.fillStyle = fillCol; ctx.fillRect(x, y, w, h); }
    if (strokeOn) { ctx.lineWidth = weight; ctx.strokeStyle = strokeCol; ctx.strokeRect(x, y, w, h); }
  };
  window.text = function (s, x, y) { ctx.fillStyle = fillCol; ctx.font = size + "px monospace"; ctx.fillText(String(s), x, y); };
  window.dist = function (x1, y1, x2, y2) { return Math.hypot(x2 - x1, y2 - y1); };
  window.mouseX = 0; window.mouseY = 0;
  window.addEventListener("load", function () {
    if (window.setup) window.setup();
    if (window.draw) window.draw();
    var s = document.getElementById("status");
    if (s && s.textContent.indexOf("loading") === 0) s.textContent += " (p5 fallback shim)";
  });
})();

