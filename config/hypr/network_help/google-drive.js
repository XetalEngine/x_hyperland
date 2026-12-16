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
const initialProject = new URLSearchParams(location.hash.slice(1)).get("project");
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
