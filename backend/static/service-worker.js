/* Root-scoped Web Push service worker. */
self.addEventListener("push", (event) => {
    let payload = {};
    try {
        payload = event.data ? event.data.json() : {};
    } catch {
        payload = { body: event.data ? event.data.text() : "" };
    }

    event.waitUntil(self.registration.showNotification(
        payload.title || "To-Do List App",
        {
            body: payload.body || "You have a task reminder.",
            tag: payload.tag || "todo-list-reminder",
            data: { url: payload.url || "/dashboard/" },
        },
    ));
});

self.addEventListener("notificationclick", (event) => {
    event.notification.close();
    const target = new URL(
        event.notification.data?.url || "/dashboard/",
        self.location.origin,
    );
    if (target.origin !== self.location.origin) return;

    event.waitUntil(
        clients.matchAll({ type: "window", includeUncontrolled: true })
            .then((windows) => {
                for (const client of windows) {
                    if (new URL(client.url).origin === self.location.origin) {
                        return client.focus().then(() => client.navigate(target.href));
                    }
                }
                return clients.openWindow(target.href);
            }),
    );
});
