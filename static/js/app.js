import { celebrate } from "./celebrate.js";
import { renderBalls } from "./balls.js";
import { loadData, saveProgress, saveSuggestions } from "./api.js";
import { card, slot, updateCard, formTab, FORM_TABS, el, img, symbol, typeBadges } from "./cards.js";
import { setupSettings, shows } from "./settings.js";
import { renderEvolution } from "./evolution.js";
import { setupHistory, setupZoom } from "./popup.js";
import { setupExtras } from "./extras.js";
import { gameBadges, setGameIcons } from "./games.js";
import { setPicture, setupAnimationSwitch } from "./anim.js";

const $ = (id) => document.getElementById(id);
const BOX_SIZE = 30; // one Pokémon HOME box: 6 × 5
const isGeneration = (p) => /^\d+$/.test(p.section);
const sectionName = (id) => (/^\d+$/.test(id) ? `Gen ${id}` : id[0].toUpperCase() + id.slice(1));
const regional = /\((Alola|Galar|Hisui|Paldea|Combat Breed|Blaze Breed|Aqua Breed)\)$/;

let pokemon = [];
let balls = new Map();
let species = {};
let editing = false; // popup is editing suggested balls
let section = "all";
let selected = null;
let variant = "shiny"; // which sprite the popup shows

const view = () => (["#home", "#balls", "#settings"].includes(location.hash)
  ? location.hash.slice(1) : "collection");
const handlers = {
  open: openDetails,
  toggle: (p) => update(p, { complete: !p.complete, in_progress: false, placeholder: false }),
  start: (p) => update(p, { complete: false, in_progress: !p.in_progress, placeholder: false }),
  viewTab: (tab) => {
    section = tab;
    $("search").value = "";
    $("status").value = "all";
    $("ball").value = "";
    renderChips();
    render();
    window.scrollTo(0, 0);
  },
};
let showPopup; // opens a Pokémon in the popup and remembers it for "back"
let popupChanged; // refreshes the arrows, box position and tabs

// The "what to show" choices from the Settings page.
const shown = (p) => (shows("show-female") || p.gender !== "female")
  && (shows("show-regional") || !regional.test(p.name));

function matches(p) {
  const query = $("search").value.trim().toLowerCase();
  // The status menu is hidden on the HOME page, so it must not filter there.
  const status = view() === "home" ? "all" : $("status").value;
  if (query && !(/^#?\d+$/.test(query)
      ? p.dex === Number(query.replace("#", ""))
      : p.name.toLowerCase().includes(query) || p.types.includes(query))) return false;
  if (status === "complete" && !p.complete) return false;
  if (status === "missing" && p.complete) return false;
  if (status === "started" && !p.in_progress) return false;
  if (status === "placeholder" && !p.placeholder) return false;
  const ball = view() === "collection" ? $("ball").value : "";
  if (ball && !p.shiny_balls.includes(ball)) return false;
  return !($("hide-locked").checked && p.shiny_locked);
}

function renderCollection() {
  // "All" shows the generations; Vivillon and Alcremie forms have their own tabs.
  // With a ball chosen, "All" lists the single forms, to agree with the Balls page.
  const source = section !== "all" ? pokemon.filter((p) => p.section === section && shown(p))
    : $("ball").value ? homeList() : pokemon.filter((p) => isGeneration(p) && shown(p));
  const list = source.filter(matches);
  const groups = Map.groupBy(list, (p) => p.section);
  return [...groups].map(([id, members]) => {
    const group = el("section", "group");
    const grid = el("div", "grid");
    grid.append(...members.map((p) => card(p, balls, handlers)));
    group.append(el("h2", "", sectionName(id)), grid);
    return group;
  });
}

// The order of your HOME boxes: every shown Pokémon by National Dex number.
// Unown, Vivillon and Alcremie take one slot per form, in HOME's form order.
const listed = (p) => shown(p) && !($("hide-locked").checked && p.shiny_locked);
const genList = () => pokemon.filter((p) => isGeneration(p) && listed(p));
const formsOf = (p) => pokemon.filter((q) => q.section === FORM_TABS[p.dex]);
const homeList = () => pokemon.filter((p) => isGeneration(p) && shown(p)).flatMap((p) => {
  const forms = FORM_TABS[p.dex] ? formsOf(p) : [];
  return forms.length ? forms.filter(listed).sort((a, b) => a.form_order - b.form_order)
    : [p].filter(listed);
});

