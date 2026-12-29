import chipUrl from "../assets/processor.png";

type Context = CanvasRenderingContext2D;
type Stop = [number, string];

function colors(gradient: CanvasGradient, stops: Stop[]) {
  for (const [at, color] of stops) gradient.addColorStop(at, color);
  return gradient;
}

const size = 1254; // Coordinates of the original artwork
const thickness = 55;
const radius = 0.3;
const square = new Path2D();
square.roundRect(-1, -1, 2, 2, radius);

// Draw the part of the chip normally hidden behind the lowest glass plate.
function drawBase(ctx: Context, image: HTMLImageElement) {
  ctx.fillStyle = "#fff0df";
  ctx.fillRect(0, 0, size, size);
  ctx.fillStyle = colors(ctx.createLinearGradient(420, 760, 810, 780), [
    [0, "#423330"],
    [0.5, "#39170a"],
    [1, "#3e312e"],
  ]);
  ctx.fill(
    new Path2D("M291 871 L597 709 Q627 694 660 706 L948 837 L650 974 Z"),
  );
  ctx.save();
  ctx.clip(
    new Path2D(
      "M0 760 H360 L445 805 L600 860 Q655 880 715 850 L825 788 H1254 V1254 H0 Z",
    ),
  );
  ctx.drawImage(image, 0, 0, size, size);
  ctx.restore();
}

// Rotate in the horizontal plane before projecting onto the chip's two axes.
// The lower rim shares the projection, offset vertically by the glass depth.
function drawPlate(ctx: Context, level: number, y: number, angle: number) {
  const projection = new DOMMatrix([223, 72, -185, 101, 0, 0]).rotate(angle);
  const { a, b, c, d } = projection;
  const halfWidth =
    (1 - radius) * (Math.abs(a) + Math.abs(c)) + radius * Math.hypot(a, c);
  const rim = (offset: number) => {
    const path = new Path2D();
    path.addPath(square, new DOMMatrix([a, b, c, d, 0, offset]));
    return path;
  };
  const top = rim(0);
  const bottom = rim(thickness);
  const side = new Path2D(bottom);
  // Bridge the two silhouettes at their leftmost and rightmost tangents.
  const tangentY =
    (1 - radius) * (Math.sign(a) * b + Math.sign(c) * d) +
    (radius * (a * b + c * d)) / Math.hypot(a, c);
  side.moveTo(-halfWidth, -tangentY);
  side.lineTo(halfWidth, tangentY);
  side.lineTo(halfWidth, tangentY + thickness);
  side.lineTo(-halfWidth, -tangentY + thickness);
  side.closePath();

  ctx.save();
  ctx.translate(627, y);
  ctx.lineJoin = "round";
  // Clip the polished edge away from the translucent upper surface.
  ctx.save();
  const exterior = new Path2D(top);
  exterior.rect(-500, -300, 1000, 600);
  ctx.clip(exterior, "evenodd");
  ctx.fillStyle = colors(
    ctx.createLinearGradient(-halfWidth, 0, halfWidth, 0),
    [
      [0, "#ffcd7f"],
      [0.018, "#f4750a"],
      [0.045, "#a43602"],
      [0.056, "#ff9d15"],
      [0.063, "#873002"],
      [0.14, "#642000"],
      [0.17, "#ffb234"],
      [0.22, "#ff7b00"],
      [0.33, "#9c3708"],
      [0.44, "#722007"],
      [0.5, "#ff7200"],
      [0.55, "#ffbf00"],
      [0.62, "#a22d02"],
      [0.76, "#802500"],
      [0.86, "#ff9700"],
      [0.9, "#952900"],
      [0.94, "#ffad21"],
      [0.96, "#9e3300"],
      [0.99, "#ef6400"],
      [1, "#ffbd61"],
    ],
  );
  ctx.fill(side);
  ctx.clip(side);
  // Blend the highlight across the edge as the frontmost corner changes.
  const glint = (a * Math.tanh(b / 24) + c * Math.tanh(d / 24)) * (1 - radius);
  ctx.fillStyle = colors(
    ctx.createRadialGradient(glint, 186, 0, glint, 186, 96),
    [
      [0, "#ffffbc"],
      [0.2, "#ffcd19"],
      [0.62, "#ff6400bd"],
      [1, "#ff740000"],
    ],
  );
  ctx.fillRect(-500, 0, 1000, 250);
  if (level === 2) {
    ctx.fillStyle = colors(ctx.createLinearGradient(-260, 0, 260, 0), [
      [0, "#ffefe100"],
      [0.08, "#ffd8a2"],
      [0.2, "#93716ecc"],
      [0.33, "#f7ebe9ee"],
      [0.44, "#eaded577"],
      [0.52, "#ffecd092"],
      [0.64, "#ffe2bb66"],
      [0.81, "#fffcde"],
      [1, "#ffdec311"],
    ]);
    ctx.fillRect(-500, -200, 1000, 450);
  }
  ctx.fillStyle = colors(
    ctx.createLinearGradient(glint - 30, 0, glint + 30, 0),
    [
      [0, "#fffe9000"],
      [0.35, "#ffff9740"],
      [0.5, "#fffcc8c9"],
      [0.75, "#ffdd5440"],
      [1, "#fffe9000"],
    ],
  );
  ctx.fillRect(-500, -200, 1000, 450);
  ctx.lineWidth = 12;
  ctx.strokeStyle = "#ff7100b0";
  ctx.stroke(bottom);
  ctx.lineWidth = 5;
  ctx.strokeStyle = "#ffdf53";
  ctx.stroke(bottom);
  ctx.restore();

  ctx.fillStyle = colors(ctx.createLinearGradient(-160, -145, 0, 160), [
    [0, ["#cf460490", "#ee78134a", "#b779623d"][level]],
    [0.44, ["#ff9247b0", "#ff90206a", "#ffc79044"][level]],
    [1, ["#f74c00e8", "#ee730093", "#ffcdb85c"][level]],
  ]);
  ctx.fill(top);
  ctx.save();
  ctx.clip(top);
  ctx.fillStyle = colors(
    ctx.createRadialGradient(glint, 155, 4, glint, 155, 240),
    [
      [0, ["#fff868", "#ffc400", "#ffffff40"][level]],
      [0.4, ["#ff8c00", "#ff7f0066", "#ffe5bd30"][level]],
      [1, "#fd760000"],
    ],
  );
  ctx.fillRect(-500, -200, 1000, 400);
  ctx.fillStyle = colors(ctx.createLinearGradient(-190, 0, 230, 0), [
    [0, "#ffffff00"],
    [0.28, "#ffffff24"],
    [0.43, "#ffa53818"],
    [0.44, "#a53b0c16"],
    [0.65, "#bc481914"],
    [1, "#ffffff00"],
  ]);
  ctx.fillRect(-500, -200, 1000, 400);
  ctx.lineWidth = 38;
  ctx.strokeStyle = "#7c23021c";
  ctx.stroke(top);
  ctx.restore();
  ctx.strokeStyle = "#b34006";
  ctx.lineWidth = 13;
  ctx.stroke(top);
  ctx.strokeStyle = colors(
    ctx.createLinearGradient(-halfWidth, 0, halfWidth, 0),
    [
      [0, "#fffac8"],
      [0.08, "#ec5900"],
      [0.2, "#ffc288"],
      [0.35, "#ff6800"],
      [0.47, "#ffffc4"],
      [0.57, "#ff8c16"],
      [0.76, "#983208"],
      [0.91, "#ffad60"],
      [1, "#fff7cf"],
    ],
  );
  ctx.lineWidth = 11;
  ctx.stroke(top);
  ctx.strokeStyle = "#fff9db";
  ctx.lineWidth = 3;
  ctx.stroke(rim(-2));
  ctx.strokeStyle = "#fffae599";
  ctx.lineWidth = 2;
  ctx.stroke(rim(6));
  ctx.restore();
}

