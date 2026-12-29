
self.addEventListener("push", function (event) {
    let data = {
        title: "FitLife",
        body: "You have a new notification."
    };

    if (event.data) {
        try {
            data = event.data.json();
        } catch (error) {
            data.body = event.data.text();
        }
    }

    const options = {
        body: data.body || "You have a new notification.",
        icon: "/static/images/logo.png",
        badge: "/static/images/logo.png",
        data: {
            url: data.url || "/notifications"
        }
    };

    event.waitUntil(
        self.registration.showNotification(
            data.title || "FitLife",
            options
        )
    );
});

self.addEventListener("notificationclick", function (event) {
    event.notification.close();

    const targetUrl = event.notification.data?.url || "/notifications";

    event.waitUntil(
        clients.matchAll({
            type: "window",
            includeUncontrolled: true
        }).then(function (windowClients) {
            for (const client of windowClients) {
                if ("focus" in client) {
                    client.navigate(targetUrl);
                    return client.focus();
                }
            }

            return clients.openWindow(targetUrl);
        })
    );
});