function boxPosition(p) {
  // A species with forms starts where its first form sits.
  const index = homeList().findIndex((q) => q.key === p.key
    || (isGeneration(p) && FORM_TABS[p.dex] && q.section === FORM_TABS[p.dex]));
  if (index < 0) return "";
  const slotNumber = index % BOX_SIZE;
  return `HOME box ${Math.floor(index / BOX_SIZE) + 1}, row ${Math.floor(slotNumber / 6) + 1}, `
    + `column ${(slotNumber % 6) + 1}`;
}

function renderHome() {
  // Box positions are fixed by the full dex, so filtering dims instead of removing.
  const list = homeList();
  const boxes = [];
  for (let start = 0; start < list.length; start += BOX_SIZE) {
    const members = list.slice(start, start + BOX_SIZE);
    const found = members.filter(matches);
    if ($("search").value.trim() && !found.length) continue;
    const box = el("section", "box");
    const grid = el("div", "box-grid");
    grid.append(...members.map((p) => {
      const node = slot(p, handlers);
      node.classList.toggle("dimmed", !matches(p));
      return node;
    }));
    box.append(el("h2", "", `Box ${start / BOX_SIZE + 1}`), grid);
    boxes.push(box);
  }
  const wrapper = el("div", "boxes");
  wrapper.append(...boxes);
  return boxes.length ? [wrapper] : [];
}

function render() {
  const current = view();
  document.body.dataset.view = current;
  document.querySelectorAll("nav a").forEach((a) =>
    a.classList.toggle("active", a.dataset.view === current));
  $("settings").hidden = current !== "settings";
  const content = current === "settings" ? [] : current === "home" ? renderHome()
    : current === "balls" ? renderBalls(balls, homeList(), pickBall) : renderCollection();
  $("content").replaceChildren(...(content.length || current === "settings" ? content
    : [el("p", "message", pokemon.length ? "No Pokémon match." : "No Pokémon yet. Fetch some on the Settings page.")]));
  renderProgress();
}

// What counts towards a tab being complete: shown, and obtainable as a shiny.
const counted = (id) => pokemon.filter((p) =>
  (id === "all" ? isGeneration(p) : p.section === id) && shown(p) && !p.shiny_locked);
const isDone = (id) => {
  const list = counted(id);
  return list.length > 0 && list.every((p) => p.complete);
};

function renderProgress() {
  const id = view() === "collection" ? section : "all";
  const available = counted(id);
  const done = available.filter((p) => p.complete).length;
  const percent = available.length ? (done / available.length) * 100 : 0;
  $("progress-fill").style.width = `${percent}%`;
  const started = available.filter((p) => p.in_progress).length;
  const placeholders = available.filter((p) => p.placeholder).length;
  $("progress-started").style.width = `${available.length ? (started / available.length) * 100 : 0}%`;
  $("progress-text").textContent = (id === "all" ? "" : `${sectionName(id)}: `)
    + `${done} of ${available.length} shinies complete (${percent.toFixed(1)}%)`
    + (started ? ` · ${started} in progress` : "")
    + (placeholders ? ` · ${placeholders} not in a matching ball` : "");
  for (const chip of $("sections").children) {
    chip.classList.toggle("finished", isDone(chip.dataset.id));
  }
}

// Species with a form tab stay locked until every form is complete.
function markBlocked() {
  for (const p of pokemon) {
    p.blocked = "";
    if (!isGeneration(p) || !FORM_TABS[p.dex]) continue;
    const forms = formsOf(p).filter((q) => !q.shiny_locked);
    const left = forms.filter((q) => !q.complete).length;
    if (left) p.blocked = `Complete all ${sectionName(FORM_TABS[p.dex])} forms first (${left} left)`;
  }
}

function pickBall(id) {
  section = "all";
  $("search").value = "";
  $("status").value = "missing";
  $("ball").value = id;
  renderChips();
  location.hash = "#collection";
  window.scrollTo(0, 0);
}

// Update just one tile in place, so the page doesn't jump or reload pictures.
function refresh(p) {
  const node = $("content").querySelector(`[data-key="${CSS.escape(p.key)}"]`);
  if (node) {
    updateCard(node, p, balls);
    if (view() === "home") {
      node.classList.toggle("dimmed", !matches(p));
    } else if (!matches(p)) {
      const group = node.closest(".group");
      node.remove();
      if (!group.querySelector(".card")) render();
    }
    node.classList.remove("pulse");
    void node.offsetWidth; // restart the animation
    node.classList.add("pulse");
  }
  renderProgress();
}

