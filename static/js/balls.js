// The "Balls" page: which balls the shinies you are still missing call for.
import { el, img } from "./cards.js";

export function renderBalls(balls, list, onPick) {
  const missing = list.filter((p) => !p.complete && !p.shiny_locked);
  const rows = [...balls.values()].map((ball) => {
    const matching = missing.filter((p) => p.shiny_balls.includes(ball.id));
    return {
      ball,
      matching: matching.length,
      only: matching.filter((p) => p.shiny_balls.length === 1).length,
      picked: missing.filter((p) => p.ball_id === ball.id).length,
    };
  }).sort((a, b) => b.only - a.only || b.matching - a.matching);

  const grid = el("div", "ball-grid");
  grid.append(...rows.map(({ ball, matching, only, picked }) => {
    const card = el("button", "ball-card");
    card.dataset.ball = ball.id;
    card.append(img(ball.image, ball.name), el("strong", "", ball.name),
      el("span", "", `${matching} missing match`),
      el("small", "", `${only} match only this ball`),
      el("small", "", picked ? `${picked} you picked it for` : ""));
    card.onclick = () => onPick(ball.id);
    return card;
  }));
  const intro = el("p", "muted ball-intro",
    `${missing.length} shinies still missing. Many match several balls, so the first number `
    + "counts them under each. Click a ball to see them.");
  return [intro, grid];
}
