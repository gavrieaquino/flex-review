/* Riot's splash art, set gently in motion: near parts shift more than far ones, hair and cloth sway, magic glows, dust drifts.
   The depth of each picture was traced by hand below. living.has(champ) says whether we have one; living.make(still) gives { canvas, show(champ, src) }. */
const living = (() => {
  /* size: the width the points were traced at. look: where a narrow crop centres. light: x, y, colour. glow and dust: colours.
     near: [how near, 0 to 255, then points]. sway: [how much, how near, then points]. shine: [x, y, radius]. */
  const ART = {
    Caitlyn: { size: 1215, look: .71, light: [352, 301, "#5a99a6"], glow: "#2a80ff", dust: "#bff2ff", smoke: [103, 495],
      near: [[60, [0, 0], [420, 0], [130, 390], [0, 560]], [60, [960, 0], [1215, 0], [1215, 717], [1060, 600], [1090, 200]], [70, [390, 0], [750, 0], [720, 130], [600, 190], [440, 130]],
        [150, [775, 0], [950, 0], [955, 90], [1080, 165], [1165, 300], [1120, 350], [1060, 470], [1058, 620], [930, 640], [820, 560], [690, 670], [720, 440], [760, 350], [850, 330], [780, 300], [700, 270], [705, 235], [770, 160], [800, 70]],
        [185, [690, 670], [780, 660], [860, 500], [880, 400], [810, 345], [750, 360], [735, 470]], [170, [660, 320], [1000, 322], [1215, 305], [1215, 385], [1070, 425], [990, 400], [670, 505]], [195, [600, 300], [625, 280], [662, 320], [670, 505], [430, 515], [440, 440], [610, 408]], [225, [84, 510], [125, 498], [440, 440], [430, 520], [160, 590], [100, 592]],
        [215, [90, 60], [140, 0], [180, 90], [425, 60], [400, 130], [290, 180], [325, 245], [180, 205], [115, 140]], [205, [560, 690], [700, 665], [1090, 610], [1215, 510], [1215, 717], [560, 717]]],
      sway: [[220, 120, [990, 125], [1060, 165], [1165, 215], [1170, 310], [1090, 260], [1010, 200]], [150, 140, [850, 200], [850, 260], [830, 330], [785, 300], [820, 250]]], shine: [[630, 335, 27], [884, 302, 20], [965, 291, 17], [935, 348, 24], [940, 396, 26]] },
    Akali: { size: 815, look: .5, light: [205, 300, "#a07a70"], glow: "#ff4a4a", dust: "#ff8a80",
      near: [[70, [0, 0], [170, 0], [130, 240], [0, 300]], [150, [350, 0], [420, 0], [470, 110], [490, 200], [545, 290], [540, 400], [520, 481], [300, 481], [300, 400], [330, 290], [250, 350], [205, 330], [215, 300], [270, 290], [300, 170], [350, 120]], [195, [315, 245], [350, 260], [470, 380], [525, 430], [520, 481], [460, 440], [330, 300]], [215, [690, 268], [682, 380], [600, 481], [575, 465], [650, 390]]],
      sway: [[200, 135, [455, 0], [600, 0], [605, 70], [540, 100], [470, 55]]], shine: [] },
    Rammus: { size: 815, look: .7, light: [170, 190, "#a08250"], glow: "#ffb020", dust: "#ffe2a8",
      near: [[80, [0, 330], [300, 240], [500, 330], [560, 481], [0, 481]], [145, [375, 60], [430, 40], [480, 60], [490, 0], [510, 60], [600, 90], [670, 30], [680, 110], [780, 180], [800, 300], [770, 400], [620, 440], [500, 481], [330, 440], [310, 350], [360, 260], [410, 190], [440, 130], [380, 130]], [205, [305, 340], [400, 310], [500, 270], [680, 260], [700, 330], [600, 420], [480, 475], [340, 460], [370, 400], [320, 390]], [235, [115, 285], [210, 390], [200, 425], [130, 380]]],
      sway: [], shine: [[463, 200, 10], [520, 233, 9]] },
    Zaahen: { size: 815, look: .55, light: [500, 45, "#a03028"], glow: "#ff3a20", dust: "#ff8a5a",
      near: [[150, [440, 30], [490, 30], [530, 0], [540, 70], [510, 110], [600, 130], [610, 250], [500, 290], [460, 380], [440, 481], [290, 481], [330, 330], [380, 200], [370, 180], [430, 130]], [185, [190, 290], [420, 190], [420, 215], [240, 320]], [220, [0, 350], [90, 300], [290, 330], [180, 400], [80, 390], [0, 365]], [195, [560, 180], [760, 60], [815, 90], [815, 481], [380, 481], [330, 440], [480, 370], [690, 350], [680, 220], [620, 200]]],
      sway: [[90, 115, [500, 260], [600, 250], [670, 320], [600, 365], [500, 370]], [110, 145, [440, 80], [430, 120], [395, 160], [415, 105]]], shine: [[110, 375, 26], [735, 180, 24], [575, 75, 26]] },
    Aphelios: { size: 815, look: .56, light: [610, 70, "#4a86b0"], glow: "#ff4fa0", dust: "#a8e4ff",
      near: [[70, [350, 30], [480, 0], [680, 0], [700, 60], [640, 160], [780, 240], [780, 330], [600, 380], [520, 180], [300, 100]], [150, [410, 60], [440, 15], [480, 30], [500, 110], [540, 180], [540, 230], [610, 220], [640, 160], [680, 170], [660, 240], [560, 330], [520, 300], [540, 440], [420, 481], [390, 470], [400, 380], [300, 350], [300, 230], [280, 190], [350, 90]], [190, [350, 260], [400, 210], [450, 240], [440, 481], [380, 481]], [215, [135, 345], [190, 310], [260, 240], [290, 250], [215, 340], [170, 405]], [195, [625, 170], [680, 100], [785, 15], [770, 150], [700, 300], [660, 370], [710, 180], [680, 130], [645, 230]]],
      sway: [[70, 70, [520, 60], [590, 20], [690, 60], [670, 150], [560, 150]], [130, 115, [290, 260], [320, 270], [300, 380], [200, 470], [140, 465], [260, 400]]], shine: [[735, 240, 24], [655, 180, 13]] },
    "Kha'Zix": { size: 815, look: .66, light: [380, 90, "#3a7890"], glow: "#d040ff", dust: "#d0a8ff",
      near: [[70, [0, 0], [330, 0], [250, 200], [240, 380], [0, 481]], [160, [570, 90], [610, 80], [650, 130], [640, 260], [700, 300], [770, 400], [780, 440], [740, 435], [680, 350], [640, 380], [620, 380], [560, 360], [480, 390], [430, 360], [470, 260], [430, 230], [480, 160], [560, 140]], [220, [190, 310], [240, 240], [400, 175], [500, 150], [520, 185], [400, 230], [300, 260]], [210, [235, 481], [330, 410], [350, 380], [365, 385], [330, 481]]],
      sway: [[170, 135, [490, 0], [540, 30], [575, 95], [550, 115], [500, 70]], [170, 135, [680, 140], [765, 75], [740, 130], [690, 165]]], shine: [[250, 275, 28], [330, 235, 20], [745, 395, 24], [595, 255, 9]] },
    Swain: { size: 815, look: .69, light: [235, 250, "#b04030"], glow: "#ff3a4a", dust: "#ff9a7a",
      near: [[60, [150, 110], [220, 110], [200, 330], [150, 320]], [110, [320, 10], [420, 0], [480, 60], [470, 130], [380, 90]], [145, [370, 130], [440, 110], [470, 60], [530, 15], [590, 30], [600, 90], [740, 80], [760, 200], [740, 481], [100, 481], [70, 420], [180, 380], [390, 260]], [180, [480, 150], [560, 110], [640, 150], [630, 300], [600, 380], [490, 340], [470, 250]], [200, [70, 410], [250, 370], [400, 380], [420, 481], [120, 481]]],
      sway: [[110, 55, [0, 60], [110, 50], [100, 150], [0, 200]]], shine: [[650, 120, 42], [640, 220, 28]] } };
  const RATIO = 717 / 1215, W = 304, H = Math.round(W * RATIO), PIXELS = `precision highp float;
    varying vec2 u; uniform sampler2D art, map; uniform vec2 size, tilt, smoke; uniform vec3 light, lit, glow, dust; uniform float T, look;
    float h(vec2 p) { p = fract(p * vec2(.1031, .1130)); p += dot(p, p.yx + 33.33); return fract((p.x + p.y) * p.x); }
    float n(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h(i), h(i + vec2(1, 0)), f.x), mix(h(i + vec2(0, 1)), h(i + vec2(1, 1)), f.x), f.y); }
    float haze(vec2 p) { return n(p) * .5 + n(p * 2.1) * .3 + n(p * 4.3) * .2; }
    void main() {
      float A = 1215. / 717., R = size.x / size.y, push = .93 - .02 * sin(T * .16); vec2 span = (R > A ? vec2(1., A / R) : vec2(R / A, 1.)) * push;
      vec2 w = clamp(vec2(look, .5), span * .5 + .02, 1. - span * .5 - .02) + vec2(u.x, -u.y) * .5 * span, v = w;
      for (int i = 0; i < 14; i++) v = mix(v, w - (texture2D(map, v).r - .45) * tilt, .45);
      vec3 k = texture2D(map, v).rgb; vec2 e = v + k.g * vec2(.0035 * sin(T * 1.5 - v.x * 26.) + .002 * sin(T * 2.7 + v.y * 40.), .006 * sin(T * 1.25 - v.x * 22.));
      e.y += .0011 * sin(T * 1.5) * smoothstep(.45, .5, k.r) * (1. - smoothstep(.64, .7, k.r)) * (1. - smoothstep(.25, .75, v.y));
      vec3 c = texture2D(art, e).rgb; vec2 d = (v - light.xy) * vec2(A, 1.); float far = 1. - smoothstep(.2, .45, k.r), near = exp(-dot(d, d) * 7.);
      c += far * near * lit * (haze(v * 4. + vec2(T * .05, T * .02)) - .2) * .45 + lit * smoothstep(.45, .9, n(vec2(atan(d.y, d.x) * 7. + T * .05, 2.))) * exp(-length(d) * 1.9) * .2 * smoothstep(.1, .3, length(d)) * (1. - k.r * .5);
      c += c * k.b * (.35 + .35 * sin(T * 2.1 + v.x * 20.)) + glow * k.b * .16 * (.5 + .5 * sin(T * 1.6 + v.x * 9.));
      if (smoke.x > 0.) { vec2 m = v - smoke; c += vec3(.19, .27, .3) * smoothstep(.45, .85, haze(vec2(v.x * 9. + sin(T * .3 + v.y * 9.) * .5, v.y * 7. + T * .35))) * exp(-abs(m.x + m.y * .16) * 24.) * smoothstep(.02, -.1, m.y) * smoothstep(-.42, -.1, m.y); }
      for (int i = 0; i < 3; i++) { float l = float(i) + 1.; vec2 r = (v + tilt * l * .5) * vec2(A, 1.) * (5. + l * 4.) + vec2(T * .09 * l, T * .05 * l + sin(T * .3 + l) * .3) + 40., id = floor(r), o = fract(r) - .5 - .35 * (vec2(h(id + l), h(id + l * 7.)) - .5) * 2.; c += dust * step(.62, h(id + l * 3.)) * (1. - smoothstep(0., .07 / l + .02, length(o))) * (.14 + .3 * near) * (.6 + .4 * sin(T * 1.3 + h(id) * 9.)); }
      gl_FragColor = vec4(c, 1.); }`;
  const rgb = c => [1, 3, 5].map(i => parseInt(c.slice(i, i + 2), 16) / 255);
  // Red is how near, green is sway, blue is shine. Softened here because Safari can't blur a canvas.
  function depth(a) {
    const c = document.createElement("canvas"); c.width = W; c.height = H; const x = c.getContext("2d", { willReadFrequently: true }), k = W / a.size, fill = (style, pts) => { x.fillStyle = style; x.beginPath(); pts.forEach(p => x.lineTo(p[0] * k, p[1] * k)); x.fill(); };
    x.fillStyle = "rgb(28,0,0)"; x.fillRect(0, 0, W, H); for (const [g, r, ...pts] of a.sway) fill(`rgb(${r},0,0)`, pts); for (const [r, ...pts] of a.near) fill(`rgb(${r},0,0)`, pts);
    x.globalCompositeOperation = "lighter"; for (const [g, , ...pts] of a.sway) fill(`rgb(0,${g},0)`, pts); x.fillStyle = "rgb(0,0,230)"; for (const [cx, cy, r] of a.shine) { x.beginPath(); x.arc(cx * k, cy * k, r * k, 0, 7); x.fill(); }
    const im = x.getImageData(0, 0, W, H), q = im.data, line = new Float32Array(Math.max(W, H)), pass = (len, step, from) => { for (let i = 0; i < len; i++) { let s = 0; for (let j = -2; j <= 2; j++) s += q[from + Math.max(0, Math.min(len - 1, i + j)) * step]; line[i] = s / 5; } for (let i = 0; i < len; i++) q[from + i * step] = line[i]; };
    for (let t = 0; t < 2; t++) for (let ch = 0; ch < 3; ch++) { for (let y = 0; y < H; y++) pass(W, 4, y * W * 4 + ch); for (let i = 0; i < W; i++) pass(H, W * 4, i * 4 + ch); }
    return im;
  }
  function make(still) {
    const canvas = document.createElement("canvas"), g = canvas.getContext("webgl"); if (!g) throw Error("no WebGL"); canvas.setAttribute("role", "img");
    const part = (type, text) => { const s = g.createShader(type); g.shaderSource(s, text); g.compileShader(s); return s; }, p = g.createProgram(); g.attachShader(p, part(g.VERTEX_SHADER, "attribute vec2 p; varying vec2 u; void main() { u = p; gl_Position = vec4(p, 0., 1.); }")); g.attachShader(p, part(g.FRAGMENT_SHADER, PIXELS)); g.linkProgram(p); if (!g.getProgramParameter(p, g.LINK_STATUS)) throw Error("the picture's program did not build"); g.useProgram(p);
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW); const at = g.getAttribLocation(p, "p"); g.enableVertexAttribArray(at); g.vertexAttribPointer(at, 2, g.FLOAT, false, 0, 0);
    const spots = new Map(), U = n => { if (!spots.has(n)) spots.set(n, g.getUniformLocation(p, n)); return spots.get(n); }, holds = ["art", "map"].map((n, i) => { const t = g.createTexture(); g.activeTexture(g.TEXTURE0 + i); g.bindTexture(g.TEXTURE_2D, t); for (const [k, v] of [[g.TEXTURE_MIN_FILTER, g.LINEAR], [g.TEXTURE_MAG_FILTER, g.LINEAR], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, k, v); g.uniform1i(U(n), i); return source => { g.activeTexture(g.TEXTURE0 + i); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, source); }; });
    let now = null, seen = false, running = false, x = 0, y = 0, tx = 0, ty = 0, moved = -9e9, last = null;
    function draw(ms) { if (!now || !canvas.width) return; g.viewport(0, 0, canvas.width, canvas.height); g.uniform2f(U("size"), canvas.width, canvas.height); g.uniform2f(U("tilt"), x * .012, y * .008); g.uniform1f(U("T"), still ? 0 : ms / 1000 % 3600); g.drawArrays(g.TRIANGLES, 0, 3); }
    function tick(ms) {
      if (!seen || !canvas.isConnected || document.hidden) { running = false; return; }
      const free = ms - moved > 2500, t = ms / 1000; x += ((free ? Math.sin(t * .42) * .8 : tx) - x) * .05; y += ((free ? Math.sin(t * .31) * .5 : ty) - y) * .05; draw(ms); requestAnimationFrame(tick);
    }
    function wake() { if (!now || !seen) return; if (still) draw(0); else if (!running) { running = true; requestAnimationFrame(tick); } }
    new ResizeObserver(() => { const b = canvas.getBoundingClientRect(), r = Math.min(devicePixelRatio, 2), w = Math.round(b.width * r), k = Math.round(b.height * r); if (w && k && (canvas.width !== w || canvas.height !== k)) { canvas.width = w; canvas.height = k; draw(performance.now()); } }).observe(canvas);
    new IntersectionObserver(e => { seen = e[e.length - 1].isIntersecting; wake(); }).observe(canvas); document.addEventListener("visibilitychange", wake);
    const hold = v => Math.max(-1, Math.min(1, v)); canvas.addEventListener("pointerdown", e => { last = [e.clientX, e.clientY]; });
    canvas.addEventListener("pointermove", e => { if (still) return; const b = canvas.getBoundingClientRect(); if (e.pointerType === "mouse") { tx = hold((e.clientX - b.left) / b.width * 2 - 1); ty = hold((e.clientY - b.top) / b.height * 2 - 1); } else if (last) { tx = hold(tx + (e.clientX - last[0]) / 140); ty = hold(ty + (e.clientY - last[1]) / 200); last = [e.clientX, e.clientY]; } moved = performance.now(); });
    canvas.addEventListener("webglcontextlost", () => { now = null; });
    return { canvas, show(champ, src) { const a = ART[champ], im = new Image(); now = null; return new Promise((done, fail) => { im.onerror = fail; im.onload = () => {
      holds[0](im); holds[1](depth(a)); const k = 1 / a.size, v = a.size * RATIO; g.uniform1f(U("look"), a.look); g.uniform3f(U("light"), a.light[0] * k, a.light[1] / v, 0); g.uniform3fv(U("lit"), rgb(a.light[2])); g.uniform3fv(U("glow"), rgb(a.glow)); g.uniform3fv(U("dust"), rgb(a.dust)); g.uniform2f(U("smoke"), a.smoke ? a.smoke[0] * k : -1, a.smoke ? a.smoke[1] / v : 0);
      now = a; canvas.setAttribute("aria-label", `${champ}'s splash art, moving gently.`); draw(performance.now()); wake(); done(); }; im.src = src; }); } };
  }
  return { has: champ => Object.hasOwn(ART, champ), look: champ => ART[champ].look, make };
})();
