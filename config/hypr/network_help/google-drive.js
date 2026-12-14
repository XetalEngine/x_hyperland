"use strict";
const projectInput = document.getElementById("project");
const projectStatus = document.getElementById("project-status");
const cloudLinks = document.querySelectorAll("a[data-cloud]");
const initialHint = projectStatus.textContent;

function projectId(value) {
  let id = value.trim();
  if (id.startsWith("https://")) {
    try {
      const page = new URL(id);
      if (page.origin !== "https://console.cloud.google.com") return "";
      id = page.searchParams.get("project") || "";
    } catch {
      return "";
    }
  }
  return /^(?:[a-z][a-z0-9-]{4,28}[a-z0-9]|[0-9]{1,20})$/.test(id) ? id : "";
}

function updateProject() {
  const id = projectId(projectInput.value);
  const invalid = Boolean(projectInput.value.trim() && !id);
  for (const link of cloudLinks) {
    const url = new URL(link.href);
    if (id) url.searchParams.set("project", id);
    else url.searchParams.delete("project");
    link.href = url.href;
  }
  projectInput.setAttribute("aria-invalid", String(invalid));
  projectStatus.textContent = invalid ? "Enter a project ID or the Google Cloud page address containing its project ID."
    : id ? "Google Cloud links on this page now open " + id + "." : initialHint;
}

const options = document.getElementById("project-links");
options.hidden = false;
const initialProject = projectId(new URLSearchParams(location.hash.slice(1)).get("project") || "");
if (initialProject) {
  projectInput.value = initialProject;
  updateProject();
}
projectInput.addEventListener("input", updateProject);
