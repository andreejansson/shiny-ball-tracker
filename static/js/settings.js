// The Settings page: fetching from PokeAPI and choosing what to show.
import { startFetch, startCheck, fetchStatus, importBackup } from "./api.js";
import { el } from "./cards.js";
import { renderChanges } from "./updates.js";

const $ = (id) => document.getElementById(id);
const PRESETS = [[1, 151], [152, 251], [252, 386], [387, 493], [494, 649],
                 [650, 721], [722, 809], [810, 905], [906, 1025]];
export const shows = (option) => localStorage.getItem(option) !== "no";

async function poll(onDone) {
  let status;
  try {
    status = await fetchStatus();
  } catch (error) {
    $("fetch-status").textContent = `Lost contact with the server: ${error.message}`;
    setTimeout(() => poll(onDone), 3000);
    return;
  }
  const percent = status.total ? (status.done / status.total) * 100 : 0;
  $("fetch-fill").style.width = `${percent}%`;
  const verb = { check: "Checking", update: "Updating" }[status.kind] ?? "Fetching";
  $("fetch-status").textContent = status.running
    ? `${verb}… ${status.done} of ${status.total}` : status.message;
  renderChanges(status, () => poll(onDone));
  $("fetch-errors").hidden = !status.errors.length;
  $("fetch-errors").querySelector("summary").textContent = `${status.errors.length} warnings`;
  $("fetch-errors").querySelector("ul").replaceChildren(
    ...status.errors.map((text) => el("li", "", text)));
  $("fetch-form").querySelectorAll("button").forEach((b) => { b.disabled = status.running; });
  if (status.running) setTimeout(() => poll(onDone), 1000);
  else if (status.total && status.kind !== "check") await onDone();
}

export function setupSettings({ reload, rerender }) {
  $("presets").append(...PRESETS.map(([first, last], i) => {
    const button = el("button", "", `Gen ${i + 1}`);
    button.onclick = () => { $("fetch-range").value = `${first}-${last}`; };
    return button;
  }));
  $("fetch-form").onsubmit = async (event) => {
    event.preventDefault();
    const checking = event.submitter?.id === "check";
    const found = $("fetch-range").value.trim().match(/^(\d+)(?:\s*-\s*(\d+))?$/);
    if (!found) {
      $("fetch-status").textContent = "Enter a number or a range such as 1-151.";
      return;
    }
    try {
      const range = [Number(found[1]), Number(found[2] ?? found[1])];
      if (checking) await startCheck(...range);
      else await startFetch(...range, $("fetch-refresh").checked);
      poll(reload);
    } catch (error) {
      $("fetch-status").textContent = error.message;
    }
  };
  for (const option of ["show-female", "show-regional"]) {
    $(option).checked = shows(option);
    $(option).onchange = () => {
      localStorage.setItem(option, $(option).checked ? "yes" : "no");
      rerender();
    };
  }
  $("import-file").onchange = async () => {
    const [file] = $("import-file").files;
    if (!file) return;
    try {
      const result = await importBackup(await file.text());
      $("import-status").textContent = `Restored ${result.restored}, skipped ${result.skipped}.`;
      await reload();
    } catch (error) {
      $("import-status").textContent = error.message;
    }
    $("import-file").value = "";
  };
  // Pick up a fetch that was already running before the page was reloaded.
  fetchStatus().then((status) => status.running && poll(reload)).catch(() => {});
}
