'use strict';
let current = null;
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const kindName = { 'Goal': 'Doelpunt', '7-meter throw scored': '7m gescoord', '7-meter throw missed': '7m gemist', "2' Exclusion": '2 minuten', 'Yellow Card': 'Gele kaart', 'Red Card': 'Rode kaart', 'Blue Card': 'Blauwe kaart', 'Timeout': 'Time-out' };
function officialsMarkup(d) {
    const list = items => items.length ? '<ul>' + items.map(o => '<li>' + esc(o.role) + ': ' + esc(o.name) + '</li>').join('') + '</ul>' : '<p class="muted">Niet beschikbaar bij Clubee.</p>';
    const referees = Array.isArray(d.referees) ? d.referees : [], officials = Array.isArray(d.officials) ? d.officials : [];
    if (!referees.length && !officials.length) return '';
    return '<section aria-label="Arbiters en officials"><h2>Arbiters en officials</h2><div class="teams"><section><h3>Scheidsrechters</h3>' + list(referees) + '</section><section><h3>Officials</h3>' + list(officials) + '</section></div></section>';
}
function render(d) {
    const scoreDetail = d.score
        ? 'Rust ' + (d.halftime.every(Number.isFinite) ? d.halftime.join(' – ') : 'onbekend')
        : (d.details || 'Datum en aanvangsuur onbekend');
    const ok = d.verified; const pending = ok === null; let out = `<h1>Wedstrijdblad</h1><div class="score"><span>${esc(displayTeamName(d.teams[0]))}</span><div><b>${d.score ? d.score.join(' – ') : '-'}</b><small>${esc(scoreDetail)}</small></div><span>${esc(displayTeamName(d.teams[1]))}</span></div><div class="check ${pending || ok ? '' : 'error'}">${pending ? 'Nog onvoldoende wedstrijdgegevens voor een controle. Beschikbare opstellingen worden hieronder getoond.' : ok ? 'Controle geslaagd: doelpunten in opstelling en wedstrijdverloop komen overeen met eindstand en ruststand.' : 'Let op: opstelling, verloop of ruststand komen niet overeen. Controleer de gegevens op Clubee.'}</div>${officialsMarkup(d)}<h2>Opstellingen</h2><div class="teams">`;
    for (let i = 0; i < 2; i++) { out += `<section><h3>${esc(displayTeamName(d.teams[i]))}</h3><table><thead><tr>${['Nr', 'Speler', 'Goals', '7m', '7m mis', 'Geel', '2\'', 'Bl.', 'R.'].map(x => '<th>' + x + '</th>').join('')}</tr></thead><tbody>`; let sums = Array(7).fill(d.players[i].length ? 0 : null); for (const r of d.players[i]) { const vals = r.slice(3, 10).map(v => v == null ? null : +v); vals.forEach((v, j) => sums[j] = v === null || sums[j] === null ? null : sums[j] + v); out += `<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td>${vals.map(v => '<td class="num">' + (v || '–') + '</td>').join('')}</tr>` } if (!d.players[i].length) out += '<tr><td colspan="9" class="muted">Nog geen opstelling beschikbaar bij Clubee.</td></tr>'; out += `<tr><td colspan="2"><b>Totaal</b></td>${sums.map(v => '<td class="num"><b>' + (v ?? '–') + '</b></td>').join('')}</tr></tbody></table><h3>Staf</h3>${d.staff[i].length ? d.staff[i].map(s => '<p>' + esc(s) + '</p>').join('') : '<p class="muted">Niet beschikbaar in dit bestand.</p>'}</section>` }
    out += `</div><p class="muted">Goals = alle doelpunten, inclusief gescoorde zevenmeters. 7m = gescoorde zevenmeters (deel van Goals). 2' = aantal tweeminutenstraffen. Bl. = blauwe kaart; R. = rode kaart. Keepers worden alleen als dusdanig vermeld als de bron dit aangeeft.</p><h2>Wedstrijdverloop</h2><table class="protocol"><thead><tr><th>Tijd</th><th>${esc(displayTeamName(d.teams[0]))}</th><th>Stand / actie</th><th>${esc(displayTeamName(d.teams[1]))}</th></tr></thead><tbody>`;
    if (!d.events.length) out += '<tr><td colspan="4" class="muted">Nog geen wedstrijdverloop beschikbaar bij Clubee.</td></tr>';
    let period = 0; for (const e of d.events) { if (e.period !== period) { if (period) out += `<tr><td colspan="4"><b>Rust ${d.halftime.every(Number.isFinite) ? d.halftime.join(' – ') : 'onbekend'}</b></td></tr>`; period = e.period; out += `<tr><td colspan="4"><b>Helft ${period}</b></td></tr>` } const who = e.kind === 'Timeout' && e.team ? displayTeamName(e.team) : (e.nr ? '#' + e.nr + ' ' : '') + e.name; const note = e.team === null ? ' · Ploeg onbekend: ' + [e.unassigned, who].filter(Boolean).join(' · ') : ''; out += `<tr><td>${e.minute}:${String(e.second).padStart(2, '0')}</td><td>${e.team === d.teams[0] ? esc(who) : ''}</td><td>${e.score.join('–')} · ${esc((kindName[e.kind] || e.kind) + note)}</td><td>${e.team === d.teams[1] ? esc(who) : ''}</td></tr>` }
    out += `</tbody></table>${d.details ? '<h2>Aanvullende wedstrijdgegevens</h2><div class="details-source">' + esc(d.details) + '</div>' : ''}<footer class="muted">Bron: Clubee-tabbladen Gamesheet en Line up. ${d.events.length} gebeurtenissen; ${d.players[0].length} + ${d.players[1].length} spelers.</footer>`; document.querySelector('#report').innerHTML = out;
}

