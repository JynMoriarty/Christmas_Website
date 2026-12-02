(() => {
    const stage = document.querySelector('.house-stage');
    const landscape = document.querySelector('.house-landscape');
    if (!stage || !('IntersectionObserver' in window)) return;

    const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
            entry.target.toggleAttribute('data-house-offscreen', !entry.isIntersecting);
        }
    });
    observer.observe(stage);
    if (landscape) observer.observe(landscape);
})();
