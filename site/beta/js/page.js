import { dither, dots, watch } from "./dither.js";

const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const $ = (at, from = document) => from.querySelector(at);

document.querySelectorAll("[data-dither]").forEach((canvas) => dither(canvas, still));
import("./pile.js").then(({ pile }) => pile($(".pile"), $(".copy"), still)).catch(() => {});

// Tabs: a press, or the arrow keys.
const tabs = [...document.querySelectorAll("[role=tab]")];
function show(tab) {
  for (const each of tabs) {
    const on = each === tab;
    each.setAttribute("aria-selected", on);
    each.tabIndex = on ? 0 : -1;
    const panel = document.getElementById(each.getAttribute("aria-controls"));
    panel.hidden = !on;
    // On a phone a picture is wider than its frame: begin where the screen's own part is.
    if (on) panel.scrollLeft = (panel.scrollWidth - panel.clientWidth) * (panel.dataset.from ?? 0);
  }
}
addEventListener("load", () => show(tabs.find((tab) => tab.tabIndex === 0)));
tabs.forEach((tab, at) => {
  tab.onclick = () => show(tab);
  tab.onkeydown = (event) => {
    const by = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!by) return;
    event.preventDefault();
    const next = tabs[(at + by + tabs.length) % tabs.length];
    show(next);
    next.focus();
  };
});

// The switches, as the app has them. The command is the one that does the same in a terminal.
const AGENTS = [["claude", "Claude Code"], ["codex", "Codex"], ["opencode", "OpenCode"]];
const NEXT = { auto: "ask", ask: "off", off: "auto" };
const skills = { "code-review": ["auto", "ask", "auto"], pdf: ["auto", "auto", "auto"], slides: ["off", "off", "off"], "commit-message": ["auto", "auto", "auto"], "sql-helper": ["ask", "ask", "ask"] };
// What was last chosen for all agents. Claude Code has no Auto of its own: it has it only when all do.
const forAll = { "code-review": "auto", pdf: "auto", slides: "off", "commit-message": "auto", "sql-helper": "ask" };
const past = [];
const grid = $(".grid");
const said = $("#said");
const undo = $("#undo");
const why = $("#why");
const drawn = {};
const button = (press) => {
  const made = document.createElement("button");
  made.type = "button";
  made.append(document.createElement("span"));
  made.onclick = press;
  return made;
};
function change(skill, to, words) {
  past.push([skill, skills[skill], forAll[skill]]);
  skills[skill] = to;
  said.textContent = `skill-studio ${words}`;
  why.textContent = "";
  draw();
}
function draw() {
  for (const [skill, wants] of Object.entries(skills)) {
    const [name, ...cells] = drawn[skill];
    const all = wants.every((want) => want === wants[0]) ? wants[0] : "mixed";
    name.className = `name ${all}`;
    name.firstChild.textContent = skill;
    name.setAttribute("aria-label", `${skill}, all agents: ${all}. Change`);
    cells.forEach((cell, at) => {
      cell.className = wants[at];
      cell.firstChild.textContent = wants[at];
      cell.setAttribute("aria-label", `${skill}, ${AGENTS[at][1]}: ${wants[at]}. Change`);
    });
  }
  undo.disabled = !past.length;
}
for (const skill of Object.keys(skills)) {
  const row = document.createElement("div");
  row.className = "row";
  drawn[skill] = [
    button(() => {
      const wants = skills[skill];
      const to = wants.every((want) => want === wants[0]) ? NEXT[wants[0]] : "auto";
      change(skill, [to, to, to], `set ${skill} ${to}`);
      forAll[skill] = to;
    }),
    ...AGENTS.map(([id], at) =>
      button(() => {
        let to = NEXT[skills[skill][at]];
        const cannot = id === "claude" && to === "auto" && forAll[skill] !== "auto";
        if (cannot) to = "ask";
        change(skill, skills[skill].with(at, to), `set ${skill} ${to} --agent ${id}`);
        if (cannot) why.textContent = "Claude Code skipped Auto: it has that only when all agents do.";
      }),
    ),
  ];
  row.append(...drawn[skill]);
  grid.append(row);
}
undo.onclick = () => {
  const [skill, wants, all] = past.pop();
  [skills[skill], forAll[skill]] = [wants, all];
  said.textContent = "skill-studio undo";
  why.textContent = "";
  draw();
};
draw();