async function update(p, changes) {
  if (changes.complete && p.blocked) return toast(p.blocked);
  const before = { complete: p.complete, in_progress: p.in_progress, ball_id: p.ball_id,
                   placeholder: p.placeholder };
  const tabs = isGeneration(p) ? ["all", p.section] : [p.section];
  const wasDone = tabs.filter(isDone);
  Object.assign(p, changes);
  markBlocked();
  refresh(p);
  if (selected === p) renderMarks();
  try {
    await saveProgress(p.key, p.complete, p.ball_id, p.in_progress, p.placeholder);
  } catch (error) {
    Object.assign(p, before);
    markBlocked();
    render();
    if (selected === p) renderMarks();
    toast(`Could not save: ${error.message}`);
    return;
  }
  followForms(p);
  const finished = tabs.filter((id) => isDone(id) && !wasDone.includes(id));
  if (finished.length) {
    const id = finished[0];
    celebrate(id === "all" ? "Every generation complete!" : `${sectionName(id)} complete!`);
  }
}

// A form changed: its species may unlock, or lose its mark (the server does the same).
function followForms(p) {
  if (FORM_TABS[p.dex] !== p.section) return;
  for (const q of pokemon.filter((q) => q.dex === p.dex && isGeneration(q))) {
    if (!p.complete && q.complete) {
      q.complete = false;
      q.placeholder = false;
      toast(`${q.name} is no longer marked complete`);
    }
    refresh(q);
  }
}

function openDetails(p) {
  showPopup(p.key);
}

function showEntry(key) {
  const p = pokemon.find((q) => q.key === key);
  if (!p) return;
  selected = p;
  variant = "shiny";
  editing = false;
  $("dex-block").open = false;
  popupChanged(p, boxPosition(p));
  renderDetails();
  $("details").scrollTop = 0;
}

function renderDetails() {
  const p = selected;
  $("details-title").textContent = `#${String(p.dex).padStart(4, "0")} ${p.name}${symbol(p)}`;
  $("details-note").textContent = p.shiny_locked ? "🔒 Shiny not available" : p.note;
  $("details-types").replaceChildren(...typeBadges(p.types));
  const sprite = $("details-sprite");
  setPicture(sprite, p, variant, 320);
  sprite.alt = `${p.name} (${variant})`;
  document.querySelectorAll("[data-variant]").forEach((button) =>
    button.setAttribute("aria-pressed", button.dataset.variant === variant));
  renderSuggested(p);
  const tab = formTab(p);
  $("view-tab").hidden = !tab;
  if (tab) $("view-tab").textContent = `View in ${sectionName(tab)} tab`;
  $("picker").replaceChildren(...[...balls.values()].map((ball) => {
    const button = el("button");
    button.dataset.ball = ball.id;
    button.append(img(ball.image, ball.name), el("small", "", ball.name));
    // Clicking the chosen ball again clears it.
    button.onclick = () => {
      if (!editing) return update(p, { ball_id: p.ball_id === ball.id ? null : ball.id });
      const current = p[`${variant}_balls`];
      suggest(p, current.includes(ball.id)
        ? current.filter((id) => id !== ball.id) : [...current, ball.id]);
    };
    return button;
  }));
  renderMarks();
  renderExtras(p);
}

function renderSuggested(p) {
  const suggested = p[`${variant}_balls`].filter((id) => balls.has(id)).map((id) => balls.get(id));
  $("suggested-label").textContent = suggested.length ? `Balls matching the ${variant} colours` : "";
  $("suggested").replaceChildren(...suggested.map((ball) => {
    const item = el("figure");
    item.append(img(ball.image, ball.name), el("figcaption", "", ball.name));
    return item;
  }));
  $("picker-hint").textContent = suggested.length ? `Gold outline = matches the ${variant} sprite` : "";
}

// Everything in the popup that changes on a click, without touching any picture.
function renderMarks() {
  const p = selected;
  for (const button of $("picker").children) {
    const recommended = p[`${variant}_balls`].includes(button.dataset.ball);
    button.classList.toggle("recommended", recommended);
    button.setAttribute("aria-pressed", editing ? recommended : p.ball_id === button.dataset.ball);
  }
  $("picker-title").textContent = editing ? `Pick balls for the ${variant} sprite` : "Ball I used";
  $("edit-balls").textContent = editing ? "Done" : "Edit suggestions";
  $("reset-balls").hidden = !(editing && p[`${variant}_edited`]);
  $("toggle-complete").textContent = p.complete ? "✓ Complete (click to undo)"
    : p.blocked || "Mark as complete";
  $("toggle-complete").disabled = Boolean(p.blocked) && !p.complete;
  $("toggle-complete").classList.toggle("done", p.complete);
  $("toggle-started").textContent = p.in_progress ? "⏳ In progress (click to undo)" : "Mark in progress";
  $("toggle-started").classList.toggle("started", p.in_progress);
  $("placeholder-row").hidden = !p.complete;
  $("placeholder").checked = p.placeholder;
}

