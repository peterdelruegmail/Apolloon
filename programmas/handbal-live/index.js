"use strict";
const $ = id => document.getElementById(id);
let busy = false, timer, activeQuery = "", checkedQuery = "", lastErrorText = "", retryAction = "", retryQuery = "", appliedForm = "";
const refreshPreferenceKey = "handbal-live-refresh";
const selectionCookie = "handbal_live_selection";
function initialQuery() {
  const query = new URLSearchParams(location.search);
  try {
    const cookie = document.cookie.split(";").map(part => part.trim()).find(part => part.startsWith(selectionCookie + "="));
    const saved = cookie ? JSON.parse(decodeURIComponent(cookie.slice(selectionCookie.length + 1))) : null;
    if (saved && typeof saved.source === "string" && saved.source && !query.has("source")) query.set("source", saved.source);
    if (saved && typeof saved.club === "string" && !query.has("club") && query.get("source") !== "apolloon") query.set("club", saved.club);
  } catch (_) { }
  return query;
}
function saveSelection(query) {
  try {
    const saved = JSON.stringify({ source: query.get("source"), club: query.get("club") || "" });
    const path = (location.pathname || "/").replace(/[^/]*$/, "");
    document.cookie = selectionCookie + "=" + encodeURIComponent(saved) + "; Max-Age=31536000; Path=" + path
      + "; SameSite=Lax" + (location.protocol === "https:" ? "; Secure" : "");
  } catch (_) { }
}
const clubDisplayName = name => name === "HBC Apolloon Spurs" ? "Apolloon Spurs" : name;
function refreshSeconds() {
  const value = Number($("refresh-seconds").value);
  return Number.isInteger(value) && value >= 30 && value <= 3600 ? value : 60;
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
  if (busy || !$("auto-refresh").checked) return;
  // No calendar requests or polling until a club has been selected.
  const active = new URLSearchParams(activeQuery);
  if (!activeQuery || active.get("source") !== "club" || active.get("club")) {
    timer = setTimeout(() => {
      timer = undefined;
      if ($("auto-refresh").checked) return refresh(retryAction || ($("source").disabled ? "init" : ""));
    }, refreshSeconds() * 1000);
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
  if (saved && Number.isInteger(saved.seconds) && saved.seconds >= 30 && saved.seconds <= 3600) {
    $("refresh-seconds").value = String(saved.seconds);
  }
} catch (_) { }
$("auto-refresh").onchange = changeRefreshPreference;
$("refresh-seconds").onchange = changeRefreshPreference;
function updateClubControls() {
  const active = new URLSearchParams(activeQuery);
  $("club-setting").hidden = !activeQuery;
  $("club").required = $("source").value === "club";
  $("club-first-setting").hidden = !activeQuery || active.get("source") === "club";
  $("club-first-label").textContent = (active.get("club") || "Onze club") + " bovenaan";
  $("club-first").disabled = busy || $("club-first-setting").hidden || !active.get("club");
}
function formQuery() {
  return new URLSearchParams({ source: $("source").value, club: $("club").value,
    from: $("start").value, to: $("end").value, clubFirst: $("club-first").checked ? "1" : "0" });
}
function hasDraft() { return appliedForm !== "" && formQuery().toString() !== appliedForm; }
function showDraft() {
  updateClubControls();
  $("settings-status").textContent = hasDraft() ? "Klik op Toepassen om je gewijzigde keuze te gebruiken." : "";
}
async function saveClubPreference(club) {
  try {
    const response = await fetch("club-preference.php", { method: "POST",
      headers: { "Content-Type": "application/json" }, body: JSON.stringify({ club }),
      signal: AbortSignal.timeout(10000) });
    const data = await responseJson(response);
    if (!response.ok || data.error) throw Error(data.error || "Je clubkeuze kon niet worden bewaard.");
    $("club-status").textContent = data.status;
  } catch (error) { $("club-status").textContent = "Je keuze geldt nu, maar is niet bewaard. " + error.message; }
}
async function refresh(action = "", explicit = false) {
  if (busy) return;
  if (action === "apply" && (explicit || !retryQuery) && $("source").value === "club" && !$("club").value) {
    $("settings-status").textContent = "Kies je club en klik op Toepassen.";
    return;
  }
  const preserveDraft = action !== "init" && (action !== "apply" || (!explicit && retryQuery !== "")) && hasDraft();
  const previousClub = new URLSearchParams(activeQuery).get("club") || "";
  let query;
  if (!explicit && retryQuery && action === retryAction) query = new URLSearchParams(retryQuery);
  else if (action === "init") query = initialQuery();
  else if (action === "apply") { query = formQuery(); query.set("previousClub", previousClub); }
  else query = new URLSearchParams(activeQuery || location.search);
  if (action === "sort" && explicit) query.set("clubFirst", $("club-first").checked ? "1" : "0");
  query.delete("view");
  query.set("action", action);
  busy = true; clearTimeout(timer);
  retryAction = action;
  retryQuery = query.toString();
  lastErrorText = "";
  if (["prev", "current", "next"].includes(action)) $("matches").replaceChildren();
  const sourceUnavailable = $("source").disabled;
  setBusyControls(true);
  $("status").textContent = "Wedstrijden ophalen. Even geduld.";
  try {
    const response = await fetch("view.php?" + query, { cache: "no-store", signal: AbortSignal.timeout(145000) });
    const data = await responseJson(response);
    if (!data.error && (typeof data.query !== "string" || typeof data.html !== "string" || typeof data.status !== "string")) {
      throw Error("De server gaf een onvolledig antwoord.");
    }
    if (data.query) {
      retryAction = "";
      retryQuery = "";
      activeQuery = data.query;
      if (data.options !== null) $("source").innerHTML = data.options;
      if (Array.isArray(data.clubs)) {
        $("club").replaceChildren(new Option("Kies je club", ""), ...data.clubs
          .slice().sort((a, b) => clubDisplayName(a).localeCompare(clubDisplayName(b), "nl"))
          .map(name => new Option(clubDisplayName(name), name)));
      }
      const active = new URLSearchParams(data.query);
      saveSelection(active);
      appliedForm = new URLSearchParams({ source: active.get("source"), club: data.club,
        from: data.from, to: data.to, clubFirst: active.get("clubFirst") !== "0" ? "1" : "0" }).toString();
      if (!preserveDraft) {
        $("club").value = data.club;
        $("source").value = new URLSearchParams(data.query).get("source");
        $("start").value = data.from; $("end").value = data.to;
        $("club-first").checked = new URLSearchParams(data.query).get("clubFirst") !== "0";
      }
      $("source").disabled = false;
      $("period").textContent = data.period;
      const competitionName = Array.from($("source").options).find(option => option.value === active.get("source"))?.textContent || "Competitie";
      $("active-selection").textContent = active.get("source") === "club"
        ? (data.club ? "Actieve club: " + data.club : "Er is nog geen club toegepast.") : "Gekozen competitie " + competitionName;
      $("competition-ranking").innerHTML = active.get("source") === "club" ? "" : (data.rankingHtml || "");
      history.replaceState(null, "", "?" + data.query);
      if (checkedQuery !== activeQuery) $("matches").replaceChildren();
      if (action === "apply" && data.club && data.club !== previousClub) await saveClubPreference(data.club);
    }
    if (!response.ok || data.error) throw Error(data.error || "Clubee kon niet worden opgehaald.");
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
    showDraft();
    scheduleRefresh();
  }
}
$("settings").onsubmit = event => { event.preventDefault(); return refresh("apply", true); };
for (const action of ["prev", "current", "next"]) $(action).onclick = () => refresh(action, true);
for (const id of ["source", "club", "start", "end"]) $(id).onchange = showDraft;
$("club-first").onchange = () => refresh("sort", true);
for (const id of ["start", "end"]) $(id).oninput = showDraft;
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
        const result = await refresh("apply", true);
        if (!result) throw Error($("status").textContent);
        return result;
      }
    });
  } catch (_) { }
}
