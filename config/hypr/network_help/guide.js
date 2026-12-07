"use strict";
const sections = [...document.querySelectorAll(".guide-section")];
const links = [...document.querySelectorAll(".guide-nav a")];
function selectSection() {
  const requested = location.hash.slice(1);
  const selected = sections.some(section => section.id === requested) ? requested : "windows";
  for (const section of sections) section.hidden = section.id !== selected;
  for (const link of links) {
    if (link.hash === `#${selected}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
}
addEventListener("hashchange", selectSection);
selectSection();
const viewer = document.getElementById("image-viewer");
for (const button of document.querySelectorAll(".zoom")) {
  button.addEventListener("click", () => {
    const image = button.querySelector("img");
    const full = document.getElementById("full-image");
    full.src = button.dataset.image;
    full.alt = image.alt;
    document.getElementById("image-caption").textContent = image.alt;
    viewer.showModal();
  });
}
document.getElementById("close-viewer").addEventListener("click", () => viewer.close());
viewer.addEventListener("click", event => { if (event.target === viewer) viewer.close(); });
for (const button of document.querySelectorAll(".copy")) {
  button.addEventListener("click", async () => {
    const text = document.getElementById(button.dataset.copy).textContent;
    let copied = false;
    try { await navigator.clipboard.writeText(text); copied = true; } catch {
      // file:// browsers may deny Clipboard API access. Use a local selection.
      const area = document.createElement("textarea");
      area.value = text; area.style.position = "fixed"; area.style.left = "-9999px";
      document.body.append(area); area.select();
      try { copied = document.execCommand("copy"); } finally { area.remove(); button.focus(); }
    }
    const original = button.textContent;
    button.textContent = document.documentElement.lang === "pt-BR"
        ? (copied ? "Copiado ✓" : "Selecione o texto para copiar")
        : (copied ? "Copied ✓" : "Select text to copy");
    document.getElementById("announcement").textContent = document.documentElement.lang === "pt-BR"
        ? (copied ? "Comandos copiados." : "Selecione os comandos e copie-os manualmente.")
        : (copied ? "Commands copied." : "Copy unavailable. Select the commands and copy them manually.");
    setTimeout(() => { button.textContent = original; }, 2200);
  });
}
