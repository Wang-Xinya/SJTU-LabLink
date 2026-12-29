for (const picker of document.querySelectorAll(".art-picker")) {
  const dialog = picker.querySelector("dialog");
  const selected = () => dialog.querySelector("input:checked");
  const preview = picker.querySelector(".cover-preview");
  const automatic = dialog.querySelector(".automatic-art");
  let saved = selected() || dialog.querySelector("input");
  saved.checked = true;

  function showCover() {
    const label = saved.closest("label");
    preview.src = label.querySelector("img").src;
    const name = saved.value === "auto"
      ? "自动匹配 · " + automatic.dataset.name
      : label.querySelector("span").textContent;
    picker.querySelector("[data-cover-name]").textContent = name + " · ";
  }

  picker.querySelector("[data-open-art]").addEventListener("click", () => {
    dialog.showModal();
    saved.focus({preventScroll: true});
    saved.closest("label").scrollIntoView({block: "nearest"});
  });
  for (const button of dialog.querySelectorAll("[data-cancel-art]")) {
    button.addEventListener("click", () => dialog.close());
  }
  // Escape and the cancel buttons both discard the unfinished selection.
  dialog.addEventListener("close", () => { saved.checked = true; });
  if (preview) {
    const department = picker.closest("form").elements.department;
    const lookup = JSON.parse(picker.querySelector("#cover-lookup").textContent);
    const covers = new Map([...dialog.querySelectorAll("input")].map(input => [input.value, input.closest("label")]));
    function matchDepartment() {
      const name = department.value.replace(/\s/g, "").replace(/^上海交通大学/, "");
      const match = covers.get(lookup.departments[name]) || covers.get(lookup.fallback);
      automatic.querySelector("img").src = match.querySelector("img").src;
      automatic.dataset.name = match.querySelector("span").textContent;
      showCover();
    }
    department.addEventListener("input", matchDepartment);
    matchDepartment();
    // Enter in the gallery should preview the choice, not publish the whole form.
    dialog.addEventListener("keydown", event => {
      if (event.key === "Enter" && event.target.matches("input")) {
        event.preventDefault();
        dialog.querySelector("[data-use-cover]").click();
      }
    });
    dialog.querySelector("[data-use-cover]").addEventListener("click", () => {
      saved = selected();
      showCover();
      dialog.close();
    });
  }
}
