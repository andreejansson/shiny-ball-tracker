// Game names (as PokeAPI spells them, tidied) to the HOME icons in static/games/.
import { el } from "./cards.js";

const PAIRS = {
  "Sword Shield": ["Sword", "Shield"], "The Isle Of Armor": ["Sword", "Shield"],
  "The Crown Tundra": ["Sword", "Shield"], "Scarlet Violet": ["Scarlet", "Violet"],
  "The Teal Mask": ["Scarlet", "Violet"], "The Indigo Disk": ["Scarlet", "Violet"],
  "Brilliant Diamond Shining Pearl": ["Brilliant Diamond", "Shining Pearl"],
  "Sun Moon": ["Sun", "Moon"], "Ultra Sun Ultra Moon": ["Ultra Sun", "Ultra Moon"],
  "X Y": ["X", "Y"], "Omega Ruby Alpha Sapphire": ["Omega Ruby", "Alpha Sapphire"],
  "Lets Go Pikachu Lets Go Eevee": ["Let's Go Pikachu", "Let's Go Eevee"],
  "Firered Leafgreen": ["FireRed", "LeafGreen"], "Mega Dimension": ["Legends Z-A"],
};
const SINGLE = {
  "Firered": "FireRed", "Leafgreen": "LeafGreen", "Legends Za": "Legends Z-A",
  "Lets Go Pikachu": "Let's Go Pikachu", "Lets Go Eevee": "Let's Go Eevee",
};
const SPLIT = {
  "Red Blue": ["Red", "Blue"], "Gold Silver": ["Gold", "Silver"], "Ruby Sapphire": ["Ruby", "Sapphire"],
  "Diamond Pearl": ["Diamond", "Pearl"], "Heartgold Soulsilver": ["HeartGold", "SoulSilver"],
  "Black White": ["Black", "White"], "Black 2 White 2": ["Black 2", "White 2"],
};
Object.assign(PAIRS, SPLIT);
Object.assign(SINGLE, { "Heartgold": "HeartGold", "Soulsilver": "SoulSilver" });

// The Japanese releases count as the same games.
Object.assign(PAIRS, { "Red Green Japan": ["Red", "Green"] });
Object.assign(SINGLE, { "Red Japan": "Red", "Green Japan": "Green", "Blue Japan": "Blue", "Xd": "XD" });

// Square tiles for games without an icon file: [short code, colour, dark text].
const TILES = {
  Red: ["R", "#c8322b"], Green: ["Gr", "#2f9e44"], Blue: ["B", "#2b58c0"], Yellow: ["Y", "#f2cc2f", true],
  Gold: ["G", "#c99a2e", true], Silver: ["S", "#b9bfc9", true], Crystal: ["C", "#7fd3e0", true],
  Ruby: ["Ru", "#a3123a"], Sapphire: ["Sa", "#14509c"], Emerald: ["Em", "#14804a"],
  Colosseum: ["Co", "#8a5a2b"], XD: ["XD", "#4b2e83"],
};

function badge(game) {
  if (!TILES[game]) return el("span", "game-text", game);
  const [code, colour, darkText] = TILES[game];
  const tile = el("span", "game-tile", code);
  tile.title = game;
  tile.setAttribute("role", "img");
  tile.setAttribute("aria-label", game);
  tile.style.background = colour;
  if (darkText) tile.style.color = "#1a1a1a";
  return tile;
}

// "HOME_Sword_icon.png", "Emerald.png" and "Pokemon HeartGold DS icon.png" all work.
const nameKey = (text) => decodeURIComponent(text).toLowerCase().replace(/\.\w+$/, "")
  .replace(/pok[eé]mon|home|icon|3ds|ds|[^a-z0-9]/g, "");
let icons = new Map();
export const setGameIcons = (files) => { icons = new Map(files.map((f) => [nameKey(f), f])); };

// DLC versions such as "The Teal Mask Scarlet" count as the base game.
const base = (name) => name.replace(/^The (Isle Of Armor|Crown Tundra|Teal Mask|Indigo Disk) /, "");

export function gameBadges(names) {
  const games = names.flatMap((name) => PAIRS[base(name)] ?? [SINGLE[base(name)] ?? base(name)]);
  // An empty name would otherwise pick up the HOME app's own icon.
  return [...new Set(games)].filter(Boolean).map((game) => {
    const file = icons.get(nameKey(game));
    if (!file) return badge(game);
    const icon = el("img", "game-icon");
    icon.src = `/static/games/${encodeURIComponent(file)}`;
    icon.alt = icon.title = game;
    icon.onerror = () => icon.replaceWith(badge(game));
    return icon;
  });
}
