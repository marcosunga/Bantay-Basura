// Shared behavior across all pages: manifest-style timestamp strip, mobile nav.
(function () {
  function pad(n) { return n.toString().padStart(2, "0"); }

  function tickClock() {
    const el = document.getElementById("clock-strip");
    if (!el) return;
    const now = new Date();
    const stamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())} `
      + `${pad(now.getHours())}:${pad(now.getMinutes())}:${pad(now.getSeconds())}`;
    el.textContent = stamp;
  }
  tickClock();
  setInterval(tickClock, 1000);

  const footRef = document.getElementById("foot-ref");
  if (footRef) {
    const seed = new Date().toISOString().slice(0, 10).replace(/-/g, "");
    footRef.textContent = `MB-${seed}`;
  }

  const hamburger = document.getElementById("hamburger-btn");
  const mobileMenu = document.getElementById("mobile-menu");
  if (hamburger && mobileMenu) {
    hamburger.addEventListener("click", () => {
      const isOpen = mobileMenu.classList.toggle("open");
      hamburger.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });
  }
})();
