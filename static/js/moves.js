// The popup's "Moves" tab: one collapsed block per game.
import { loadMoves } from "./api.js";
import { el, typeBadges } from "./cards.js";
import { gameBadges } from "./games.js";

const $ = (id) => document.getElementById(id);
const HEADINGS = ["Lv", "Move", "Type", "Category", "Power", "Acc", "PP"];
let shownKey = null;

function table(method) {
  const node = el("table", "moves");
  const head = el("tr");
  head.append(...HEADINGS.map((h) => el("th", "", h)));
  node.append(head);
  for (const move of method.moves) {
    const row = el("tr");
    const type = el("td");
    type.append(...typeBadges([move.type]));
    const name = el("td");
    name.append(el("strong", "", move.name), el("small", "", move.effect));
    row.append(el("td", "", method.name === "Level Up" ? String(move.level || "—") : ""), name, type,
      el("td", "", move.category), el("td", "", String(move.power ?? "—")),
      el("td", "", String(move.accuracy ?? "—")), el("td", "", String(move.pp ?? "—")));
    node.append(row);
  }
  return node;
}

function gameBlock(group) {
  const block = el("details", "info");
  const count = group.methods.reduce((sum, m) => sum + m.moves.length, 0);
  const summary = el("summary", "button game-summary");
  summary.append(...gameBadges([group.game]), el("span", "", `${group.game} (${count})`));
  block.append(summary);
  // Tables are built only when a game is opened.
  block.addEventListener("toggle", () => {
    if (!block.open || block.childElementCount > 1) return;
    for (const method of group.methods) {
      const wrapper = el("div", "table-wrap");
      wrapper.append(table(method));
      block.append(el("h4", "", method.name), wrapper);
    }
  });
  return block;
}

export function resetMoves() {
  shownKey = null;
}

export async function showMoves(p) {
  if (shownKey === p.key) return;
  shownKey = p.key;
  const panel = $("tab-moves");
  panel.replaceChildren(el("p", "message", "Loading moves… the first time can take a little while."));
  try {
    const groups = await loadMoves(p.key);
    if (shownKey !== p.key) return; // another Pokémon was opened meanwhile
    panel.replaceChildren(...(groups.length ? groups.map(gameBlock)
      : [el("p", "message", "PokeAPI has no moves for this Pokémon.")]));
  } catch (error) {
    shownKey = null;
    panel.replaceChildren(el("p", "message", `Could not load moves: ${error.message}`));
  }
}
