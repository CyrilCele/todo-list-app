(() => {
    "use strict";

    const api = window.AppAPI;
    const addForm = document.getElementById("add-task-form");
    const feedback = document.getElementById("task-feedback");
    const taskList = document.getElementById("task-list");
    const searchInput = document.getElementById("global-task-search");
    const filters = document.querySelectorAll("[data-task-filter]");
    const deleteDialog = document.getElementById("task-delete-dialog");
    const deleteMessage = document.getElementById("task-delete-message");
    const deleteFeedback = document.getElementById("task-delete-feedback");
    const confirmDeleteButton = document.getElementById("confirm-delete-task");
    let deletingRow = null;
    let deleteDialogTrigger = null;
    const filteredEmpty = taskList && (filters.length || searchInput)
        ? document.createElement("div")
        : null;

    if (filteredEmpty) {
        filteredEmpty.className = "card empty";
        filteredEmpty.id = "task-filter-empty";
        filteredEmpty.hidden = true;
        filteredEmpty.setAttribute("role", "status");
        filteredEmpty.setAttribute("aria-live", "polite");
        const heading = document.createElement("h3");
        heading.textContent = "No matching tasks";

        const description = document.createElement("p");
        description.textContent = "Try a different filter or search term.";

        filteredEmpty.append(heading, description);
        taskList.insertAdjacentElement("afterend", filteredEmpty);
    }

    if (!api) {
        console.error("AppAPI is not available.");
        return;
    }

    let activeFilter = "all";

    function showFeedback(message, isError = false) {
        if (!feedback) return;

        feedback.textContent = message;
        feedback.classList.toggle("error", isError);
    }

    function taskUrl(row) {
        return `/api/v1/lists/${row.dataset.listId}/tasks/${row.dataset.taskId}/`;
    }

    async function perform(action) {
        try {
            await action();
            window.location.reload();
        } catch (error) {
            showFeedback(error.message || "Something went wrong.", true);
        }
    }

    function applyFilter() {
        if (!taskList) return;

        let visibleCount = 0;

        const query = searchInput?.value.trim().toLocaleLowerCase() || "";

        taskList.querySelectorAll("[data-task-id]").forEach((row) => {
            const completed = row.classList.contains("done");
            const priority = row.classList.contains("is-prio");
            const text = row.querySelector(".task-text")?.textContent
                .trim()
                .toLocaleLowerCase() || "";

            const matchesFilter =
                activeFilter === "all" ||
                (activeFilter === "open" && !completed) ||
                (activeFilter === "priority" && priority) ||
                (activeFilter === "done" && completed);
            const matchesSearch = !query || text.includes(query);
            const visible = matchesFilter && matchesSearch;

            row.hidden = !visible;
            if (visible) visibleCount += 1;
        });

        taskList.hidden = visibleCount === 0;
        if (filteredEmpty) filteredEmpty.hidden = visibleCount !== 0;

        filters.forEach((button) => {
            button.setAttribute(
                "aria-pressed",
                String(button.dataset.taskFilter === activeFilter),
            );
        });
    }

    confirmDeleteButton?.addEventListener("click", async () => {
        if (!deletingRow || confirmDeleteButton.disabled) return;

        confirmDeleteButton.disabled = true;
        deleteFeedback.textContent = "";

        try {
            await api.delete(taskUrl(deletingRow));
            deleteDialog.close();
            window.location.reload();
        } catch (error) {
            deleteFeedback.textContent =
                error.message || "Unable to delete this task.";
        } finally {
            confirmDeleteButton.disabled = false;
        }
    });

    document.querySelector("[data-close-task-delete]")?.addEventListener(
        "click",
        () => deleteDialog.close(),
    );

    deleteDialog?.addEventListener("close", () => {
        deleteDialogTrigger?.focus();
        deleteDialogTrigger = null;
        deletingRow = null;
        deleteFeedback.textContent = "";
    });

    if (addForm) {
        addForm.addEventListener("submit", (event) => {
            event.preventDefault();

            const input = addForm.querySelector('[name="text"]');
            const text = input.value.trim();
            const listId = addForm.dataset.listId;
            const submitButton = addForm.querySelector('[type="submit"]');

            if (!text || !listId) return;

            submitButton.disabled = true;

            perform(async () => {
                await api.post(`/api/v1/lists/${listId}/tasks/`, { text });
            }).finally(() => {
                submitButton.disabled = false;
            });
        });
    }

    if (taskList) {
        taskList.addEventListener("change", (event) => {
            const checkbox = event.target.closest('[data-task-action="toggle"]');
            if (!checkbox) return;

            const row = checkbox.closest("[data-task-id]");
            if (!row) return;

            const previousValue = !checkbox.checked;

            perform(async () => {
                try {
                    await api.patch(taskUrl(row), {
                        is_completed: checkbox.checked,
                    });
                } catch (error) {
                    checkbox.checked = previousValue;
                    throw error;
                }
            });
        });

        taskList.addEventListener("click", async (event) => {
            const button = event.target.closest("[data-task-action]");
            if (!button) return;

            const action = button.dataset.taskAction;
            const row = button.closest("[data-task-id]");
            if (!row) return;

            const url = taskUrl(row);

            if (action === "priority") {
                const priority = button.getAttribute("aria-pressed") !== "true";

                await perform(async () => {
                    await api.patch(url, { priority });
                });
                return;
            }

            if (action === "delete") {
                deletingRow = row;
                deleteDialogTrigger = button;
                deleteMessage.textContent =
                    `Delete "${row.querySelector(".task-text")?.textContent.trim()}"? This cannot be undone.`;
                deleteFeedback.textContent = "";
                deleteDialog.showModal();
                deleteDialog.querySelector("[data-close-task-delete]")?.focus();
                return;
            }

            if (action === "edit") {
                const text = row.querySelector(".task-text");
                const meta = row.querySelector(".task-meta");
                const input = row.querySelector(".edit-input");
                const actions = row.querySelector(".task-actions");

                if (!text || !input || !actions) return;

                text.hidden = true;
                if (meta) meta.hidden = true;
                input.hidden = false;
                input.focus();
                input.select();

                actions.querySelectorAll("button").forEach((item) => {
                    item.hidden = true;
                });

                const save = document.createElement("button");
                save.type = "button";
                save.className = "btn primary";
                save.textContent = "Save";
                save.dataset.taskAction = "save";

                const cancel = document.createElement("button");
                cancel.type = "button";
                cancel.className = "btn";
                cancel.textContent = "Cancel";
                cancel.dataset.taskAction = "cancel";

                actions.append(save, cancel);
                return;
            }

            if (action === "cancel") {
                const input = row.querySelector(".edit-input");
                const text = row.querySelector(".task-text");
                const meta = row.querySelector(".task-meta");
                const actions = row.querySelector(".task-actions");

                input.hidden = true;
                text.hidden = false;
                if (meta) meta.hidden = false;

                actions.querySelectorAll("button").forEach((item) => {
                    if (item.dataset.taskAction === "save" ||
                        item.dataset.taskAction === "cancel") {
                        item.remove();
                    } else {
                        item.hidden = false;
                    }
                });

                return;
            }

            if (action === "save") {
                const input = row.querySelector(".edit-input");
                const text = input.value.trim();

                if (!text) {
                    showFeedback("Task text cannot be empty.", true);
                    input.focus();
                    return;
                }

                button.disabled = true;

                try {
                    await api.patch(url, { text });
                    window.location.reload();
                } catch (error) {
                    showFeedback(error.message || "Unable to update this task.", true);
                    button.disabled = false;
                    input.focus();
                }
            }
        });

        taskList.addEventListener("keydown", (event) => {
            if (!event.target.matches(".edit-input")) return;

            const row = event.target.closest("[data-task-id]");

            if (event.key === "Enter") {
                event.preventDefault();
                row.querySelector('[data-task-action="save"]')?.click();
            }

            if (event.key === "Escape") {
                row.querySelector('[data-task-action="cancel"]')?.click();
            }
        });
    }

    filters.forEach((button) => {
        button.addEventListener("click", () => {
            activeFilter = button.dataset.taskFilter;
            applyFilter();
        });
    });

    searchInput?.addEventListener("input", applyFilter);

    const targetTask = window.location.hash
        ? document.getElementById(decodeURIComponent(window.location.hash.slice(1)))
        : null;

    if (targetTask?.matches("[data-task-id]")) {
        targetTask.focus({ preventScroll: true });
        targetTask.scrollIntoView({ behavior: "smooth", block: "center" });
    }

    applyFilter();
})();
