const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");
const root = path.resolve(__dirname, "../../programmas/handbal-live");
async function run() {
 const ids = ["source", "start", "end", "club-first", "club", "club-setting", "club-status", "club-first-setting", "club-first-label", "status", "matches", "period",
  "settings", "prev", "current", "next", "refresh", "auto-refresh", "refresh-seconds", "settings-status", "active-selection", "competition-ranking"];
 const elements = Object.fromEntries(ids.map(id => [id, {
  value: "", disabled: id === "source", checked: true, textContent: "", childElementCount: 0, options: [],
  replaceChildren() { this.innerHTML = ""; this.childElementCount = 0; },
  set innerHTML(html) { this.html = html; this.childElementCount = html.includes("<article") ? 1 : 0; },
  get innerHTML() { return this.html || ""; }
 }]));
 elements["refresh-seconds"].value = "60";
 const query = "source=https%3A%2F%2Fwww.clubee.com%2Fhandballbelgium%2Ftestv4&from=2026-11-23&to=2026-11-29&clubFirst=1&club=Aalst";
 let payload = {query, club: "Aalst", from: "23/11/2026", to: "29/11/2026", options: '<option value="test">Test</option>',
  period: "23/11/2026 - 29/11/2026", html: "<article>Match</article>", status: "One match"};
 let ok = true, requested, timer, address;
 const context = vm.createContext({
  document: {getElementById: id => elements[id], querySelectorAll: () => Object.values(elements)},
  location: {search: "?view=ticker&from=2026-11-23&to=2026-11-29"},
  history: {replaceState: (_, __, url) => { address = url; }},
  URLSearchParams, AbortSignal, Error,
  clearTimeout() {}, setTimeout(callback) { timer = callback; },
  async fetch(url) {
   if (url === "club-preference.php") return {ok: true, text: async () => JSON.stringify({status: "Bewaard"})};
   requested = url; return {ok, text: async () => JSON.stringify(payload)};
  }
 });
 vm.runInContext(fs.readFileSync(path.join(root, "index.js"), "utf8"), context);
 await new Promise(resolve => setImmediate(resolve));
 assert(!new URL(requested, "http://localhost").searchParams.has("view"), "Index URL cannot select ticker response");
 assert.equal(elements.matches.innerHTML, "<article>Match</article>");
 assert.equal(address, "?" + query);
 assert.equal(elements.source.disabled, false);
 assert.equal(elements.start.disabled, false);
 elements.source.value = "https://www.clubee.com/handballbelgium/testv4";
 payload = {...payload, options: null, error: "Upstream unavailable"}; ok = false;
 await vm.runInContext('refresh("")', context);
 assert.equal(elements.matches.innerHTML, "<article>Match</article>", "Same-filter outage retains last results");
 assert(elements.status.textContent.includes("laatst opgehaalde"));
 payload = {...payload, query: query.replace("2026-11-23", "2026-11-30"), from: "30/11/2026"};
 await vm.runInContext('refresh("next")', context);
 assert.equal(new URL(requested, "http://localhost").searchParams.get("action"), "next");
 assert.equal(elements.matches.innerHTML, "", "Changed-filter outage clears old results");
 assert.equal(elements.start.disabled, false, "Error restores controls");
 assert.equal(typeof timer, "function", "Errors schedule retry");

 elements.source.value = "club";
 payload = {...payload, query: "source=club&club=Aalst&from=2026-11-23&to=2026-11-29&clubFirst=1",
  from: "23/11/2026", html: "<article>Apolloon home and away</article>", error: undefined}; ok = true;
 await vm.runInContext('refresh("apply", true)', context);
 assert.equal(new URL(requested, "http://localhost").searchParams.get("source"), "club", "Club selection sent to server");
 assert.equal(new URL(requested, "http://localhost").searchParams.get("club"), "Aalst", "Chosen club sent to server");
 assert.equal(new URL(address, "http://localhost").searchParams.get("source"), "club", "Club selection retained in shareable URL");
 assert.equal(elements.matches.innerHTML, "<article>Apolloon home and away</article>");
 await vm.runInContext('refresh("next")', context);
 assert.equal(new URL(requested, "http://localhost").searchParams.get("source"), "club", "Week navigation retains club selection");

 const listeners = {};
 let widthReads = 0, resize;
 const offsets = {};
 const tickerElements = Object.fromEntries(["games", "track", "viewport", "status", "pause"].map(id => [id, {
  textContent: "", innerHTML: "", style: {
   setProperty(name, value) { offsets[name] = value; },
   removeProperty(name) { delete offsets[name]; }
  }, clientWidth: 500,
  getBoundingClientRect() { widthReads++; return {width: 200}; },
  cloneNode() { return {removeAttribute() {}, classList: {add() {}}, setAttribute() {}}; },
  addEventListener(name, callback) { listeners[id + ":" + name] = callback; },
  querySelectorAll: () => [], append() {}, setAttribute() {}
 }]));
 let frame, tickerTimer, tickerDelay, tickerAvailable = true;
 let tickerPayload = {
  html: "Geen wedstrijden van Apolloon Spurs in deze periode", hasGames: false, warning: "", checkedAt: "12:00:00"
 };
 const tickerContext = vm.createContext({
  document: {getElementById: id => tickerElements[id], body: {classList: {toggle() {}}}},
  location: {search: "?speed=99&start=2026-01-01&end=2026-01-07"},
  matchMedia: () => ({matches: false, addEventListener() {}}),
  ResizeObserver: class { constructor(callback) { resize = callback; } observe() {} }, URLSearchParams, AbortSignal, Error,
  requestAnimationFrame(callback) { frame = callback; }, setTimeout(callback, delay) { tickerTimer = callback; tickerDelay = delay; },
  async fetch(url) { requested = url; if (!tickerAvailable) throw Error('Upstream unavailable'); return {ok: true, json: async () => tickerPayload}; }
 });
 vm.runInContext(fs.readFileSync(path.join(root, "ticker.js"), "utf8"), tickerContext);
 await new Promise(resolve => setImmediate(resolve));
 assert(requested.includes("view=ticker") && requested.includes("start=2026-01-01"));
 assert.equal(tickerDelay, 120000, "Ticker refreshes every 120 seconds");
 frame(1000); frame(2000);
 assert.equal(offsets["--ticker-offset"], undefined, "Empty ticker does not scroll");
 tickerPayload = {...tickerPayload, html: '<span class="match">Apolloon 12 - 10</span>', hasGames: true};
 await tickerTimer();
 const readsAfterRender = widthReads;
 frame(2100); frame(2200);
 assert.equal(offsets["--ticker-offset"], "-19.8px", "Ticker advances at the configured speed");
 assert.equal(widthReads, readsAfterRender, "Animation frames reuse the width measured on render or resize");
 resize();
 assert.equal(widthReads, readsAfterRender + 1, "Resizing measures the content again");
 listeners["pause:click"]();
 assert.equal(tickerElements.pause.textContent, "Afspelen", "Pause remains available");
 const pausedOffset = offsets["--ticker-offset"];
 frame(2300);
 assert.equal(offsets["--ticker-offset"], pausedOffset, "Paused ticker stays still");
 tickerAvailable = false;
 await tickerTimer();
 assert.equal(tickerDelay, 120000, "Ticker error retries also wait 120 seconds");
 console.log("All browser regression checks passed.");
}
run().catch(error => { console.error(error); process.exitCode = 1; });
