// Popup extras: tabs, previous/next, HOME box position and the per-Pokémon update check.
import { startCheck, applyUpdates, fetchStatus } from "./api.js";
import { el } from "./cards.js";
import { showDetails, resetDetails } from "./details.js";
import { showMoves, resetMoves } from "./moves.js";

const $ = (id) => document.getElementById(id);
let tab = "overview";

function selectTab(name) {
  tab = name;
  document.querySelectorAll("[data-tab]").forEach((b) =>
    b.setAttribute("aria-pressed", b.dataset.tab === name));
  $("tab-overview").hidden = name !== "overview";
  $("tab-details").hidden = name !== "details";
  $("tab-moves").hidden = name !== "moves";
}

// Wait for the server's background job to finish.
async function finished() {
  let status = await fetchStatus();
  while (status.running) {
    await new Promise((resolve) => setTimeout(resolve, 700));
    status = await fetchStatus();
  }
  return status;
}

export function setupExtras({ current, list, show, reload }) {
  const move = (step) => {
    const entries = list(current().selected);
    const index = entries.findIndex((p) => p.key === current().selected.key);
    const next = entries[index + step];
    if (next) show(next.key, true);
  };
  $("previous").onclick = () => move(-1);
  $("next").onclick = () => move(1);
  $("details").addEventListener("keydown", (event) => {
    if (event.key === "ArrowLeft") move(-1);
    if (event.key === "ArrowRight") move(1);
  });
  document.querySelectorAll("[data-tab]").forEach((button) => {
    button.onclick = () => {
      selectTab(button.dataset.tab);
      const { selected, species } = current();
      if (tab === "details") showDetails(selected, species[selected.dex]?.dexes);
      if (tab === "moves") showMoves(selected);
    };
  });

  const report = (lines) => $("check-result").replaceChildren(...lines.map((t) => el("li", "", t)));
  const job = async (start, done) => {
    const { selected } = current();
    $("check-one").disabled = $("update-one").disabled = true;
    report(["Working…"]);
    try {
      await start(selected.dex);
      const status = await finished();
      if (current().selected.dex === selected.dex) await done(status, selected);
    } catch (error) {
      report([error.message]);
    }
    $("check-one").disabled = $("update-one").disabled = false;
  };
  $("check-one").onclick = () => job((dex) => startCheck(dex, dex), (status) => {
    const lines = [...status.errors, ...status.changes.flatMap((c) => c.items)];
    report(lines.length ? lines : ["Everything saved is up to date."]);
    $("update-one").hidden = !status.changes.length;
  });
  $("update-one").onclick = () => job((dex) => applyUpdates([dex]), async (status, selected) => {
    await reload();
    resetDetails();
    resetMoves();
    show(selected.key, true);
    report(status.errors.length ? status.errors : ["Updated."]);
  });

  // Called whenever the popup shows another Pokémon.
  return (p, position) => {
    const entries = list(p);
    const index = entries.findIndex((q) => q.key === p.key);
    $("previous").disabled = index <= 0;
    $("next").disabled = index < 0 || index >= entries.length - 1;
    $("box-slot").textContent = position;
    $("check-result").replaceChildren();
    $("update-one").hidden = true;
    resetDetails();
    resetMoves();
    selectTab("overview");
  };
}
