const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

module.exports = (async () => {
  const source = fs.readFileSync(path.join(__dirname, '../../programmas/handbal-live/index.js'), 'utf8');
  const settle = async () => { for (let i = 0; i < 30; i++) await Promise.resolve(); };
  function browser(savedClub = '', saveFails = false) {
    const calls = [], timers = new Map(), elements = new Map();
    class Element {
      constructor(id) { this.id = id; this.value = ''; this.disabled = false; this.checked = true; this.options = []; this.childElementCount = 0; }
      replaceChildren(...options) { this.options = options; this.childElementCount = options.length; this.value = options[0]?.value || ''; }
      set innerHTML(html) {
        this.html = html; this.childElementCount = html ? 1 : 0;
        if (this.id === 'source') {
          this.value = /<option value="([^"]*)" selected/.exec(html)?.[1] || '';
        }
      }
      get innerHTML() { return this.html; }
    }
    const ids = ['source', 'club', 'club-setting', 'club-status', 'club-first', 'club-first-setting', 'club-first-label', 'status', 'matches', 'period', 'start', 'end', 'settings', 'prev', 'current', 'next', 'refresh', 'auto-refresh', 'refresh-seconds', 'settings-status', 'active-selection', 'competition-ranking'];
    ids.forEach(id => elements.set(id, new Element(id)));
    elements.get('refresh-seconds').value = '60';
    elements.get('source').disabled = true;
    const context = vm.createContext({
      URLSearchParams, AbortSignal, console,
      Option: class { constructor(text, value) { this.text = text; this.value = value; } },
      location: { search: '' }, history: { replaceState() {} },
      document: { getElementById: id => elements.get(id), querySelectorAll: () => [...elements.values()] },
      setTimeout: fn => { const id = timers.size + 1; timers.set(id, fn); return id; },
      clearTimeout: id => timers.delete(id),
      fetch: async (url, options) => {
        calls.push({ url, options });
        if (url === 'club-preference.php') return { ok: !saveFails, text: async () => JSON.stringify(saveFails
          ? { error: 'Opslag niet beschikbaar.' } : { status: 'Club bewaard.' }) };
        const request = new URLSearchParams(url.split('?')[1]);
        const init = request.get('action') === 'init';
        const club = init ? savedClub : request.get('club');
        const source = init ? 'club' : request.get('source');
        const query = new URLSearchParams({ source, club, from: '2026-12-01', to: '2026-12-06', clubFirst: '1' }).toString();
        const waiting = source === 'club' && !club;
        return { ok: true, text: async () => JSON.stringify({ query, club, from: '01/12/2026', to: '06/12/2026', period: 'Deze week',
          options: init ? '<option value="club" selected>Alle matchen van onze club</option>' : null,
          clubs: init ? ['Aalst', 'HBC Apolloon Spurs'] : null,
          html: waiting ? '' : '<article>Wedstrijd</article>', count: waiting ? 0 : 1,
          status: waiting ? 'Kies je club om de wedstrijden op te halen.' : '1 wedstrijd' }) };
      },
    });
    vm.runInContext(source, context);
    return { calls, timers, get: id => elements.get(id), context };
  }
  const first = browser();
  await settle();
  assert.equal(first.calls.length, 1, 'Only initialize the form before a club is chosen');
  assert.equal(first.timers.size, 0, 'No match polling before a club is chosen');
  assert.equal(first.get('club-setting').hidden, false);
  assert.equal(first.get('club').options.length, 3);
  const apolloonOption = first.get('club').options.find(option => option.value === 'HBC Apolloon Spurs');
  assert.equal(apolloonOption.text, 'Apolloon Spurs', 'Shorten the visible club name while retaining its canonical value');
  first.get('club').value = 'Aalst';
  await first.get('club').onchange();
  assert.equal(first.calls.length, 1, 'Changing the dropdown is only a draft');
  await first.get('settings').onsubmit({ preventDefault() {} });
  await settle();
  assert.equal(new URLSearchParams(first.calls[1].url.split('?')[1]).get('club'), 'Aalst');
  assert.equal(new URLSearchParams(first.calls[1].url.split('?')[1]).get('action'), 'apply');
  assert.equal(first.calls[2].url, 'club-preference.php');
  assert.deepEqual(JSON.parse(first.calls[2].options.body), { club: 'Aalst' });
  assert.equal(first.get('matches').innerHTML, '<article>Wedstrijd</article>');
  assert.equal(first.timers.size, 1, 'Poll the selected club');
  assert.equal(first.get('club-first-label').textContent, 'Aalst bovenaan');
  first.get('club').value = '';
  await first.get('club').onchange();
  assert.equal(first.timers.size, 1, 'The applied club remains active while drafting');
  assert.equal(first.get('matches').childElementCount, 1, 'Keep the applied club visible until a new selection is applied');
  assert.equal(first.calls.length, 3, 'Deselecting must not fetch matches');

  const returning = browser('HBC Apolloon Spurs');
  await settle();
  assert.equal(returning.get('club').value, 'HBC Apolloon Spurs');
  assert.equal(returning.timers.size, 1, 'Use the saved club on a return visit');
  const unavailable = browser('', true);
  await settle();
  unavailable.get('club').value = 'Aalst';
  await unavailable.get('club').onchange();
  await unavailable.get('settings').onsubmit({ preventDefault() {} });
  await settle();
  assert.match(unavailable.get('club-status').textContent, /niet bewaard/);
  assert.equal(unavailable.get('matches').innerHTML, '<article>Wedstrijd</article>', 'Storage failure must not block matches');
  console.log('Club dropdown, deferred loading, saving, return visits and storage failure: OK');
})();
