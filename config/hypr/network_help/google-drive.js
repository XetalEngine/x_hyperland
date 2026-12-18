"use strict";
const projectInput = document.getElementById("project");
const projectStatus = document.getElementById("project-status");
const cloudLinks = document.querySelectorAll("a[data-cloud]");
const initialHint = projectStatus.textContent;

function projectParams(value) {
  let id = value.trim();
  let account = "";
  if (id.startsWith("https://")) {
    try {
      const page = new URL(id);
      if (page.origin !== "https://console.cloud.google.com") return null;
      id = page.searchParams.get("project") || "";
      account = page.searchParams.get("authuser") || "";
    } catch {
      return null;
    }
  }
  if (!/^(?:[a-z][a-z0-9-]{4,28}[a-z0-9]|[0-9]{1,20})$/.test(id)) return null;
  const params = new URLSearchParams({project: id});
  if (/^[0-9]+$/.test(account)) params.set("authuser", account);
  return params;
}

function updateProject() {
  const params = projectParams(projectInput.value);
  const invalid = Boolean(projectInput.value.trim() && !params);
  for (const link of cloudLinks) {
    link.search = params ? params.toString() : "";
  }
  projectInput.setAttribute("aria-invalid", String(invalid));
  projectStatus.textContent = invalid ? "Copy the Project ID from Google Cloud Welcome, or paste the Console address after selecting a project. Until then, select your project on each Console page."
    : params ? "The Console links on this page now use project " + params.get("project") + "." : initialHint;
}

document.getElementById("project-links").hidden = false;
const initialProject = new URLSearchParams(location.search).get("project")
  || new URLSearchParams(location.hash.slice(1)).get("project");
if (initialProject && projectParams(initialProject)) {
  projectInput.value = initialProject;
  updateProject();
}
projectInput.addEventListener("input", updateProject);

const copyScope = document.getElementById("copy-scope");
copyScope.hidden = false;
copyScope.addEventListener("click", async () => {
  const scope = document.getElementById("drive-scope");
  const status = document.getElementById("copy-status");
  try {
    await navigator.clipboard.writeText(scope.textContent);
    status.textContent = "Scope copied.";
  } catch {
    const range = document.createRange();
    range.selectNodeContents(scope);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    status.textContent = "Scope selected. Press Ctrl+C to copy.";
  }
});

// Image links still open normally without JavaScript. With it, keep readers
// on their current step and return focus to the picture when they close it.
const picture = document.createElement("dialog");
picture.id = "drive-picture";
picture.setAttribute("aria-label", "Setup picture");
const closePicture = document.createElement("button");
closePicture.type = "button";
closePicture.textContent = "Close picture";
const fullImage = document.createElement("img");
const caption = document.createElement("p");
picture.append(closePicture, fullImage, caption);
document.body.append(picture);
closePicture.addEventListener("click", () => picture.close());
picture.addEventListener("click", event => { if (event.target === picture) picture.close(); });
for (const link of document.querySelectorAll("figure a:has(img)")) {
  link.addEventListener("click", event => {
    if (event.button !== 0 || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey
        || typeof picture.showModal !== "function") return;
    event.preventDefault();
    fullImage.src = link.href;
    fullImage.alt = link.querySelector("img").alt;
    caption.textContent = link.closest("figure").querySelector("figcaption")?.textContent || fullImage.alt;
    picture.showModal();
  });
}
