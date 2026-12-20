document.querySelectorAll(".language-menu").forEach((menu) => {
  const summary = menu.querySelector("summary");

  menu.addEventListener("toggle", () => {
    summary.setAttribute("aria-expanded", String(menu.open));
  });

  document.addEventListener("click", (event) => {
    if (menu.open && !menu.contains(event.target)) {
      menu.open = false;
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menu.open) {
      menu.open = false;
      summary.focus();
    }
  });
});
