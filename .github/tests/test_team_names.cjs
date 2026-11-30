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
const sheetContext = vm.createContext({document, location: {search: ""}, URLSearchParams});
vm.runInContext(helper + fs.readFileSync(path.join(root, "wedstrijdblad.js"), "utf8"), sheetContext);
const fixture = {verified: true, teams: ["Apolloon (M)", "Gent (M)"], score: [1, 0],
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
const template = vm.runInContext("exportTemplate", sheetContext);
const exported = template.replace("__TEAM_NAME__", () => context.displayTeamName.toString())
 .replace("__DATA__", () => JSON.stringify(fixture));
const exportCode = /<script>([\s\S]*?)<\/script>/.exec(exported)[1];
vm.runInContext(exportCode, vm.createContext({document}));
checkSheet(node("#report").innerHTML);
assert.equal(fixture.teams[0], "Apolloon (M)", "Raw names used for matching remain unchanged");
for (const file of ["score.html", "ranking/standings.html", "wedstrijdblad.html"]) {
 const html = fs.readFileSync(path.join(root, file), "utf8");
 assert(html.includes("team-names.js?v=1"), file + " loads the shared helper");
 for (const match of html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)) {
  if (!/\bsrc=/.test(match[1])) new vm.Script(match[2], {filename: file});
 }
}
console.log("All team-name display checks passed, including standalone export.");
