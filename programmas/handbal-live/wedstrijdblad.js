'use strict';
let current = null;
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const kindName = { 'Goal': 'Doelpunt', '7-meter throw scored': '7m gescoord', '7-meter throw missed': '7m gemist', "2' Exclusion": '2 minuten', 'Yellow Card': 'Gele kaart', 'Red Card': 'Rode kaart', 'Red card disqualification': 'Rode kaart / diskwalificatie', 'Blue Card': 'Blauwe kaart', 'Timeout': 'Time-out' };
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
    const extraDetails = [];
    if (Array.isArray(d.regulation)) extraDetails.push('Na reguliere speeltijd ' + d.regulation.join(' – '));
    if (d.shootout) {
        if (d.shootout.periodCode !== 'H2') extraDetails.push('Na verlengingen ' + d.shootout.before.join(' – '));
        extraDetails.push('Strafworpen ' + d.shootout.score.join(' – '));
    }
    const ok = d.verified; const pending = ok === null; let out = `<h1>Wedstrijdblad</h1><div class="score${extraDetails.length ? ' extended-score' : ''}"><span>${esc(displayTeamName(d.teams[0]))}</span><div><b>${d.score ? d.score.join(' – ') : '-'}</b><small>${esc(scoreDetail)}</small>${extraDetails.map(value => '<small>' + esc(value) + '</small>').join('')}</div><span>${esc(displayTeamName(d.teams[1]))}</span></div><div class="check ${pending || ok ? '' : 'error'}">${pending ? 'Nog onvoldoende wedstrijdgegevens voor een controle. Beschikbare opstellingen worden hieronder getoond.' : ok ? 'Controle geslaagd: doelpunten in opstelling en wedstrijdverloop komen overeen met eindstand en ruststand.' : 'Let op: opstelling, verloop of ruststand komen niet overeen. Controleer de gegevens op Clubee.'}</div>${officialsMarkup(d)}<h2>Opstellingen</h2><div class="teams">`;
    for (let i = 0; i < 2; i++) { out += `<section><h3>${esc(displayTeamName(d.teams[i]))}</h3><table><thead><tr>${['Nr', 'Speler', 'Goals', '7m', '7m mis', 'Geel', '2\'', 'Bl.', 'R.'].map(x => '<th>' + x + '</th>').join('')}</tr></thead><tbody>`; let sums = Array(7).fill(d.players[i].length ? 0 : null); for (const r of d.players[i]) { const vals = r.slice(3, 10).map(v => v == null ? null : +v); vals.forEach((v, j) => sums[j] = v === null || sums[j] === null ? null : sums[j] + v); out += `<tr><td>${esc(r[0])}</td><td>${esc(r[1])}</td>${vals.map(v => '<td class="num">' + (v || '–') + '</td>').join('')}</tr>` } if (!d.players[i].length) out += '<tr><td colspan="9" class="muted">Nog geen opstelling beschikbaar bij Clubee.</td></tr>'; out += `<tr><td colspan="2"><b>Totaal</b></td>${sums.map(v => '<td class="num"><b>' + (v ?? '–') + '</b></td>').join('')}</tr></tbody></table><h3>Staf</h3>${d.staff[i].length ? d.staff[i].map(s => '<p>' + esc(s) + '</p>').join('') : '<p class="muted">Niet beschikbaar in dit bestand.</p>'}</section>` }
    out += `</div><p class="muted">Goals = alle doelpunten, inclusief gescoorde zevenmeters. 7m = gescoorde zevenmeters (deel van Goals). 2' = aantal tweeminutenstraffen. Bl. = blauwe kaart; R. = rode kaart. Keepers worden alleen als dusdanig vermeld als de bron dit aangeeft.</p><h2>Wedstrijdverloop</h2><table class="protocol"><thead><tr><th>Tijd</th><th>${esc(displayTeamName(d.teams[0]))}</th><th>Stand / actie</th><th>${esc(displayTeamName(d.teams[1]))}</th></tr></thead><tbody>`;
    if (!d.events.length) out += '<tr><td colspan="4" class="muted">Nog geen wedstrijdverloop beschikbaar bij Clubee.</td></tr>';
    const periodCode = e => e.periodCode || (e.period > 2 ? 'ET' + (e.period - 2) : 'H' + e.period);
    const periodLabel = code => /^H[1-9]$/.test(code) ? 'Helft ' + code.slice(1)
        : /^ET[1-9]$/.test(code) ? 'Verlenging ' + code.slice(2)
        : code === 'shootout' ? 'Strafworpenreeks (afgeleid uit Clubee)' : 'Bronperiode ' + code;
    const divider = label => '<tr><td colspan="4"><b>' + esc(label) + '</b></td></tr>';
    let phase = '', previous = null, shootoutAttempts = 0;
    for (const e of d.events) {
        const nextPhase = e.shootout ? 'shootout' : periodCode(e);
        if (nextPhase !== phase) {
            if (previous) {
                if (phase === 'H1') out += divider('Rust ' + (d.halftime.every(Number.isFinite) ? d.halftime.join(' – ') : 'onbekend'));
                else if (phase === 'H2') out += divider('Na reguliere speeltijd ' + previous.score.join(' – '));
                else if (/^ET[1-9]$/.test(phase)) out += divider((nextPhase === 'shootout' ? 'Na verlengingen' : 'Na verlenging ' + phase.slice(2)) + ' ' + previous.score.join(' – '));
            }
            phase = nextPhase;
            out += divider(periodLabel(phase));
        }
        const who = e.kind === 'Timeout' && e.team ? displayTeamName(e.team) : (e.nr ? '#' + e.nr + ' ' : '') + e.name;
        const note = e.team === null ? ' · Ploeg onbekend: ' + [e.unassigned, who].filter(Boolean).join(' · ') : '';
        const action = e.shootout ? (e.kind === '7-meter throw missed' ? 'Strafworp gemist' : 'Strafworp gescoord') : (kindName[e.kind] || e.kind);
        out += `<tr${Number.isSafeInteger(e.actionId) ? ' data-action-id="' + e.actionId + '"' : ''}><td>${e.minute}:${String(e.second).padStart(2, '0')}</td><td>${e.team === d.teams[0] ? esc(who) : ''}</td><td>${e.score.join('–')} · ${esc(action + note)}</td><td>${e.team === d.teams[1] ? esc(who) : ''}</td></tr>`;
        if (e.shootout && d.shootout) {
            shootoutAttempts++;
            // Count actual attempts (goals AND misses). Never invent throws
            // when Clubee ends a series early. Do not claim a partial score
            // when the same-clock sequence could not be verified.
            if (shootoutAttempts % 10 === 0 && d.orderVerified === true) {
                const seriesScore = e.score.map((value, i) => value - d.shootout.before[i]);
                out += divider('Na ' + shootoutAttempts + ' strafworpen: ' + seriesScore.join(' – ')
                    + ' (totaal ' + e.score.join(' – ') + ')');
            }
        }
        previous = e;
    }
    if (d.shootout) out += divider('Strafworpen ' + d.shootout.score.join(' – ')
        + ' (' + shootoutAttempts + ' pogingen; eindstand ' + d.score.join(' – ') + ')');
    const sourceWarnings = [];
    if (d.orderVerified === false && d.events.length) sourceWarnings.push('De volledige actievolgorde kon niet worden bevestigd. Tussenstanden bij gelijke tijdstippen kunnen afwijken.');
    if (d.unknownPeriods?.length) sourceWarnings.push('Onbekende periodecode(s): ' + d.unknownPeriods.join(', ') + '. De gebeurtenissen zijn wel getoond.');
    if (d.unparsed?.length) sourceWarnings.push(d.unparsed.length + ' bronactie(s) konden niet automatisch worden verwerkt; zie hieronder.');
    const warningsMarkup = sourceWarnings.length ? '<div class="check error">' + sourceWarnings.map(w => '<p>' + esc(w) + '</p>').join('')
        + (d.unparsed?.length ? '<ul>' + d.unparsed.map(a => '<li>' + esc(a) + '</li>').join('') + '</ul>' : '') + '</div>' : '';
    const orderNote = d.actionIdsUsed ? '<p class="muted">Volgorde: speelperiode, wedstrijdtijd en bij gelijke tijd het Clubee-actie-ID.</p>' : '';
    const shootoutNote = d.shootout ? '<p class="muted">Clubee geeft geen aparte strafworpenperiode: de reeks is afgeleid uit de gegroepeerde acties op ' + esc(d.shootout.minute) + ':00 bij gelijkstand. Clubee telt de gescoorde strafworpen mee in de eindstand en opstelling.</p>' : '';
    out += `</tbody></table>${shootoutNote}${orderNote}${warningsMarkup}${d.details ? '<h2>Aanvullende wedstrijdgegevens</h2><div class="details-source">' + esc(d.details) + '</div>' : ''}<footer class="muted">Bron: Clubee-tabbladen Gamesheet en Line up. ${d.events.length} verwerkte gebeurtenissen${d.unparsed?.length ? "; " + d.unparsed.length + " onverwerkte bronacties" : ""}; ${d.players[0].length} + ${d.players[1].length} spelers.</footer>`; document.querySelector('#report').innerHTML = out;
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
