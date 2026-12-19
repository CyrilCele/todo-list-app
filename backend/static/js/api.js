/**
 * Same-origin API client for the Django REST API.
 * Uses Django session authentication and CSRF protection.
 */
(() => {
    "use strict";

    const COOKIE_NAME = "csrftoken";

    class ApiError extends Error {
        constructor(message, status, data) {
            super(message);
            this.name = "ApiError";
            this.status = status;
            this.data = data;
        }
    }

    function getCookie(name) {
        const prefix = `${name}=`;
        const cookie = document.cookie
            .split(";")
            .map((item) => item.trim())
            .find((item) => item.startsWith(prefix));

        return cookie ? decodeURIComponent(cookie.slice(prefix.length)) : null;
    }

    async function getCsrfToken() {
        let token = getCookie(COOKIE_NAME);

        if (!token) {
            await fetch("/api/v1/auth/me/", {
                method: "GET",
                credentials: "same-origin",
                headers: { Accept: "application/json" },
            });

            token = getCookie(COOKIE_NAME);
        }

        if (!token) {
            throw new Error("Unable to obtain a CSRF token. Reload the page and try again.");
        }

        return token;
    }

    function errorMessage(data, status) {
        if (typeof data === "string" && data) {
            return data;
        }

        if (data && typeof data === "object") {
            if (typeof data.error === "string") return data.error;
            if (typeof data.detail === "string") return data.detail;

            const messages = [];

            for (const [field, value] of Object.entries(data)) {
                const errors = Array.isArray(value) ? value : [value];

                for (const error of errors) {
                    if (typeof error === "string") {
                        messages.push(
                            field === "non_field_errors"
                                ? error
                                : `${field}: ${error}`,
                        );
                    }
                }
            }

            if (messages.length) return messages.join(" ");
        }

        return `The request failed (${status}). Please try again.`;
    }

    async function request(url, options = {}) {
        const method = (options.method || "GET").toUpperCase();
        const headers = new Headers(options.headers || {});

        headers.set("Accept", "application/json");

        const hasBody = options.body !== undefined;

        if (hasBody && !(options.body instanceof FormData)) {
            headers.set("Content-Type", "application/json");
        }

        if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
            headers.set("X-CSRFToken", await getCsrfToken());
        }

        const response = await fetch(url, {
            ...options,
            method,
            headers,
            credentials: "same-origin",
        });

        if (response.status === 204) return null;

        const contentType = response.headers.get("content-type") || "";
        let data = null;

        if (contentType.includes("application/json")) {
            data = await response.json();
        } else {
            const text = await response.text();
            data = text || null;
        }

        if (!response.ok) {
            throw new ApiError(
                errorMessage(data, response.status),
                response.status,
                data,
            );
        }

        return data;
    }

    function send(method, url, data) {
        return request(url, {
            method,
            ...(data === undefined ? {} : { body: JSON.stringify(data) }),
        });
    }

    window.AppAPI = Object.freeze({
        ApiError,
        request,
        get: (url) => request(url),
        post: (url, data) => send("POST", url, data),
        patch: (url, data) => send("PATCH", url, data),
        put: (url, data) => send("PUT", url, data),
        delete: (url) => request(url, { method: "DELETE" }),
    });
})();
