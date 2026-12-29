const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");
const assert = require("node:assert/strict");
const root = path.resolve(__dirname, "../../programmas/handbal-live");
const helper = fs.readFileSync(path.join(root, "team-names.js"), "utf8");
const context = vm.createContext({});
vm.runInContext(helper, context);
for (const [name, expected] of JSON.parse(fs.readFileSync(path.join(__dirname, "team-name-cases.json"), "utf8"))) {
 assert.equal(context.displayTeamName(name), expected);
}
const nodes = {};
const node = id => nodes[id] ??= {textContent: "", innerHTML: "", hidden: false, removeAttribute() {}};
const document = {getElementById: node, querySelector: node};
const score = fs.readFileSync(path.join(root, "score.html"), "utf8");
const renderTeam = score.slice(score.indexOf("function renderTeam("), score.indexOf("async function refresh("));
const scoreContext = vm.createContext({document, URL, $: node});
vm.runInContext(helper + renderTeam, scoreContext);
scoreContext.renderTeam("home", "Apolloon (M)", null);
assert.equal(node("home-name").textContent, "Apolloon");
assert.equal(node("home-category").textContent, "");
const ranking = fs.readFileSync(path.join(root, "ranking/standings.html"), "utf8");
const renderTable = ranking.slice(ranking.indexOf("    function renderTable("), ranking.indexOf("    async function loadStandings("));
vm.runInContext(renderTable, vm.createContext({
 displayTeamName: context.displayTeamName, escapeHtml: value => String(value ?? ""),
 rows: [{team: "Apolloon (M)"}]
}));
const rankContext = vm.createContext({displayTeamName: context.displayTeamName, escapeHtml: String});
vm.runInContext(renderTable, rankContext);
assert(rankContext.renderTable([{team: "Apolloon (M)"}]).includes("<span>Apolloon</span>"));
let download, exportedBlob;
document.createElement = () => ({click() { download = this; }});
node("#report-styles").sheet = {cssRules: [
 {cssText: ".score { font-size: 32px; }"},
 {cssText: "@media print { .tools { display: none; } }"}
]};
const sheetContext = vm.createContext({document, location: {search: ""}, URLSearchParams, Blob,
 URL: {createObjectURL(blob) { exportedBlob = blob; return "blob:report"; }, revokeObjectURL() {}},
 setTimeout(callback) { callback(); }
});
vm.runInContext(helper + fs.readFileSync(path.join(root, "wedstrijdblad.js"), "utf8"), sheetContext);
const fixture = {matchId: "123", verified: true, teams: ["Apolloon (M)", "Gent (M)"], score: [1, 0],
 halftime: [1, 0], referees: [], officials: [], staff: [[], []],
 players: [[["1", "Jan (keeper)", "", 1, 0, 0, 0, 0, 0, 0]], []],
 events: [{period: 1, kind: "Timeout", team: "Apolloon (M)", minute: 1, second: 0, score: [1, 0]}]};
sheetContext.render(fixture);
function checkSheet(html) {
 assert(html.includes("<span>Apolloon</span>") && html.includes("<span>Gent</span>"));
 assert(!html.includes("Apolloon (M)") && !html.includes("Gent (M)"));
 assert(html.includes("Jan (keeper)"), "Player names are preserved");
 assert(html.includes("<td>Apolloon</td>"), "Timeout remains assigned to the correct team");
}
checkSheet(node("#report").innerHTML);
sheetContext.fixture = fixture;
vm.runInContext("current = fixture", sheetContext);
node("#save").onclick();
assert.equal(download.download, "Clubee-wedstrijdblad-123.html");
assert.equal(download.href, "blob:report");
async function checkExport() {
const exported = await exportedBlob.text();
checkSheet(exported);
assert(exported.includes(".score { font-size: 32px; }"), "Offline export includes the current stylesheet");
assert(exported.includes("@media print"), "Offline export keeps print formatting");
assert(!/<link\b|<script\b[^>]*\bsrc=/.test(exported), "Export works without external assets");
const exportCode = /<script>([\s\S]*?)<\/script>/.exec(exported)[1];
let printed = false;
vm.runInContext(exportCode, vm.createContext({document, window: {print() { printed = true; }}}));
node("print").onclick();
assert(printed, "Offline export can still be printed");
node("#report-styles").sheet = null;
download = null;
node("#save").onclick();
assert.equal(download, null, "Missing stylesheet does not produce an unstyled download");
assert(node("#status").textContent.includes("opmaak"), "Missing stylesheet explains how to retry");
assert.equal(fixture.teams[0], "Apolloon (M)", "Raw names used for matching remain unchanged");
for (const file of ["score.html", "ranking/standings.html", "wedstrijdblad.html"]) {
 const html = fs.readFileSync(path.join(root, file), "utf8");
 assert.match(html, /src="(?:\.\.\/)?team-names\.js\?v=\d+"/, file + " loads the versioned shared helper");
 for (const match of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
  if (!/\bsrc=/.test(match[1])) new vm.Script(match[2], {filename: file});
 }
}
console.log("All team-name display checks passed, including standalone export.");
}
checkExport().catch(error => { console.error(error); process.exitCode = 1; });
