// A pile of skills. They fall, then most are struck out in red: off, and still where they were. A press changes one, and they can be thrown.
// The names are of public skills on skills.sh. What is struck out is chance and says nothing about them.
const NAMES = `frontend-design code-review commit skill-creator pdf release-notes changelog playwright api-docs seo-audit docx pptx xlsx mcp-builder web-design-guidelines
brainstorming copywriting image-edit video-edit remotion-render prisma-cli shadcn turborepo tdd triage handoff research prototype agent-browser find-skills motion
systematic-debugging writing-skills executing-plans security-audit sql-helper flaky-tests bug-report commit-message onboarding wizard web-search notion-api obsidian-vault
canvas-design theme-factory webapp-testing slack-gif-creator internal-comms brand-guidelines algorithmic-art ui-design effect-ts grilling domain-modeling to-tickets
implement diagnosing-bugs color-palette email-draft csv-cleaner slides teach analytics product-marketing ad-creative churn-prevention cold-email explore-code loop-me
azure-deploy azure-storage firebase-basics convex firecrawl lark-doc lark-wiki ios-design write-swift animate mobile-native figma`.split(/\s+/);
const SCALE = 36;
const STEP = 1 / 90;
const HIGH = 31;

function random(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 2 ** 32;
  };
}

const load = () =>
  new Promise((done, failed) => {
    const script = document.createElement("script");
    script.src = "/js/planck.min.js";
    script.onload = () => done(window.planck);
    script.onerror = failed;
    document.head.append(script);
  });

