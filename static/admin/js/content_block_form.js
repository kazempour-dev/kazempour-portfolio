(function () {
  const languages = ["", "_en", "_fa", "_de"];
  const groups = {text: languages.map((code) => "text" + code), image: ["media"], gallery: ["gallery"], video: ["media"], button: [...languages.map((code) => "link_label" + code), "link_url"]};

  function init() {
    const type = document.getElementById("id_block_type");
    if (!type) return;
    function refresh() {
      const wanted = groups[type.value] || [];
      Object.values(groups).flat().forEach((name) => {
        const row = document.querySelector(".form-row.field-" + name);
        if (!row) return;
        row.style.display = wanted.includes(name) ? "" : "none";
        const section = row.closest("fieldset.module");
        const rows = [...section.querySelectorAll(".form-row")];
        section.style.display = rows.some((item) => item.style.display !== "none") ? "" : "none";
      });
      const tabs = document.querySelector(".lang-tabs");
      if (tabs) tabs.style.display = ["text", "button"].includes(type.value) ? "" : "none";
    }
    type.addEventListener("change", refresh);
    refresh();
  }

  // Django loads this file in <head>; wait until the form and its language tabs exist.
  if (document.readyState === "complete") init();
  else document.addEventListener("DOMContentLoaded", init);
}());
