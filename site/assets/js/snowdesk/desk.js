/* SnowDesk web demo: the scene. Snow falls behind the fake windows, piles on their tops and above the Dock,
   Santa drops ornaments on the tree, and fallen snow rolls into snowmen. Uses the macOS app's own artwork. */
(function () {
  "use strict";
  var P = window.SnowPhysics;
  var IMG = "../assets/img/snowdesk/";
  var STORE = "snowdesk-demo-v1";
  var RATES = { light: [20, 200], normal: [45, 420], heavy: [110, 820] };   // flakes per second at 860 px, max flakes
  var HATS = ["santa", "topHat", "beanie", "none"];
  var REDUCED = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var stage = document.getElementById("desk");
  var canvas = document.getElementById("snow");
  var ctx = canvas.getContext("2d");
  var ui = null;   // set by start(): window list, bubbles and menu refresh from ui.js

  var img = {};
  function load(name) { var i = new Image(); i.src = IMG + name + ".png"; img[name] = i; return i; }
  ["tree", "santa"].concat(HATS.map(function (h) { return "snowman-" + h; })).forEach(load);
  P.KINDS.forEach(function (k) { for (var v = 0; v < (k.variants || 1); v++) load("deco-" + k.id + "-" + v); });
  var dot = (function () {
    var c = document.createElement("canvas"); c.width = c.height = 32;
    var g = c.getContext("2d"), r = g.createRadialGradient(16, 16, 0, 16, 16, 16);
    r.addColorStop(0, "#fff"); r.addColorStop(0.4, "#fff"); r.addColorStop(0.62, "rgba(184,204,242,.55)"); r.addColorStop(1, "rgba(184,204,242,0)");
    g.fillStyle = r; g.fillRect(0, 0, 32, 32); return c;
  })();

  var S = {
    W: 0, H: 0, k: 1, groundY: 0, settings: { snowing: true, rate: "normal", piles: true },
    ground: null, surfaces: {}, flakes: [], sparks: [], falling: [], santa: null,
    decor: [], snowmen: [], wind: 0, windTarget: 0, windIn: 0, debt: 0, santaIn: 6, last: 0, pointer: null, running: true
  };

  function saved() {
    try { var v = JSON.parse(localStorage.getItem(STORE) || "null"); return v && Array.isArray(v.decor) ? v : null; } catch (e) { return null; }
  }
  function persist() {
    try { localStorage.setItem(STORE, JSON.stringify({ decor: S.decor, snowmen: S.snowmen })); } catch (e) { /* private mode: keep it in memory only */ }
  }

  /* ---------- layout ---------- */
  function resize() {
    var r = stage.getBoundingClientRect(), dpr = Math.min(2, window.devicePixelRatio || 1);
    var oldW = S.W;
    S.W = r.width; S.H = r.height; S.k = S.H / 560;
    canvas.width = Math.round(S.W * dpr); canvas.height = Math.round(S.H * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var dock = document.getElementById("dock");
    S.groundY = dock ? dock.offsetTop - 4 : S.H - 50;
    S.ground = S.ground && oldW ? P.resized(S.ground, S.W) : seededGround();
  }
  function seededGround() {
    var g = P.pile(S.W, 60 * S.k);
    return { h: g.h.map(function (_, i) { return 3.6 + 1.4 * Math.sin(i / 9) + Math.random(); }), max: g.max };
  }
  function tree() {
    var h = S.H * 0.47;
    return { x: S.W * 0.66, base: S.groundY + 8 * S.k, h: h, w: h * 0.62, ds: h / 290 };
  }
  function slotPoint(d) {
    var t = tree(), s = P.SLOTS[P.kind(d.k).place][d.s];
    return { x: t.x + s.x * t.w, y: t.base - s.y * t.h };
  }

  /* ---------- flakes ---------- */
  function flake(x, y, vx, vy, thrown) {
    var r = thrown ? 1 + Math.random() * 1.4 : 1.2 + Math.pow(Math.random(), 2) * 2.8;
    return { x: x, y: y, vx: vx || 0, vy: vy === undefined ? (22 + r * 11) * (0.8 + Math.random() * 0.3) : vy, r: r,
      a: thrown ? 0.9 : 0.55 + r / 8, ph: Math.random() * 6.28, f: 0.6 + Math.random(), amp: (4 + Math.random() * 10) * r / 3 };
  }
  function cap() { return RATES[S.settings.rate][1] * (REDUCED ? 0.4 : 1); }
  function throwSnow(x, y, vx, vy, n) {
    var room = Math.max(0, cap() + 300 - S.flakes.length);
    for (var i = 0; i < Math.min(n, room); i++) S.flakes.push(flake(x, y, vx + (Math.random() - 0.5) * 120, vy - Math.random() * 100, true));
  }
  function covered(x, y, index, wins) {
    for (var j = 0; j < index; j++) { var r = wins[j].rect; if (x >= r.x && x < r.x + r.w && y >= r.y && y < r.y + r.h) return true; }
    return false;
  }
  /* Frontmost window top the flake crossed this frame (and whose edge is visible), else the floor. */
  function landing(x, y0, y1, wins) {
    if (S.settings.piles) {
      for (var i = 0; i < wins.length; i++) {
        var r = wins[i].rect, s = S.surfaces[wins[i].id];
        if (!s || x < r.x || x >= r.x + r.w) continue;
        var top = r.y - P.heightAt(s.pile, x - r.x);
        if (y0 <= top && y1 >= top && !covered(x, r.y + 1, i, wins)) return s;
      }
    }
    return y1 >= S.groundY - P.heightAt(S.ground, x) ? "ground" : null;
  }
  function stepFlakes(dt, t, wins) {
    S.flakes = S.flakes.filter(function (f) {
      var term = 22 + f.r * 11;
      f.vy = Math.min(term, f.vy + 520 * dt);
      f.vx += (S.wind * (0.6 + f.r * 0.15) - f.vx) * Math.min(1, dt * 1.5);
      var y0 = f.y;
      f.x += (f.vx + Math.sin(t * f.f + f.ph) * f.amp) * dt;
      f.y += f.vy * dt;
      if (f.x < -30 || f.x > S.W + 30 || f.y > S.H + 20) return false;
      if (f.vy <= 0) return true;
      var hit = landing(f.x, y0, f.y, wins);
      if (!hit) return true;
      if (hit === "ground") S.ground = P.addSnow(S.ground, f.r * 0.85, f.x);
      else hit.pile = P.addSnow(hit.pile, f.r * 0.85, f.x - hit.rect.x);
      return false;
    });
  }

  /* ---------- window piles ---------- */
  function syncWindows(wins, dt) {
    var alive = {};
    wins.forEach(function (w) {
      alive[w.id] = true;
      var s = S.surfaces[w.id];
      if (!s) { S.surfaces[w.id] = { pile: P.pile(w.rect.w, Math.min(34 * S.k, w.rect.h * 0.25)), rect: w.rect }; return; }
      var moved = Math.hypot(w.rect.x - s.rect.x, w.rect.y - s.rect.y);
      if (dt > 0 && moved / dt > 1400 * S.k) shakeOff(s);
      if (w.rect.w !== s.rect.w) s.pile = P.resized(s.pile, w.rect.w);
      s.rect = w.rect;
    });
    Object.keys(S.surfaces).forEach(function (id) { if (!alive[id]) delete S.surfaces[id]; });
  }
  function shakeOff(s) {
    Array.prototype.forEach.call(s.pile.h, function (v, i) {
      if (v > 0.5) throwSnow(s.rect.x + P.centerX(i), s.rect.y - v / 2, 0, -40, Math.floor(v / 8) + 1);
    });
    s.pile = P.cleared(s.pile);
  }
  function sweep(dt) {
    var p = S.pointer;
    if (!p || !p.prev) return;
    var vx = (p.x - p.prev.x) / dt, vy = (p.y - p.prev.y) / dt;
    p.prev = { x: p.x, y: p.y };
    if (Math.hypot(vx, vy) < 260) return;
    var surfaces = [{ pile: S.ground, rect: { x: 0, y: S.groundY, w: S.W }, ground: true }].concat(
      S.settings.piles ? Object.keys(S.surfaces).map(function (id) { return S.surfaces[id]; }) : []);
    surfaces.forEach(function (s) {
      var lx = p.x - s.rect.x;
      if (lx < -16 || lx > s.rect.w + 16 || p.y > s.rect.y + 6 || p.y < s.rect.y - P.heightAt(s.pile, lx) - 10) return;
      var res = P.swept(s.pile, lx, 16);
      if (!res.removed.length) return;
      if (s.ground) S.ground = res.pile; else s.pile = res.pile;
      res.removed.forEach(function (c) { throwSnow(s.rect.x + c.x, s.rect.y - c.h * 0.6, vx * 0.35, -(Math.abs(vy) * 0.2 + 80 + Math.random() * 140), Math.max(1, Math.floor(c.h / 5))); });
    });
  }

  /* ---------- snowmen ---------- */
  var GATHER = 64, NEEDED = 110;   // lower than the app so visitors can build one within seconds
  function bestSpot() {
    var best = -1, bestSum = 0;
    for (var x = GATHER; x <= S.W - GATHER; x += 30) { var s = P.gatherable(S.ground, x, GATHER); if (s > bestSum) { bestSum = s; best = x; } }
    return bestSum >= NEEDED ? best : -1;
  }
  function buildSnowman(x, y) {
    var avail = P.gatherable(S.ground, x, GATHER);
    if (avail < NEEDED) { ui.bubble("Not enough snow here yet. Try again in a moment ❄️", x, Math.min(y, S.groundY - 120 * S.k)); return; }
    S.ground = P.swept(S.ground, x, GATHER).pile;
    var h = Math.min(120, 60 + (avail - NEEDED) * 0.08);
    var man = { x: x / S.W, h: h, hat: HATS[Math.floor(Math.random() * HATS.length)], born: S.last };
    S.snowmen = S.snowmen.concat([man]).slice(-10);
    persist();
    ui.bubble("⛄ Snowman built!", x, S.groundY - (h + 60) * S.k);
    ui.refresh();
  }

  /* ---------- Santa ---------- */
  function callSanta() {
    if (S.santa) return;
    var right = Math.random() < 0.5, w = 316 * 0.85 * S.k * 1.1;
    S.santa = { x: right ? -w : S.W + w, y: S.H * (0.12 + Math.random() * 0.12), dir: right ? 1 : -1, w: w, h: w * 110 / 316,
      dropX: tree().x + (Math.random() - 0.5) * 60 * S.k, dropped: false, spark: 0 };
  }
  function stepSanta(dt, t) {
    var s = S.santa;
    if (!s) return;
    s.x += s.dir * 230 * S.k * 1.2 * dt;
    s.spark -= dt;
    if (s.spark <= 0) { s.spark = 0.06; spark(s.x - s.dir * s.w * 0.48, s.y + Math.sin(t * 2.6) * 7 * S.k + 12 * S.k, 4); }
    if (!s.dropped && (s.dir > 0 ? s.x >= s.dropX : s.x <= s.dropX)) { s.dropped = true; dropGift(s.x, s.y); }
    if (s.x < -s.w * 1.2 || s.x > S.W + s.w * 1.2) S.santa = null;
  }
  function dropGift(x, y) {
    var d = P.drawDecoration(S.decor);
    if (!d) { ui.bubble("🎄 The tree is fully decorated! Santa waves hello", tree().x, tree().base - tree().h - 30); return; }
    S.decor = S.decor.concat([d]);
    persist();
    S.falling.push({ d: d, x0: x, y0: y, t: 0 });
    ui.refresh();
  }
  function stepFalling(dt) {
    S.falling = S.falling.filter(function (f) {
      f.t += dt / 2.2;
      if (f.t < 1) return true;
      var p = slotPoint(f.d);
      for (var i = 0; i < 14; i++) spark(p.x, p.y, 14);
      ui.bubble("🎅 Santa dropped off a " + P.kind(f.d.k).title + "!", tree().x, tree().base - tree().h - 30);
      return false;
    });
  }
  function spark(x, y, spread) {
    S.sparks.push({ x: x + (Math.random() - 0.5) * 2 * spread, y: y + (Math.random() - 0.5) * 2 * spread,
      vx: (Math.random() - 0.5) * 20, vy: 8 + Math.random() * 18, r: 1.2 + Math.random() * 1.4, life: 0.9 });
  }

  /* ---------- drawing ---------- */
  function drawPile(p, left, base) {
    [[1.5, "rgba(0,0,0,.13)"], [-1, "rgba(189,207,240,.9)"], [0, "rgba(255,255,255,.97)"]].forEach(function (layer) {
      ctx.beginPath(); P.tracePile(ctx, p, left, base + layer[0]); ctx.fillStyle = layer[1]; ctx.fill();
    });
  }
  function decoImage(d) {
    var k = P.kind(d.k);
    return img["deco-" + d.k + "-" + (k.variants ? d.s % k.variants : 0)];
  }
  function drawDeco(d, x, y, t, angle) {
    var k = P.kind(d.k), im = decoImage(d), sc = tree().ds;
    if (!im || !im.complete) return;
    var w = k.size[0] * sc, h = k.size[1] * sc;
    ctx.save();
    if (d.k === "light" || d.k === "star") ctx.globalAlpha = (d.k === "star" ? 0.9 : 0.72) + 0.28 * Math.sin(t * (2.2 + (d.s % 5) * 0.4));
    ctx.translate(x, y); if (angle) ctx.rotate(angle);
    ctx.drawImage(im, -w / 2, k.place === "under" ? -h : -h / 2, w, h);
    ctx.restore();
  }
  function draw(t) {
    ctx.clearRect(0, 0, S.W, S.H);
    var tr = tree(), s = S.santa;
    if (s && img.santa.complete) {
      ctx.save(); ctx.translate(s.x, s.y + Math.sin(t * 2.6) * 7 * S.k); ctx.scale(s.dir, 1);
      ctx.drawImage(img.santa, -s.w / 2, -s.h / 2, s.w, s.h); ctx.restore();
    }
    if (img.tree.complete) ctx.drawImage(img.tree, tr.x - tr.w / 2, tr.base - tr.h, tr.w, tr.h);
    var landed = S.decor.filter(function (d) { return !S.falling.some(function (f) { return f.d === d; }); });
    landed.filter(function (d) { return P.kind(d.k).place !== "under"; }).forEach(function (d) { var p = slotPoint(d); drawDeco(d, p.x, p.y, t); });
    drawPile(S.ground, 0, S.groundY);
    landed.filter(function (d) { return P.kind(d.k).place === "under"; }).forEach(function (d) { var p = slotPoint(d); drawDeco(d, p.x, p.y, t); });
    S.snowmen.forEach(function (m) {
      var im = img["snowman-" + m.hat]; if (!im || !im.complete) return;
      var grow = m.born === undefined ? 1 : Math.min(1, (t - m.born) / 0.4), pop = grow < 1 ? grow * 1.08 : 1;
      var sc = m.h / 100 * S.k * pop, w = 103.5 * sc, h = 136.5 * sc;
      ctx.drawImage(im, m.x * S.W - w / 2, S.groundY + 4 * S.k - h, w, h);
    });
    if (S.settings.piles) Object.keys(S.surfaces).forEach(function (id) { var sf = S.surfaces[id]; drawPile(sf.pile, sf.rect.x, sf.rect.y); });
    S.falling.forEach(function (f) {
      var p = slotPoint(f.d), e = f.t * f.t;
      drawDeco(f.d, f.x0 + (p.x - f.x0) * e, f.y0 + (p.y - f.y0) * e, t, Math.sin(f.t * 9) * 0.5 * (1 - f.t));
    });
    S.sparks.forEach(function (p) { ctx.globalAlpha = Math.max(0, p.life / 0.9); ctx.fillStyle = "#ffe080"; ctx.beginPath(); ctx.arc(p.x, p.y, p.r, 0, 6.283); ctx.fill(); });
    ctx.globalAlpha = 1;
    S.flakes.forEach(function (f) { ctx.globalAlpha = f.a; ctx.drawImage(dot, f.x - f.r * 1.5, f.y - f.r * 1.5, f.r * 3, f.r * 3); });
    ctx.globalAlpha = 1;
  }

  /* ---------- loop ---------- */
  function frame(now) {
    var t = now / 1000, dt = Math.min(0.05, S.last ? t - S.last : 0);
    S.last = t;
    if (S.running && dt > 0) {
      var wins = ui.windows();
      syncWindows(wins, dt);
      S.windIn -= dt;
      if (S.windIn <= 0) { S.windTarget = (Math.random() - 0.5) * 56; S.windIn = 4 + Math.random() * 6; }
      S.wind += (S.windTarget - S.wind) * Math.min(1, dt * 0.4);
      if (S.settings.snowing) {
        S.debt += RATES[S.settings.rate][0] * (S.W / 860) * (REDUCED ? 0.4 : 1) * dt;
        var n = Math.min(Math.floor(S.debt), Math.max(0, cap() - S.flakes.length));
        S.debt -= Math.floor(S.debt);
        for (var i = 0; i < n; i++) S.flakes.push(flake(Math.random() * (S.W + 40) - 20, -8));
      } else {
        S.ground = P.melted(S.ground, 2.5 * dt);
        Object.keys(S.surfaces).forEach(function (id) { S.surfaces[id].pile = P.melted(S.surfaces[id].pile, 2.5 * dt); });
      }
      stepFlakes(dt, t, wins);
      sweep(dt);
      stepSanta(dt, t);
      stepFalling(dt);
      S.sparks = S.sparks.filter(function (p) { p.x += p.vx * dt; p.y += p.vy * dt; p.life -= dt; return p.life > 0; });
      S.santaIn -= dt;
      if (S.santaIn <= 0) { S.santaIn = 20; if (S.decor.length === 0 || Math.random() < 0.3) callSanta(); }
      draw(t);
    }
    requestAnimationFrame(frame);
  }

  function seedSky() {
    var n = Math.min(cap(), RATES[S.settings.rate][0] * 5);
    for (var i = 0; i < n; i++) S.flakes.push(flake(Math.random() * S.W, Math.random() * S.H * 0.8));
  }

  window.SnowDesk = {
    start: function (uiApi) {
      ui = uiApi;
      var v = saved();
      if (v) { S.decor = v.decor; S.snowmen = (v.snowmen || []).map(function (m) { return { x: m.x, h: m.h, hat: m.hat }; }); }
      resize();
      seedSky();
      new ResizeObserver(resize).observe(stage);
      new IntersectionObserver(function (es) { S.running = es[0].isIntersecting && !document.hidden; }).observe(stage);
      document.addEventListener("visibilitychange", function () { S.running = !document.hidden; S.last = 0; });
      requestAnimationFrame(frame);
    },
    settings: function () { return S.settings; },
    setSettings: function (next) { S.settings = Object.assign({}, S.settings, next); if (!S.settings.piles) S.surfaces = {}; ui.refresh(); },
    clearSnow: function () { S.ground = P.cleared(S.ground); Object.keys(S.surfaces).forEach(function (id) { S.surfaces[id].pile = P.cleared(S.surfaces[id].pile); }); },
    buildSnowmanAt: function (x, y) { buildSnowman(x, y); },
    buildSnowman: function () {
      var x = bestSpot();
      if (x < 0) ui.bubble("Wait for a bit more snow to build a snowman ❄️", S.W / 2, S.groundY - 120 * S.k);
      else buildSnowman(x, S.groundY - 140 * S.k);
    },
    callSanta: callSanta,
    undecorate: function () { S.decor = []; S.falling = []; persist(); ui.refresh(); },
    removeSnowmen: function () { S.snowmen = []; persist(); ui.refresh(); },
    progress: function () { return S.decor.length + "/" + P.CAPACITY; },
    pointer: function (x, y) { S.pointer = { x: x, y: y, prev: S.pointer ? { x: S.pointer.x, y: S.pointer.y } : null }; }
  };
})();
