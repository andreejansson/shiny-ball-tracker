// The "Animated sprites" switch. Still pictures show first; the animation replaces
// them only while they are on screen, so a long grid stays light.
import { img } from "./cards.js";

const KEY = "animated-sprites";
export const animationOn = () => localStorage.getItem(KEY) === "on";

const loading = new WeakMap();

function stop(node) {
  const loader = loading.get(node);
  if (loader) { loader.onload = null; loader.src = ""; loading.delete(node); }
  if (node.getAttribute("src") !== node.dataset.still) node.src = node.dataset.still;
}

// Read ahead: put the animations just past the screen into the browser's cache.
const AHEAD = 60; // pictures, about five rows of cards
const LANES = 3; // leaves connections free for what is on screen
const fetched = new Set();
let queue = [];
let busy = 0;

function pump() {
  while (busy < LANES && queue.length) {
    const url = queue.shift();
    if (fetched.has(url)) continue;
    fetched.add(url);
    busy += 1;
    fetch(url, { priority: "low" })
      .then((response) => (response.ok ? response.blob() : Promise.reject()))
      .catch(() => fetched.delete(url))
      .finally(() => { busy -= 1; pump(); });
  }
}

function readAhead(from) {
  const all = [...document.querySelectorAll('img[data-moving^="/anim/"]')];
  const index = all.indexOf(from);
  if (index < 0) return;
  // Replaces the old queue, so after a long scroll the new place comes first.
  queue = all.slice(index + 1, index + 1 + AHEAD).map((node) => node.dataset.moving);
  pump();
}

const observer = new IntersectionObserver((entries) => {
  const last = entries.filter((entry) => entry.isIntersecting).at(-1);
  if (last) readAhead(last.target);
  for (const { target, isIntersecting } of entries) {
    stop(target);
    if (!isIntersecting) continue;
    const loader = new Image();
    loader.onload = () => { target.src = loader.src; };
    loader.src = target.dataset.moving;
    loading.set(target, loader);
  }
}, { rootMargin: "100px" });

// Show one variant of a Pokémon in an <img>. size: 160, 320 or "full".
export function setPicture(node, p, variant, size) {
  observer.unobserve(node);
  const still = p[`${variant}_${size === 160 ? "thumb" : "sprite"}`];
  const file = p[`${variant}_anim`];
  node.dataset.still = still;
  node.dataset.moving = "";
  stop(node);
  node.src = still;
  if (!animationOn() || !file) return node;
  node.dataset.moving = size === "full" ? `/remote/${file}` : `/anim/${size}/${file}`;
  observer.observe(node);
  return node;
}

export const picture = (p, variant, size, alt) => setPicture(img("", alt), p, variant, size);

export function setupAnimationSwitch(rerender) {
  const box = document.getElementById("animate");
  box.checked = animationOn();
  box.onchange = () => {
    localStorage.setItem(KEY, box.checked ? "on" : "off");
    rerender();
  };
}
