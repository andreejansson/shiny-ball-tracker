// Confetti and a banner when a tab is completed. A popover sits above open dialogs.
const COLOURS = ["#8b6cff", "#2cc985", "#ffcf5c", "#2f9dff", "#ff6b81", "#ffffff"];
let layer;

export function celebrate(message) {
  layer?.remove();
  const mine = document.createElement("div");
  layer = mine;
  mine.className = "party";
  mine.popover = "manual";
  const canvas = document.createElement("canvas");
  const banner = document.createElement("p");
  banner.setAttribute("role", "status");
  banner.textContent = `🎉 ${message} 🎉`;
  mine.append(canvas, banner);
  document.body.append(mine);
  mine.showPopover();
  setTimeout(() => mine.remove(), 4500);
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const width = (canvas.width = innerWidth);
  const height = (canvas.height = innerHeight);
  const context = canvas.getContext("2d");
  // Two cannons in the bottom corners.
  const pieces = Array.from({ length: 260 }, (_, i) => {
    const side = i % 2 ? 1 : -1;
    return {
      x: side > 0 ? 0 : width, y: height,
      dx: side * (2 + Math.random() * width * 0.012), dy: -(8 + Math.random() * height * 0.022),
      size: 6 + Math.random() * 8, spin: Math.random() * 6, colour: COLOURS[i % COLOURS.length],
    };
  });
  let before = performance.now();
  const draw = (now) => {
    if (!mine.isConnected) return;
    const step = Math.min((now - before) / 16.7, 3); // same speed on any screen
    before = now;
    context.clearRect(0, 0, width, height);
    for (const p of pieces) {
      p.dy += 0.35 * step;
      p.dx *= 0.99 ** step;
      p.dy *= 0.99 ** step;
      p.x += p.dx * step;
      p.y += p.dy * step;
      p.spin += 0.15 * step;
      context.save();
      context.translate(p.x, p.y);
      context.rotate(p.spin);
      context.fillStyle = p.colour;
      context.fillRect(-p.size / 2, -p.size / 4, p.size, (p.size / 2) * Math.abs(Math.cos(p.spin)) + 1);
      context.restore();
    }
    requestAnimationFrame(draw);
  };
  requestAnimationFrame(draw);
}
