// "Check for updates": list differences first, download only when asked.
import { applyUpdates } from "./api.js";
import { el } from "./cards.js";

const $ = (id) => document.getElementById(id);

export function renderChanges(status, watch) {
  const done = !status.running && status.kind === "check";
  $("changes").hidden = !done || !status.changes.length;
  if (!done) return;
  $("changes-list").replaceChildren(...status.changes.map((change) => {
    const item = el("li");
    const list = el("ul");
    list.append(...change.items.map((text) => el("li", "", text)));
    item.append(el("strong", "", `#${change.dex} ${change.name}`), list);
    return item;
  }));
  $("apply-changes").textContent = `Download these (${status.changes.length} Pokémon)`;
  $("apply-changes").onclick = async () => {
    try {
      await applyUpdates(status.changes.map((c) => c.dex));
      watch();
    } catch (error) {
      $("fetch-status").textContent = error.message;
    }
  };
}
