// Turn the four language sections of a form into tabs. Without JavaScript they stay as normal sections.
(function () {
  const panels = [...document.querySelectorAll("#content-main form fieldset.lang-tab")];
  if (panels.length < 2) return;
  const list = document.createElement("div");
  list.className = "lang-tabs";
  list.setAttribute("role", "tablist");
  const tabs = panels.map((panel, index) => {
    const heading = panel.querySelector(".fieldset-heading");
    const tab = document.createElement("button");
    tab.type = "button";
    tab.id = "lang-tab-" + index;
    tab.setAttribute("role", "tab");
    tab.textContent = heading ? heading.textContent : String(index + 1);
    panel.id = panel.id || "lang-panel-" + index;
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tab.id);
    tab.setAttribute("aria-controls", panel.id);
    if (panel.querySelector(".errorlist")) tab.classList.add("has-error");
    tab.addEventListener("click", () => select(index));
    list.append(tab);
    return tab;
  });
  function select(index) {
    panels.forEach((panel, i) => { panel.hidden = i !== index; });
    tabs.forEach((tab, i) => {
      tab.setAttribute("aria-selected", String(i === index));
      tab.tabIndex = i === index ? 0 : -1;
    });
  }
  list.addEventListener("keydown", (event) => {
    const current = tabs.indexOf(document.activeElement);
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (current < 0 || !step) return;
    event.preventDefault();
    const direction = getComputedStyle(list).direction === "rtl" ? -step : step;
    const next = (current + direction + tabs.length) % tabs.length;
    select(next);
    tabs[next].focus();
  });
  panels[0].before(list);
  select(Math.max(0, tabs.findIndex((tab) => tab.classList.contains("has-error"))));
}());
