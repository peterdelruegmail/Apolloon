const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const assert = require("node:assert/strict");
const root = path.resolve(__dirname, "../../programmas/handbal-live");
const html = fs.readFileSync(path.join(root, "ranking/standings.html"), "utf8");
const script = [...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)]
 .filter(match => !/\bsrc\s*=/.test(match[1])).map(match => match[2]).join("\n");

function createPage(hidden = false) {
 const nodes = {content: {innerHTML: ""}, lastUpdated: {textContent: ""}};
 const listeners = {};
 const timers = new Map();
 let nextTimer = 0, requests = 0, unavailable = false;
 const document = {hidden, body: {scrollHeight: 200},
  getElementById: id => nodes[id],
  addEventListener(name, callback) { listeners[name] = callback; }
 };
 const context = vm.createContext({document, URL, URLSearchParams, AbortSignal,
  displayTeamName: String,
  window: {location: {search: "", href: "https://example.test/ranking/standings.html"},
   parent: {postMessage() {}}, addEventListener() {}},
  setTimeout(callback, delay) {
   assert.equal(delay, 15 * 60 * 1000, "Rankings refresh once per quarter hour");
   timers.set(++nextTimer, callback);
   return nextTimer;
  },
  clearTimeout(id) { timers.delete(id); },
  async fetch() {
   requests++;
   if (unavailable) throw new Error("Clubee unavailable");
   return {ok: true, json: async () => ({checked_at: "2026-12-01T10:00:00Z",
    standings: [{team: "Apolloon", position: 1, pts: 2}]})};
  }
 });
 vm.runInContext(script, context);
 return {document, context, nodes, timers,
  get requests() { return requests; },
  setUnavailable(value) { unavailable = value; },
  async tick() {
   assert.equal(timers.size, 1, "A single refresh timer is pending");
   const [id, callback] = timers.entries().next().value;
   timers.delete(id);
   await callback();
  },
  async setHidden(value) {
   document.hidden = value;
   listeners.visibilitychange();
   await new Promise(resolve => setImmediate(resolve));
  }
 };
}

async function run() {
 const page = createPage();
 await new Promise(resolve => setImmediate(resolve));
 assert.equal(page.requests, 1, "Visible rankings load immediately");
 await page.tick();
 assert.equal(page.requests, 2, "Open rankings update automatically");
 await page.setHidden(true);
 assert.equal(page.timers.size, 0, "Hidden rankings stop polling");
 await page.context.loadStandings();
 assert.equal(page.requests, 2, "Hidden rankings make no network requests");
 await page.setHidden(false);
 assert.equal(page.requests, 3, "Returning to rankings refreshes immediately");
 page.setUnavailable(true);
 await page.tick();
 assert(page.nodes.content.innerHTML.includes("Clubee unavailable"));
 assert.equal(page.timers.size, 1, "An outage schedules another attempt");
 page.setUnavailable(false);
 await page.tick();
 assert(page.nodes.content.innerHTML.includes("Apolloon"), "Automatic refresh recovers after an outage");
 const background = createPage(true);
 assert.equal(background.requests, 0, "A background page waits until visible");
 await background.setHidden(false);
 assert.equal(background.requests, 1);
 console.log("All ranking refresh checks passed.");
}
run().catch(error => { console.error(error); process.exitCode = 1; });
