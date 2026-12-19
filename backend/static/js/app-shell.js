
"use strict";

(() => {
    const menuButton = document.getElementById("menu-btn");
    const sidebar = document.getElementById("sidebar");
    const scrim = document.getElementById("scrim");

    if (!menuButton || !sidebar || !scrim) {
        return;
    }

    const mobileQuery = window.matchMedia("(max-width: 900px)");

    function setMenuOpen(isOpen) {
        const shouldOpen = isOpen && mobileQuery.matches;

        document.body.classList.toggle("nav-open", shouldOpen);
        menuButton.setAttribute("aria-expanded", String(shouldOpen));
        menuButton.setAttribute(
            "aria-label",
            shouldOpen ? "Close navigation menu" : "Open navigation menu"
        );

        scrim.hidden = !shouldOpen;
    }

    menuButton.addEventListener("click", () => {
        const isOpen = document.body.classList.contains("nav-open");
        setMenuOpen(!isOpen);
    });

    scrim.addEventListener("click", () => {
        setMenuOpen(false);
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            setMenuOpen(false);
        }
    });

    sidebar.addEventListener("click", (event) => {
        if (
            mobileQuery.matches &&
            event.target.closest("a, button") &&
            !event.target.closest("form")
        ) {
            setMenuOpen(false);
        }
    });

    mobileQuery.addEventListener("change", () => {
        setMenuOpen(false);
    });
})();
