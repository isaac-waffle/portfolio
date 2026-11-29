/* Figures 1–4: Ulam spiral, bit map, primes on a hypercube, real vs fake primes in 20 bits. */
(function () {
  "use strict";
  var P = window.Primes, q = P.$;

  /* ---------- 1. Ulam spiral ---------- */
  P.lazy("fig-spiral", function (root) {
    var cv = q(root, "canvas"), sz = q(root, ".sz"), out = q(root, ".out"), hv = q(root, ".hv"), grid = null, side = 0;
    var S = P.getSieve();
    function spiral(s) {
      var g = new Int32Array(s * s), x = (s - 1) / 2, y = x, n = 1, step = 1, dx = 1, dy = 0;
      g[y * s + x] = 1;
      while (n < s * s) {
        for (var r = 0; r < 2; r++) {
          for (var k = 0; k < step && n < s * s; k++) { x += dx; y += dy; n++; g[y * s + x] = n; }
          var t = dx; dx = dy; dy = -t;
        }
        step++;
      }
      return g;
    }
    function draw() {
      side = +sz.value; grid = spiral(side);
      var c = P.setupCanvas(cv), cell = c.w / side, fg = P.css("--text"), acc = P.css("--accent"), cnt = 0;
      for (var i = 0; i < grid.length; i++) {
        var n = grid[i], x = i % side, y = (i / side) | 0;
        if (n === 1) { c.ctx.fillStyle = acc; c.ctx.fillRect(x * cell, y * cell, Math.max(cell, 2), Math.max(cell, 2)); }
        else if (S[n]) { cnt++; c.ctx.fillStyle = fg; c.ctx.fillRect(x * cell, y * cell, Math.max(cell, 1), Math.max(cell, 1)); }
      }
      out.textContent = side + " × " + side + " · " + cnt.toLocaleString() + " primes";
    }
    cv.addEventListener("pointermove", function (e) {
      var r = cv.getBoundingClientRect(), cell = r.width / side;
      var x = Math.floor((e.clientX - r.left) / cell), y = Math.floor((e.clientY - r.top) / cell);
      if (x < 0 || y < 0 || x >= side || y >= side) return;
      var n = grid[y * side + x];
      hv.textContent = n.toLocaleString() + " = " + n.toString(2) + (S[n] ? " · prime" : "");
    });
    sz.addEventListener("input", draw);
    window.addEventListener("resize", draw);
    draw();
  });

  /* ---------- 2. Bit map ---------- */
  P.lazy("fig-bitmap", function (root) {
    var bm = q(root, ".bm"), bar = q(root, ".bar"), mx = q(root, ".mx"), out = q(root, ".out"), hv = q(root, ".hv"), list = [];
    var S = P.getSieve();
    function draw() {
      var N = +mx.value, bits = P.bitLength(N);
      list = [];
      for (var n = 2; n <= N; n++) if (S[n]) list.push(n);
      out.textContent = "2 – " + N.toLocaleString() + " · " + list.length.toLocaleString() + " primes";
      var c = P.setupCanvas(bm, 360), cw = c.w / bits, rh = c.h / list.length, ones = new Array(bits).fill(0);
      c.ctx.fillStyle = P.css("--text");
      list.forEach(function (n, r) {
        for (var b = 0; b < bits; b++) if ((n >> b) & 1) { ones[b]++; c.ctx.fillRect((bits - 1 - b) * cw, r * rh, cw - 1, Math.max(rh, 0.6)); }
      });
      var d = P.setupCanvas(bar, 140), ch = 118;
      d.ctx.font = "11px Inter, sans-serif"; d.ctx.textAlign = "center";
      for (var b = 0; b < bits; b++) {
        var col = bits - 1 - b, p = ones[b] / list.length, h = p * ch;
        d.ctx.fillStyle = P.css("--accent"); d.ctx.fillRect(col * cw + 2, ch - h, cw - 4, h);
        d.ctx.fillStyle = P.css("--sub"); d.ctx.fillText("2^" + b, col * cw + cw / 2, 136);
        if (cw > 30) d.ctx.fillText(Math.round(p * 100) + "%", col * cw + cw / 2, Math.max(ch - h - 4, 11));
      }
      d.ctx.strokeStyle = P.css("--mute"); d.ctx.setLineDash([4, 4]);
      d.ctx.beginPath(); d.ctx.moveTo(0, ch / 2); d.ctx.lineTo(d.w, ch / 2); d.ctx.stroke(); d.ctx.setLineDash([]);
    }
    bm.addEventListener("pointermove", function (e) {
      var r = bm.getBoundingClientRect(), n = list[Math.floor((e.clientY - r.top) / r.height * list.length)];
      if (n) hv.textContent = n.toLocaleString() + " = " + n.toString(2);
    });
    mx.addEventListener("input", draw);
    window.addEventListener("resize", draw);
    draw();
  });

  /* Hypercube projection shared by figures 3 and 4: bit i is axis i, squashed into 3D. */
  function axes(k) {
    if (k === 2) return [[1, 0, 0], [0, 1, 0]];
    if (k === 3) return [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
    var r = [];
    for (var i = 0; i < k; i++) { var t = Math.PI * i / k; r.push([Math.cos(t), Math.sin(t), i % 2 ? 0.45 : -0.45]); }
    return r;
  }
  function place(list, k) {
    var D = axes(k), c = D.reduce(function (s, v) { return [s[0] + v[0] / 2, s[1] + v[1] / 2, s[2] + v[2] / 2]; }, [0, 0, 0]);
    var pos = new Float32Array(list.length * 3), R = 1;
    list.forEach(function (n, j) {
      var x = -c[0], y = -c[1], z = -c[2];
      for (var i = 0; i < k; i++) if ((n >> i) & 1) { x += D[i][0]; y += D[i][1]; z += D[i][2]; }
      pos[j * 3] = x; pos[j * 3 + 1] = y; pos[j * 3 + 2] = z; R = Math.max(R, Math.hypot(x, y, z));
    });
    return { pos: pos, R: R };
  }
  function project(G, st, w, h, scale) {
    var cy = Math.cos(st.ay), sy = Math.sin(st.ay), cx = Math.cos(st.ax), sx = Math.sin(st.ax);
    var sc = Math.min(w, h) * scale / G.R, out = new Float32Array(G.pos.length);
    for (var j = 0; j < G.pos.length; j += 3) {
      var x = G.pos[j], y = G.pos[j + 1], z = G.pos[j + 2], x1 = x * cy + z * sy, z1 = -x * sy + z * cy;
      out[j] = w / 2 + x1 * sc; out[j + 1] = h / 2 - (y * cx - z1 * sx) * sc; out[j + 2] = y * sx + z1 * cx;
    }
    return out;
  }
  window.Primes.cube = { place: place, project: project };

  /* ---------- 3. Primes on a k-dimensional cube ---------- */
  P.lazy("fig-cube", function (root, vis) {
    var cv = q(root, "canvas"), kS = q(root, ".k"), out = q(root, ".out"), hv = q(root, ".hv"), spin = q(root, ".spin");
    var S = P.getSieve(), st = { ay: 0.6, ax: -0.45, dragging: false, run: true }, K, list, G, E, pr, hover = -1;
    function build() {
      K = +kS.value;
      var top = Math.min((1 << K) - 1, 10000), idx = new Map();
      list = [];
      for (var n = 2; n <= top; n++) if (S[n]) { idx.set(n, list.length); list.push(n); }
      G = place(list, K); E = [];
      list.forEach(function (n, a) {
        for (var i = 0; i < K; i++) { var m = n ^ (1 << i); if (m > n && idx.has(m)) E.push([a, idx.get(m)]); }
      });
      out.textContent = "k = " + K + " · 2 – " + top.toLocaleString() + " · " + list.length.toLocaleString() + " primes · " + E.length.toLocaleString() + " links";
      hover = -1; hv.textContent = "";
    }
    function draw() {
      var c = P.setupCanvas(cv), ctx = c.ctx, acc = P.css("--accent"), big = K >= 10;
      pr = project(G, st, c.w, c.h, 0.44);
      ctx.strokeStyle = P.css("--sub"); ctx.lineWidth = big ? 0.3 : 0.9; ctx.globalAlpha = big ? 0.14 : 0.5; ctx.beginPath();
      E.forEach(function (e) { ctx.moveTo(pr[e[0] * 3], pr[e[0] * 3 + 1]); ctx.lineTo(pr[e[1] * 3], pr[e[1] * 3 + 1]); });
      ctx.stroke(); ctx.globalAlpha = 1;
      if (hover >= 0) {
        ctx.strokeStyle = acc; ctx.lineWidth = 2; ctx.beginPath();
        E.forEach(function (e) { if (e[0] === hover || e[1] === hover) { ctx.moveTo(pr[e[0] * 3], pr[e[0] * 3 + 1]); ctx.lineTo(pr[e[1] * 3], pr[e[1] * 3 + 1]); } });
        ctx.stroke();
      }
      var rad = K <= 4 ? 7 : K <= 6 ? 5 : K <= 8 ? 3.5 : K <= 11 ? 2.2 : 1.6;
      ctx.font = "12px Inter, sans-serif"; ctx.textBaseline = "middle";
      list.forEach(function (n, i) {
        ctx.fillStyle = P.PAL[Math.max(0, Math.min(6, P.bitLength(n) - K + 6))];
        ctx.beginPath(); ctx.arc(pr[i * 3], pr[i * 3 + 1], i === hover ? rad + 4 : rad, 0, 7); ctx.fill();
        if (K <= 5) { ctx.fillStyle = P.css("--text"); ctx.fillText(n + " (" + n.toString(2).padStart(K, "0") + ")", pr[i * 3] + rad + 4, pr[i * 3 + 1]); }
      });
    }
    P.draggable(cv, st, function (e) {
      if (!pr) return;
      var r = cv.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top, best = -1, bd = 80;
      for (var i = 0; i < list.length; i++) { var dd = Math.pow(pr[i * 3] - mx, 2) + Math.pow(pr[i * 3 + 1] - my, 2); if (dd < bd) { bd = dd; best = i; } }
      hover = best;
      if (best < 0) return;
      var n = list[best], nb = E.filter(function (e2) { return e2[0] === best || e2[1] === best; })
        .map(function (e2) { return list[e2[0] === best ? e2[1] : e2[0]]; }).sort(function (a, b) { return a - b; });
      hv.textContent = n + " = " + n.toString(2) + " · " + (nb.length ? nb.length + " neighbour primes: " + nb.slice(0, 8).join(", ") + (nb.length > 8 ? " …" : "") : "isolated: every one-bit flip is composite");
    });
    spin.addEventListener("click", function () { st.run = !st.run; spin.textContent = st.run ? "Pause" : "Rotate"; });
    kS.addEventListener("input", build);
    build();
    P.animate(vis, function () { if (st.run && !st.dragging) st.ay += 0.004; draw(); });
  });

  /* ---------- 4. Real vs fake primes, 20 bits ---------- */
  P.lazy("fig-fake", function (root, vis) {
    var K = 20, LIM = 1000000, S = P.getSieve(), st = { ay: 0.6, ax: -0.45, dragging: false, run: true };
    var cA = q(root, ".a"), cB = q(root, ".b"), m3 = q(root, ".m3"), spin = q(root, ".spin"), regen = q(root, ".regen");
    var M3 = [[226, 75, 74], [55, 138, 221], [29, 158, 117]];
    function rgb(hex) { return [parseInt(hex.slice(1, 3), 16), parseInt(hex.slice(3, 5), 16), parseInt(hex.slice(5, 7), 16)]; }
    var PALRGB = P.PAL.map(rgb);
    function make(list) {
      var G = place(list, K), A = new Uint8Array(list.length), B = new Uint8Array(list.length), set = new Set(list), deg = 0, iso = 0;
      list.forEach(function (n, j) {
        A[j] = P.altMod3(n); B[j] = Math.max(0, Math.min(6, P.bitLength(n) - 14));
        var d = 0;
        for (var i = 0; i < K; i++) if (set.has(n ^ (1 << i))) d++;
        deg += d; if (!d) iso++;
      });
      return { list: list, G: G, A: A, B: B, deg: deg / list.length, iso: iso / list.length };
    }
    function fakeList() { var out = [2]; for (var n = 3; n <= LIM; n += 2) if (P.fakeKeep(n)) out.push(n); return out; }
    var real = []; for (var n = 2; n <= LIM; n++) if (S[n]) real.push(n);
    var GA = make(real), GB = make(fakeList());
    function label() {
      var f = function (g) { return g.list.length.toLocaleString() + " · avg neighbours " + g.deg.toFixed(3) + " · isolated " + (g.iso * 100).toFixed(1) + "%"; };
      q(root, ".la").textContent = "Real primes · " + f(GA);
      q(root, ".lb").textContent = "Fake primes · " + f(GB);
      q(root, ".leg").textContent = m3.checked ? "Red = alternating bit sum ≡ 0 (mod 3), blue ≡ 1, green ≡ 2. Red holds only the prime 3." : "Colour = bit length (blue → violet = larger numbers).";
    }
    function draw(cv, g) {
      var c = P.setupCanvas(cv), w = Math.round(c.w * c.dpr), h = Math.round(c.h * c.dpr);
      var img = c.ctx.createImageData(w, h), buf = img.data, pr = project(g.G, st, w, h, 0.46), useM3 = m3.checked;
      for (var j = 0; j < g.list.length; j++) {
        var px = pr[j * 3] | 0, py = pr[j * 3 + 1] | 0;
        if (px < 0 || py < 0 || px >= w || py >= h) continue;
        var col = useM3 ? M3[g.A[j]] : PALRGB[g.B[j]], k = (py * w + px) * 4;
        buf[k] = col[0]; buf[k + 1] = col[1]; buf[k + 2] = col[2]; buf[k + 3] = Math.min(255, buf[k + 3] + 110);
      }
      c.ctx.putImageData(img, 0, 0);
    }
    P.draggable(cA, st); P.draggable(cB, st);
    spin.addEventListener("click", function () { st.run = !st.run; spin.textContent = st.run ? "Pause" : "Rotate"; });
    regen.addEventListener("click", function () { GB = make(fakeList()); label(); });
    m3.addEventListener("change", label);
    label();
    P.animate(vis, function () { if (st.run && !st.dragging) st.ay += 0.004; draw(cA, GA); draw(cB, GB); });
  });
})();
