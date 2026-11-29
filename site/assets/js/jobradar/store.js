/* Per-visitor storage. Everything stays in this browser; every access is guarded because storage can be blocked. */
const PREFIX = "jr.";

function area(persist) {
  try { return persist ? window.localStorage : window.sessionStorage; } catch (err) { return null; }
}

export function load(key, fallback, persist = true) {
  try {
    const raw = area(persist)?.getItem(PREFIX + key);
    return raw == null ? fallback : JSON.parse(raw);
  } catch (err) {
    return fallback;
  }
}

export function save(key, value, persist = true) {
  try { area(persist)?.setItem(PREFIX + key, JSON.stringify(value)); return true; } catch (err) { return false; }
}

export function remove(key) {
  [true, false].forEach((p) => { try { area(p)?.removeItem(PREFIX + key); } catch (err) { /* storage blocked */ } });
}

/* The API key lives in sessionStorage unless the visitor ticks "remember on this device". */
export function loadKey() {
  return load("key", null, false) || load("key", null, true) || "";
}

export function saveKey(key, remember) {
  remove("key");
  if (key) save("key", key, remember);
}

export function clearAll() {
  ["cv", "letters", "custom", "key", "route", "ai", "filters"].forEach(remove);
}
