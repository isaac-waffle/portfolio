/* Figures 5–7: the zeros-vs-ones grid, the shrinking odd/even popcount bias, and the last-two-bits race. */
(function () {
  "use strict";
  var P = window.Primes, q = P.$;

  function comb(n, k) { if (k < 0 || k > n) return 0; var r = 1; for (var i = 1; i <= k; i++) r = r * (n - k + i) / i; return Math.round(r); }
  function fitFont(ctx, txt, g) {
    for (var f = 12; f >= 7; f--) { ctx.font = f + "px Inter, sans-serif"; if (ctx.measureText(txt).width <= g - 3) return; }
  }

  /* ---------- 5. (number of 0s, number of 1s) grid ---------- */
  P.lazy("fig-grid", function (root) {
    var cv = q(root, "canvas"), Ls = q(root, ".L"), out = q(root, ".out"), hv = q(root, ".hv"), leg = q(root, ".leg"), geo = null;
    var S = P.getSieve(), cnt = {}, ex = {};
    for (var n = 2; n < P.LIMIT; n++) if (S[n]) {
      var y = P.popcount(n), x = P.bitLength(n) - y, key = x + "," + y;
      cnt[key] = (cnt[key] || 0) + 1;
      if (!ex[key]) ex[key] = [];
      if (ex[key].length < 6) ex[key].push(n);
    }
    function odds(x, y) { return x + y === 1 ? 1 : comb(x + y - 2, y - 2); }
    function rateAt(L) { var p = 0; for (var y = 1; y <= L; y++) p += cnt[(L - y) + "," + y] || 0; return p / Math.max(1, Math.pow(2, L - 2)); }
    function mode() { return q(root, "input[name=gm]:checked").value; }
    function cellLabel(m, x, y, ctx, px, py, g, mx) {
      var o = odds(x, y), c = cnt[x + "," + y] || 0;
      if (m === "cnt") {
        if (!c) return { t: "0", muted: true };
        ctx.fillStyle = "#378ADD"; ctx.globalAlpha = 0.1 + 0.5 * Math.log(1 + c) / Math.log(1 + mx); ctx.fillRect(px + 1, py + 1, g - 2, g - 2);
        return { t: String(c) };
      }
      if (m === "ratio") {
        if (c) { ctx.fillStyle = "#1D9E75"; ctx.globalAlpha = Math.min(0.6, 0.08 + c / o * 2.5); ctx.fillRect(px + 1, py + 1, g - 2, g - 2); return { t: String(Math.round(c / o * 100)) }; }
        if (o > 0) { ctx.fillStyle = "#E24B4A"; ctx.globalAlpha = 0.18; ctx.fillRect(px + 1, py + 1, g - 2, g - 2); return { t: "0" }; }
        return { t: "–", muted: true };
      }
      if (o < 50) return { t: "·", muted: true };
      var rel = (c / o) / rateAt(x + y);
      ctx.fillStyle = y % 2 ? "#1D9E75" : "#D85A30"; ctx.globalAlpha = Math.min(0.6, Math.abs(rel - 1) * 5 + 0.08); ctx.fillRect(px + 1, py + 1, g - 2, g - 2);
      return { t: (rel >= 1 ? "+" : "") + Math.round((rel - 1) * 100) };
    }
    function draw() {
      var L = +Ls.value, m = mode(), pad = 28, w0 = cv.clientWidth, g = Math.min((w0 - pad - 4) / L, 48), h = Math.round(pad + 8 + L * g);
      var c = P.setupCanvas(cv, h), ctx = c.ctx, tot = 0, mx = 1;
      geo = { pad: pad, g: g, L: L, h: h };
      Object.keys(cnt).forEach(function (k) { var a = k.split(",").map(Number); if (a[0] + a[1] <= L) { tot += cnt[k]; mx = Math.max(mx, cnt[k]); } });
      out.textContent = "up to " + (Math.pow(2, L) - 1).toLocaleString() + " · " + tot.toLocaleString() + " primes";
      ctx.font = "11px Inter, sans-serif"; ctx.fillStyle = P.css("--sub"); ctx.textAlign = "center";
      for (var i = 0; i < L; i++) ctx.fillText(i, pad + i * g + g / 2, h - pad + 14);
      ctx.textAlign = "right";
      for (var j = 1; j <= L; j++) ctx.fillText(j, pad - 4, h - pad - j * g + g / 2 + 4);
      ctx.textAlign = "center"; ctx.fillText("x = number of 0s →", pad + L * g / 2, h - 4);
      ctx.save(); ctx.translate(9, h - pad - L * g / 2); ctx.rotate(-Math.PI / 2); ctx.fillText("y = number of 1s →", 0, 0); ctx.restore();
      var fg = P.css("--text"), mu = P.css("--mute"), line = P.css("--line");
      for (var x = 0; x < L; x++) for (var y = 1; y <= L - x; y++) {
        var px = pad + x * g, py = h - pad - y * g;
        ctx.strokeStyle = line; ctx.lineWidth = 0.6; ctx.strokeRect(px + 0.5, py + 0.5, g - 1, g - 1);
        var lab = cellLabel(m, x, y, ctx, px, py, g, mx);
        ctx.globalAlpha = 1; fitFont(ctx, lab.t, g);
        ctx.fillStyle = lab.muted ? mu : fg; ctx.textAlign = "center"; ctx.textBaseline = "middle";
        ctx.fillText(lab.t, px + g / 2, py + g / 2); ctx.textBaseline = "alphabetic";
      }
      leg.textContent = m === "cnt" ? "Each cell: how many primes have exactly x zeros and y ones. Cells on one diagonal share a bit length."
        : m === "ratio" ? "Each cell: % of the odd numbers in that cell that are prime. Red 0 = odd numbers exist but none is prime. – = no odd numbers at all (the y = 1 row is 1, 10, 100, …)."
        : "Each cell: prime rate vs the average for its bit length, in %. Green rows = odd number of 1s, orange = even. Cells with under 50 odd numbers show ·";
    }
    cv.addEventListener("pointermove", function (e) {
      if (!geo) return;
      var r = cv.getBoundingClientRect(), x = Math.floor((e.clientX - r.left - geo.pad) / geo.g), y = Math.floor((geo.h - geo.pad - (e.clientY - r.top)) / geo.g) + 1;
      if (x < 0 || y < 1 || x + y > geo.L) { hv.textContent = ""; return; }
      var k = x + "," + y, c = cnt[k] || 0;
      hv.textContent = "(" + x + " zeros, " + y + " ones) · " + (x + y) + " bits · " + c.toLocaleString() + " primes of " + comb(x + y - 1, y - 1).toLocaleString() + " numbers"
        + (c && c <= 6 ? " · " + ex[k].map(function (v) { return v + " = " + v.toString(2); }).join(", ") : "");
    });
    if (cv.clientWidth < 560) Ls.value = 14; /* 22 bits is unreadable on a phone; the slider still goes up */
    Ls.addEventListener("input", draw);
    root.querySelectorAll("input[name=gm]").forEach(function (r) { r.addEventListener("change", draw); });
    window.addEventListener("resize", draw);
    draw();
  });

  /* ---------- 6. Odd-vs-even popcount bias by bit length (computed offline up to 26 bits) ---------- */
  P.lazy("fig-parity", function (root) {
    var cv = q(root, "canvas");
    var DATA = [[8, 4.75], [10, 1.778], [12, 1.684], [14, 1.376], [16, 1.388], [18, 1.212], [20, 1.181], [22, 1.126], [24, 1.089], [26, 1.066]];
    function draw() {
      var c = P.setupCanvas(cv, 260), ctx = c.ctx, padL = 44, padB = 28, pw = c.w - padL - 14, ph = c.h - padB - 14;
      var X = function (L) { return padL + (L - 8) / 18 * pw; }, Y = function (v) { return 14 + (5 - v) / 4.2 * ph; };
      ctx.font = "11px Inter, sans-serif"; ctx.fillStyle = P.css("--sub"); ctx.strokeStyle = P.css("--line");
      [1, 2, 3, 4, 5].forEach(function (v) {
        ctx.beginPath(); ctx.moveTo(padL, Y(v)); ctx.lineTo(c.w - 14, Y(v)); ctx.stroke();
        ctx.textAlign = "right"; ctx.fillText(v + "×", padL - 6, Y(v) + 4);
      });
      ctx.textAlign = "center";
      DATA.forEach(function (d) { ctx.fillText(d[0] + " bits", X(d[0]), c.h - 8); });
      ctx.strokeStyle = P.css("--accent"); ctx.lineWidth = 2; ctx.beginPath();
      DATA.forEach(function (d, i) { if (i) ctx.lineTo(X(d[0]), Y(d[1])); else ctx.moveTo(X(d[0]), Y(d[1])); });
      ctx.stroke();
      DATA.forEach(function (d) {
        ctx.fillStyle = P.css("--accent"); ctx.beginPath(); ctx.arc(X(d[0]), Y(d[1]), 4, 0, 7); ctx.fill();
        ctx.fillStyle = P.css("--text"); ctx.fillText(d[1].toFixed(2) + "×", X(d[0]), Y(d[1]) - 10);
      });
    }
    window.addEventListener("resize", draw);
    draw();
  });

  /* ---------- 7. The race between primes ending …01 and …11 ---------- */
  P.lazy("fig-race", function (root) {
    var cv = q(root, "canvas"), Ls = q(root, ".L"), out = q(root, ".out"), hv = q(root, ".hv"), regen = q(root, ".regen");
    var S = P.getSieve(), N = P.LIMIT, geo = null;
    function walk(keep) {
      var xs = [], ys = [], d = 0;
      for (var n = 3; n < N; n += 2) if (keep(n)) { d += (n & 3) === 3 ? 1 : -1; xs.push(n); ys.push(d); }
      return { xs: xs, ys: ys };
    }
    var real = walk(function (n) { return S[n] === 1; }), fake = walk(P.fakeKeep);
    function upto(W, lim) { var lo = 0, hi = W.xs.length; while (lo < hi) { var mid = (lo + hi) >> 1; if (W.xs[mid] < lim) lo = mid + 1; else hi = mid; } return lo; }
    function ahead(W, k) { var a = 0; for (var i = 0; i < k; i++) if (W.ys[i] > 0) a++; return k ? a / k : 0; }
    function draw() {
      var L = +Ls.value, lim = Math.pow(2, L), c = P.setupCanvas(cv, 320), ctx = c.ctx, kA = upto(real, lim), kB = upto(fake, lim);
      out.textContent = "up to " + (lim - 1).toLocaleString();
      q(root, ".ma").textContent = (ahead(real, kA) * 100).toFixed(2) + "%";
      q(root, ".mb").textContent = (ahead(fake, kB) * 100).toFixed(2) + "%";
      var first = "none yet";
      for (var i = 0; i < kA; i++) if (real.ys[i] < 0) { first = real.xs[i].toLocaleString(); break; }
      q(root, ".mc").textContent = first;
      var lo = 0, hi = 1;
      [[real, kA], [fake, kB]].forEach(function (p) { for (var j = 0; j < p[1]; j++) { lo = Math.min(lo, p[0].ys[j]); hi = Math.max(hi, p[0].ys[j]); } });
      var padL = 44, padB = 22, pw = c.w - padL - 8, ph = c.h - padB - 10;
      var X = function (n) { return padL + n / lim * pw; }, Y = function (v) { return 10 + (hi - v) / (hi - lo) * ph; };
      geo = { padL: padL, pw: pw, lim: lim };
      ctx.strokeStyle = P.css("--line"); ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(padL, Y(0)); ctx.lineTo(c.w - 8, Y(0)); ctx.stroke();
      ctx.fillStyle = P.css("--sub"); ctx.font = "11px Inter, sans-serif"; ctx.textAlign = "right";
      [hi, 0, lo].forEach(function (v) { ctx.fillText(Math.round(v), padL - 6, Y(v) + 4); });
      ctx.textAlign = "center";
      for (var t = 0; t <= 4; t++) { var nn = lim * t / 4; ctx.fillText(Math.round(nn).toLocaleString(), Math.min(c.w - 30, Math.max(padL + 20, X(nn))), c.h - 6); }
      [[fake, kB, "#D85A30"], [real, kA, "#378ADD"]].forEach(function (p) {
        var W = p[0], k = p[1], step = Math.max(1, Math.floor(k / (pw * 2)));
        ctx.strokeStyle = p[2]; ctx.lineWidth = 1.4; ctx.beginPath();
        for (var j = 0; j < k; j += step) { if (j) ctx.lineTo(X(W.xs[j]), Y(W.ys[j])); else ctx.moveTo(X(W.xs[j]), Y(W.ys[j])); }
        ctx.stroke();
      });
      ctx.fillStyle = "#E24B4A";
      for (var r = 0; r < kA; r++) if (real.ys[r] < 0) { ctx.beginPath(); ctx.arc(X(real.xs[r]), Y(real.ys[r]), 2.5, 0, 7); ctx.fill(); }
    }
    cv.addEventListener("pointermove", function (e) {
      if (!geo) return;
      var r = cv.getBoundingClientRect(), n = (e.clientX - r.left - geo.padL) / geo.pw * geo.lim;
      if (n < 3) return;
      var i = Math.max(0, upto(real, n) - 1), j = Math.max(0, upto(fake, n) - 1), p = real.xs[i];
      hv.textContent = "≈ " + Math.round(n).toLocaleString() + " · real lead " + real.ys[i] + " (last prime " + p.toLocaleString() + " = …" + p.toString(2).slice(-6) + ") · fake lead " + fake.ys[j];
    });
    Ls.addEventListener("input", draw);
    regen.addEventListener("click", function () { fake = walk(P.fakeKeep); draw(); });
    window.addEventListener("resize", draw);
    draw();
  });
})();
