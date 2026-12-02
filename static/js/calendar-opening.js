(() => {
    'use strict';

    const board = document.querySelector('.advent-page--player .advent-board');
    const template = document.getElementById('calendar-opening');
    if (!board || !template) return;

    const root = document.documentElement;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const colors = {
        ivory: '#F5E9D2',
        antique_gold: '#C9A45C',
        forest: '#153C2C',
        burgundy: '#68252F',
        midnight: '#182C43',
    };
    let active = null;

    function isReduced() {
        return root.hasAttribute('data-motion-reduced') || reduced.matches
            || Boolean(document.querySelector('.site-motion-toggle input:checked'));
    }

    function cloneArtwork(original) {
        const artwork = original.cloneNode(true);
        const ids = new Map();
        const nodes = [artwork, ...artwork.querySelectorAll('*')];
        for (const node of nodes) {
            if (!node.id) continue;
            ids.set(node.id, 'magic-copy-' + node.id);
            node.id = ids.get(node.id);
        }
        for (const node of nodes) {
            for (const attribute of [...node.attributes]) {
                let value = attribute.value.replace(/url\(#([^)]*)\)/g, (reference, id) =>
                    ids.has(id) ? 'url(#' + ids.get(id) + ')' : reference
                );
                if (attribute.localName === 'href' && value.startsWith('#') && ids.has(value.slice(1))) {
                    value = '#' + ids.get(value.slice(1));
                }
                if (value !== attribute.value) node.setAttributeNS(attribute.namespaceURI, attribute.name, value);
            }
        }
        return artwork;
    }

    function addSparks(stage) {
        const compact = matchMedia('(max-width: 600px)').matches;
        const count = compact ? 20 : 36;
        for (let i = 0; i < count; i++) {
            const spark = document.createElement('span');
            spark.className = 'magic-spark';
            spark.setAttribute('aria-hidden', 'true');
            const angle = i * 2.39996;
            const distance = (65 + (i * 37) % 240) * (compact ? .6 : 1);
            spark.style.setProperty('--x', Math.cos(angle) * distance + 'px');
            spark.style.setProperty('--y', Math.sin(angle) * distance + 'px');
            spark.style.setProperty('--delay', (1.25 + (i % 10) * .045) + 's');
            spark.style.setProperty('--spark-size', (2 + i % 4) + 'px');
            stage.append(spark);
        }
    }

    function goToPuzzle() {
        if (!active || active.navigating) return;
        active.navigating = true;
        clearTimeout(active.timer);
        window.location.assign(active.href);
    }

    function syncTimer() {
        if (!active || active.navigating) return;
        if (isReduced()) {
            goToPuzzle();
        } else if (document.hidden && active.timer !== null) {
            clearTimeout(active.timer);
            active.remaining -= performance.now() - active.startedAt;
            active.timer = null;
        } else if (!document.hidden && active.timer === null) {
            active.startedAt = performance.now();
            active.timer = setTimeout(goToPuzzle, Math.max(0, active.remaining));
        }
    }

    document.addEventListener('site-motion-change', syncTimer);
    window.addEventListener('pagehide', () => {
        if (!active) return;
        clearTimeout(active.timer);
        active.stage.remove();
        active.inert.forEach(element => { element.inert = false; });
        active = null;
    });

    board.addEventListener('click', event => {
        const link = event.target.closest('a.calendar-cell[href]');
        if (!link || !['open', 'closed'].includes(link.dataset.state)) return;
        if (event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey
            || event.shiftKey || event.altKey || link.hasAttribute('download')
            || (link.target && link.target !== '_self')) return;
        if (active) {
            event.preventDefault();
            return;
        }
        if (isReduced()) return;

        const stage = template.content.firstElementChild.cloneNode(true);
        const title = link.dataset.puzzleTitle || 'Énigme du ' + link.dataset.day + ' décembre';
        stage.setAttribute('aria-label', 'Ouverture de l’énigme « ' + title + ' »');
        stage.style.setProperty('--magic-color', colors[link.dataset.palette] || colors.burgundy);
        stage.querySelector('strong').textContent = link.dataset.day;
        stage.querySelector('.magic-card p').textContent = title;

        const original = link.querySelector('.cell-face > svg');
        const art = stage.querySelector('.magic-art');
        if (original) art.append(cloneArtwork(original));
        else art.textContent = link.dataset.day;
        addSparks(stage);

        const inert = [...document.body.children].filter(element =>
            !element.inert && !['SCRIPT', 'STYLE'].includes(element.tagName)
        );
        const skip = stage.querySelector('.magic-skip');
        skip.addEventListener('click', goToPuzzle);
        stage.addEventListener('keydown', event => {
            if (event.key === 'Escape') {
                event.preventDefault();
                goToPuzzle();
            } else if (event.key === 'Tab') {
                event.preventDefault();
                skip.focus();
            }
        });

        event.preventDefault();
        inert.forEach(element => { element.inert = true; });
        document.body.append(stage);
        active = { stage, inert, href: link.href, timer: null, remaining: 3200 };
        syncTimer();
        skip.focus({ preventScroll: true });
    });
})();
