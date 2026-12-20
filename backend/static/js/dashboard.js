(() => {
    "use strict";

    const api = window.AppAPI;

    document.addEventListener("change", async (event) => {
        const checkbox = event.target.closest("[data-dashboard-toggle]");
        if (!checkbox) return;

        const row = checkbox.closest("[data-task-id][data-list-id]");
        if (!row || !api) return;

        const previousValue = !checkbox.checked;
        checkbox.disabled = true;

        try {
            await api.patch(
                `/api/v1/lists/${row.dataset.listId}/tasks/${row.dataset.taskId}/`,
                { is_completed: checkbox.checked },
            );
            window.location.reload();
        } catch (error) {
            checkbox.checked = previousValue;
            checkbox.disabled = false;
            checkbox.setAttribute("aria-invalid", "true");
            console.error("Could not update task completion.", error);
        }
    });
})();
