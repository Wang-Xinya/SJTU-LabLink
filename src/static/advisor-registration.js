"use strict";

const newLab = document.getElementById("new-lab");
const choices = document.querySelectorAll('input[name="mode"]');
const existingLab = document.getElementById("id_lab");

function showLabFields() {
  const create = document.querySelector('input[name="mode"]:checked')?.value === "new";
  newLab.hidden = !create;
  newLab.disabled = !create;
  existingLab.disabled = create;
  existingLab.closest("div").hidden = create;
}

choices.forEach((choice) => choice.addEventListener("change", showLabFields));
showLabFields();
