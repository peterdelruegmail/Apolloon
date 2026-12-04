const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

module.exports = (async () => {
  const script = fs.readFileSync(path.join(__dirname, '../../programmas/handbal-live/index.js'), 'utf8');
  const settle = async () => { for (let i = 0; i < 30; i++) await Promise.resolve(); };
  function page(stored = null) {
    const nodes = {}, timers = new Map(), requests = [], values = new Map();
    let responseOverride, nextTimer = 0;
    if (stored) values.set('handbal-live-refresh', JSON.stringify(stored));
    for (const id of ['source', 'club', 'club-setting', 'club-status', 'club-first', 'club-first-label', 'status', 'matches', 'period', 'start', 'end', 'settings', 'prev', 'current', 'next', 'refresh', 'auto-refresh', 'refresh-seconds', 'settings-status', 'active-selection']) {
      nodes[id] = { id, value: id === 'refresh-seconds' ? '60' : '', checked: true, disabled: id === 'source', options: [],
        childElementCount: 0, textContent: '',
        replaceChildren(...options) { this.options = options; this.value = options[0]?.value || ''; this.innerHTML = ''; },
        set innerHTML(html) { this.html = html; this.childElementCount = html ? 1 : 0; if (id === 'source') this.value = 'club'; },
        get innerHTML() { return this.html; },
      };
    }
    const payload = {
      query: 'source=club&club=Aalst&from=2026-12-01&to=2026-12-06&clubFirst=1', club: 'Aalst',
      from: '01/12/2026', to: '06/12/2026', period: 'Deze week',
      options: '<option value="club" selected>Alle matchen van onze club</option>', clubs: ['Aalst'],
      html: '<article>Aalst</article>', count: 1, status: '1 wedstrijd',
    };
    const context = vm.createContext({
      document: { getElementById: id => nodes[id], querySelectorAll: () => Object.values(nodes) },
      location: { search: '' }, history: { replaceState() {} }, URLSearchParams, AbortSignal,
      Option: class { constructor(text, value) { this.text = text; this.value = value; } },
      localStorage: { getItem: key => values.get(key) || null, setItem: (key, value) => values.set(key, value) },
      setTimeout: (callback, delay) => { timers.set(++nextTimer, { callback, delay }); return nextTimer; },
      clearTimeout: id => timers.delete(id),
      fetch: async (url, options) => {
        requests.push({ url, options });
        if (responseOverride) return responseOverride();
        return { ok: true, text: async () => JSON.stringify(payload) };
      },
    });
    vm.runInContext(script, context);
    return { nodes, timers, requests, values, payload, context,
      respond: callback => { responseOverride = callback; },
      async tick() { const [id, timer] = timers.entries().next().value; timers.delete(id); await timer.callback(); await settle(); },
    };
  }
  const first = page();
  await settle();
  assert.equal(first.timers.size, 1);
  assert.equal([...first.timers.values()][0].delay, 60000, 'Default refresh interval is 60 seconds');
  const initialRequests = first.requests.length;
  first.nodes['auto-refresh'].checked = false;
  first.nodes['auto-refresh'].onchange();
  assert.equal(first.timers.size, 0, 'Disabling refresh cancels the pending poll');
  assert.equal(first.requests.length, initialRequests, 'Changing refresh settings does not fetch matches');
  await vm.runInContext('refresh()', first.context);
  assert.equal(first.timers.size, 0, 'A manual refresh does not re-enable automatic polling');
  first.nodes['refresh-seconds'].value = '75';
  first.nodes['refresh-seconds'].onchange();
  first.nodes['auto-refresh'].checked = true;
  first.nodes['auto-refresh'].onchange();
  assert.equal([...first.timers.values()][0].delay, 75000, 'Chosen interval controls the timer');
  assert.deepEqual(JSON.parse(first.values.get('handbal-live-refresh')), { enabled: true, seconds: 75 });
  first.nodes['refresh-seconds'].value = '0';
  first.nodes['refresh-seconds'].onchange();
  assert.equal(first.nodes['refresh-seconds'].value, '60', 'Invalid interval resets to the default');
  for (const invalid of ['29', '30.5', '3601']) {
    first.nodes['refresh-seconds'].value = invalid;
    first.nodes['refresh-seconds'].onchange();
    assert.equal(first.nodes['refresh-seconds'].value, '60', 'Invalid interval must fall back to 60 seconds');
    assert.equal([...first.timers.values()][0].delay, 60000);
  }
  first.nodes['refresh-seconds'].value = '30';
  first.nodes['refresh-seconds'].onchange();
  assert.equal([...first.timers.values()][0].delay, 30000, 'Minimum allowed interval is 30 seconds');
  const tooFast = page({ enabled: false, seconds: 5 });
  await settle();
  assert.equal(tooFast.nodes['refresh-seconds'].value, '60', 'Previously stored short intervals use the new default');
  assert.equal(tooFast.nodes['auto-refresh'].checked, false, 'Migrating an interval preserves the on/off choice');
  const minimum = page({ enabled: true, seconds: 30 });
  await settle();
  assert.equal([...minimum.timers.values()][0].delay, 30000, 'Keep a valid saved minimum interval');

  const returning = page({ enabled: false, seconds: 60 });
  await settle();
  assert.equal(returning.nodes['auto-refresh'].checked, false, 'Restore the previous on/off choice');
  assert.equal(returning.nodes['refresh-seconds'].value, '60');
  assert.equal(returning.timers.size, 0);
  returning.respond(() => ({ ok: false, status: 504, text: async () => '' }));
  await vm.runInContext('refresh()', returning.context);
  assert.match(returning.nodes.status.textContent, /leeg of onvolledig antwoord \(HTTP 504\)/);
  assert.doesNotMatch(returning.nodes.status.textContent, /JSON|Automatisch opnieuw/);
  assert.equal(returning.timers.size, 0, 'A truncated response must not schedule a retry when polling is off');
  returning.respond(() => ({ ok: true, text: async () => '<html>Hosting error</html>' }));
  await vm.runInContext('refresh()', returning.context);
  assert.match(returning.nodes.status.textContent, /leeg of onvolledig antwoord/);

  let release;
  first.respond(() => new Promise(resolve => { release = resolve; }));
  const request = vm.runInContext('refresh()', first.context);
  await settle();
  assert.equal(first.nodes['auto-refresh'].disabled, false, 'Refresh controls remain usable while loading');
  first.nodes['auto-refresh'].checked = false;
  first.nodes['auto-refresh'].onchange();
  release({ ok: true, text: async () => JSON.stringify(first.payload) });
  await request;
  assert.equal(first.timers.size, 0, 'Disabling during a request also prevents the next poll');

  const loading = page({ enabled: false, seconds: 30 });
  await settle();
  loading.respond(() => ({ ok: true, text: async () => JSON.stringify({ ...loading.payload,
    loading: true, retryAfter: 1, count: 0, html: '', status: 'Clubkalender laden (6/57 reeksen)...' }) }));
  await vm.runInContext('refresh()', loading.context);
  assert.equal([...loading.timers.values()][0].delay, 1000, 'Finish an explicitly requested cold calendar load even when periodic updates are off');
  loading.respond(() => ({ ok: true, text: async () => JSON.stringify(loading.payload) }));
  await loading.tick();
  assert.equal(loading.nodes.matches.innerHTML, '<article>Aalst</article>');
  assert.equal(loading.timers.size, 0, 'Once loaded, periodic updates remain off');
  loading.respond(() => ({ ok: true, text: async () => JSON.stringify({ ...loading.payload,
    refreshing: true, retryAfter: 1, status: 'Clubkalender wordt vernieuwd (4/57 reeksen).' }) }));
  await vm.runInContext('refresh()', loading.context);
  assert.equal(loading.nodes.matches.innerHTML, '<article>Aalst</article>', 'Keep complete cached matches visible while refreshing');
  assert.equal([...loading.timers.values()][0].delay, 1000, 'Manual refresh finishes all batches when periodic updates are off');
  loading.respond(() => ({ ok: false, status: 504, text: async () => '' }));
  await loading.tick();
  assert.equal(loading.timers.size, 0, 'An interrupted scan does not retry indefinitely when automatic updates are off');
  const interruptedWeek = page();
  await settle();
  interruptedWeek.respond(() => ({ ok: false, status: 504, text: async () => '' }));
  await vm.runInContext('refresh("next")', interruptedWeek.context);
  interruptedWeek.respond(() => ({ ok: true, text: async () => JSON.stringify(interruptedWeek.payload) }));
  await interruptedWeek.tick();
  assert.equal(new URLSearchParams(interruptedWeek.requests.at(-1).url.split('?')[1]).get('action'), 'next', 'Retry an interrupted week request instead of silently returning to the previous week');
  console.log('Refresh on/off, intervals, saved settings, busy controls, incomplete JSON and staged loading: OK');
})();
