'use strict';
(() => {
    const checkbox = document.getElementById('keep-screen-on');
    const status = document.getElementById('wake-lock-status');
    if (!window.isSecureContext || !navigator.wakeLock?.request) {
        checkbox.disabled = true;
        status.textContent = 'Scherm aanhouden is niet beschikbaar. Open deze pagina via HTTPS in een recente browser.';
        return;
    }

    let lock = null;
    let requesting = false;
    let pageActive = true;
    const visible = () => pageActive && document.visibilityState === 'visible';
    const paused = 'Gepauzeerd. Scherm aanhouden wordt hervat zodra deze pagina zichtbaar is.';

    async function release() {
        const previous = lock;
        lock = null;
        if (previous) {
            try { await previous.release(); }
            catch { status.textContent = 'Scherm aanhouden kon niet worden uitgeschakeld. Sluit deze pagina om te stoppen.'; }
        }
    }

    async function request() {
        if (!checkbox.checked || lock || requesting || !visible()) return;
        requesting = true;
        let discarded = false;
        status.textContent = 'Scherm aanhouden inschakelen…';
        try {
            const acquired = await navigator.wakeLock.request('screen');
            // The user can uncheck or leave the page while the request is pending.
            if (!checkbox.checked || !visible()) {
                discarded = true;
                await acquired.release();
                return;
            }
            lock = acquired;
            acquired.addEventListener('release', () => {
                if (lock !== acquired) return;
                lock = null;
                if (!checkbox.checked) return;
                if (!visible()) status.textContent = paused;
                else {
                    checkbox.checked = false;
                    status.textContent = 'Scherm aanhouden is gestopt door je toestel. Vink opnieuw aan om te proberen.';
                }
            });
            status.textContent = 'Actief: het scherm blijft aan zolang deze pagina zichtbaar is.';
        } catch {
            if (checkbox.checked) {
                checkbox.checked = false;
                status.textContent = 'Scherm aanhouden lukt niet. Controleer de batterijbesparing en probeer opnieuw.';
            }
        } finally {
            requesting = false;
            if (discarded && checkbox.checked && visible()) request();
        }
    }

    checkbox.addEventListener('change', () => {
        if (checkbox.checked) request();
        else {
            status.textContent = '';
            release();
        }
    });
    document.addEventListener('visibilitychange', () => {
        if (document.visibilityState === 'visible') request();
        else {
            if (checkbox.checked) status.textContent = paused;
            release();
        }
    });
    window.addEventListener('pagehide', () => {
        pageActive = false;
        if (checkbox.checked) status.textContent = paused;
        release();
    });
    window.addEventListener('pageshow', () => {
        pageActive = true;
        request();
    });
})();
