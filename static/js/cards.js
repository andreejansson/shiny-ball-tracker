// Builds the elements shown in the grids.
import { picture } from "./anim.js";

export function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

export function img(src, alt, className = "") {
  const node = el("img", className);
  node.loading = "lazy";
  node.alt = alt;
  node.title = alt;
  node.src = src;
  return node;
}

export const symbol = (p) => ({ male: " ♂", female: " ♀" }[p.gender] ?? "");
export const typeBadges = (types) => types.map((t) => el("span", `type ${t}`, t));
const number = (p) => `#${String(p.dex).padStart(4, "0")}`;

// Change a tile's marks without rebuilding it, so its pictures don't blink.
export function updateCard(root, pokemon, balls) {
  root.classList.toggle("complete", pokemon.complete);
  root.classList.toggle("started", pokemon.in_progress);
  root.classList.toggle("placeholder", pokemon.placeholder);
  const check = root.querySelector(".check");
  if (check) {
    check.setAttribute("aria-pressed", pokemon.complete);
    check.disabled = Boolean(pokemon.blocked) && !pokemon.complete;
    check.title = check.disabled ? pokemon.blocked
      : pokemon.placeholder ? "Complete, but not in a matching ball" : "Complete";
  }
  root.querySelector(".start")?.setAttribute("aria-pressed", pokemon.in_progress);

  const row = root.querySelector(".balls");
  const shownBalls = JSON.stringify([pokemon.ball_id, pokemon.shiny_balls]);
  if (!row || row.dataset.shown === shownBalls) return;
  row.dataset.shown = shownBalls;
  const used = balls.get(pokemon.ball_id);
  if (used) {
    row.replaceChildren(img(used.image, `Used: ${used.name}`, "used"), el("small", "", used.name));
  } else if (pokemon.shiny_locked) {
    row.replaceChildren(el("small", "", "🔒 Shiny not available"));
  } else {
    row.replaceChildren(...pokemon.shiny_balls.filter((id) => balls.has(id)).slice(0, 5)
      .map((id) => img(balls.get(id).image, balls.get(id).name)));
  }
}

// Species whose forms have a tab of their own.
export const FORM_TABS = { 201: "unown", 666: "vivillon", 869: "alcremie" };
export const formTab = (p) => (/^\d+$/.test(p.section) ? FORM_TABS[p.dex] : undefined);

export function card(pokemon, balls, handlers) {
  const root = el("article", "card");
  root.dataset.key = pokemon.key;
  root.classList.toggle("locked", pokemon.shiny_locked);

  const open = el("button", "open");
  const sprites = el("div", "pair");
  sprites.append(picture(pokemon, "normal", 160, "Normal"), picture(pokemon, "shiny", 160, "Shiny"));
  open.append(el("span", "dex", number(pokemon)), sprites,
              el("strong", "", pokemon.name + symbol(pokemon)));
  const types = el("span", "types");
  types.append(...typeBadges(pokemon.types));
  open.append(types);

  open.append(el("span", "balls"));
  open.onclick = () => handlers.open(pokemon);

  const check = el("button", "check", "✓");
  check.setAttribute("aria-label", `Mark ${pokemon.name}${symbol(pokemon)} complete`);
  check.onclick = () => handlers.toggle(pokemon);

  const start = el("button", "start", "⏳");
  start.title = "In progress";
  start.setAttribute("aria-label", `Mark ${pokemon.name}${symbol(pokemon)} in progress`);
  start.onclick = () => handlers.start(pokemon);

  root.append(open, start, check);
  const tab = formTab(pokemon);
  if (tab) {
    const link = el("button", "button view-tab", `View in ${tab[0].toUpperCase()}${tab.slice(1)} tab`);
    link.onclick = () => handlers.viewTab(tab);
    root.append(link);
  }
  updateCard(root, pokemon, balls);
  return root;
}

export function slot(pokemon, handlers) {
  const node = el("button", "slot");
  node.dataset.key = pokemon.key;
  node.classList.toggle("complete", pokemon.complete);
  node.classList.toggle("started", pokemon.in_progress);
  node.classList.toggle("placeholder", pokemon.placeholder);
  node.classList.toggle("locked", pokemon.shiny_locked);
  node.append(picture(pokemon, "shiny", 160, pokemon.name + symbol(pokemon)),
              el("small", "", `${number(pokemon)} ${pokemon.name}${symbol(pokemon)}`));
  node.onclick = () => handlers.open(pokemon);
  return node;
}
