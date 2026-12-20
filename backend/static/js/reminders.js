/**
 * Persist task reminders through the Django reminder API.
 */
(() => {
    "use strict";

    const api = window.AppAPI;
    const dialog = document.getElementById("reminder-dialog");
    const form = document.getElementById("reminder-form");

    if (!api || !dialog || !form) return;

    const taskLabel = document.getElementById("reminder-task");
    const dateInput = document.getElementById("reminder-at");
    const pushInput = document.getElementById("reminder-push");
    const emailInput = document.getElementById("reminder-email");
    const status = document.getElementById("reminder-status");
    const message = document.getElementById("reminder-message");
    const clearButton = document.getElementById("reminder-clear");
    const saveButton = document.getElementById("reminder-save");

    let activeTask = null;
    let reminderTrigger = null;
    let reminderRequest = 0;

    function reminderUrl(task) {
        return `/api/v1/lists/${task.dataset.listId}/tasks/${task.dataset.taskId}/reminder/`;
    }

    function localDateValue(value) {
        const date = new Date(value);
        const local = new Date(
            date.getTime() - date.getTimezoneOffset() * 60000,
        );
        return local.toISOString().slice(0, 16);
    }

    function showMessage(text, isError = false) {
        message.textContent = text;
        message.classList.toggle("is-error", isError);
    }

    function setBusy(busy) {
        saveButton.disabled = busy;
        clearButton.disabled = busy;
        dateInput.disabled = busy;
        pushInput.disabled = busy;
        emailInput.disabled = busy;
    }

    async function openReminder(task) {
        activeTask = task;
        const requestId = ++reminderRequest;
        taskLabel.textContent =
            task.querySelector(".task-text")?.textContent.trim() || "Task";

        form.reset();
        showMessage("");
        status.textContent = "Loading reminder…";
        clearButton.hidden = true;
        dateInput.min = localDateValue(Date.now());

        pushInput.checked = false;
        emailInput.checked = true;

        dialog.showModal();
        dateInput.focus();

        try {
            const reminder = await api.get(reminderUrl(task));

            if (requestId !== reminderRequest || activeTask !== task) return;

            dateInput.value = localDateValue(reminder.scheduled_at);
            pushInput.checked = reminder.send_push;
            emailInput.checked = reminder.send_email;
            clearButton.hidden = false;
            status.textContent = "Existing reminder";
        } catch (error) {
            if (requestId !== reminderRequest || activeTask !== task) return;

            if (error.status === 404) {
                status.textContent = "No reminder has been set.";
            } else {
                status.textContent = "";
                showMessage(error.message, true);
            }
        }
    }

    document.addEventListener("click", (event) => {
        const button = event.target.closest(
            '[data-task-action="reminder"]',
        );
        if (!button) return;

        const task = button.closest("[data-task-id]");
        if (task) {
            reminderTrigger = button;
            openReminder(task);
        }
    });

    dialog.querySelectorAll("[data-reminder-close]").forEach((button) => {
        button.addEventListener("click", () => dialog.close());
    });

    dialog.addEventListener("click", (event) => {
        if (event.target === dialog) dialog.close();
    });

    dialog.addEventListener("close", () => {
        reminderRequest += 1;
        activeTask = null;
        reminderTrigger?.focus();
        reminderTrigger = null;
    });

    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        if (!activeTask) return;

        if (!dateInput.value) {
            showMessage("Choose a date and time.", true);
            dateInput.focus();
            return;
        }

        if (!pushInput.checked && !emailInput.checked) {
            showMessage("Choose at least one reminder delivery method.", true);
            return;
        }

        const scheduledAt = new Date(dateInput.value);

        if (Number.isNaN(scheduledAt.getTime()) ||
            scheduledAt.getTime() <= Date.now()) {
            showMessage("Choose a date and time in the future.", true);
            return;
        }

        setBusy(true);
        showMessage("");

        try {
            await api.put(reminderUrl(activeTask), {
                scheduled_at: scheduledAt.toISOString(),
                send_push: pushInput.checked,
                send_email: emailInput.checked,
            });

            dialog.close();
            window.location.reload();
        } catch (error) {
            showMessage(error.message || "Unable to save the reminder.", true);
        } finally {
            setBusy(false);
        }
    });

    clearButton.addEventListener("click", async () => {
        if (!activeTask) return;

        setBusy(true);
        showMessage("");

        try {
            await api.delete(reminderUrl(activeTask));
            dialog.close();
            window.location.reload();
        } catch (error) {
            showMessage(error.message || "Unable to remove the reminder.", true);
        } finally {
            setBusy(false);
        }
    });
})();
