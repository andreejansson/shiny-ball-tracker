// The popup's "Details" tab.
import { loadDetails } from "./api.js";
import { el, img } from "./cards.js";
import { gameBadges } from "./games.js";

const $ = (id) => document.getElementById(id);
let shownKey = null;

function section(title, ...content) {
  const node = el("section", "info");
  node.append(el("h3", "", title), ...content);
  return node;
}

function facts(data) {
  const female = data.gender_rate * 12.5;
  const list = el("dl", "facts");
  for (const [term, value] of [
    ["Category", data.genus], ["Height", `${data.height} m`], ["Weight", `${data.weight} kg`],
    ["Gender", data.gender_rate < 0 ? "Genderless" : `${100 - female}% ♂ / ${female}% ♀`],
    ["Egg groups", data.egg_groups.join(", ")], ["Catch rate", data.capture_rate],
    ["Base friendship", data.happiness ?? "—"], ["Egg cycles", data.hatch_counter ?? "—"],
    ["Abilities", data.abilities.map((a) => a.name + (a.hidden ? " (hidden)" : "")).join(", ")],
  ]) list.append(el("dt", "", term), el("dd", "", String(value)));
  return list;
}

function stats(data) {
  const list = el("div", "stats");
  for (const [name, value] of data.stats) {
    const bar = el("div", "bar");
    const fill = el("div");
    fill.style.width = `${(value / 255) * 100}%`;
    bar.append(fill);
    list.append(el("span", "", name), el("strong", "", String(value)), bar);
  }
  return list;
}

function games(data, dexes) {
  const row = (names) => {
    const node = el("div", "games");
    node.append(...gameBadges(names));
    return node;
  };
  const content = [el("p", "muted", "Has a Pokédex entry in:"), row(Object.keys(data.dex_entries))];
  if (dexes?.length) {
    content.push(el("p", "muted", "Regional Pokédexes:"), ...dexes.map((d) => {
      const line = el("div", "dex-line");
      line.append(row(d.games.split(", ")), el("span", "", `${d.name} #${d.number}`));
      return line;
    }));
  }
  return section("Games", ...content);
}

function encounters(data) {
  const found = Object.entries(data.encounters);
  const note = el("p", "muted", "PokeAPI has no locations for BDSP, Legends: Arceus, Scarlet/Violet "
    + "or Legends: Z-A, and older games have gaps. A missing game doesn't mean you can't get it there.");
  const lines = found.map(([game, places]) => {
    const line = el("div", "dex-line");
    const badges = el("div", "games");
    badges.append(...gameBadges([game]));
    line.append(badges, el("span", "", places.join(", ")));
    return line;
  });
  return section("Wild locations", note, ...(lines.length ? lines : [el("p", "", "No location data.")]));
}

// A button that builds its content the first time it is opened.
function folded(label, build) {
  const node = el("details", "info");
  node.append(el("summary", "button", label));
  node.addEventListener("toggle", () => {
    if (node.open && node.childElementCount === 1) node.append(build());
  });
  return node;
}

// Best-looking sets first, then the games from newest to oldest.
const GROUPS = ["home", "official-artwork", "default", "generation-ix", "generation-viii",
  "generation-vii", "generation-vi", "generation-v", "generation-iv", "generation-iii",
  "generation-ii", "generation-i", "showdown", "dream_world"];
const GROUP_NAMES = { home: "Pokémon HOME", "official-artwork": "Official artwork",
  default: "Classic sprites", showdown: "Showdown (animated)", dream_world: "Dream World" };
const groupName = (g) => GROUP_NAMES[g]
  ?? g.replace(/^generation-(\w+)$/, (_, n) => `Generation ${n.toUpperCase()}`);
const rank = (g) => (GROUPS.indexOf(g) + 1 || GROUPS.length + 1);

// Within a set: by game, then still before animated, front before back,
// male/default before female, and normal before shiny.
function sortKey(picture) {
  const words = picture.label.split(" ");
  const flags = ["animated", "back", "female", "shiny"];
  const game = words.filter((w) => ![...flags, "front", "default"].includes(w)).join(" ");
  return `${game}|${flags.map((f) => Number(words.includes(f))).join("")}`;
}

function gallery(data) {
  const wrapper = el("div");
  const sorted = [...data.gallery].sort((a, b) =>
    rank(a.group) - rank(b.group) || sortKey(a).localeCompare(sortKey(b)));
  for (const [group, pictures] of Map.groupBy(sorted, (p) => p.group)) {
    const grid = el("div", "gallery");
    grid.append(...pictures.map((p) => {
      const figure = el("figure");
      figure.append(img(`/remote/${p.path}`, p.label), el("figcaption", "", p.label));
      return figure;
    }));
    wrapper.append(el("h4", "", groupName(group)), grid);
  }
  return wrapper;
}

function dexEntries(data) {
  const wrapper = el("div");
  wrapper.append(...Object.entries(data.dex_entries).map(([game, text]) => {
    const line = el("p", "entry");
    line.append(...gameBadges([game]), el("span", "", text));
    return line;
  }));
  return wrapper;
}

export function resetDetails() {
  shownKey = null;
}

export async function showDetails(p, dexes) {
  if (shownKey === p.key) return;
  shownKey = p.key;
  const panel = $("tab-details");
  panel.replaceChildren(el("p", "message", "Loading details…"));
  try {
    const data = await loadDetails(p.key);
    if (shownKey !== p.key) return; // another Pokémon was opened meanwhile
    const parts = [section("About", facts(data)), section("Base stats", stats(data))];
    if (data.cry) {
      const audio = new Audio(data.cry_local ?? data.cry);
      const play = el("button", "button", "▶ Play cry");
      play.onclick = () => { audio.currentTime = 0; audio.play(); };
      parts.push(section("Cry", play));
    }
    parts.push(games(data, dexes), encounters(data),
      folded(`Pokédex entries (${Object.keys(data.dex_entries).length})`, () => dexEntries(data)),
      folded(`All sprites (${data.gallery.length})`, () => gallery(data)));
    panel.replaceChildren(...parts);
  } catch (error) {
    shownKey = null;
    panel.replaceChildren(el("p", "message", `Could not load details: ${error.message}`));
  }
}
