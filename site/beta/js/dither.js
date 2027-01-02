// Slow clouds of red, drawn as dots: one pixel of the canvas for each 3 by 3 on screen.
const CELL = 3;
const FRAGMENT = `
precision highp float;
uniform float time, least;
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + 1.), f.x), f.y); }
float cloud(vec2 p) { return .55 * noise(p) + .3 * noise(p * 2.03 + 7.) + .15 * noise(p * 4.1 + 3.); }
float bayer(vec2 p) { vec2 a = floor(p); float v = 0., s = .25;
  for (int i = 0; i < 2; i++) { vec2 b = mod(a, 2.); v += s * mod(b.x * 2. + b.y * 3., 4.); a = floor(a / 2.); s *= .25; } return v; }
void main() {
  vec2 p = gl_FragCoord.xy / 130.;
  vec2 bend = vec2(cloud(p + time * .05), cloud(p + 9. - time * .04));
  float much = smoothstep(.36, .86, cloud(p * vec2(.8, 1.3) + 2.4 * bend + time * .02));
  much = max(much, least);
  float on = step(bayer(gl_FragCoord.xy) + .06, much);
  vec3 color = mix(vec3(.50, .05, .13), vec3(.90, .13, .25), much);
  gl_FragColor = vec4(color * on, on);
}`;

/** Tells `then` whether any of `element` shows below the bar that stays at the top. */
export function watch(element, then) {
  const top = document.querySelector(".bar").offsetHeight;
  new IntersectionObserver((entries) => then(entries.at(-1).isIntersecting), { rootMargin: `-${top}px 0px 0px` }).observe(element);
}

export function dither(canvas, still) {
  const gl = canvas.getContext("webgl", { alpha: true, antialias: false });
  if (!gl) return;
  const program = gl.createProgram();
  for (const [kind, text] of [[gl.VERTEX_SHADER, "attribute vec2 at; void main() { gl_Position = vec4(at, 0, 1); }"], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
    const shader = gl.createShader(kind);
    gl.shaderSource(shader, text);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return;
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0);
  gl.bindAttribLocation(program, 0, "at");
  gl.vertexAttribPointer(gl.getAttribLocation(program, "at"), 2, gl.FLOAT, false, 0, 0);
  // Letters are cut out of some: there the dots never thin out.
  gl.uniform1f(gl.getUniformLocation(program, "least"), Number(canvas.dataset.least ?? 0));
  const time = gl.getUniformLocation(program, "time");
  let clock = 40;
  function draw() {
    gl.uniform1f(time, clock);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  new ResizeObserver(() => {
    canvas.width = Math.max(1, Math.round(canvas.clientWidth / CELL));
    canvas.height = Math.max(1, Math.round(canvas.clientHeight / CELL));
    gl.viewport(0, 0, canvas.width, canvas.height);
    draw();
  }).observe(canvas);
  if (still) return;
  // 20 times a second, and only in view.
  let frame = 0;
  let last = 0;
  const tick = (now) => {
    frame = requestAnimationFrame(tick);
    if (now - last < 48) return;
    clock += Math.min(now - last, 100) / 1000;
    last = now;
    draw();
  };
  watch(canvas, (shows) => {
    cancelAnimationFrame(frame);
    if (shows) frame = requestAnimationFrame(tick);
  });
}

/** A strip of red dots to fill a bar with. */
export function dots() {
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = [256, 9];
  const pen = canvas.getContext("2d");
  const order = [0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5];
  for (let y = 0; y < 9; y++)
    for (let x = 0; x < 256; x++) {
      const much = 0.72 + 0.26 * Math.sin((x / 256) * 2 * Math.PI + y * 0.35);
      pen.fillStyle = order[(y % 4) * 4 + (x % 4)] / 16 < much ? "#dc1f3b" : "#5c0e1c";
      pen.fillRect(x, y, 1, 1);
    }
  return canvas.toDataURL();
}
