const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

module.exports = (async () => {
  const script = fs.readFileSync(path.join(__dirname, '../../programmas/handbal-live/index.js'), 'utf8');
  const settle = async () => { for (let i = 0; i < 30; i++) await Promise.resolve(); };
  function page() {
    const nodes = {}, calls = [], timers = new Map();
    let responseOverride, nextTimer = 0;
    for (const id of ['source', 'club', 'club-setting', 'club-status', 'club-first', 'club-first-setting', 'club-first-label', 'status', 'matches', 'period', 'start', 'end', 'settings', 'prev', 'current', 'next', 'refresh', 'auto-refresh', 'refresh-seconds', 'settings-status', 'active-selection', 'competition-ranking']) {
      nodes[id] = { id, value: id === 'refresh-seconds' ? '60' : '', checked: true, disabled: id === 'source', options: [], childElementCount: 0,
        replaceChildren(...options) { this.options = options; this.value = options[0]?.value || ''; this.innerHTML = ''; },
        set innerHTML(html) { this.html = html; this.childElementCount = html ? 1 : 0; if (id === 'source') this.value = 'club'; },
        get innerHTML() { return this.html || ''; },
      };
    }
    const display = iso => iso.split('-').reverse().join('/');
    const iso = input => input.includes('/') ? input.split('/').reverse().join('-') : input;
    const context = vm.createContext({
      document: { getElementById: id => nodes[id], querySelectorAll: () => Object.values(nodes) },
      location: { search: '' }, history: { replaceState() {} }, URLSearchParams, AbortSignal,
      Option: class { constructor(text, value) { this.text = text; this.value = value; } },
      setTimeout: (callback, delay) => { timers.set(++nextTimer, { callback, delay }); return nextTimer; }, clearTimeout: id => timers.delete(id),
      fetch: async (url, options) => {
        calls.push({ url, options });
        if (url === 'club-preference.php') return { ok: true, text: async () => JSON.stringify({ status: 'Club bewaard.' }) };
        if (responseOverride) { const result = responseOverride(); if (result) return result; }
        const query = new URLSearchParams(url.split('?')[1]);
        const init = query.get('action') === 'init';
        if (init) {
          query.set('source', 'club'); query.set('club', 'Aalst'); query.set('from', '2026-12-01'); query.set('to', '2026-12-06'); query.set('clubFirst', '1');
        }
        query.set('from', iso(query.get('from'))); query.set('to', iso(query.get('to')));
        if (query.get('action') === 'next') { query.set('from', '2026-12-08'); query.set('to', '2026-12-13'); }
        query.delete('action'); query.delete('previousClub');
        const club = query.get('club');
        return { ok: true, text: async () => JSON.stringify({ query: query.toString(), club,
          from: display(query.get('from')), to: display(query.get('to')), period: display(query.get('from')) + ' - ' + display(query.get('to')),
          options: init ? '<option value="club" selected>Onze club</option>' : null, clubs: init ? ['Aalst', 'HBC Apolloon Spurs', 'AtomiX'] : null,
          rankingHtml: query.get('source') === 'club' ? '' : '<a>Open Ranking</a>',
          html: '<article>' + club + '</article>', count: 1, status: '1 wedstrijd' }) };
      },
    });
    vm.runInContext(script, context);
    return { nodes, calls, timers, context, respond: callback => { responseOverride = callback; },
      async tick() { const [id, timer] = timers.entries().next().value; timers.delete(id); await timer.callback(); await settle(); },
      async apply() { await nodes.settings.onsubmit({ preventDefault() {} }); await settle(); },
    };
  }
  const first = page(); await settle();
  assert.equal(first.nodes['club-first-setting'].hidden, true, 'Hide club-first sorting when all club matches are active');
  first.nodes.club.value = 'HBC Apolloon Spurs'; first.nodes.club.onchange();
  assert.equal(first.calls.length, 1, 'Changing clubs must not fetch or save anything');
  assert.equal(first.nodes.matches.innerHTML, '<article>Aalst</article>', 'The applied club remains visible');
  assert.match(first.nodes['settings-status'].textContent, /Toepassen/);
  await first.tick();
  assert.equal(new URLSearchParams(first.calls.at(-1).url.split('?')[1]).get('club'), 'Aalst', 'Automatic refresh follows the applied club');
  assert.equal(first.nodes.club.value, 'HBC Apolloon Spurs', 'Automatic refresh preserves the draft club');
  assert.equal(first.nodes['active-selection'].textContent, 'Actieve club: Aalst');
  await first.nodes.next.onclick();
  const navigation = new URLSearchParams(first.calls.at(-1).url.split('?')[1]);
  assert.equal(navigation.get('club'), 'Aalst', 'Week navigation does not apply the draft club');
  assert.equal(navigation.get('from'), '2026-12-01');
  assert.equal(first.nodes.club.value, 'HBC Apolloon Spurs');
  await first.apply();
  const applied = new URLSearchParams(first.calls.at(-2).url.split('?')[1]);
  assert.equal(applied.get('action'), 'apply');
  assert.equal(applied.get('club'), 'HBC Apolloon Spurs');
  assert.equal(applied.get('previousClub'), 'Aalst', 'Only explicit apply identifies a club change');
  assert.equal(first.calls.at(-1).url, 'club-preference.php', 'Save the accepted club only after applying');
  assert.equal(first.nodes.matches.innerHTML, '<article>HBC Apolloon Spurs</article>');
  assert.equal(first.nodes['settings-status'].textContent, '');
  const saved = first.calls.filter(call => call.url === 'club-preference.php').length;
  await first.apply();
  assert.equal(first.calls.filter(call => call.url === 'club-preference.php').length, saved, 'Applying only dates does not save the club again');

  const competition = page(); await settle();
  competition.nodes.source.options = [{ value: 'club', textContent: 'Alle matchen van onze club' },
    { value: 'https://www.clubee.com/handballbelgium/testv4', textContent: 'DIVISION 1 (M)' }];
  competition.nodes.source.value = 'https://www.clubee.com/handballbelgium/testv4'; competition.nodes.source.onchange();
  competition.nodes.start.value = '10/12/2026'; competition.nodes.start.oninput();
  await competition.tick();
  const poll = new URLSearchParams(competition.calls.at(-1).url.split('?')[1]);
  assert.equal(poll.get('source'), 'club'); assert.equal(poll.get('from'), '2026-12-01');
  assert.equal(competition.nodes.source.value, 'https://www.clubee.com/handballbelgium/testv4');
  assert.equal(competition.nodes.start.value, '10/12/2026', 'Polling preserves draft dates');
  await competition.nodes.refresh.onclick();
  assert.equal(new URLSearchParams(competition.calls.at(-1).url.split('?')[1]).get('source'), 'club', 'Nu verversen does not apply draft settings');
  assert.equal(competition.nodes['club-first-setting'].hidden, true, 'A draft competition must not change controls for the active club view');
  competition.nodes.end.value = '18/12/2026'; competition.nodes.end.onchange();
  await competition.apply();
  assert.equal(competition.nodes['club-first-setting'].hidden, false, 'Show club-first sorting for an applied competition');
  assert.equal(competition.nodes['active-selection'].textContent, 'Gekozen competitie DIVISION 1 (M)');
  assert.equal(competition.nodes['competition-ranking'].innerHTML, '<a>Open Ranking</a>');
  assert.equal(competition.nodes['club-setting'].hidden, false, 'Keep the club selector visible in a competition');
  assert.equal(competition.nodes.club.required, false, 'A club is optional in a competition');
  competition.nodes.club.value = 'HBC Apolloon Spurs'; competition.nodes.club.onchange();
  await competition.apply();
  const competitionQuery = new URLSearchParams(competition.calls.at(-2).url.split('?')[1]);
  assert.equal(competitionQuery.get('source'), 'https://www.clubee.com/handballbelgium/testv4');
  assert.equal(competitionQuery.get('club'), 'HBC Apolloon Spurs');
  assert.equal(competitionQuery.get('clubFirst'), '1');
  assert.equal(competition.nodes['club-first-label'].textContent, 'HBC Apolloon Spurs bovenaan');
  const beforeSort = competition.calls.length;
  competition.nodes['club-first'].checked = false;
  await competition.nodes['club-first'].onchange();
  assert.equal(competition.calls.length, beforeSort + 1, 'Unchecking immediately requests a new sort without applying');
  const sorted = new URLSearchParams(competition.calls.at(-1).url.split('?')[1]);
  assert.equal(sorted.get('action'), 'sort');
  assert.equal(sorted.get('clubFirst'), '0');
  assert.equal(sorted.get('club'), 'HBC Apolloon Spurs');
  assert.equal(competition.nodes['settings-status'].textContent, '', 'Sorting alone leaves no pending form changes');
  competition.nodes.club.value = ''; competition.nodes.club.onchange();
  competition.nodes.start.value = 'invalid draft'; competition.nodes.start.oninput();
  competition.nodes.source.value = 'club'; competition.nodes.source.onchange();
  assert.equal(competition.nodes['club-first'].disabled, false, 'Sorting uses the active club even if the draft club is empty');
  competition.nodes['club-first'].checked = true;
  competition.respond(() => ({ ok: false, status: 504, text: async () => '' }));
  await competition.nodes['club-first'].onchange();
  const failedSort = competition.calls.at(-1).url;
  const sortQuery = new URLSearchParams(failedSort.split('?')[1]);
  assert.equal(sortQuery.get('clubFirst'), '1');
  assert.equal(sortQuery.get('club'), 'HBC Apolloon Spurs');
  assert.equal(sortQuery.get('source'), competitionQuery.get('source'), 'Sorting does not apply the draft competition');
  assert.equal(sortQuery.get('from'), sorted.get('from'), 'Sorting does not apply draft dates');
  competition.respond(() => null);
  await competition.nodes.refresh.onclick();
  assert.equal(competition.calls.at(-1).url, failedSort, 'Retry keeps the requested sort');
  assert.equal(competition.nodes.club.value, '', 'Sorting preserves the draft club');
  assert.equal(competition.nodes.start.value, 'invalid draft', 'Sorting preserves draft dates');
  assert.equal(competition.nodes.source.value, 'club', 'Sorting preserves the draft competition');
  assert.equal(competition.nodes['active-selection'].textContent, 'Gekozen competitie DIVISION 1 (M)', 'Heading follows applied competition while a club is drafted');
  assert.equal(competition.nodes['competition-ranking'].innerHTML, '<a>Open Ranking</a>');
  assert.match(competition.nodes['settings-status'].textContent, /Toepassen/);
  await competition.tick();
  assert.equal(new URLSearchParams(competition.calls.at(-1).url.split('?')[1]).get('clubFirst'), '1', 'Polling retains the new sort');
  competition.nodes.club.value = 'HBC Apolloon Spurs';
  competition.nodes.start.value = '10/12/2026';
  competition.nodes.source.value = 'club'; competition.nodes.source.onchange();
  assert.equal(competition.nodes.club.required, true, 'A club is required for the club-only view');
  assert.equal(competition.nodes['club-first-setting'].hidden, false, 'Keep sorting available until the club-only selection is applied');
  await competition.apply();
  assert.equal(competition.nodes['club-first-setting'].hidden, true, 'Hide sorting after applying all club matches');
  assert.equal(competition.nodes['competition-ranking'].innerHTML, '', 'Remove inline ranking when applying the club view');

  const interrupted = page(); await settle();
  interrupted.nodes.club.value = 'HBC Apolloon Spurs'; interrupted.nodes.club.onchange();
  interrupted.respond(() => ({ ok: false, status: 504, text: async () => '' }));
  await interrupted.apply();
  assert.equal(interrupted.calls.filter(call => call.url === 'club-preference.php').length, 0, 'Unaccepted requests must not save a new club');
  interrupted.nodes.club.value = 'AtomiX'; interrupted.nodes.club.onchange();
  interrupted.respond(() => null);
  await interrupted.tick();
  const retried = new URLSearchParams(interrupted.calls.at(-2).url.split('?')[1]);
  assert.equal(retried.get('club'), 'HBC Apolloon Spurs', 'Retry only the previously submitted club');
  assert.equal(interrupted.nodes.club.value, 'AtomiX', 'A failed apply must not consume later draft edits');
  assert.equal(interrupted.nodes['active-selection'].textContent, 'Actieve club: HBC Apolloon Spurs');
  assert.match(interrupted.nodes['settings-status'].textContent, /Toepassen/);
  const emptyDraft = page(); await settle();
  emptyDraft.nodes.club.value = 'HBC Apolloon Spurs'; emptyDraft.nodes.club.onchange();
  emptyDraft.respond(() => ({ ok: false, status: 504, text: async () => '' }));
  await emptyDraft.apply();
  emptyDraft.nodes.club.value = ''; emptyDraft.nodes.club.onchange();
  emptyDraft.respond(() => null);
  await emptyDraft.tick();
  assert.equal(new URLSearchParams(emptyDraft.calls.at(-2).url.split('?')[1]).get('club'), 'HBC Apolloon Spurs', 'An empty draft must not block retry of an already submitted club');
  assert.equal(emptyDraft.nodes.club.value, '', 'Keep the empty draft until explicitly applied');
  console.log('Explicit apply, active selection, draft preservation, preference saving and frozen retries: OK');
})();
