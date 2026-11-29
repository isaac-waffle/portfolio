/* SnowDesk web demo: snow physics. A browser port of the macOS app's SnowCore module.
   Coordinates are canvas pixels with y growing downward. Piles are immutable: every change returns a new pile. */
(function () {
  "use strict";

  var COL = 4;          // column width of a snow pile, px
  var REPOSE = 1.6;     // height step to a neighbour at which new snow slides instead of sticking

  function pile(width, maxHeight) {
    return { h: new Float32Array(Math.max(1, Math.ceil(width / COL))), max: maxHeight };
  }
  function column(p, x) { var i = Math.floor(x / COL); return x >= 0 && i < p.h.length ? i : -1; }
  function heightAt(p, x) { var i = column(p, x); return i < 0 ? 0 : p.h[i]; }
  function centerX(i) { return (i + 0.5) * COL; }

  /* Walks downhill from `start`; each step goes to a strictly lower column, so it always ends. -1 = slid off an edge. */
  function restingColumn(h, start) {
    var i = start;
    for (var n = 0; n <= h.length; n++) {
      var left = i > 0 ? h[i - 1] : 0, right = i < h.length - 1 ? h[i + 1] : 0;
      if (h[i] - Math.min(left, right) < REPOSE) return i;
      var target = (left < right || (left === right && i % 2 === 0)) ? i - 1 : i + 1;
      if (target < 0 || target >= h.length) return -1;
      i = target;
    }
    return i;
  }

  function addSnow(p, amount, x) {
    var start = column(p, x);
    if (amount <= 0 || start < 0) return p;
    var rest = restingColumn(p.h, start);
    if (rest < 0) return p;
    var h = Float32Array.from(p.h);
    h[rest] = Math.min(p.max, h[rest] + amount);
    return { h: h, max: p.max };
  }

  function resized(p, width) {
    var h = new Float32Array(Math.max(1, Math.ceil(width / COL)));
    h.set(p.h.subarray(0, Math.min(h.length, p.h.length)));
    return { h: h, max: p.max };
  }

  function melted(p, amount) { return { h: p.h.map(function (v) { return Math.max(0, v - amount); }), max: p.max }; }
  function cleared(p) { return { h: new Float32Array(p.h.length), max: p.max }; }
  function total(p) { return p.h.reduce(function (a, b) { return a + b; }, 0); }

  /* Removes snow within `radius` of x; returns the new pile and what was removed (to throw as flakes). */
  function swept(p, x, radius) {
    var removed = [];
    var h = p.h.map(function (v, i) {
      if (v > 0.3 && Math.abs(centerX(i) - x) <= radius) { removed.push({ x: centerX(i), h: v }); return 0; }
      return v;
    });
    return { pile: { h: h, max: p.max }, removed: removed };
  }

  function gatherable(p, x, radius) {
    var sum = 0;
    for (var i = 0; i < p.h.length; i++) if (Math.abs(centerX(i) - x) <= radius) sum += p.h[i];
    return sum;
  }

  /* Path through the column tops, one closed mound per run of snowy columns (matches the app's PileNode). */
  function tracePile(ctx, p, left, base, visible) {
    var shown = Array.prototype.map.call(p.h, function (v, i) { return (!visible || visible[i]) && v > 0.3 ? v : 0; });
    var i = 0;
    while (i < shown.length) {
      if (!shown[i]) { i++; continue; }
      var j = i;
      while (j + 1 < shown.length && shown[j + 1]) j++;
      var x0 = left + i * COL, x1 = left + (j + 1) * COL;
      ctx.moveTo(x0, base);
      ctx.lineTo(x0, base - shown[i] * 0.5);
      for (var k = i + 1; k <= j; k++) {
        var px = left + centerX(k - 1), py = base - shown[k - 1], cx = left + centerX(k), cy = base - shown[k];
        ctx.quadraticCurveTo(px, py, (px + cx) / 2, (py + cy) / 2);
      }
      ctx.quadraticCurveTo(left + centerX(j), base - shown[j], x1, base - shown[j] * 0.5);
      ctx.lineTo(x1, base);
      ctx.closePath();
      i = j + 1;
    }
  }

  /* Tree layout, identical to the app's TreeLayout: x is a fraction of tree width from the centre, y of height from the base. */
  var TIER = function (i) { return { bottom: 0.1 + i * 0.13, half: 0.5 - i * 0.07 }; };
  var BRANCHES = (function () {
    var rows = [];
    for (var i = 0; i < 6; i++) rows.push([TIER(i).bottom + 0.035, TIER(i).half * 0.75, 7 - i]);
    [4, 3, 3, 2].forEach(function (count, i) { rows.push([TIER(i).bottom + 0.11, TIER(i).half * 0.5, count]); });
    var out = [];
    rows.forEach(function (r) {
      for (var k = 0; k < r[2]; k++) out.push({ x: r[2] === 1 ? 0 : -r[1] + 2 * r[1] * k / (r[2] - 1), y: r[0] });
    });
    return out;
  })();
  var SLOTS = { top: [{ x: 0, y: 1 }], branch: BRANCHES, under: [-0.42, -0.3, -0.18, 0.18, 0.3, 0.42].map(function (x) { return { x: x, y: 0 }; }) };

  var KINDS = [
    { id: "redBall", title: "red ornament", w: 12, place: "branch", size: [20, 22] },
    { id: "goldBall", title: "gold ornament", w: 10, place: "branch", size: [20, 22] },
    { id: "blueBall", title: "blue ornament", w: 9, place: "branch", size: [20, 22] },
    { id: "silverBall", title: "silver ornament", w: 7, place: "branch", size: [20, 22] },
    { id: "light", title: "twinkle light", w: 18, place: "branch", size: [18, 18], variants: 5 },
    { id: "candyCane", title: "candy cane", w: 9, place: "branch", size: [18, 26] },
    { id: "bell", title: "bell", w: 9, place: "branch", size: [22, 22] },
    { id: "bow", title: "bow", w: 8, place: "branch", size: [22, 22] },
    { id: "star", title: "tree-top star", w: 6, place: "top", size: [50, 50] },
    { id: "gift", title: "gift box", w: 12, place: "under", size: [32, 30], variants: 4 }
  ];
  var CAPACITY = SLOTS.top.length + SLOTS.branch.length + SLOTS.under.length;

  function kind(id) { return KINDS.filter(function (k) { return k.id === id; })[0]; }
  function freeSlots(decor, place) {
    var used = decor.filter(function (d) { return kind(d.k).place === place; }).map(function (d) { return d.s; });
    return SLOTS[place].map(function (_, i) { return i; }).filter(function (i) { return used.indexOf(i) < 0; });
  }
  /* Weighted random pick among kinds that still have room; null when the tree is full. */
  function drawDecoration(decor) {
    var options = KINDS.filter(function (k) { return freeSlots(decor, k.place).length; });
    var totalW = options.reduce(function (a, k) { return a + k.w; }, 0);
    if (!totalW) return null;
    var roll = Math.random() * totalW, pick = options[options.length - 1];
    for (var i = 0; i < options.length; i++) { if (roll < options[i].w) { pick = options[i]; break; } roll -= options[i].w; }
    var free = freeSlots(decor, pick.place);
    return { k: pick.id, s: free[Math.floor(Math.random() * free.length)] };
  }

  window.SnowPhysics = {
    COL: COL, pile: pile, heightAt: heightAt, centerX: centerX, addSnow: addSnow, resized: resized, melted: melted,
    cleared: cleared, total: total, swept: swept, gatherable: gatherable, tracePile: tracePile,
    TIER: TIER, SLOTS: SLOTS, KINDS: KINDS, CAPACITY: CAPACITY, kind: kind, drawDecoration: drawDecoration
  };
})();
