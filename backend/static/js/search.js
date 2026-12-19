/**
 * Accessible global task search.
 */
(() => {
    "use strict";

    const input = document.getElementById("global-task-search");
    const container = document.getElementById("global-search-results");
    const optionsContainer = document.getElementById("global-search-options");
    const heading = document.getElementById("global-search-heading");
    const status = document.getElementById("global-search-status");

    if (
        !input ||
        !container ||
        !optionsContainer ||
        !heading ||
        !status ||
        !window.AppAPI
    ) return;

    let debounceTimer = null;
    let activeRequest = null;
    let activeIndex = -1;
    let results = [];

    function closeResults() {
        window.clearTimeout(debounceTimer);
        debounceTimer = null;

        if (activeRequest) {
            activeRequest.abort();
            activeRequest = null;
        }

        container.hidden = true;
        optionsContainer.replaceChildren();
        heading.hidden = true;
        heading.textContent = "";
        status.hidden = true;
        status.textContent = "";
        input.setAttribute("aria-expanded", "false");
        input.removeAttribute("aria-activedescendant");
        activeIndex = -1;
        results = [];
    }

    function showMessage(message) {
        optionsContainer.replaceChildren();
        heading.hidden = true;
        heading.textContent = "";
        status.textContent = message;
        status.hidden = false;
        container.hidden = false;
        input.setAttribute("aria-expanded", "true");
        input.removeAttribute("aria-activedescendant");
        activeIndex = -1;
        results = [];
    }

    function updateActiveResult() {
        const options = optionsContainer.querySelectorAll("[role='option']");

        options.forEach((option, index) => {
            const active = index === activeIndex;
            option.classList.toggle("is-active", active);
            option.setAttribute("aria-selected", String(active));
        });

        if (activeIndex >= 0 && options[activeIndex]) {
            input.setAttribute("aria-activedescendant", options[activeIndex].id);
            options[activeIndex].scrollIntoView({ block: "nearest" });
        } else {
            input.removeAttribute("aria-activedescendant");
        }
    }

    function renderResults(items) {
        optionsContainer.replaceChildren();
        status.hidden = true;
        status.textContent = "";
        results = items;
        activeIndex = -1;

        if (!items.length) {
            showMessage("No matching tasks found.");
            return;
        }

        heading.textContent =
            `${items.length} matching task${items.length === 1 ? "" : "s"}`;
        heading.hidden = false;

        items.forEach((task, index) => {
            const link = document.createElement("a");
            link.className = "search-result";
            link.href = `/lists/${encodeURIComponent(task.list_id)}/#task-${encodeURIComponent(task.id)}`;
            link.id = `global-search-option-${index}`;
            link.setAttribute("role", "option");
            link.setAttribute("aria-selected", "false");

            const title = document.createElement("span");
            title.className = "search-result-title";
            title.textContent = task.text;

            const meta = document.createElement("span");
            meta.className = "search-result-meta";

            const listName = document.createElement("span");
            listName.textContent = task.list_name;
            meta.append(listName);

            if (task.is_completed) {
                const status = document.createElement("span");
                status.textContent = "Completed";
                meta.append(status);
            } else if (task.priority) {
                const status = document.createElement("span");
                status.textContent = "Priority";
                meta.append(status);
            }

            link.append(title, meta);
            optionsContainer.append(link);
        });

        container.hidden = false;
        input.setAttribute("aria-expanded", "true");
    }

    async function performSearch(query) {
        if (activeRequest) activeRequest.abort();

        if (!query) {
            closeResults();
            return;
        }

        const controller = new AbortController();
        activeRequest = controller;
        showMessage("Searching...");

        try {
            const params = new URLSearchParams({ q: query });
            const items = await window.AppAPI.request(
                `/api/v1/tasks/search/?${params.toString()}`,
                { signal: controller.signal },
            );

            if (activeRequest !== controller) return;
            activeRequest = null;
            renderResults(items);
        } catch (error) {
            if (error.name === "AbortError") return;
            if (activeRequest !== controller) return;

            activeRequest = null;
            showMessage("Search is temporarily unavailable. Please try again.");
        }
    }

    input.addEventListener("input", () => {
        window.clearTimeout(debounceTimer);

        if (activeRequest) {
            activeRequest.abort();
            activeRequest = null;
        }

        const query = input.value.trim();

        if (!query) {
            closeResults();
            return;
        }

        debounceTimer = window.setTimeout(() => performSearch(query), 200);
    });

    input.addEventListener("keydown", (event) => {
        const options = optionsContainer.querySelectorAll("[role='option']");

        if (event.key === "Escape") {
            closeResults();
            return;
        }

        if (container.hidden || !options.length) return;

        if (event.key === "ArrowDown") {
            event.preventDefault();
            activeIndex = (activeIndex + 1) % options.length;
            updateActiveResult();
        } else if (event.key === "ArrowUp") {
            event.preventDefault();
            activeIndex = activeIndex <= 0 ? options.length - 1 : activeIndex - 1;
            updateActiveResult();
        } else if (event.key === "Enter" && activeIndex >= 0) {
            event.preventDefault();
            options[activeIndex].click();
        }
    });

    document.addEventListener("click", (event) => {
        if (!event.target.closest("#global-search")) closeResults();
    });

    input.addEventListener("focus", () => {
        if (input.value.trim() && results.length) {
            container.hidden = false;
            input.setAttribute("aria-expanded", "true");
        }
    });
})();
