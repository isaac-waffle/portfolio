/* SnowDesk web demo: the fake desktop. Draggable windows, the ❄ menu-bar menu, speech bubbles and ⌥/Alt-click. */
(function () {
  "use strict";
  var stage = document.getElementById("desk");
  var D = window.SnowDesk;
  var wins = Array.prototype.slice.call(stage.querySelectorAll(".win"));
  var menu = document.getElementById("snowMenu");
  var menuBtn = document.getElementById("snowMenuBtn");
  var z = 10;

  function local(e) { var r = stage.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }

  /* Front-to-back list of window rectangles in stage coordinates. */
  function windows() {
    return wins.slice().sort(function (a, b) { return (+b.style.zIndex || 0) - (+a.style.zIndex || 0); })
      .map(function (el) { return { id: el.id, rect: { x: el.offsetLeft, y: el.offsetTop, w: el.offsetWidth, h: el.offsetHeight } }; });
  }

  wins.forEach(function (el) {
    el.style.zIndex = ++z;
    el.addEventListener("pointerdown", function () { el.style.zIndex = ++z; });
    var bar = el.querySelector(".bar");
    bar.addEventListener("pointerdown", function (e) {
      if (e.button !== 0) return;
      e.preventDefault();
      var start = local(e), ox = el.offsetLeft, oy = el.offsetTop;
      bar.setPointerCapture(e.pointerId);
      function move(ev) {
        var p = local(ev);
        var x = Math.max(-el.offsetWidth + 60, Math.min(stage.clientWidth - 60, ox + p.x - start.x));
        var y = Math.max(24, Math.min(stage.clientHeight - 60, oy + p.y - start.y));
        el.style.left = x + "px"; el.style.top = y + "px";
      }
      function up() { bar.removeEventListener("pointermove", move); bar.removeEventListener("pointerup", up); bar.removeEventListener("pointercancel", up); }
      bar.addEventListener("pointermove", move);
      bar.addEventListener("pointerup", up);
      bar.addEventListener("pointercancel", up);
    });
  });

  stage.addEventListener("pointermove", function (e) { var p = local(e); D.pointer(p.x, p.y); });
  stage.addEventListener("pointerdown", function (e) {
    if (!e.altKey || e.target.closest(".win,.dock,.menubar,.menu")) return;
    e.preventDefault();
    var p = local(e);
    D.buildSnowmanAt(p.x, p.y);
  });

  function bubble(text, x, y) {
    var b = document.createElement("div");
    b.className = "bubble";
    b.textContent = text;
    stage.appendChild(b);
    var w = b.offsetWidth;
    b.style.left = Math.min(Math.max(x - w / 2, 8), stage.clientWidth - w - 8) + "px";
    b.style.top = Math.min(Math.max(y, 34), stage.clientHeight - 90) + "px";
    requestAnimationFrame(function () { b.classList.add("on"); });
    setTimeout(function () { b.classList.remove("on"); b.classList.add("off"); }, 3000);
    setTimeout(function () { b.remove(); }, 3700);
  }

  /* ---------- ❄ menu (mirrors the macOS app's menu) ---------- */
  function item(label, action, opts) {
    var o = opts || {};
    var b = document.createElement("button");
    b.type = "button";
    b.className = "mi" + (o.on ? " on" : "") + (o.sub ? " sub" : "");
    b.disabled = !!o.disabled;
    b.innerHTML = "<span>" + label + "</span>" + (o.key ? "<kbd>" + o.key + "</kbd>" : "");
    if (action) b.addEventListener("click", function () { action(); render(); });
    return b;
  }
  function sep() { var h = document.createElement("hr"); return h; }
  function render() {
    var s = D.settings();
    menu.innerHTML = "";
    [
      item(s.snowing ? "Stop Snow" : "Let It Snow", function () { D.setSettings({ snowing: !s.snowing }); }, { key: "⌘S" }),
      item("Snowfall", null, { disabled: true }),
      item("Light", function () { D.setSettings({ rate: "light" }); }, { on: s.rate === "light", sub: true }),
      item("Normal", function () { D.setSettings({ rate: "normal" }); }, { on: s.rate === "normal", sub: true }),
      item("Blizzard", function () { D.setSettings({ rate: "heavy" }); }, { on: s.rate === "heavy", sub: true }),
      item("Pile Snow on Windows", function () { D.setSettings({ piles: !s.piles }); }, { on: s.piles }),
      item("Clear Fallen Snow", D.clearSnow, { key: "⌘C" }),
      sep(),
      item("Build a Snowman (⌥-click the desktop)", D.buildSnowman, { key: "⌘N" }),
      item("Call Santa 🎅", D.callSanta),
      item("🎄 Tree ornaments " + D.progress(), null, { disabled: true }),
      item("Undecorate the Tree", D.undecorate),
      item("Remove All Snowmen", D.removeSnowmen)
    ].forEach(function (n) { menu.appendChild(n); });
  }
  function toggleMenu(open) {
    var show = open === undefined ? menu.hidden : open;
    menu.hidden = !show;
    menuBtn.setAttribute("aria-expanded", String(show));
    if (show) render();
  }
  menuBtn.addEventListener("click", function (e) { e.stopPropagation(); toggleMenu(); });
  document.addEventListener("click", function (e) { if (!menu.hidden && !e.target.closest("#snowMenu")) toggleMenu(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") toggleMenu(false); });

  /* Buttons under the desktop, for touch screens without ⌥. */
  document.querySelectorAll("[data-act]").forEach(function (b) {
    b.addEventListener("click", function () {
      var act = b.getAttribute("data-act");
      if (act === "santa") D.callSanta();
      if (act === "snowman") D.buildSnowman();
      if (act === "blizzard") D.setSettings({ rate: D.settings().rate === "heavy" ? "normal" : "heavy" });
      if (act === "clear") D.clearSnow();
      syncButtons();
    });
  });
  function syncButtons() {
    var b = document.querySelector('[data-act="blizzard"]');
    if (b) b.setAttribute("aria-pressed", String(D.settings().rate === "heavy"));
    var p = document.getElementById("ornCount");
    if (p) p.textContent = D.progress();
  }

  var clock = document.getElementById("clock");
  function tick() {
    if (clock) clock.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  tick();
  setInterval(tick, 30000);

  D.start({ windows: windows, bubble: bubble, refresh: function () { if (!menu.hidden) render(); syncButtons(); } });
  syncButtons();
})();