export async function pile(canvas, copy, still) {
  const [{ World, Box, Polygon, Vec2, MouseJoint }] = await Promise.all([load(), document.fonts.load("500 14px Mono")]);
  const pen = canvas.getContext("2d");
  const at = (x, y) => new Vec2(x / SCALE, y / SCALE);
  let world, ground, chips, width, height, ratio, clock, struck, held, joint, frame = 0, last = 0, left = 0, inView = true;

  function start() {
    cancelAnimationFrame(frame);
    frame = 0;
    const roll = random(11);
    [width, height] = [canvas.clientWidth, canvas.clientHeight];
    ratio = Math.min(devicePixelRatio, 2);
    [canvas.width, canvas.height] = [width * ratio, height * ratio];
    world = new World(at(0, 1900));
    ground = world.createBody();
    const wall = (x, y, w, h) => ground.createFixture(new Box(w / 2 / SCALE, h / 2 / SCALE, at(x + w / 2, y + h / 2), 0), { friction: 0.6 });
    wall(-200, height, width + 400, 60);
    wall(-60, -4000, 60, 4000 + height);
    wall(width, -4000, 60, 4000 + height);
    // The words have a roof, so that nothing lies on them.
    const box = copy.getBoundingClientRect();
    const own = canvas.getBoundingClientRect();
    const [l, r, t, b] = [box.left - own.left, box.right - own.left, box.top - own.top, box.bottom - own.top + 10];
    const roof = Math.min(150, (r - l) / 4);
    if (width > 760) ground.createFixture(new Polygon([at(l, t + 20), at((l + r) / 2, t - roof), at(r, t + 20), at(r, b), at(l, b)]), { friction: 0 });
    pen.font = "500 13px Mono, ui-monospace, monospace";
    const count = Math.round(Math.min(NAMES.length, width > 760 ? width / 15 : width / 13));
    chips = NAMES.slice(0, count).map((name, i) => {
      const w = Math.ceil(pen.measureText(name).width) + 26;
      // On a phone the words fill the width, so the skills start below them.
      const side = roll() < 0.5;
      const room = width > 760 ? l - 20 : width;
      const x = width > 760 ? (side ? w / 2 + roll() * Math.max(10, room - w) : width - w / 2 - roll() * Math.max(10, room - w)) : w / 2 + roll() * (width - w);
      const body = world.createDynamicBody({ position: at(x, width > 760 ? -40 - i * 26 : b + 30 + (i % 4) * 34), angle: (roll() - 0.5) * 1.6, angularDamping: 0.7, linearDamping: 0.12, active: false });
      const half = w / 2 - 4;
      const up = HIGH / 2;
      const shape = new Polygon([at(-half, -up), at(half, -up), at(half + 4, 0), at(half, up), at(-half, up), at(-half - 4, 0)]);
      const fixture = body.createFixture(shape, { density: 1, friction: 0.4, restitution: 0.2 });
      const luck = roll();
      return { name, w, body, fixture, due: width > 760 ? i * 0.012 : i * 0.045, want: "auto", to: luck < 0.5 ? "off" : luck < 0.68 ? "ask" : "auto", since: 0, edge: Array.from({ length: 24 }, () => roll()), flipped: false };
    });
    [clock, struck, left] = [0, false, 0];
    if (still) {
      while (clock < 7) step();
      strike();
      for (const chip of chips) chip.since = -9;
      draw();
    } else wake();
  }

  function strike() {
    struck = true;
    for (const chip of chips) {
      const { x, y } = chip.body.getPosition();
      chip.since = clock + Math.hypot(x * SCALE - width / 2, y * SCALE - height * 0.45) / 900;
      chip.want = chip.to;
    }
  }

  function step() {
    clock += STEP;
    for (const chip of chips) if (clock >= chip.due && !chip.body.isActive()) chip.body.setActive(true);
    world.step(STEP, 4, 3);
    for (const { body } of chips) if (body.isActive() && Math.abs(body.getAngularVelocity()) < 0.3) body.flipped = Math.cos(body.getAngle()) < 0;
    if (!struck && clock > 3.3) strike();
  }

  /** The red bar over a name, with a ragged edge, as wide as `much` of it. */
  function bar({ w, edge }, much) {
    const [from, to, up] = [-w / 2 + 6, -w / 2 + 6 + (w - 12) * much, 9.5];
    pen.beginPath();
    pen.moveTo(from, -up);
    for (let i = 0; i < 8; i++) pen.lineTo(from + ((to - from) * (i + 1)) / 8, -up + edge[i] * 3 - 1);
    pen.lineTo(to + edge[8] * 3, 0);
    for (let i = 8; i > 0; i--) pen.lineTo(from + ((to - from) * i) / 8, up - edge[i + 8] * 3 + 1);
    pen.lineTo(from - edge[20] * 3, up - 3);
    pen.fill();
  }

  function draw() {
    pen.setTransform(ratio, 0, 0, ratio, 0, 0);
    pen.clearRect(0, 0, width, height);
    pen.font = "500 13px Mono, ui-monospace, monospace";
    pen.textAlign = "center";
    pen.textBaseline = "middle";
    for (const chip of chips) {
      const { body, w, name, want } = chip;
      if (!body.isActive()) continue;
      const { x, y } = body.getPosition();
      const angle = body.getAngle() + (body.flipped ? Math.PI : 0);
      const turn = [Math.cos(angle) * ratio, Math.sin(angle) * ratio];
      pen.setTransform(turn[0], turn[1], -turn[1], turn[0], x * SCALE * ratio, y * SCALE * ratio);
      const age = Math.max(0, Math.min(1, (clock - chip.since) / 0.16));
      const off = want === "off" ? age : 0;
      const ask = want === "ask" && age > 0;
      pen.beginPath();
      pen.roundRect(-w / 2, -HIGH / 2, w, HIGH, 4);
      pen.fillStyle = off ? "#1d0a0f" : "#171515";
      pen.fill();
      pen.strokeStyle = off ? "#5d1424" : ask ? "#8b8280" : "#3a3534";
      pen.setLineDash(ask ? [4, 3] : []);
      pen.stroke();
      if (off) {
        pen.fillStyle = "#dc1f3b";
        bar(chip, off);
      }
      pen.fillStyle = off > 0.5 ? "#1d0509" : ask ? "#cfc9c6" : "#f4f1ef";
      pen.fillText(name, 0, 1);
    }
  }

  function wake() {
    if (frame || !inView) return;
    last = performance.now();
    frame = requestAnimationFrame(tick);
  }
  function tick(now) {
    left += Math.min(0.05, (now - last) / 1000);
    last = now;
    for (; left >= STEP; left -= STEP) step();
    draw();
    const calm = struck && !joint && chips.every(({ body, since }) => !body.isAwake() && clock - since > 0.3);
    frame = calm ? 0 : requestAnimationFrame(tick);
  }

  const under = ({ clientX, clientY }) => {
    const box = canvas.getBoundingClientRect();
    return at(clientX - box.left, clientY - box.top);
  };
  const find = (point) => chips.find(({ body, fixture }) => body.isActive() && fixture.testPoint(point));
  canvas.onpointerdown = (event) => {
    const point = under(event);
    const chip = find(point);
    if (!chip) return;
    held = { chip, x: event.clientX, y: event.clientY };
    if (still || event.pointerType === "touch") return;
    canvas.setPointerCapture(event.pointerId);
    chip.body.setAwake(true);
    joint = world.createJoint(new MouseJoint({ maxForce: 900 * chip.body.getMass(), frequencyHz: 9, dampingRatio: 0.8, collideConnected: true }, ground, chip.body, point));
    wake();
  };
  canvas.onpointermove = (event) => {
    const point = under(event);
    if (joint) joint.setTarget(point);
    canvas.style.cursor = joint ? "grabbing" : find(point) ? "pointer" : "";
  };
  const drop = (event) => {
    if (joint) world.destroyJoint(joint);
    joint = null;
    // A press, not a throw.
    if (held && event.type === "pointerup" && Math.hypot(event.clientX - held.x, event.clientY - held.y) < 5) {
      const { chip } = held;
      [chip.want, chip.since] = [{ auto: "ask", ask: "off", off: "auto" }[chip.want], clock];
      chip.to = chip.want;
      if (still) {
        chip.since = -9;
        draw();
      } else wake();
    }
    held = null;
  };
  canvas.onpointerup = canvas.onpointercancel = drop;

  new IntersectionObserver((entries) => {
    inView = entries.at(-1).isIntersecting;
    if (inView && !still) wake();
    else {
      cancelAnimationFrame(frame);
      frame = 0;
    }
  }).observe(canvas);
  let seen = 0;
  new ResizeObserver(() => {
    if (canvas.clientWidth === seen) return;
    seen = canvas.clientWidth;
    start();
  }).observe(canvas);
}
