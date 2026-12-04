"use strict";
const $ = id => document.getElementById(id);
let busy = false, timer, activeQuery = "", checkedQuery = "", lastErrorText = "", pendingCalendar = false, calendarRetryAfter = 1, retryAction = "";
const refreshPreferenceKey = "handbal-live-refresh";
function refreshSeconds() {
  const value = Number($("refresh-seconds").value);
  return Number.isInteger(value) && value >= 5 && value <= 3600 ? value : 30;
}
function setBusyControls(disabled) {
  for (const field of document.querySelectorAll("input, select, button")) {
    if (!["auto-refresh", "refresh-seconds"].includes(field.id)) field.disabled = disabled;
  }
}
function showRefreshError() {
  $("status").textContent = lastErrorText + ($("auto-refresh").checked
    ? " Automatisch opnieuw proberen." : " Klik op Nu verversen om opnieuw te proberen.");
}
function scheduleRefresh() {
  clearTimeout(timer); timer = undefined;
  if (busy || (!pendingCalendar && !$("auto-refresh").checked)) return;
  // No calendar requests or polling until a club has been selected.
  if ($("source").disabled || $("source").value !== "club" || $("club").value) {
    timer = setTimeout(() => {
      timer = undefined;
      if (pendingCalendar || $("auto-refresh").checked) return refresh(retryAction || ($("source").disabled ? "init" : ""));
    }, (pendingCalendar ? calendarRetryAfter : refreshSeconds()) * 1000);
  }
}
function changeRefreshPreference() {
  $("refresh-seconds").value = String(refreshSeconds());
  try { localStorage.setItem(refreshPreferenceKey, JSON.stringify({
    enabled: $("auto-refresh").checked, seconds: refreshSeconds()
  })); } catch (_) { }
  if (lastErrorText) showRefreshError();
  scheduleRefresh();
}
async function responseJson(response) {
  let data;
  try { data = JSON.parse(await response.text()); }
  catch (error) {
    if (error.name !== "SyntaxError") throw error;
    throw Error("De server gaf een leeg of onvolledig antwoord" + (response.status ? " (HTTP " + response.status + ")" : "") + ".");
  }
  if (!data || typeof data !== "object" || Array.isArray(data)) throw Error("De server gaf een ongeldig antwoord.");
  return data;
}
try {
  const saved = JSON.parse(localStorage.getItem(refreshPreferenceKey));
  if (saved && typeof saved.enabled === "boolean") $("auto-refresh").checked = saved.enabled;
  if (saved && Number.isInteger(saved.seconds) && saved.seconds >= 5 && saved.seconds <= 3600) {
    $("refresh-seconds").value = String(saved.seconds);
  }
} catch (_) { }
$("auto-refresh").onchange = changeRefreshPreference;
$("refresh-seconds").onchange = changeRefreshPreference;
function updateClubControls() {
  $("club-setting").hidden = $("source").value !== "club";
  $("club").required = !$("club-setting").hidden;
  $("club-first-label").textContent = ($("club").value || "Onze club") + " bovenaan";
  $("club-first").disabled = busy || !$("club").value;
}
async function refresh(action = "") {
  if (busy) return;
  busy = true; clearTimeout(timer);
  retryAction = action;
  pendingCalendar = false; lastErrorText = "";
  if (["prev", "current", "next"].includes(action)) $("matches").replaceChildren();
  const sourceUnavailable = $("source").disabled;
  setBusyControls(true);
  $("status").textContent = action === "init" ? "Keuzelijsten laden." : "Wedstrijden ophalen.";
  const query = action === "init" ? new URLSearchParams(location.search) : new URLSearchParams({
    source: $("source").value, from: $("start").value, to: $("end").value,
    club: $("club").value, clubFirst: $("club-first").checked ? "1" : "0"
  });
  query.delete("view");
  query.set("action", action);
  try {
    const response = await fetch("view.php?" + query, { cache: "no-store", signal: AbortSignal.timeout(35000) });
    const data = await responseJson(response);
    if (!data.error && (typeof data.query !== "string" || typeof data.html !== "string" || typeof data.status !== "string")) {
      throw Error("De server gaf een onvolledig antwoord.");
    }
    if (data.query) {
      retryAction = "";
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
    pendingCalendar = data.loading === true || data.refreshing === true;
    calendarRetryAfter = Number.isFinite(data.retryAfter) ? Math.min(5, Math.max(1, data.retryAfter)) : 1;
    $("matches").innerHTML = data.html;
    checkedQuery = activeQuery;
    lastErrorText = "";
    $("status").textContent = data.status;
    return { matches: data.count, status: data.status };
  } catch (error) {
    lastErrorText = (error.name === "TimeoutError" ? "Clubee reageert niet op tijd." : error.message)
      + ($("matches").childElementCount ? " De laatst opgehaalde wedstrijden blijven staan." : "");
    showRefreshError();
  } finally {
    busy = false;
    setBusyControls(false);
    $("source").disabled = sourceUnavailable && !activeQuery;
    $("club").disabled = $("club").options.length <= 1;
    updateClubControls();
    scheduleRefresh();
  }
}
$("settings").onsubmit = event => { event.preventDefault(); refresh(); };
for (const action of ["prev", "current", "next"]) $(action).onclick = () => refresh(action);
$("source").onchange = () => { $("matches").replaceChildren(); updateClubControls(); refresh(); };
$("club").onchange = async () => {
  clearTimeout(timer);
  pendingCalendar = false;
  $("matches").replaceChildren();
  updateClubControls();
  const club = $("club").value;
  if (!club) { $("status").textContent = "Kies je club om de wedstrijden op te halen."; return; }
  busy = true;
  setBusyControls(true);
  $("status").textContent = "Clubkeuze bewaren.";
  try {
    const response = await fetch("club-preference.php", { method: "POST",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ club }),
      signal: AbortSignal.timeout(10000) });
    const data = await responseJson(response);
    if (!response.ok || data.error) throw Error(data.error || "Je clubkeuze kon niet worden bewaard.");
    $("club-status").textContent = data.status;
  } catch (error) { $("club-status").textContent = "Je keuze geldt nu, maar is niet bewaard. " + error.message; }
  finally { busy = false; refresh(); }
};
$("club-first").onchange = () => refresh();
$("refresh").onclick = () => refresh(retryAction || ($("source").disabled ? "init" : ""));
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
