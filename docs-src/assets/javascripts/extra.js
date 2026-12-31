document.addEventListener("DOMContentLoaded", () => {
  const root = document.documentElement;
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  if (!reduceMotion) {
    const hero = document.querySelector(".l-hero");
    if (hero) {
      window.addEventListener(
        "pointermove",
        (event) => {
          const rect = hero.getBoundingClientRect();
          const x = (event.clientX - rect.left) / rect.width;
          const y = (event.clientY - rect.top) / rect.height;
          hero.style.setProperty("--pointer-x", `${Math.round(x * 100)}%`);
          hero.style.setProperty("--pointer-y", `${Math.round(y * 100)}%`);
        },
        { passive: true }
      );
    }
  }

  // Let keyboard users skip the animated hero and jump to the content.
  const main = document.querySelector("main");
  if (main) {
    root.classList.add("l-js-ready");
  }
});
