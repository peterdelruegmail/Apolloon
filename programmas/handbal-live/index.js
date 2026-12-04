"use strict";
const $ = id => document.getElementById(id);
let busy = false, timer, activeQuery = "", checkedQuery = "";
function updateClubControls() {
  $("club-setting").hidden = $("source").value !== "club";
  $("club").required = !$("club-setting").hidden;
  $("club-first-label").textContent = ($("club").value || "Onze club") + " bovenaan";
  $("club-first").disabled = busy || !$("club").value;
}
async function refresh(action = "") {
  if (busy) return;
  busy = true; clearTimeout(timer);
  const sourceUnavailable = $("source").disabled;
  for (const field of document.querySelectorAll("input, select")) field.disabled = true;
  for (const button of document.querySelectorAll("button")) button.disabled = true;
  $("status").textContent = action === "init" ? "Keuzelijsten laden." : "Wedstrijden ophalen.";
  const query = action === "init" ? new URLSearchParams(location.search) : new URLSearchParams({
    source: $("source").value, from: $("start").value, to: $("end").value,
    club: $("club").value, clubFirst: $("club-first").checked ? "1" : "0"
  });
  query.delete("view");
  query.set("action", action);
  try {
    const response = await fetch("view.php?" + query, { cache: "no-store", signal: AbortSignal.timeout(145000) });
    const data = await response.json();
    if (data.query) {
      activeQuery = data.query;
      if (data.options !== null) $("source").innerHTML = data.options;
      if (Array.isArray(data.clubs)) {
        $("club").replaceChildren(new Option("Kies je club", ""), ...data.clubs.map(name => new Option(name, name)));
      }
      $("club").value = data.club;
      $("source").disabled = false;
      $("start").value = data.from; $("end").value = data.to;
      $("club-first").checked = new URLSearchParams(data.query).get("clubFirst") !== "0";
      $("period").textContent = data.period;
      history.replaceState(null, "", "?" + data.query);
      if (checkedQuery !== activeQuery) $("matches").replaceChildren();
    }
    if (!response.ok || data.error) throw Error(data.error || "Clubee kon niet worden opgehaald.");
    $("matches").innerHTML = data.html;
    checkedQuery = activeQuery;
    $("status").textContent = data.status;
    return { matches: data.count, status: data.status };
  } catch (error) {
    $("status").textContent = (error.name === "TimeoutError" ? "Clubee reageert niet op tijd." : error.message)
      + ($("matches").childElementCount ? " De laatst opgehaalde wedstrijden blijven staan." : "")
      + " Automatisch opnieuw proberen.";
  } finally {
    busy = false;
    for (const field of document.querySelectorAll("input, select")) field.disabled = false;
    $("source").disabled = sourceUnavailable && !activeQuery;
    for (const button of document.querySelectorAll("button")) button.disabled = false;
    $("club").disabled = $("club").options.length <= 1;
    updateClubControls();
    // No calendar requests or polling until a club has been selected.
    if ($("source").disabled || $("source").value !== "club" || $("club").value) {
      timer = setTimeout(() => refresh($("source").disabled ? "init" : ""), 30000);
    }
  }
}
$("settings").onsubmit = event => { event.preventDefault(); refresh(); };
for (const action of ["prev", "current", "next"]) $(action).onclick = () => refresh(action);
$("source").onchange = () => { $("matches").replaceChildren(); updateClubControls(); refresh(); };
$("club").onchange = async () => {
  clearTimeout(timer);
  $("matches").replaceChildren();
  updateClubControls();
  const club = $("club").value;
  if (!club) { $("status").textContent = "Kies je club om de wedstrijden op te halen."; return; }
  busy = true;
  for (const field of document.querySelectorAll("input, select, button")) field.disabled = true;
  $("status").textContent = "Clubkeuze bewaren.";
  try {
    const response = await fetch("club-preference.php", { method: "POST",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ club }),
      signal: AbortSignal.timeout(10000) });
    const data = await response.json();
    if (!response.ok || data.error) throw Error(data.error || "Je clubkeuze kon niet worden bewaard.");
    $("club-status").textContent = data.status;
  } catch (error) { $("club-status").textContent = "Je keuze geldt nu, maar is niet bewaard. " + error.message; }
  finally { busy = false; refresh(); }
};
$("club-first").onchange = () => refresh();
$("refresh").onclick = () => refresh($("source").disabled ? "init" : "");
refresh("init");

if (document.modelContext?.registerTool) {
  try {
    document.modelContext.registerTool({
      name: "configure_match_view", description: "Stel de Clubee-competitie en het datumbereik in en laad de wedstrijden.",
      inputSchema: {
        type: "object", properties: { source: { type: "string" }, from: { type: "string" }, to: { type: "string" }, club: { type: "string" } },
        required: ["source", "from", "to"], additionalProperties: false
      },
      annotations: { readOnlyHint: false, untrustedContentHint: true },
      async execute(input) {
        if (busy || !input || ["source", "from", "to"].some(key => typeof input[key] !== "string")) throw Error("Ongeldige invoer of ophalen bezig.");
        $("source").value = input.source; $("start").value = input.from; $("end").value = input.to;
        if (typeof input.club === "string") $("club").value = input.club;
        const result = await refresh();
        if (!result) throw Error($("status").textContent);
        return result;
      }
    });
  } catch (_) { }
}