function renderExtras(p) {
  const info = species[p.dex];
  const chain = info?.evolution ?? [];
  $("evolution-block").hidden = chain.length < 2;
  // Chains saved before this version have no methods until fetched again.
  const usable = chain.every((step) => step.methods?.every((m) => "src" in m));
  $("evolution").replaceChildren(...(usable
    ? renderEvolution(chain, p, pokemon, openDetails)
    : [el("p", "muted", "Fetch this Pokémon again to see how it evolves.")]));
  $("dex-block").hidden = !info?.dexes.length;
  $("dexes").replaceChildren(...(info?.dexes ?? []).map((d) => {
    const line = el("li", "dex-line");
    const badges = el("div", "games");
    badges.append(...gameBadges(d.games.split(", ")));
    line.append(badges, el("span", "", `${d.name} #${d.number}`));
    return line;
  }));
}

// Save changed ball suggestions; null goes back to the built-in ones.
async function suggest(p, ids) {
  const kind = variant;
  try {
    await saveSuggestions(p.key, kind, ids);
    if (ids === null) {
      await reload();
      selected = pokemon.find((q) => q.key === p.key);
    } else {
      p[`${kind}_balls`] = ids;
      p[`${kind}_edited`] = true;
      refresh(p);
      renderSuggested(p);
      renderMarks();
      return;
    }
    renderDetails();
  } catch (error) {
    toast(`Could not save: ${error.message}`);
  }
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").hidden = false;
  setTimeout(() => ($("toast").hidden = true), 4000);
}

function renderChips() {
  const generations = [...new Set(pokemon.filter(isGeneration).map((p) => p.section))]
    .sort((a, b) => a - b);
  const others = [...new Set(pokemon.filter((p) => !isGeneration(p)).map((p) => p.section))].sort().reverse();
  $("sections").replaceChildren(...["all", ...generations, ...others].map((id) => {
    const chip = el("button", id === section ? "active" : "", id === "all" ? "All" : sectionName(id));
    chip.dataset.id = id;
    chip.onclick = () => { section = id; renderChips(); render(); };
    return chip;
  }));
}

async function reload() {
  const data = await loadData();
  balls = new Map(data.balls.map((b) => [b.id, b]));
  pokemon = data.pokemon;
  species = data.species;
  setGameIcons(data.game_icons);
  const chosen = $("ball").value;
  $("ball").replaceChildren(new Option("Any ball", ""),
    ...data.balls.map((b) => new Option(b.name, b.id)));
  $("ball").value = chosen;
  markBlocked();
  renderChips();
  render();
}

function setupControls() {
  setupSettings({ reload, rerender: render });
  setupAnimationSwitch(render);
  $("home-link").onclick = () => {
    section = "all";
    $("search").value = "";
    $("status").value = "all";
    $("ball").value = "";
    renderChips();
    if (view() === "collection") render(); // otherwise the address change renders
    window.scrollTo(0, 0);
  };
  $("view-tab").onclick = () => {
    const tab = formTab(selected);
    $("details").querySelector(".close").click();
    if (location.hash === "#home") location.hash = "#collection";
    handlers.viewTab(tab);
  };
  $("edit-balls").onclick = () => { editing = !editing; renderDetails(); };
  $("reset-balls").onclick = () => suggest(selected, null);
  let timer;
  $("search").oninput = () => { clearTimeout(timer); timer = setTimeout(render, 150); };
  $("status").onchange = render;
  $("ball").onchange = render;
  $("hide-locked").onchange = render;
  window.onhashchange = render;
  document.querySelectorAll("[data-variant]").forEach((button) => {
    button.onclick = () => { variant = button.dataset.variant; renderDetails(); };
  });
  $("toggle-complete").onclick = () => handlers.toggle(selected);
  $("toggle-started").onclick = () => handlers.start(selected);
  $("placeholder").onchange = () => update(selected, { placeholder: $("placeholder").checked });
  showPopup = setupHistory(showEntry);
  popupChanged = setupExtras({
    current: () => ({ selected, species }),
    list: (p) => {
      if (view() === "home" && homeList().some((q) => q.key === p.key)) return homeList();
      return isGeneration(p) ? genList() : pokemon.filter((q) => q.section === p.section);
    },
    show: (key, replace) => showPopup(key, replace),
    reload,
  });
  setupZoom(() => ({ selected, variant, pokemon }));
}

async function start() {
  setupControls();
  try {
    await reload();
  } catch (error) {
    $("content").replaceChildren(el("p", "message", `Could not load: ${error.message}`));
  }
}

start();
