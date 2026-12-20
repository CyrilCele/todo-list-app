/**
 * Persistent appearance and notification preferences.
 * Preferences are stored on the authenticated Django user profile.
 */
(() => {
    "use strict";

    const DEFAULT_ACCENT = "#0284c7";
    const PRESETS = [
        "#0284c7", "#0d9488", "#16a34a", "#7c3aed",
        "#e11d48", "#ea580c", "#475569",
    ];

    let preferences = null;
    let persistedPreferences = null;
    let saveQueue = Promise.resolve();
    const appliedPaletteProperties = new Set();

    function hexToHsl(hex) {
        const [r, g, b] = [1, 3, 5].map(
            (i) => parseInt(hex.slice(i, i + 2), 16) / 255,
        );
        const max = Math.max(r, g, b);
        const min = Math.min(r, g, b);
        const delta = max - min;
        const lightness = (max + min) / 2;
        let hue = 0;

        if (delta) {
            hue = (
                max === r
                    ? ((g - b) / delta) % 6
                    : max === g
                      ? (b - r) / delta + 2
                      : (r - g) / delta + 4
            ) * 60;
            if (hue < 0) hue += 360;
        }

        return [
            Math.round(hue),
            delta ? delta / (1 - Math.abs(2 * lightness - 1)) : 0,
            lightness,
        ];
    }

    const hsl = (h, s, l) =>
        `hsl(${h} ${Math.round(s * 100)}% ${Math.round(l * 100)}%)`;

    const rgbOf = (h, s, l) => {
        const a = s * Math.min(l, 1 - l);
        const f = (n) => {
            const k = (n + h / 30) % 12;
            return l - a * Math.max(
                -1,
                Math.min(k - 3, 9 - k, 1),
            );
        };
        return [f(0), f(8), f(4)]
            .map((value) => Math.round(value * 255))
            .join(",");
    };

    function paletteFor(hex, dark) {
        const [h, saturation, lightness] = hexToHsl(hex);
        const tint = (low, high) =>
            (low + (high - low) * Math.min(1, saturation / 0.8)) / 100;
        const brandLightness = dark
            ? Math.min(0.55, Math.max(0.4, lightness))
            : Math.min(0.44, Math.max(0.12, lightness));

        const brand = {
            "--brand": hsl(h, saturation, brandLightness),
            "--c-deep": hsl(h, saturation, brandLightness * 0.8),
            "--c-light": hsl(
                h, saturation, Math.min(0.72, brandLightness + 0.2),
            ),
            "--c-darkest": hsl(
                h, saturation, Math.max(0.1, brandLightness * 0.55),
            ),
        };

        if (!dark) {
            return {
                ...brand,
                "--brand-dark": hsl(
                    h, saturation, Math.max(0.12, brandLightness * 0.7),
                ),
                "--brand-soft": hsl(h, tint(10, 75), 0.93),
                "--bg": hsl(h, tint(8, 70), 0.92),
                "--bg-rgb": rgbOf(h, tint(8, 70), 0.92),
                "--line": hsl(h, tint(10, 55), 0.85),
                "--ink": hsl(h, tint(10, 40), 0.14),
                "--muted": hsl(h, tint(6, 20), 0.4),
                "--edge": hsl(h, tint(8, 50), 0.8),
                "--track": hsl(h, tint(8, 60), 0.9),
                "--track2": hsl(h, tint(8, 60), 0.87),
                "--tick-edge": hsl(h, tint(8, 45), 0.62),
                "--hover-edge": hsl(h, tint(8, 50), 0.72),
                "--sky-top": hsl(h, tint(10, 70), 0.84),
                "--text-soft": hsl(h, tint(6, 22), 0.33),
                "--shadow": `0 1px 2px hsl(${h} 70% 25% / .06), 0 8px 24px hsl(${h} 70% 25% / .08)`,
            };
        }

        return {
            ...brand,
            "--brand-dark": hsl(h, tint(10, 85), 0.78),
            "--brand-soft": hsl(h, tint(8, 40), 0.2),
            "--bg": hsl(h, tint(8, 45), 0.08),
            "--bg-rgb": rgbOf(h, tint(8, 45), 0.08),
            "--surface": hsl(h, tint(8, 38), 0.14),
            "--surface-rgb": rgbOf(h, tint(8, 38), 0.14),
            "--ink": hsl(h, tint(8, 40), 0.93),
            "--muted": hsl(h, tint(6, 22), 0.7),
            "--line": hsl(h, tint(8, 35), 0.24),
            "--d-input": hsl(h, tint(8, 40), 0.1),
            "--d-edge": hsl(h, tint(8, 32), 0.28),
            "--d-track": hsl(h, tint(8, 35), 0.22),
            "--d-track2": hsl(h, tint(8, 35), 0.19),
            "--d-top": hsl(h, tint(8, 48), 0.16),
            "--d-tick": hsl(h, tint(8, 30), 0.42),
            "--d-hover": hsl(h, tint(8, 35), 0.34),
        };
    }

    function applyAppearance(value) {
        const root = document.documentElement;
        const dark = value.theme === "dark";

        // Remove variables from the previous palette so dark-only
        // values cannot leak into light mode (or vice versa).
        for (const property of appliedPaletteProperties) {
            root.style.removeProperty(property);
        }
        appliedPaletteProperties.clear();

        root.dataset.theme = dark ? "dark" : "light";

        const palette = paletteFor(
            value.accent_color || DEFAULT_ACCENT,
            dark,
        );

        for (const [property, colour] of Object.entries(palette)) {
            root.style.setProperty(property, colour);
            appliedPaletteProperties.add(property);
        }
    }

    function showMessage(element, message, isError = false) {
        if (!element) return;
        element.textContent = message;
        element.classList.toggle("is-error", isError);
    }

    async function savePreferences(changes, messageElement) {
        const requested = { ...changes };
        preferences = { ...preferences, ...requested };
        applyAppearance(preferences);
        syncControls();

        saveQueue = saveQueue.catch(() => {}).then(async () => {
            try {
                const response = await window.AppAPI.patch(
                    "/api/v1/auth/me/",
                    requested,
                );

                persistedPreferences = {
                    ...persistedPreferences,
                    ...(response.user || response),
                };

                showMessage(
                    messageElement,
                    "Your changes have been saved.",
                );
            } catch (error) {
                for (const [key, value] of Object.entries(requested)) {
                    if (preferences[key] === value) {
                        preferences[key] = persistedPreferences[key];
                    }
                }

                applyAppearance(preferences);
                syncControls();

                showMessage(
                    messageElement,
                    error.message || "Unable to save your changes.",
                    true,
                );
            }
        });

        await saveQueue;
    }

    function syncControls() {
        if (!preferences) return;

        const accent = preferences.accent_color || DEFAULT_ACCENT;
        const colourInput = document.getElementById("preference-accent");
        const colourValue = document.getElementById(
            "preference-accent-value",
        );
        const themeInput = document.getElementById("preference-dark");

        if (colourInput) colourInput.value = accent;
        if (colourValue) colourValue.textContent = accent.toLowerCase();
        if (themeInput) themeInput.checked = preferences.theme === "dark";

        document.querySelectorAll(".swatch").forEach((button) => {
            button.setAttribute(
                "aria-pressed",
                String(button.dataset.color.toLowerCase() === accent.toLowerCase()),
            );
        });

        const pushInput = document.getElementById("settings-push");
        const emailInput = document.getElementById("settings-email");
        if (pushInput) pushInput.checked = preferences.push_notifications_enabled;
        if (emailInput) emailInput.checked = preferences.email_reminders_enabled;

        const firstNameInput = document.getElementById("profile-first-name");
        const lastNameInput = document.getElementById("profile-last-name");
        if (firstNameInput) firstNameInput.value = preferences.first_name || "";
        if (lastNameInput) lastNameInput.value = preferences.last_name || "";
    }

    async function saveProfile(form, messageElement, saveButton) {
        const firstNameInput = form.elements.first_name;
        const lastNameInput = form.elements.last_name;
        const requested = {
            first_name: firstNameInput.value.trim(),
            last_name: lastNameInput.value.trim(),
        };

        saveButton.disabled = true;
        showMessage(messageElement, "");

        try {
            const response = await window.AppAPI.patch(
                "/api/v1/auth/me/",
                requested,
            );
            const updatedUser = response.user || response;

            preferences = { ...preferences, ...updatedUser };
            persistedPreferences = { ...persistedPreferences, ...updatedUser };
            syncControls();

            showMessage(messageElement, "Your profile has been saved.");
        } catch (error) {
            showMessage(
                messageElement,
                error.message || "Unable to save your profile. Please try again.",
                true,
            );
        } finally {
            saveButton.disabled = false;
        }
    }


    function decodeVapidKey(value) {
        const padding = "=".repeat((4 - value.length % 4) % 4);
        const base64 = (value + padding).replace(/-/g, "+").replace(/_/g, "/");
        const raw = window.atob(base64);
        return Uint8Array.from(raw, (character) => character.charCodeAt(0));
    }

    function pushSupported() {
        return window.isSecureContext &&
            "serviceWorker" in navigator &&
            "PushManager" in window &&
            "Notification" in window;
    }

    async function enablePush(messageElement) {
        if (!pushSupported()) {
            throw new Error(
                "Push notifications require HTTPS and a browser that supports service workers and notifications.",
            );
        }

        let permission = Notification.permission;
        if (permission !== "granted") {
            permission = await Notification.requestPermission();
        }
        if (permission !== "granted") {
            throw new Error(
                "Notification permission was not granted. Check your browser site settings.",
            );
        }

        const keyResponse = await window.AppAPI.get(
            "/api/v1/auth/push-public-key/",
        );
        if (!keyResponse.public_key) {
            throw new Error("The server did not provide a push notification key.");
        }

        const registration = await navigator.serviceWorker.register(
            "/service-worker.js",
            { scope: "/" },
        );
        await navigator.serviceWorker.ready;

        let subscription = await registration.pushManager.getSubscription();
        let createdHere = false;

        if (!subscription) {
            subscription = await registration.pushManager.subscribe({
                userVisibleOnly: true,
                applicationServerKey: decodeVapidKey(keyResponse.public_key),
            });
            createdHere = true;
        }

        const json = subscription.toJSON();
        if (!json.endpoint || !json.keys?.p256dh || !json.keys?.auth) {
            if (createdHere) await subscription.unsubscribe();
            throw new Error("The browser returned an incomplete push subscription.");
        }

        try {
            await window.AppAPI.post(
                "/api/v1/auth/push-subscriptions/",
                {
                    endpoint: json.endpoint,
                    p256dh: json.keys.p256dh,
                    auth: json.keys.auth,
                    user_agent: navigator.userAgent,
                },
            );

            const response = await window.AppAPI.patch(
                "/api/v1/auth/me/",
                { push_notifications_enabled: true },
            );

            preferences = {
                ...preferences,
                ...(response.user || response),
                push_notifications_enabled: true,
            };
            persistedPreferences = {
                ...persistedPreferences,
                push_notifications_enabled: true,
            };
            syncControls();

            showMessage(
                messageElement,
                "Browser push notifications are enabled on this device.",
            );
        } catch (error) {
            // Do not delete the server record: it may represent an
            // existing device subscription. Only undo a browser
            // subscription created during this attempt.
            if (createdHere) {
                try {
                    await subscription.unsubscribe();
                } catch {
                    // Preserve the original setup error.
                }
            }
            throw error;
        }
    }

    async function disablePush(messageElement) {
        const response = await window.AppAPI.patch(
            "/api/v1/auth/me/",
            { push_notifications_enabled: false },
        );

        preferences = {
            ...preferences,
            ...(response.user || response),
            push_notifications_enabled: false,
        };
        persistedPreferences = {
            ...persistedPreferences,
            push_notifications_enabled: false,
        };
        syncControls();

        const failures = [];
        try {
            const subscriptions = await window.AppAPI.get(
                "/api/v1/auth/push-subscriptions/",
            );
            for (const item of subscriptions) {
                try {
                    await window.AppAPI.delete(
                        `/api/v1/auth/push-subscriptions/${item.id}/`,
                    );
                } catch (error) {
                    failures.push(error);
                }
            }
        } catch (error) {
            failures.push(error);
        }

        try {
            const registration = await navigator.serviceWorker.getRegistration("/");
            const subscription = await registration?.pushManager.getSubscription();
            if (subscription) await subscription.unsubscribe();
        } catch (error) {
            failures.push(error);
        }

        showMessage(
            messageElement,
            failures.length
                ? "Push is disabled for your account, but the device subscription could not be completely removed. Please try again."
                : "Browser push notifications are disabled.",
            failures.length > 0,
        );
    }

    async function initialise() {
        if (!window.AppAPI) return;

        const preferencesMessage = document.getElementById(
            "preference-message",
        );
        const settingsMessage = document.getElementById("settings-message");

        try {
            const response = await window.AppAPI.get("/api/v1/auth/me/");
            if (!response.authenticated || !response.user) return;

            preferences = { ...response.user };
            persistedPreferences = { ...response.user };
            applyAppearance(preferences);
            syncControls();

            document.querySelectorAll(".swatch").forEach((button) => {
                button.addEventListener("click", () => {
                    savePreferences(
                        { accent_color: button.dataset.color },
                        preferencesMessage,
                    );
                });
            });

            document.getElementById("preference-accent")?.addEventListener(
                "input",
                (event) => {
                    const colour = event.target.value;
                    preferences = { ...preferences, accent_color: colour };
                    applyAppearance(preferences);
                    syncControls();
                },
            );

            document.getElementById("preference-accent")?.addEventListener(
                "change",
                (event) => {
                    savePreferences(
                        { accent_color: event.target.value },
                        preferencesMessage,
                    );
                },
            );

            document.getElementById("preference-dark")?.addEventListener(
                "change",
                (event) => {
                    savePreferences(
                        { theme: event.target.checked ? "dark" : "light" },
                        preferencesMessage,
                    );
                },
            );

            document.getElementById("preference-reset")?.addEventListener(
                "click",
                () => savePreferences(
                    {
                        accent_color: DEFAULT_ACCENT,
                        theme: "light",
                    },
                    preferencesMessage,
                ),
            );

            document.getElementById("settings-email")?.addEventListener(
                "change",
                (event) => savePreferences(
                    { email_reminders_enabled: event.target.checked },
                    settingsMessage,
                ),
            );

            const profileForm = document.getElementById("profile-form");
            const profileSaveButton = document.getElementById("profile-save");
            const profileMessage = document.getElementById("profile-message");

            profileForm?.addEventListener("submit", (event) => {
                event.preventDefault();
                if (profileForm.reportValidity()) {
                    saveProfile(profileForm, profileMessage, profileSaveButton);
                }
            });

            document.getElementById("settings-push")?.addEventListener(
                "change",
                async (event) => {
                    const checkbox = event.target;
                    const enabled = checkbox.checked;
                    checkbox.disabled = true;

                    try {
                        if (enabled) {
                            await enablePush(settingsMessage);
                        } else {
                            await disablePush(settingsMessage);
                        }
                    } catch (error) {
                        checkbox.checked = !enabled;
                        showMessage(
                            settingsMessage,
                            error.message || "Unable to update push notifications.",
                            true,
                        );
                    } finally {
                        checkbox.disabled = false;
                        syncControls();
                    }
                },
            );
        } catch (error) {
            showMessage(
                preferencesMessage || settingsMessage,
                error.message || "Unable to load your preferences.",
                true,
            );
        }
    }

    document.addEventListener("DOMContentLoaded", initialise);
})();
