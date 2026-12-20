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
    let listDialogTrigger = null;
    let deleteDialogTrigger = null;

    function showFeedback(message, isError = false) {
        if (!feedback) return;

        feedback.textContent = message;
        feedback.hidden = false;
        feedback.classList.toggle("error", isError);
    }

    function getListCards() {
        return grid ? [...grid.querySelectorAll(".list-card")] : [];
    }

    function openListDialog(listId = null, currentName = "", trigger = null) {
        listDialogTrigger = trigger;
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

    document.getElementById("create-list")?.addEventListener("click", (event) => {
        openListDialog(null, "", event.currentTarget);
    });

    document.getElementById("create-first-list")?.addEventListener("click", (event) => {
        openListDialog(null, "", event.currentTarget);
    });

    listDialog?.addEventListener("close", () => {
        listDialogTrigger?.focus();
        listDialogTrigger = null;
    });

    deleteDialog?.addEventListener("close", () => {
        deleteDialogTrigger?.focus();
        deleteDialogTrigger = null;
        deletingListId = null;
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
            openListDialog(
                button.dataset.listId,
                button.dataset.listName,
                button,
            );
        });
    });

    document.querySelectorAll("[data-list-action='delete']").forEach((button) => {
        button.addEventListener("click", () => {
            deleteDialogTrigger = button;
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

    function updateReorderControls() {
        getListCards().forEach((card, index, cards) => {
            let controls = card.querySelector(".list-reorder-controls");

            if (!rearranging) {
                controls?.remove();
                card.draggable = false;
                card.classList.remove("rearranging");
                return;
            }

            card.draggable = true;
            card.classList.add("rearranging");

            if (!controls) {
                controls = document.createElement("div");
                controls.className = "list-reorder-controls";
                controls.setAttribute("role", "group");
                controls.setAttribute("aria-label", "Reorder list");

                const up = document.createElement("button");
                up.type = "button";
                up.className = "icon-btn";
                up.dataset.listMove = "-1";
                up.textContent = "↑";
                up.setAttribute("aria-label", `Move ${card.querySelector(".list-open")?.textContent.trim()} earlier`);

                const down = document.createElement("button");
                down.type = "button";
                down.className = "icon-btn";
                down.dataset.listMove = "1";
                down.textContent = "↓";
                down.setAttribute("aria-label", `Move ${card.querySelector(".list-open")?.textContent.trim()} later`);

                controls.append(up, down);
                card.querySelector("header")?.prepend(controls);
            }

            const [up, down] = controls.querySelectorAll("button");
            up.disabled = index === 0;
            down.disabled = index === cards.length - 1;
        });
    }

    async function persistListOrder(previousOrder = null) {
        const listIds = getListCards().map((card) => Number(card.dataset.listId));

        try {
            await api.patch("/api/v1/lists/order/", { list_ids: listIds });
            showFeedback("List order saved.");
            updateReorderControls();
            return true;
        } catch (error) {
            if (previousOrder) {
                const cardsById = new Map(
                    getListCards().map((card) => [Number(card.dataset.listId), card]),
                );

                previousOrder.forEach((id) => {
                    const card = cardsById.get(id);
                    if (card) grid.appendChild(card);
                });

                updateReorderControls();
            }

            showFeedback(error.message || "Unable to save the new list order.", true);
            return false;
        }
    }

    grid?.addEventListener("click", async (event) => {
        const button = event.target.closest("[data-list-move]");

        if (!button || !rearranging || saving) return;

        const card = button.closest(".list-card");
        const direction = Number(button.dataset.listMove);
        const cards = getListCards();
        const index = cards.indexOf(card);
        const target = cards[index + direction];

        if (!card || !target) return;

        saving = true;
        const previousOrder = cards.map((item) => Number(item.dataset.listId));

        try {
            if (direction < 0) {
                grid.insertBefore(card, target);
            } else {
                grid.insertBefore(target, card);
            }

            updateReorderControls();
            const saved = await persistListOrder(previousOrder);

            if (saved) {
                card.querySelector(
                    direction < 0
                        ? '[data-list-move="-1"]:not(:disabled)'
                        : '[data-list-move="1"]:not(:disabled)',
                )?.focus();
            }
        } finally {
            saving = false;
        }
    });

    const rearrangeButton = document.getElementById("rearrange-lists");

    rearrangeButton?.addEventListener("click", () => {
        rearranging = !rearranging;
        rearrangeButton.setAttribute("aria-pressed", String(rearranging));
        rearrangeButton.classList.toggle("active", rearranging);
        rearrangeButton.lastChild.textContent = rearranging
            ? " Finish rearranging"
            : " Rearrange";

        updateReorderControls();
    });

    if (grid) {
        let dragStartOrder = null;

        grid.addEventListener("dragstart", (event) => {
            if (!rearranging) {
                event.preventDefault();
                return;
            }

            draggedCard = event.target.closest(".list-card");

            if (draggedCard) {
                if (saving) {
                    draggedCard = null;
                    event.preventDefault();
                    return;
                }

                dragStartOrder = getListCards().map(
                    (card) => Number(card.dataset.listId),
                );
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

            const changed = dragStartOrder?.some(
                (id, index) => getListCards()[index]?.dataset.listId !== String(id),
            );
            const previousOrder = dragStartOrder;
            dragStartOrder = null;

            if (!changed || saving) return;

            saving = true;
            try {
                await persistListOrder(previousOrder);
            } finally {
                saving = false;
            }
        });
    }
})();
