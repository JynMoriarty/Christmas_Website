const header = document.querySelector("[data-player-navigation]");
const toggle = header.querySelector(".site-menu-button");
const menu = header.querySelector(".site-menu");
const account = menu.querySelector(".site-account");
const compact = window.matchMedia("(max-width: 47rem)");

function setMenu(open) {
    toggle.setAttribute("aria-expanded", String(open));
    menu.hidden = !open;
}

function updateLayout() {
    const focusInMenu = menu.contains(document.activeElement);
    const focusOnToggle = document.activeElement === toggle;
    toggle.hidden = !compact.matches;
    setMenu(!compact.matches || focusInMenu);
    if (!compact.matches && focusOnToggle) {
        menu.querySelector("nav a").focus();
    }
}

toggle.addEventListener("click", () => setMenu(menu.hidden));
header.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    if (account?.open && account.contains(document.activeElement)) {
        account.open = false;
        account.querySelector("summary").focus();
    } else if (compact.matches && !menu.hidden) {
        setMenu(false);
        toggle.focus();
    }
});
compact.addEventListener("change", updateLayout);
updateLayout();
