// The evolution tree in the popup: one branch per way of evolving, regional forms included.
import { el, img } from "./cards.js";
import { picture } from "./anim.js";

// Which of our entries stands for a PokeAPI form. Forms we don't list separately
// (and "no particular form") fall back to the species' first entry.
function entryFor(pokemon, dex, form, gender) {
  const all = pokemon.filter((q) => q.dex === dex && /^\d+$/.test(q.section));
  let found = form ? all.filter((q) => q.slug === form) : [];
  if (!found.length) found = all.filter((q) => q.name === all[0].name);
  return found.find((q) => q.gender === gender) ?? found[0];
}

export function buildForest(chain, p, pokemon) {
  const nodes = new Map();
  const node = (step, form) => {
    const entry = entryFor(pokemon, step.dex, form, p.gender);
    const id = `${step.dex}|${entry?.name ?? step.name}`;
    if (!nodes.has(id)) {
      nodes.set(id, { id, dex: step.dex, name: entry?.name ?? step.name, entry,
        children: new Map(), root: true });
    }
    return nodes.get(id);
  };
  const parents = []; // the latest step seen at each stage
  for (const step of chain) {
    parents[step.stage] = step;
    for (const method of step.methods) {
      const from = node(parents[step.stage - 1], method.src);
      const to = node(step, method.dst);
      to.root = false;
      if (!from.children.has(to.id)) from.children.set(to.id, { to, methods: [] });
      from.children.get(to.id).methods.push(method);
    }
  }
  const viewed = `${p.dex}|${p.name}`;
  const contains = (n) => n.id === viewed || [...n.children.values()].some((c) => contains(c.to));
  const roots = [...nodes.values()].filter((n) => n.root);
  // The family you are looking at comes first.
  roots.sort((a, b) => contains(b) - contains(a));
  return { roots, viewed: nodes.has(viewed) ? viewed : null };
}

const describe = (m) => (m.area ? `${m.text} (in ${m.area})` : m.text);
const unique = (methods, key) => [...new Map(methods.map((m) => [key(m), m])).values()];

function methodLine(method, withGame) {
  const line = el("span", "method");
  if (method.icon) line.append(img(method.icon, ""));
  line.append(el("small", "", withGame ? `${method.game}: ${describe(method)}` : describe(method)));
  return line;
}

function methodLines(methods) {
  let current = methods.filter((m) => m.current);
  if (!current.length) {
    const newest = Math.max(...methods.map((m) => m.order));
    current = methods.filter((m) => m.order === newest);
  }
  current = unique(current, describe);
  const lines = current.map((m) => methodLine(m, false));
  const older = unique(methods.filter((m) => !current.some((c) => describe(c) === describe(m))),
    (m) => m.game + describe(m));
  if (older.length) {
    const more = el("details", "older");
    more.append(el("summary", "button", "Other games"), ...older.map((m) => methodLine(m, true)));
    lines.push(more);
  }
  return lines;
}

export function renderEvolution(chain, p, pokemon, onJump) {
  const { roots, viewed } = buildForest(chain, p, pokemon);
  const draw = (node, methods) => {
    const current = viewed ? node.id === viewed : node.dex === p.dex;
    const box = el("div", current ? "step current" : "step");
    const name = el(node.entry ? "button" : "div", "step-name");
    if (node.entry) {
      name.append(picture(node.entry, "shiny", 160, node.name));
      if (!current) name.onclick = () => onJump(node.entry);
    }
    name.append(el("strong", "", node.name));
    box.append(name, ...(methods ? methodLines(methods) : []));
    const tree = el("div", "tree");
    tree.append(box);
    if (node.children.size) {
      const branches = el("div", "branches");
      branches.append(...[...node.children.values()].map((c) => draw(c.to, c.methods)));
      tree.append(branches);
    }
    return tree;
  };
  return roots.map((root) => draw(root));
}
