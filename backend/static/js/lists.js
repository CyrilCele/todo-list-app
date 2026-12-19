(() => {
    "use strict";

    const api = window.AppAPI;
    const grid = document.getElementById("list-grid");
    const feedback = document.getElementById("list-feedback");
    const listDialog = document.getElementById("list-dialog");
    const deleteDialog = document.getElementById("delete-list-dialog");
    const form = document.getElementById("list-form");
    const nameInput = document.getElementById("list-name");
    const formMessage = document.getElementById("list-msg");
    const submitButton = document.getElementById("list-submit");
    const dialogTitle = document.getElementById("list-dialog-title");
    const deleteMessage = document.getElementById("delete-list-message");
    const confirmDeleteButton = document.getElementById("confirm-delete-list");

    let editingListId = null;
    let deletingListId = null;
    let draggedCard = null;
    let rearranging = false;
    let saving = false;

    function showFeedback(message, isError = false) {
        if (!feedback) return;

        feedback.textContent = message;
        feedback.hidden = false;
        feedback.classList.toggle("error", isError);
    }

    function getListCards() {
        return grid ? [...grid.querySelectorAll(".list-card")] : [];
    }

    function openListDialog(listId = null, currentName = "") {
        editingListId = listId;
        form.reset();
        formMessage.textContent = "";
        dialogTitle.textContent = listId ? "Rename list" : "Create new list";
        submitButton.textContent = listId ? "Save changes" : "Create list";
        nameInput.value = currentName;
        listDialog.showModal();
        nameInput.focus();
        nameInput.select();
    }

    function closeListDialog() {
        listDialog.close();
        editingListId = null;
        formMessage.textContent = "";
    }

    document.getElementById("create-list")?.addEventListener("click", () => {
        openListDialog();
    });

    document.getElementById("create-first-list")?.addEventListener("click", () => {
        openListDialog();
    });

    document.querySelector("[data-close-list-dialog]")?.addEventListener("click", closeListDialog);

    form?.addEventListener("submit", async (event) => {
        event.preventDefault();

        const name = nameInput.value.trim();

        if (!name) {
            formMessage.textContent = "Enter a name for this list.";
            nameInput.focus();
            return;
        }

        const duplicate = getListCards().some((card) => {
            if (editingListId && card.dataset.listId === String(editingListId)) {
                return false;
            }

            const existingName = card.querySelector(".list-open")?.textContent.trim();
            return existingName?.toLocaleLowerCase() === name.toLocaleLowerCase();
        });

        if (duplicate) {
            formMessage.textContent = "A list with that name already exists.";
            nameInput.focus();
            return;
        }

        submitButton.disabled = true;
        submitButton.textContent = "Saving…";

        try {
            if (editingListId) {
                await api.patch(`/api/v1/lists/${editingListId}/`, { name });
            } else {
                await api.post("/api/v1/lists/", { name });
            }

            closeListDialog();
            window.location.reload();
        } catch (error) {
            formMessage.textContent = error.message || "Unable to save this list.";
        } finally {
            submitButton.disabled = false;
            submitButton.textContent = editingListId ? "Save changes" : "Create list";
        }
    });

    document.querySelectorAll("[data-list-action='rename']").forEach((button) => {
        button.addEventListener("click", () => {
            openListDialog(button.dataset.listId, button.dataset.listName);
        });
    });

    document.querySelectorAll("[data-list-action='delete']").forEach((button) => {
        button.addEventListener("click", () => {
            deletingListId = button.dataset.listId;
            deleteMessage.textContent =
                `Delete "${button.dataset.listName}" and all its tasks? This cannot be undone.`;
            deleteDialog.showModal();
        });
    });

    document.querySelector("[data-close-delete-dialog]")?.addEventListener("click", () => {
        deleteDialog.close();
        deletingListId = null;
    });

    confirmDeleteButton?.addEventListener("click", async () => {
        if (!deletingListId || saving) return;

        saving = true;
        confirmDeleteButton.disabled = true;

        try {
            await api.delete(`/api/v1/lists/${deletingListId}/`);
            deleteDialog.close();
            window.location.reload();
        } catch (error) {
            deleteDialog.close();
            showFeedback(error.message || "Unable to delete this list.", true);
        } finally {
            saving = false;
            confirmDeleteButton.disabled = false;
            deletingListId = null;
        }
    });

    const rearrangeButton = document.getElementById("rearrange-lists");

    rearrangeButton?.addEventListener("click", () => {
        rearranging = !rearranging;
        rearrangeButton.setAttribute("aria-pressed", String(rearranging));
        rearrangeButton.classList.toggle("active", rearranging);

        getListCards().forEach((card) => {
            card.draggable = rearranging;
            card.classList.toggle("rearranging", rearranging);
        });

        rearrangeButton.lastChild.textContent = rearranging ? " Finish rearranging" : " Rearrange";
    });

    if (grid) {
        grid.addEventListener("dragstart", (event) => {
            if (!rearranging) {
                event.preventDefault();
                return;
            }

            draggedCard = event.target.closest(".list-card");

            if (draggedCard) {
                draggedCard.classList.add("dragging");
                event.dataTransfer.effectAllowed = "move";
                event.dataTransfer.setData("text/plain", draggedCard.dataset.listId);
            }
        });

        grid.addEventListener("dragover", (event) => {
            event.preventDefault();

            const target = event.target.closest(".list-card");

            if (!draggedCard || !target || target === draggedCard) return;

            const bounds = target.getBoundingClientRect();
            const after = event.clientY > bounds.top + bounds.height / 2;

            grid.insertBefore(draggedCard, after ? target.nextSibling : target);
        });

        grid.addEventListener("dragend", async () => {
            if (!draggedCard) return;

            draggedCard.classList.remove("dragging");
            draggedCard = null;

            const listIds = getListCards().map((card) => Number(card.dataset.listId));

            try {
                await api.patch("/api/v1/lists/order/", { list_ids: listIds });
                showFeedback("List order saved.");
            } catch (error) {
                showFeedback(error.message || "Unable to save the new list order.", true);
                window.location.reload();
            }
        });
    }
})();
