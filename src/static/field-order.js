(() => {
  const form = document.getElementById("field-order");
  if (!form) return;
  let source, target;
  const clearTarget = () => {
    target?.classList.remove("insert-above", "insert-below");
    target = null;
  };
  form.querySelectorAll(".grip").forEach(handle => {
    handle.hidden = false;
    handle.addEventListener("dragstart", event => {
      source = handle.closest(".field-item");
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", source.dataset.id);
      source.classList.add("moving");
    });
    handle.addEventListener("dragend", () => {
      source?.classList.remove("moving");
      source = null;
      clearTarget();
    });
  });
  form.addEventListener("dragover", event => {
    if (!source) return;
    event.preventDefault();
    const row = event.target.closest(".field-item");
    clearTarget();
    if (!row || row === source) return;
    target = row;
    const below = source.compareDocumentPosition(row) & Node.DOCUMENT_POSITION_FOLLOWING;
    row.classList.add(below ? "insert-below" : "insert-above");
  });
  form.addEventListener("drop", event => {
    event.preventDefault();
    if (!source || !target || event.target.closest(".field-item") !== target) return;
    form.elements.target.value = target.dataset.id;
    const move = document.createElement("input");
    move.type = "hidden";
    move.name = "move";
    move.value = "drop:" + source.dataset.id;
    form.append(move);
    form.requestSubmit();
  });
})();
