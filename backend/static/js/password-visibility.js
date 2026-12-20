document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-password-toggle]");
    if (!button) return;

    const input = document.getElementById(button.getAttribute("aria-controls"));
    if (!input) return;

    const isVisible = input.type === "text";
    input.type = isVisible ? "password" : "text";

    button.setAttribute("aria-pressed", String(!isVisible));
    button.setAttribute(
        "aria-label",
        isVisible ? "Show password" : "Hide password"
    );

    const icon = button.querySelector("use");
    if (icon) {
        icon.setAttribute("href", isVisible ? "#i-eye" : "#i-eye-off");
    }
});
