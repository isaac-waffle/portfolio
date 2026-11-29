/* Shared helpers for the Primes in Binary page: one sieve, theme colours, canvas setup,
   pointer dragging, and lazy start so each figure only does work once it scrolls into view. */
(function () {
  "use strict";
  var MAX_BITS = 22, LIMIT = 1 << MAX_BITS;
  var sieve = null;

  function getSieve() {
    if (sieve) return sieve;
    var s = new Uint8Array(LIMIT).fill(1);
    s[0] = 0; s[1] = 0;
    for (var i = 2; i * i < LIMIT; i++) if (s[i]) for (var j = i * i; j < LIMIT; j += i) s[j] = 0;
    sieve = s;
    return s;
  }

  function popcount(n) { var c = 0; while (n) { n &= n - 1; c++; } return c; }
  function bitLength(n) { return 32 - Math.clz32(n); }
  /* even-position ones minus odd-position ones, mod 3 (equals n mod 3) */
  function altMod3(n) {
    var a = 0, i = 0;
    while (n) { if (n & 1) a += (i % 2 ? -1 : 1); n >>>= 1; i++; }
    return ((a % 3) + 3) % 3;
  }

  var SMALL = null, DENS = 1;
  function smallPrimes() {
    if (SMALL) return SMALL;
    var s = getSieve(), out = [];
    for (var q = 2; q < 100; q++) if (s[q]) out.push(q);
    DENS = out.reduce(function (d, q) { return d * (1 - 1 / q); }, 1);
    SMALL = out;
    return out;
  }
  /* "Fake primes": keep the numbers no prime below 100 divides, then thin them at random
     to the density primes have near n. Anything primes share with these is a sieve effect. */
  function isFakeCandidate(n) {
    var qs = smallPrimes();
    for (var k = 0; k < qs.length; k++) if (n % qs[k] === 0) return n === qs[k];
    return true;
  }
  function fakeKeep(n) {
    if (n < 100) return getSieve()[n] === 1;
    return isFakeCandidate(n) && Math.random() < 1 / (DENS * Math.log(n));
  }

  function css(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "#888";
  }
  var PAL = ["#378ADD", "#1D9E75", "#639922", "#BA7517", "#D85A30", "#D4537E", "#7F77DD"];

  function setupCanvas(cv, h) {
    var d = Math.min(window.devicePixelRatio || 1, 2), w = cv.clientWidth;
    if (h) cv.style.height = h + "px";
    var hh = h || cv.clientHeight;
    if (cv.width !== Math.round(w * d) || cv.height !== Math.round(hh * d)) {
      cv.width = Math.round(w * d); cv.height = Math.round(hh * d);
    }
    var ctx = cv.getContext("2d");
    ctx.setTransform(d, 0, 0, d, 0, 0);
    ctx.clearRect(0, 0, w, hh);
    return { ctx: ctx, w: w, h: hh, dpr: d };
  }

  /* Drag to rotate with mouse or touch. state = {ay, ax, dragging} */
  function draggable(el, state, onMove) {
    var last = null;
    el.addEventListener("pointerdown", function (e) {
      last = [e.clientX, e.clientY]; state.dragging = true;
      try { el.setPointerCapture(e.pointerId); } catch (err) { /* capture is optional */ }
    });
    el.addEventListener("pointermove", function (e) {
      if (!last) { if (onMove) onMove(e); return; }
      state.ay += (e.clientX - last[0]) * 0.01;
      state.ax += (e.clientY - last[1]) * 0.01;
      last = [e.clientX, e.clientY];
    });
    var end = function () { last = null; state.dragging = false; };
    el.addEventListener("pointerup", end);
    el.addEventListener("pointercancel", end);
  }

  /* Run init once the figure is near the viewport; keep a visibility flag for animation loops. */
  function lazy(id, init) {
    var el = document.getElementById(id);
    if (!el) return;
    var vis = { on: false, started: false };
    var start = function () {
      if (vis.started) return;
      vis.started = true;
      try { init(el, vis); } catch (err) {
        console.error("Figure " + id + " failed:", err);
        el.insertAdjacentHTML("beforeend", '<p class="err">This figure could not load in your browser.</p>');
      }
    };
    if (!("IntersectionObserver" in window)) { vis.on = true; start(); return; }
    new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { vis.on = en.isIntersecting; if (en.isIntersecting) start(); });
    }, { rootMargin: "200px" }).observe(el);
  }

  /* requestAnimationFrame loop that only draws while the figure is on screen. */
  function animate(vis, step) {
    var tick = function () { if (vis.on) step(); requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }

  window.Primes = {
    MAX_BITS: MAX_BITS, LIMIT: LIMIT, getSieve: getSieve, popcount: popcount, bitLength: bitLength,
    altMod3: altMod3, smallPrimes: smallPrimes, fakeKeep: fakeKeep, css: css, PAL: PAL,
    setupCanvas: setupCanvas, draggable: draggable, lazy: lazy, animate: animate,
    $: function (root, sel) { return root.querySelector(sel); }
  };
})();
