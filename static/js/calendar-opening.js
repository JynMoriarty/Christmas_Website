(() => {
    'use strict';
    const board = document.querySelector('.advent-page--player .advent-board');
    if (!board) return;
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    let active = null;
    function reset() {
        if (!active) return;
        clearTimeout(active.timer);
        active.stage.remove();
        active.inert.forEach(el => el.inert = false);
        active = null;
    }
    window.addEventListener('pageshow', reset);
    board.addEventListener('click', event => {
        const link = event.target.closest('a.calendar-cell[href]');
        if (!link || !['open','closed'].includes(link.dataset.state) || event.defaultPrevented || event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || link.hasAttribute('download') || (link.target && link.target !== '_self')) return;
        if (active) { event.preventDefault(); return; }
        if (reduced.matches || document.querySelector('.site-motion-toggle input:checked')) return;
        const stage = document.createElement('div');
        stage.className = 'magic-stage';
        stage.setAttribute('role','dialog'); stage.setAttribute('aria-modal','true'); stage.setAttribute('aria-label','Ouverture magique de l’énigme');
        stage.innerHTML = `<div class="magic-halo"></div><div class="magic-rays"></div><div class="magic-gift" aria-hidden="true"><div class="magic-body"><div class="magic-art"></div><div class="magic-ribbon"></div></div><div class="magic-lid"><div class="magic-ribbon"></div></div><svg class="magic-bow" viewBox="0 0 110 48"><path d="M55 28C10 -15 -15 30 55 31C125 30 100 -15 55 28Z" fill="#c9a45c" stroke="#987344" stroke-width="2"/><path d="M55 30L32 47L42 27M55 30L78 47L68 27" fill="#e8d19c" stroke="#987344"/><ellipse cx="55" cy="28" rx="10" ry="8" fill="#e8d19c" stroke="#987344"/></svg></div><div class="magic-card" aria-hidden="true"><small>ÉNIGME DU JOUR</small><strong></strong>✧ ─── ✧<p></p></div><button type="button" class="magic-skip">Passer l’animation</button>`;
        const colors = {ivory:'#F5E9D2', antique_gold:'#C9A45C', forest:'#153C2C', burgundy:'#68252F', midnight:'#182C43'};
        stage.style.setProperty('--magic-color',colors[link.dataset.palette] || colors.burgundy);
        stage.querySelector('strong').textContent = link.dataset.day;
        stage.querySelector('.magic-card p').textContent = link.dataset.puzzleTitle || 'Énigme du ' + link.dataset.day + ' décembre';
        const original = link.querySelector('.cell-face > svg');
        if (original) {
            const art = original.cloneNode(true), ids = new Map();
            [art,...art.querySelectorAll('[id]')].forEach(el => { if(el.id){ids.set(el.id,'magic-copy-'+el.id);el.id=ids.get(el.id);} });
            [art,...art.querySelectorAll('*')].forEach(el => Array.from(el.attributes).forEach(attr => {
                let value = attr.value.replace(/url\(#([^)]*)\)/g,(m,id)=>ids.has(id)?`url(#${ids.get(id)})`:m);
                if(attr.localName==='href' && value.startsWith('#') && ids.has(value.slice(1))) value='#'+ids.get(value.slice(1));
                if(value!==attr.value) el.setAttributeNS(attr.namespaceURI,attr.name,value);
            }));
            stage.querySelector('.magic-art').append(art);
        } else { stage.querySelector('.magic-art').textContent=link.dataset.day; }
        for(let i=0;i<60;i++) {
            const p=document.createElement('span');p.className='magic-spark';p.setAttribute('aria-hidden','true');
            const a=i*2.39996,r=65+(i*37%240);
            p.style.setProperty('--x',Math.cos(a)*r+'px');p.style.setProperty('--y',Math.sin(a)*r+'px');p.style.setProperty('--delay',(1.25+i%10*.045)+'s');p.style.width=p.style.height=(2+i%5)+'px';stage.append(p);
        }
        const inert = Array.from(document.body.children).filter(el=>!el.inert && !['SCRIPT','STYLE'].includes(el.tagName));
        const go=()=>{if(!active)return;clearTimeout(active.timer);window.location.assign(link.href);};
        stage.querySelector('button').addEventListener('click',go);
        stage.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();go();}else if(e.key==='Tab'){e.preventDefault();stage.querySelector('button').focus();}});
        document.body.append(stage);inert.forEach(el=>el.inert=true);
        active={stage,inert,timer:setTimeout(go,3200)};
        event.preventDefault();stage.classList.add('magic-playing');stage.querySelector('button').focus({preventScroll:true});
    });
})();
