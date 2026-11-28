function countLeaveDays(startValue, endValue) {
    if (!startValue || !endValue) return 0;
    const start = new Date(startValue + "T00:00:00");
    const end = new Date(endValue + "T00:00:00");
    if (end < start) return 0;
    let count = 0;
    for (const current = new Date(start); current <= end; current.setDate(current.getDate() + 1)) {
        if (current.getDay() !== 0) count += 1;
    }
    return count;
}

document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll(".hero-carousel").forEach(function (carousel) {
        const slides = Array.from(carousel.querySelectorAll(".hero-slide"));
        const dots = Array.from(carousel.querySelectorAll(".carousel-dot"));
        const previousButton = carousel.querySelector(".carousel-previous");
        const nextButton = carousel.querySelector(".carousel-next");
        const toggleButton = carousel.querySelector(".carousel-toggle");
        if (slides.length < 2 || !toggleButton) return;

        const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
        let currentIndex = 0;
        let timer = null;
        let paused = reducedMotion.matches;
        let pointerHover = false;

        const updateToggle = function () {
            const shouldPause = !paused && !pointerHover;
            toggleButton.setAttribute(
                "aria-label",
                shouldPause ? "Pause feature rotation" : "Start feature rotation"
            );
            toggleButton.setAttribute(
                "title",
                shouldPause ? "Pause rotation" : "Start rotation"
            );
            toggleButton.innerHTML = shouldPause
                ? '<i class="fa-solid fa-pause"></i>'
                : '<i class="fa-solid fa-play"></i>';
        };

        const showSlide = function (index) {
            currentIndex = (index + slides.length) % slides.length;
            slides.forEach(function (slide, slideIndex) {
                const active = slideIndex === currentIndex;
                slide.classList.toggle("is-active", active);
                slide.setAttribute("aria-hidden", String(!active));
            });
            dots.forEach(function (dot, dotIndex) {
                const active = dotIndex === currentIndex;
                dot.classList.toggle("is-active", active);
                dot.setAttribute("aria-pressed", String(active));
            });
        };

        const stopTimer = function () {
            if (timer !== null) {
                window.clearInterval(timer);
                timer = null;
            }
        };

        const startTimer = function () {
            stopTimer();
            if (!paused && !pointerHover && !document.hidden) {
                timer = window.setInterval(function () {
                    showSlide(currentIndex + 1);
                }, 6500);
            }
            updateToggle();
        };

        const moveTo = function (index) {
            showSlide(index);
            startTimer();
        };

        dots.forEach(function (dot, index) {
            dot.addEventListener("click", function () {
                moveTo(index);
            });
        });
        if (previousButton) {
            previousButton.addEventListener("click", function () {
                moveTo(currentIndex - 1);
            });
        }
        if (nextButton) {
            nextButton.addEventListener("click", function () {
                moveTo(currentIndex + 1);
            });
        }
        toggleButton.addEventListener("click", function () {
            paused = !paused;
            startTimer();
        });
        carousel.addEventListener("mouseenter", function () {
            pointerHover = true;
            stopTimer();
            updateToggle();
        });
        carousel.addEventListener("mouseleave", function () {
            pointerHover = false;
            startTimer();
        });
        carousel.addEventListener("focusin", function () {
            paused = true;
            stopTimer();
            updateToggle();
        });
        document.addEventListener("visibilitychange", startTimer);
        reducedMotion.addEventListener("change", function (event) {
            paused = event.matches;
            startTimer();
        });

        showSlide(0);
        startTimer();
    });

    document.querySelectorAll(".password-toggle").forEach(function (button) {
        button.addEventListener("click", function () {
            const field = button.parentElement.querySelector("input");
            if (!field) return;
            const showing = field.type === "text";
            field.type = showing ? "password" : "text";
            button.setAttribute("aria-label", showing ? "Show password" : "Hide password");
            button.setAttribute("title", showing ? "Show password" : "Hide password");
            button.innerHTML = showing
                ? '<i class="fa-solid fa-eye"></i>'
                : '<i class="fa-solid fa-eye-slash"></i>';
            field.focus();
        });
    });

    const start = document.getElementById("start-date");
    const end = document.getElementById("end-date");
    const output = document.getElementById("leave-count");

    if (start && end) {
        const today = new Date();
        const localToday = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
            .toISOString().split("T")[0];
        start.min = localToday;
        end.min = localToday;
        const update = function () {
            if (output) output.textContent = countLeaveDays(start.value, end.value);
            if (start.value) end.min = start.value;
        };
        start.addEventListener("change", update);
        end.addEventListener("change", update);
        update();
    }

    document.querySelectorAll(".confirm-action").forEach(function (button) {
        button.addEventListener("click", function () {
            if (window.confirm(button.dataset.message || "Are you sure?")) {
                button.closest("form").submit();
            }
        });
    });
});
