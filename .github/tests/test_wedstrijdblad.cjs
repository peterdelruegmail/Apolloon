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
    console.log('Wedstrijdblad display tests passed.');
}
run().catch(error => { console.error(error); process.exitCode = 1; });