function ease(t: number) {
  const x = Math.min(1, Math.max(0, t));
  return x * x * (3 - 2 * x);
}

export function playEntrance(canvas: HTMLCanvasElement) {
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const ctx = canvas.getContext("2d");
  if (!ctx || motion.matches) return;

  const image = new Image();
  let frame = 0;
  let start: number | undefined;
  function stop() {
    cancelAnimationFrame(frame);
    image.onload = image.onerror = null;
    motion.removeEventListener("change", stop);
    canvas.hidden = true;
    canvas.width = canvas.height = 0;
  }

  const paint = (now: number) => {
    start ??= now;
    const elapsed = now - start;
    drawBase(ctx, image);
    for (let level = 0; level < 3; level++) {
      // Leave room for the next plate before it begins to turn.
      const time = elapsed - 240 - (2 - level) * 135;
      const stacked = 792 - 66 * level;
      const y =
        stacked + ([647, 449, 247][level] - stacked) * ease(time / 1520);
      const turn = (level === 1 ? -90 : 90) * ease((time - 30) / 1480);
      drawPlate(ctx, level, y, turn);
    }
    canvas.style.opacity = String(1 - ease((elapsed - 1960) / 370));
    if (elapsed < 2330) frame = requestAnimationFrame(paint);
    else stop();
  };

  canvas.hidden = false;
  canvas.style.opacity = "1";
  const pixels = Math.min(
    size,
    Math.ceil(canvas.clientWidth * Math.max(1.5, devicePixelRatio)),
  );
  canvas.width = canvas.height = pixels;
  ctx.scale(pixels / size, pixels / size);
  ctx.fillStyle = "#fff0df";
  ctx.fillRect(0, 0, size, size);
  motion.addEventListener("change", stop);
  image.onload = () => {
    frame = requestAnimationFrame(paint);
  };
  image.onerror = stop;
  image.src = chipUrl;
  return stop;
}
