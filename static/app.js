document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.dataset.confirm || "Are you sure?";
      if (!window.confirm(message)) event.preventDefault();
    });
  });

  // Briefly fade out flash messages after reading time.
  document.querySelectorAll(".alert").forEach((alert) => {
    window.setTimeout(() => {
      alert.style.transition = "opacity .4s";
      alert.style.opacity = "0";
      window.setTimeout(() => alert.remove(), 450);
    }, 5000);
  });
});
