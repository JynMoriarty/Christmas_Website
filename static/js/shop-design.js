'use strict';
document.querySelectorAll('.shop-page form[data-confirm]').forEach(form => {
    form.addEventListener('submit', event => {
        if (!window.confirm(form.dataset.confirm)) { event.preventDefault(); return; }
        form.closest('.shop-card')?.classList.add('is-submitting');
    });
});
