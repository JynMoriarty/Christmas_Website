(() => {
    const panel = document.getElementById('private-protection');
    const output = document.getElementById('protection-countdown');
    if (!panel || !output) return;
    const end = Date.parse(panel.dataset.expiry);
    function tick() {
        const seconds = Math.max(0, Math.ceil((end - Date.now()) / 1000));
        if (!seconds) { panel.hidden = true; return; }
        output.textContent = `${Math.floor(seconds / 3600)} h ${Math.floor(seconds / 60) % 60} min ${seconds % 60} s`;
        setTimeout(tick, 1000);
    }
    if (Number.isFinite(end)) tick();
})();
