(() => {
    const storageKey = 'af-christmas-motion';
    const controls = document.querySelectorAll('.site-motion-toggle input, .auth-motion-toggle input');
    const systemMotion = matchMedia('(prefers-reduced-motion: reduce)');
    const root = document.documentElement;
    let suspended = false;

    function syncState() {
        const reduced = suspended || systemMotion.matches;
        root.toggleAttribute('data-motion-reduced', reduced);
        root.toggleAttribute('data-motion-paused', reduced || document.hidden);
        document.dispatchEvent(new Event('site-motion-change'));
    }

    function restorePreference() {
        try {
            suspended = localStorage.getItem(storageKey) === 'paused';
        } catch {
            // Retain the current setting if storage is unavailable.
        }
        controls.forEach(control => { control.checked = suspended; });
        syncState();
    }

    controls.forEach(control => {
        control.addEventListener('change', () => {
            suspended = control.checked;
            try {
                if (suspended) localStorage.setItem(storageKey, 'paused');
                else localStorage.removeItem(storageKey);
            } catch {
                // The preference still applies within this page.
            }
            controls.forEach(input => { input.checked = suspended; });
            syncState();
        });
    });

    window.addEventListener('storage', event => {
        if (event.key === storageKey || event.key === null) restorePreference();
    });
    window.addEventListener('pageshow', restorePreference);
    document.addEventListener('visibilitychange', syncState);
    systemMotion.addEventListener('change', syncState);
    restorePreference();
})();
