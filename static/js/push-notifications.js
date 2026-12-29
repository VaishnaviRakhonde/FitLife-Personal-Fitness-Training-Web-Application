
document.addEventListener("DOMContentLoaded", function () {
    const enableButton = document.getElementById("enablePushNotifications");

    if (!enableButton) return;

    enableButton.addEventListener("click", async function () {
        try {
            if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
                alert("Your browser does not support push notifications.");
                return;
            }

            if (!window.isSecureContext) {
                alert("Please open FitLife using http://localhost:5000.");
                return;
            }

            enableButton.disabled = true;
            enableButton.textContent = "Enabling...";

            const permission = await Notification.requestPermission();

            if (permission !== "granted") {
                alert("Notification permission was not granted.");
                return;
            }

            const registration = await navigator.serviceWorker.register("/static/js/sw.js");

            const keyResponse = await fetch("/push/public-key");

            if (!keyResponse.ok) {
                throw new Error("Could not retrieve the VAPID public key.");
            }

            const keyData = await keyResponse.json();

            if (!keyData.publicKey) {
                throw new Error("VAPID public key is missing.");
            }

            function urlBase64ToUint8Array(base64String) {
                const padding = "=".repeat((4 - base64String.length % 4) % 4);
                const base64 = (base64String + padding)
                    .replace(/-/g, "+")
                    .replace(/_/g, "/");

                const rawData = window.atob(base64);
                return Uint8Array.from(rawData, char => char.charCodeAt(0));
            }

            let subscription = await registration.pushManager.getSubscription();

            if (!subscription) {
                subscription = await registration.pushManager.subscribe({
                    userVisibleOnly: true,
                    applicationServerKey: urlBase64ToUint8Array(keyData.publicKey)
                });
            }

            const saveResponse = await fetch("/push/subscribe", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(subscription)
            });

            const saveData = await saveResponse.json();

            if (!saveResponse.ok || !saveData.success) {
                throw new Error(saveData.message || "Could not save notification subscription.");
            }

            alert("FitLife notifications enabled successfully!");
            enableButton.textContent = "Notifications Enabled";

        } catch (error) {
            console.error("Push notification error:", error);
            alert("Unable to enable notifications: " + error.message);
            enableButton.textContent = "Enable Notifications";
        } finally {
            enableButton.disabled = false;
        }
    });
});
