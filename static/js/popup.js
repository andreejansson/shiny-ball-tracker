// Back-button support for the popup, and the enlarged picture with ♂/♀ compare.
import { el, symbol } from "./cards.js";
import { picture } from "./anim.js";

const $ = (id) => document.getElementById(id);

// Each Pokémon opened in the popup is one browser history entry, so the
// mouse's back button steps back through them instead of leaving the page.
export function setupHistory(show) {
  const details = $("details");
  const depth = () => history.state?.depth ?? 0;
  const display = () => {
    $("back").hidden = depth() < 2;
    show(history.state.popup);
    if (!details.open) details.showModal();
  };
  window.addEventListener("popstate", () => {
    $("zoom").close();
    if (history.state?.popup) display();
    else details.close();
  });
  // × , Escape and clicks outside all drop the popup's history; popstate then closes it.
  const leave = () => (depth() ? history.go(-depth()) : details.close());
  details.querySelector(".close").onclick = leave;
  details.onclick = (event) => { if (event.target === details) leave(); };
  details.addEventListener("cancel", (event) => { event.preventDefault(); leave(); });
  // Fallback in case the browser closes the dialog on its own.
  details.addEventListener("close", () => {
    if (!details.open && depth()) history.go(-depth());
  });
  $("back").onclick = () => history.back();
  if (depth()) history.go(-depth()); // the page was reloaded with a popup open
  return (key, replace = false) => {
    if (replace) history.replaceState({ popup: key, depth: depth() }, "");
    else history.pushState({ popup: key, depth: depth() + 1 }, "");
    display();
  };
}

function partner(p, pokemon) {
  const swap = { male: "female", female: "male", Male: "Female", Female: "Male" };
  if (p.gender) return pokemon.find((q) => q.key === p.key.replace(/\|(male|female)$/, `|${swap[p.gender]}`));
  const label = p.name.match(/\((Male|Female)\)$/)?.[1];
  return label && pokemon.find((q) => q.dex === p.dex && q.name.endsWith(`(${swap[label]})`));
}

export function setupZoom(current) {
  const zoom = $("zoom");
  let variant = "shiny";
  let comparing = false;
  let p;
  let other;

  function draw() {
    const female = (q) => q.gender === "female" || q.name.endsWith("(Female)");
    const shown = comparing && other ? [p, other].sort((a, b) => female(a) - female(b)) : [p];
    $("zoom-title").textContent = p.name + (comparing ? "" : symbol(p));
    $("compare").hidden = !other;
    $("compare").textContent = comparing ? "Show one" : "Compare ♂ / ♀";
    zoom.classList.toggle("wide", shown.length > 1);
    document.querySelectorAll("[data-zoom]").forEach((b) =>
      b.setAttribute("aria-pressed", b.dataset.zoom === variant));
    $("zoom-pictures").replaceChildren(...shown.map((q) => {
      const figure = el("figure");
      figure.append(picture(q, variant, "full", `${q.name} ${variant}`));
      if (shown.length > 1) figure.append(el("figcaption", "", female(q) ? "Female ♀" : "Male ♂"));
      return figure;
    }));
  }

  document.querySelectorAll("[data-zoom]").forEach((b) => {
    b.onclick = () => { variant = b.dataset.zoom; draw(); };
  });
  $("compare").onclick = () => { comparing = !comparing; draw(); };
  zoom.querySelector(".close").onclick = () => zoom.close();
  zoom.onclick = (event) => { if (event.target === zoom) zoom.close(); };
  $("enlarge").onclick = () => {
    const state = current();
    ({ selected: p, variant } = state);
    other = partner(p, state.pokemon);
    comparing = false;
    draw();
    zoom.showModal();
  };
}
