const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '../../programmas/handbal-live/score-wake-lock.js'), 'utf8');
function eventTarget(properties = {}) {
    const listeners = {};
    return {...properties,
        addEventListener(type, callback) { (listeners[type] ??= []).push(callback); },
        emit(type) { for (const callback of listeners[type] || []) callback(); }
    };
}
function sentinel() {
    return eventTarget({released: false, releases: 0,
        async release() { this.released = true; this.releases++; this.emit('release'); }
    });
}
function setup({supported = true, secure = true} = {}) {
    const checkbox = eventTarget({checked: false, disabled: false});
    const status = {textContent: ''};
    const document = eventTarget({visibilityState: 'visible',
        getElementById: id => id === 'keep-screen-on' ? checkbox : status});
    const window = eventTarget({isSecureContext: secure});
    const requests = [];
    const navigator = supported ? {wakeLock: {request(type) {
        assert.equal(type, 'screen');
        return new Promise((resolve, reject) => requests.push({resolve, reject}));
    }}} : {};
    vm.runInNewContext(source, {document, window, navigator});
    return {checkbox, status, document, window, requests,
        toggle(value) { checkbox.checked = value; checkbox.emit('change'); },
        visibility(value) { document.visibilityState = value; document.emit('visibilitychange'); }
    };
}
const settle = () => new Promise(resolve => setImmediate(resolve));
async function run() {
    const page = setup();
    assert.equal(page.requests.length, 0, 'Screen stays under device control until checked');
    page.toggle(true);
    const first = sentinel();
    page.requests[0].resolve(first);
    await settle();
    assert.match(page.status.textContent, /Actief/);
    page.window.emit('pageshow');
    assert.equal(page.requests.length, 1, 'No duplicate lock while active');
    page.toggle(false);
    await settle();
    assert.equal(first.releases, 1, 'Unchecking releases the screen');
    assert.equal(page.status.textContent, '');

    page.toggle(true);
    const second = sentinel();
    page.requests[1].resolve(second);
    await settle();
    page.visibility('hidden');
    await settle();
    assert.equal(second.releases, 1, 'Leaving the tab releases the lock');
    assert.equal(page.checkbox.checked, true, 'Keep the choice while away');
    assert.match(page.status.textContent, /Gepauzeerd/);
    page.visibility('visible');
    const third = sentinel();
    page.requests[2].resolve(third);
    await settle();
    assert.match(page.status.textContent, /Actief/, 'Returning restores the selected lock');
    page.window.emit('pagehide');
    await settle();
    assert.equal(third.releases, 1, 'Navigating away releases the lock');
    page.window.emit('pageshow');
    const fourth = sentinel();
    page.requests[3].resolve(fourth);
    await settle();
    await fourth.release();
    assert.equal(page.checkbox.checked, false, 'A system release no longer claims the screen stays on');
    assert.match(page.status.textContent, /gestopt door je toestel/);
    page.toggle(true);
    page.requests[4].reject(new Error('Power saving'));
    await settle();
    assert.equal(page.checkbox.checked, false);
    assert.match(page.status.textContent, /batterijbesparing/);

    const pending = setup();
    pending.toggle(true);
    pending.toggle(false);
    const late = sentinel();
    pending.requests[0].resolve(late);
    await settle();
    assert.equal(late.releases, 1, 'An unchecked pending request must not keep the screen on');
    assert.equal(pending.status.textContent, '');

    const switching = setup();
    switching.toggle(true);
    switching.visibility('hidden');
    const hidden = sentinel();
    let finishRelease;
    hidden.release = () => new Promise(resolve => { hidden.releases++; finishRelease = resolve; });
    switching.requests[0].resolve(hidden);
    await settle();
    switching.visibility('visible');
    assert.equal(switching.requests.length, 1, 'Wait for the pending release');
    finishRelease();
    await settle();
    assert.equal(switching.requests.length, 2, 'Returning during a pending release still reacquires');
    switching.requests[1].resolve(sentinel());
    await settle();
    assert.match(switching.status.textContent, /Actief/);

    for (const options of [{supported: false}, {secure: false}]) {
        const unsupported = setup(options);
        assert.equal(unsupported.checkbox.disabled, true);
        assert.match(unsupported.status.textContent, /niet beschikbaar/);
        assert.equal(unsupported.requests.length, 0);
    }
    const html = fs.readFileSync(path.join(__dirname, '../../programmas/handbal-live/score.html'), 'utf8');
    assert.match(html, /id="keep-screen-on" type="checkbox"/);
    assert.match(html, /src="score-wake-lock\.js\?v=\d+"/);
    console.log('Live Score wake lock tests passed.');
}
run().catch(error => { console.error(error); process.exitCode = 1; });
