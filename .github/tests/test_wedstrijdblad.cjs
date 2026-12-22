const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const path = require('node:path');
async function run() {
    const elements = Object.fromEntries(['report', 'status', 'load', 'form', 'matchid', 'exports', 'sources',
        'print', 'save', 'report-styles'].map(id => [id, {innerHTML: '', textContent: ''}]));
    elements.matchid.value = '123';
    elements['report-styles'].sheet = {cssRules: [{cssText: 'body { color: black; }'}]};
    let data = {teams: ['Home', 'Away'], score: null, halftime: [null, null], verified: null,
        players: [[['7', '<Player>', null, null, null, null, null, null, null, null]], []],
        staff: [[], []], events: [], matchId: '123', details: 'Wedstrijd: 12/12/2026 om 17:45'};
    let saved, printed = false, downloaded;
    const context = vm.createContext({document: {
        querySelector: selector => elements[selector.slice(1)],
        createElement: () => ({click() { downloaded = this.download; }})
    }, location: {search: ''}, URLSearchParams, AbortSignal,
    URL: {createObjectURL(blob) { saved = blob; return 'blob:report'; }, revokeObjectURL() {}}, Blob,
    setTimeout() {}, displayTeamName: value => value,
    window: {print() { printed = true; }},
    fetch: async () => ({ok: true, json: async () => ({match: data})})});
    vm.runInContext(fs.readFileSync(path.join(__dirname, '../../programmas/handbal-live/wedstrijdblad.js'), 'utf8'), context);
    const load = () => elements.form.onsubmit({preventDefault() {}});
    await load();
    assert.match(elements.report.innerHTML, /<b>-<\/b><small>Wedstrijd: 12\/12\/2026 om 17:45<\/small>/);
    assert.doesNotMatch(elements.report.innerHTML, /Rust onbekend/);
    assert.match(elements.report.innerHTML, /&lt;Player&gt;/);
    assert.match(elements.report.innerHTML, /Nog geen opstelling beschikbaar/);
    assert.match(elements.report.innerHTML, /Nog geen wedstrijdverloop beschikbaar/);
    assert.doesNotMatch(elements.report.innerHTML, /class="check error"|Controle geslaagd|<b>0<\/b>/);
    assert.match(elements.status.textContent, /nog onvoldoende wedstrijdgegevens/);
    assert.equal(elements.exports.hidden, false);
    elements.print.onclick();
    assert(printed);
    elements.save.onclick();
    assert.equal(downloaded, 'Clubee-wedstrijdblad-123.html');
    assert((await saved.text()).includes(elements.report.innerHTML), 'Download includes lineup without match data');
    data = {...data, details: ''};
    await load();
    assert.match(elements.report.innerHTML, /<small>Datum en aanvangsuur onbekend<\/small>/);
    data = {...data, details: '<script>test</script>'};
    await load();
    assert.match(elements.report.innerHTML, /<small>&lt;script&gt;test&lt;\/script&gt;<\/small>/);
    data = {...data, score: [0, 0]};
    await load();
    assert.match(elements.report.innerHTML, /0 – 0/);
    assert.match(elements.report.innerHTML, /<small>Rust onbekend<\/small>/);
    data = {...data, halftime: [0, 0]};
    await load();
    assert.match(elements.report.innerHTML, /<small>Rust 0 – 0<\/small>/);
    for (const verified of [true, false]) {
        data = {...data, verified};
        await load();
        assert.equal(elements.report.innerHTML.includes('class="check error"'), !verified);
        assert.equal(elements.report.innerHTML.includes('Controle geslaagd'), verified);
    }
    const event = (periodCode, minute, score, kind, team, shootout = false) => ({
        periodCode, minute, second: 0, score, kind, team, shootout, nr: '7', name: 'Test Player'
    });
    data = {...data, verified: true, score: [4,5], halftime: [1,0], regulation: [1,1],
        shootout: {before: [3,3], score: [1,2], minute: 80, periodCode: 'ET4', inferred: true},
        events: [
            event('H1', 1, [1,0], 'Goal', 'Home'), event('H2', 35, [1,1], 'Goal', 'Away'),
            event('ET1', 61, [2,1], 'Goal', 'Home'), event('ET2', 66, [2,2], 'Goal', 'Away'),
            event('ET3', 71, [2,3], 'Goal', 'Away'), event('ET4', 77, [3,3], 'Goal', 'Home'),
            event('ET4', 80, [4,3], '7-meter throw scored', 'Home', true),
            event('ET4', 80, [4,4], 'Goal', 'Away', true),
            event('ET4', 80, [4,4], '7-meter throw missed', 'Home', true),
            event('ET4', 80, [4,5], '7-meter throw scored', 'Away', true)
        ]};
    await load();
    data.actionIdsUsed = true; data.orderVerified = true;
    data.events.forEach((e, i) => { e.actionId = i+1; });
    await load();
    const report = elements.report.innerHTML;
    assert.match(report, /Rust 1 – 0/);
    assert.match(report, /Na reguliere speeltijd 1 – 1/);
    assert.match(report, /Na verlenging 1 2 – 1/);
    assert.match(report, /Na verlenging 2 2 – 2/);
    assert.match(report, /Na verlenging 3 2 – 3/);
    assert.match(report, /Na verlengingen 3 – 3/);
    assert.match(report, /Strafworpen 1 – 2 \(4 pogingen; eindstand 4 – 5\)/);
    assert.doesNotMatch(report, /Na 10 strafworpen:/, 'A series that stops early has no invented attempts or subtotal');
    for (let n = 1; n <= 4; n++) assert(report.includes('Verlenging ' + n));
    assert.match(report, /Strafworpenreeks \(afgeleid uit Clubee\)/);
    assert.match(report, /Strafworp gemist/);
    assert.match(report, /data-action-id="10"/);
    assert.match(report, /Clubee-actie-ID/);
    assert.match(report, /Strafworp gescoord/);
    assert.equal((report.match(/<b>Rust /g) || []).length, 1, 'Only the first half ends with the half-time score');
    elements.save.onclick();
    assert((await saved.text()).includes(report), 'Offline report includes overtime and shootout');
    const shortData = data;
    const series = [
        event('ET4', 80, [3,3], '7-meter throw missed', 'Away', true),
        event('ET4', 80, [4,3], 'Goal', 'Home', true),
        event('ET4', 80, [4,4], 'Goal', 'Away', true),
        event('ET4', 80, [5,4], 'Goal', 'Home', true),
        event('ET4', 80, [5,5], 'Goal', 'Away', true),
        event('ET4', 80, [6,5], 'Goal', 'Home', true),
        event('ET4', 80, [6,6], 'Goal', 'Away', true),
        event('ET4', 80, [7,6], 'Goal', 'Home', true),
        event('ET4', 80, [7,7], 'Goal', 'Away', true),
        event('ET4', 80, [7,7], '7-meter throw missed', 'Home', true),
        event('ET4', 80, [7,7], '7-meter throw missed', 'Home', true),
        event('ET4', 80, [7,8], 'Goal', 'Away', true)
    ];
    data = {...shortData, score: [7,8], shootout: {...shortData.shootout, score: [4,5]},
        events: [...shortData.events.slice(0,6), ...series]};
    data.events.forEach((e, i) => { e.actionId = i+1; });
    await load();
    const longerReport = elements.report.innerHTML;
    assert.match(longerReport, /Na 10 strafworpen: 4 – 4 \(totaal 7 – 7\)/);
    assert.match(longerReport, /Strafworpen 4 – 5 \(12 pogingen; eindstand 7 – 8\)/);
    assert(longerReport.indexOf('data-action-id="16"') < longerReport.indexOf('Na 10 strafworpen:'));
    assert(longerReport.indexOf('Na 10 strafworpen:') < longerReport.indexOf('data-action-id="17"'));
    data = {...data, orderVerified: false};
    await load();
    assert.doesNotMatch(elements.report.innerHTML, /Na 10 strafworpen:/, 'No unverified partial shootout score');
    data = shortData;
    data = {...data, verified: false, actionIdsUsed: false, orderVerified: false, shootout: null, unknownPeriods: ['SO'],
        unparsed: ['<source>'], events: [...data.events, event('SO', 81, [4,5], 'New source action', 'Home')]};
    await load();
    assert.match(elements.report.innerHTML, /Bronperiode SO/);
    assert.match(elements.report.innerHTML, /actievolgorde kon niet worden bevestigd/);
    assert.match(elements.report.innerHTML, /New source action/);
    assert.match(elements.report.innerHTML, /Onbekende periodecode\(s\)/);
    assert.match(elements.report.innerHTML, /1 bronactie\(s\)/);
    assert.match(elements.report.innerHTML, /&lt;source&gt;/);
    assert.doesNotMatch(elements.report.innerHTML, /<source>/);
    console.log('Wedstrijdblad display tests passed.');
}
run().catch(error => { console.error(error); process.exitCode = 1; });