const status = document.querySelector('#status'), button = document.querySelector('#load');
function matchNumber(value) { const s = value.trim(); if (/^\d+$/.test(s)) return s; try { const u = new URL(s); if (!['www.clubee.com', 'clubee.com'].includes(u.hostname)) throw Error(); const m = u.pathname.match(/^\/handballbelgium\/games\/(\d+)(?:\/|$)/); if (m) return m[1] } catch { } throw Error('Vul een geldig wedstrijdnummer of Clubee-wedstrijdlink in.'); }
document.querySelector('#form').onsubmit = async event => {
    event.preventDefault(); let id; try { id = matchNumber(document.querySelector('#matchid').value) } catch (e) { status.textContent = e.message; return }
    button.disabled = true; document.querySelector('#exports').hidden = true; document.querySelector('#sources').textContent = ''; document.querySelector('#report').textContent = ''; current = null; status.className = '';
    try {
        status.textContent = 'Wedstrijdblad ophalen…';
        const response = await fetch('wedstrijdblad-data.php?' + new URLSearchParams({ match: id }), { signal: AbortSignal.timeout(60000) });
        const data = await response.json();
        if (!response.ok || !data.match) throw Error(data.error || 'Geen wedstrijdgegevens ontvangen.');
        const d = data.match; render(d); current = d;
        document.querySelector('#exports').hidden = false;
        status.textContent = 'Wedstrijd ' + id + ' opgehaald. ' + (d.verified === null ? 'Beschikbare opstellingen getoond; nog onvoldoende wedstrijdgegevens voor een controle.' : d.verified ? 'Doelpunten en ruststand gecontroleerd.' : 'Controleer de cijfers in het overzicht.');
    } catch (e) { status.textContent = e.message; status.className = 'error-message' } finally { button.disabled = false }
};
document.querySelector('#print').onclick = () => window.print();
document.querySelector('#save').onclick = () => {
    if (!current) return;
    try {
        // Use the displayed report and its stylesheet so the offline copy stays identical.
        const sheet = document.querySelector('#report-styles').sheet;
        if (!sheet) throw Error('De opmaak is nog niet geladen. Probeer opnieuw.');
        const css = Array.from(sheet.cssRules, rule => rule.cssText).join('\n');
        const html = '<!doctype html><html lang="nl"><head><meta charset="utf-8">'
            + '<meta name="viewport" content="width=device-width,initial-scale=1">'
            + '<title>Clubee wedstrijdblad</title><style>' + css.replace(/<\/style/gi, '<\\/style')
            + '</style></head><body><main><section class="tools">'
            + '<button id="print" type="button">Afdrukken / bewaren als PDF</button></section>'
            + '<article id="report">' + document.querySelector('#report').innerHTML
            + '</article></main><script>document.getElementById("print").onclick=()=>window.print();</script></body></html>';
        const url = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = 'Clubee-wedstrijdblad-' + current.matchId + '.html';
        a.click();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
        status.textContent = 'HTML downloaden is mislukt. ' + error.message;
        status.className = 'error-message';
    }
};

const linkedMatch = new URLSearchParams(location.search).get('match');
if (linkedMatch && /^\d+$/.test(linkedMatch)) {
    document.querySelector('#matchid').value = linkedMatch;
    document.querySelector('#form').requestSubmit();
}
