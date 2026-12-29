
document.addEventListener("DOMContentLoaded", function () {

    // =================================
    // 1. INPUT AND TEXTAREA FOCUS EFFECT
    // =================================

    document.querySelectorAll("input, textarea").forEach(function (el) {

        el.addEventListener("focus", function () {
            el.closest("label")?.classList.add("focused");
        });

        el.addEventListener("blur", function () {
            el.closest("label")?.classList.remove("focused");
        });

    });


    // =================================
    // 2. MOBILE NAVIGATION MENU
    // =================================

    const menuToggle = document.querySelector(".menu-toggle");
    const navLinks = document.querySelector(".nav-links");

    if (menuToggle && navLinks) {

        // Update accessibility state
        menuToggle.setAttribute("aria-expanded", "false");

        menuToggle.addEventListener("click", function () {

            const isOpen = navLinks.classList.toggle("open");

            menuToggle.setAttribute(
                "aria-expanded",
                isOpen ? "true" : "false"
            );

        });

        // Close menu after clicking a navigation link
        navLinks.querySelectorAll("a").forEach(function (link) {

            link.addEventListener("click", function () {

                navLinks.classList.remove("open");

                menuToggle.setAttribute("aria-expanded", "false");

            });

        });

        // Close menu when Escape is pressed
        document.addEventListener("keydown", function (event) {

            if (event.key === "Escape") {

                navLinks.classList.remove("open");

                menuToggle.setAttribute("aria-expanded", "false");

            }

        });

    }


    // =================================
    // 3. FLASH MESSAGE CLOSE BUTTONS
    // =================================

    document.querySelectorAll(".flash button").forEach(function (button) {

        button.addEventListener("click", function () {

            button.closest(".flash")?.remove();

        });

    });


    // =================================
    // 4. SMOOTH INTERNAL NAVIGATION
    // =================================

    document.querySelectorAll('a[href^="#"]').forEach(function (link) {

        link.addEventListener("click", function (event) {

            const targetId = link.getAttribute("href");

            if (!targetId || targetId === "#") {
                return;
            }

            const target = document.querySelector(targetId);

            if (target) {

                event.preventDefault();

                target.scrollIntoView({
                    behavior: "smooth",
                    block: "start"
                });

            }

        });

    });

});