const copy = $("#copy");
copy.onclick = async () => {
  try {
    await navigator.clipboard.writeText($("#curl").textContent);
    copy.textContent = "copied";
  } catch {
    getSelection().selectAllChildren($("#curl"));
    copy.textContent = "⌘C";
  }
  setTimeout(() => (copy.textContent = "copy"), 1800);
};

/** Calls `then` once, when `element` comes into view. */
function seen(element, then) {
  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return;
    observer.disconnect();
    then();
  }, { threshold: 0.35 });
  observer.observe(element);
}

const bars = $(".bars");
bars.style.setProperty("--dots", `url(${dots()}) left / auto 100% repeat-x`);
if (!still) {
  bars.classList.add("wait");
  seen(bars, () => bars.classList.remove("wait"));
}

// One dot for each stop. They light up in the order of a fixed shuffle.
const STOPS = 6509;
const stops = $(".stops");
const count = $("#count");
let lit = still ? STOPS : 0;
function plot() {
  const pitch = 5;
  const columns = Math.floor(stops.clientWidth / pitch);
  const rows = Math.ceil(STOPS / columns);
  const ratio = Math.min(devicePixelRatio, 2);
  stops.width = columns * pitch * ratio;
  stops.height = rows * pitch * ratio;
  stops.style.aspectRatio = `${columns} / ${rows}`;
  const pen = stops.getContext("2d");
  pen.scale(ratio, ratio);
  for (let at = 0; at < STOPS; at++) {
    const noise = (Math.imul(at + 1, 2654435761) >>> 0) / 2 ** 32;
    const on = at < lit;
    pen.fillStyle = on ? (noise > 0.82 ? "#ff5468" : noise > 0.3 ? "#dc1f3b" : "#8f1429") : "#2a2525";
    pen.fillRect((at % columns) * pitch, Math.floor(at / columns) * pitch, 3, 3);
  }
}
new ResizeObserver(plot).observe(stops.parentElement);
if (!still) {
  count.textContent = "0";
  seen(stops, () => {
    const from = performance.now();
    let shows = true;
    watch(stops, (now) => (shows = now));
    (function step(now) {
      // Out of view they are all lit at once.
      const t = shows ? Math.min(1, Math.max(0, now - from) / 1600) : 1;
      lit = Math.round(STOPS * (1 - (1 - t) ** 3));
      count.textContent = lit.toLocaleString("en-US");
      plot();
      if (t < 1) requestAnimationFrame(step);
    })(from);
  });
}

// The name fills the page's width and is cut off by its end. The dots show through its letters, and faintly behind the rest.
const finale = $(".finale");
const word = $(".word");
function write() {
  const inset = parseFloat(getComputedStyle($(".close")).paddingLeft);
  const width = Math.min(1280, finale.clientWidth) - 2 * inset;
  const page = document.createElement("canvas");
  const pen = page.getContext("2d");
  const font = (size) => `720 ${size}px system-ui, -apple-system, sans-serif`;
  pen.font = font(100);
  pen.letterSpacing = "-4px";
  const size = (100 * width) / pen.measureText("Skill Studio").width;
  const height = Math.round(size * 0.58);
  word.style.height = `${height}px`;
  page.width = finale.clientWidth;
  page.height = finale.clientHeight;
  const glow = pen.createRadialGradient(page.width / 2, page.height, 0, page.width / 2, page.height, page.height * 0.95);
  glow.addColorStop(0, "rgb(0 0 0 / .26)");
  glow.addColorStop(1, "transparent");
  pen.fillStyle = glow;
  pen.fillRect(0, 0, page.width, page.height);
  pen.font = font(size);
  pen.letterSpacing = `${-0.04 * size}px`;
  pen.fillStyle = "#000";
  pen.fillText("Skill Studio", (finale.clientWidth - width) / 2, page.height - height + size * 0.76);
  $(".dither", finale).style.maskImage = `url(${page.toDataURL()})`;
}
let wide = 0;
new ResizeObserver(() => {
  if (finale.clientWidth === wide) return;
  wide = finale.clientWidth;
  write();
}).observe(finale);
