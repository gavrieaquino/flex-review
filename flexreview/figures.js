/* Low-poly figures of the champions our regulars play most. Fan-made shapes built here from code: nothing is taken from the game's files.
   figures(THREE) gives { studio(renderer), make: { "Champion": () => ({ group, head }) } }. A figure stands on y = 0, is about 2.8 high and faces +z. */
function figures(T) {
  const { PI, sin, cos, sqrt, min, max, abs } = Math, V = (x, y, z) => new T.Vector3(x, y, z), hue = c => new T.Color(c).convertSRGBToLinear();
  const mat = (color, rough = .5, metal = 0, more = {}) => new T.MeshPhysicalMaterial({ flatShading: true, ...more, color: hue(color), emissive: hue(more.emissive || "#000"), roughness: rough, metalness: metal, envMapIntensity: metal ? 1.1 : .75 });
  const vinyl = (c, more) => mat(c, .5, 0, { clearcoat: .15, clearcoatRoughness: .5, ...more }), cloth = (c, more) => mat(c, .85, 0, more), both = { side: 2 }, glow = c => new T.MeshBasicMaterial({ color: hue(c), toneMapped: false });
  const gold = () => mat("#d9a441", .3, 1), steel = () => mat("#cfd6e4", .24, 1), dark = () => mat("#2b303c", .4, .85);
  const add = (p, g, m, x = 0, y = 0, z = 0, s) => { const o = new T.Mesh(g, m); o.position.set(x, y, z); if (s) o.scale.set(...(Array.isArray(s) ? s : [s, s, s])); o.castShadow = o.receiveShadow = true; p.add(o); return o; };
  const ball = (r = 1, fine = 1) => new T.IcosahedronGeometry(r, fine), lathe = (pts, from = 0, turn = 2 * PI) => new T.LatheGeometry(pts.map(p => new T.Vector2(...p)), 10, from, turn);
  const hard = (pts, n = 10) => new T.LatheGeometry(pts.map(p => new T.Vector2(...p)), n), ring = (r, t) => new T.TorusGeometry(r, t, 4, 10);
  // A shape pulled along a curve and getting thinner: hair, horns, claws, tails, folds. `flat` squeezes it towards a ribbon.
  function sweep(pts, r, flat = 1, face = V(0, 0, 1), n = 6, k = 4) {
    const c = new T.CatmullRomCurve3(pts.map(p => V(...p))), size = typeof r === "function" ? r : u => r * (1 - u) ** .7 + .002, at = [], idx = [];
    for (let i = 0; i <= n; i++) {
      const u = i / n, p = c.getPoint(u), t = c.getTangent(u), a = V().crossVectors(face, t).normalize(), b = V().crossVectors(t, a), s = size(u);
      for (let j = 0; j <= k; j++) { const w = j / k * 2 * PI; at.push(...p.clone().addScaledVector(a, cos(w) * s).addScaledVector(b, sin(w) * s * flat).toArray()); }
    }
    for (let i = 0; i < n; i++) for (let j = 0; j < k; j++) { const a = i * (k + 1) + j, b = a + k + 1; idx.push(a, a + 1, b, a + 1, b + 1, b); }
    const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(at, 3)); g.setIndex(idx); g.computeVertexNormals(); return g;
  }
  const strand = (p, m, pts, r, flat = .45, face) => add(p, sweep(pts, r, flat, face), m);
  const lock = (a = .5) => u => a * (.35 + .65 * sin(min(1, u * 1.6 + .25) * PI / 2)) * (1 - u ** 2.2) ** .8 + .002;  // thick in the middle, pointed at the end
  function limb(p, m, a, b, r1, r2) { const A = V(...a), B = V(...b), d = B.clone().sub(A), o = add(p, new T.CylinderGeometry(r2, r1, d.length(), 6), m); o.position.copy(A).addScaledVector(d, .5); o.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); add(p, ball(r1, 0), m, ...a, 1.06); add(p, ball(r2, 0), m, ...b, 1.06); return o; }
  function plate(pts, depth, bevel, curve) { const s = new T.Shape(); if (curve) { s.moveTo(...pts[0]); s.splineThru(pts.slice(1).map(q => new T.Vector2(...q))); } else pts.forEach((q, i) => i ? s.lineTo(...q) : s.moveTo(...q)); const g = new T.ExtrudeGeometry(s, { depth, bevelEnabled: true, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 1, curveSegments: 5 }); g.translate(0, 0, -depth / 2); return g; }
  const cone = (p, m, at, to, r, k = 5) => { const A = V(...at), d = V(...to).sub(A), o = add(p, new T.ConeGeometry(r, d.length(), k), m); o.position.copy(A).addScaledVector(d, .5); o.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); return o; };
  const sub = (p, x, y, z, rx = 0, ry = 0, rz = 0) => { const g = new T.Group(); g.position.set(x, y, z); g.rotation.set(rx, ry, rz); p.add(g); return g; };

  const R = .52;  // head radius
  // Flat cheeks, a hard jaw line and a pointed chin
  function headShape(jaw = .3, r = R) { const g = new T.SphereGeometry(r, 10, 8, PI / 10), q = g.attributes.position; for (let i = 0; i < q.count; i++) { const y = q.getY(i) / r, k = y < 0 ? 1 - (jaw + .18) * y * y : 1; q.setX(i, q.getX(i) * k * .93); if (y < 0) { q.setZ(i, q.getZ(i) * (1 - jaw * .3 * y * y) + .05 * y * y); q.setY(i, q.getY(i) * 1.06); } } return g; }
  const front = (x, y, out = 0) => sqrt(max(.01, (R + out) ** 2 - x * x - y * y)) * .985;
  // Slanted, cut like gems. `tilt` below zero is a frown.
  function eyes(h, { iris = "#6b4a2b", y = -.05, x = .18, size = 1, brow = "#1b1720", tilt = -.2 }) {
    for (const s of [-1, 1]) {
      const e = sub(h, s * x, y, front(x, y, .004), 0, s * .33, -s * tilt * .45); e.scale.set(s * size, size, 1);
      add(e, plate([[-.1, -.035], [-.075, .035], [.03, .062], [.115, .058], [.085, -.03], [.0, -.062]], .012, .004), mat("#f4f2f4", .4)); add(e, plate([[-.045, -.045], [-.052, .035], [.0, .055], [.05, .04], [.045, -.035], [.0, -.058]], .012, .003), mat(iris, .3, 0, { emissive: iris, emissiveIntensity: .35 }), .006, 0, .011); add(e, plate([[-.018, -.03], [0, .035], [.018, -.03], [0, -.045]], .008, .002), mat("#0a080d", .3), .006, 0, .021);
      add(e, plate([[-.12, .03], [-.075, .07], [.04, .098], [.15, .1], [.115, .055], [.03, .058], [-.075, .034]], .03, .004), mat("#120f17", .6), 0, 0, .006); add(e, plate([[-.115, .115], [-.09, .16], [.05, .195], [.16, .165], [.05, .15]], .035, .006), mat(brow, .7), 0, 0, .004);
    }
  }
  const nose = (h, m) => { const o = add(h, new T.ConeGeometry(.052, .15, 4), m, 0, -.125, front(0, .13) + .004); o.rotation.set(-.12, PI / 4, 0); return o; };
  const mouth = (h, c = "#8c3f3f", bend = -.01, w = .07) => { const o = add(h, plate([[-w, -bend], [0, .012], [w, -bend], [w * .5, -.014], [-w * .5, -.014]], .02, .003), mat(c, .6), 0, -.3, front(0, .3) + .012); o.rotation.x = .42; return o; };

  function human({ skin, top, legs, boots, arms, sleeves, gloves, wide = 1, jaw, tall = 0 }) {
    const group = new T.Group(), body = sub(group, 0, 0, 0), sk = vinyl(skin), long = 1.2, t = tall, tp = top || sk;
    for (const s of [-1, 1]) {
      limb(body, legs, [s * .17, .82 + t, 0], [s * .21, .2, 0], .165, .125); limb(body, boots || legs, [s * .195, .42, 0], [s * .21, .16, 0], .15, .145);
      const f = add(body, plate([[-.13, 0], [-.13, .2], [.02, .2], [.2, .1], [.27, .06], [.27, 0]], .17, .02), boots || legs, s * .225, .025, .05); f.rotation.y = -PI / 2 + s * .22;
    }
    add(body, lathe([[0, .7], [.27, .72], [.29, .8], [.225, .96], [.3, 1.16], [.27, 1.32], [.12, 1.4], [0, 1.41]]), tp, 0, t, 0, [wide, 1, .8]);
    limb(body, sk, [0, 1.34 + t, 0], [0, 1.5 + t, 0], .1, .1);
    arms.forEach(([elbow, hand], i) => { const s = i ? 1 : -1, a = [s * .33 * wide, 1.24 + t, 0]; limb(body, sleeves || sk, a, elbow, .118, .095); limb(body, gloves || sleeves || sk, elbow, hand, .1, .085); add(body, ball(.112, 0), gloves || sk, ...hand); });
    body.scale.y = long; const head = sub(body, 0, 1.8 + t, .01); head.scale.set(.8, .8 / long, .8); add(head, headShape(jaw), sk); for (const s of [-1, 1]) cone(head, sk, [s * R * .88, -.12, 0], [s * R * 1.02, .08, -.08], .075, 4);
    return { group, body, head, sk, t };
  }
  // Hair that covers the skull but leaves the face open
  function skull(h, m, { out = .035, lift = 0, tip = -.62, low = 1.72 } = {}) { const o = add(h, new T.SphereGeometry(R + out, 10, 6, PI / 10, 2 * PI, 0, low), m, 0, lift, -.025); o.rotation.x = tip; return o; }
  function plinth(g, c) { add(g, hard([[0, -.14], [.74, -.14], [.84, -.09], [.84, -.05], [.76, 0], [0, 0]], 8), mat("#12151f", .35, 0, { clearcoat: .8 })); const r = add(g, new T.TorusGeometry(.835, .018, 4, 8), glow(c), 0, -.07, 0); r.rotation.set(PI / 2, 0, PI / 2); r.castShadow = false; }

  const make = {
    Akali() {
      const hair = vinyl("#241c33"), green = vinyl("#7fa63a"), red = cloth("#6d2229"), wrap = cloth("#4a151d"), f = human({ skin: "#d9a184", top: null, legs: cloth("#2a2230"), boots: cloth("#33262f"), arms: [[[-.62, 1.0, .1], [-.74, .92, .45]], [[.62, .98, .02], [.78, .82, .38]]], jaw: .34 }), { body: b, head: h } = f;
      add(b, lathe([[.262, 1.09], [.31, 1.16], [.305, 1.24], [.27, 1.29]]), green, 0, 0, 0, [1.04, 1, .87]); for (const s of [-1, 1]) add(b, sweep([[s * .17, 1.27, .15], [s * .13, 1.38, .06], [s * .05, 1.43, -.08]], () => .035, .5), green);
      add(b, lathe([[.24, .99], [.29, .9], [.37, .72], [.42, .6]]), Object.assign(red, both), 0, 0, 0, [1, 1, .88]);
      for (let i = 0; i < 3; i++) { const o = add(b, ring(.265 + i * .022, .038), wrap, 0, .97 - i * .06, 0, [1, .88, 1]); o.rotation.x = PI / 2 + .1 * (i - 1); }
      strand(b, wrap, [[.24, .93, .2], [.33, .7, .3], [.3, .46, .34]], () => .035, .6); strand(b, wrap, [[.2, .93, .22], [.22, .74, .33], [.18, .55, .36]], () => .032, .6);
      [[-.66, .97, .22, -.74, .92, .43], [.66, .94, .13, .76, .84, .34]].forEach(q => limb(b, green, q.slice(0, 3), q.slice(3), .108, .1));
      // the dragon on her back and arm, as one winding line
      add(b, sweep([[-.2, 1.3, -.17], [.05, 1.24, -.262], [-.1, 1.12, -.25], [.12, 1.05, -.215], [0, .98, -.2]], u => .022 * (1 - u * .6), .5), vinyl("#3e6f7a"));
      eyes(h, { iris: "#c23b3b", brow: "#241c33", tilt: -.3 }); 
      const mask = add(h, new T.SphereGeometry(R + .03, 10, 4, PI / 10, 2 * PI, PI * .6, PI * .33), green, 0, 0, .012, [.9, 1.05, 1]); mask.rotation.x = .04; cone(h, green, [0, -.2, .43], [0, -.18, .6], .13, 4);
      skull(h, hair, { tip: -.6 }); strand(h, hair, [[-.1, .47, .28], [-.3, .3, .44], [-.44, .02, .36], [-.45, -.3, .3]], lock(.115)); strand(h, hair, [[.02, .48, .3], [.28, .32, .45], [.45, .06, .33], [.47, -.22, .25]], lock(.115)); strand(h, hair, [[0, .5, .25], [-.08, .36, .49], [-.12, .16, .55]], lock(.08));
      const tail = sub(h, 0, .46, -.3); add(tail, ring(.115, .055), green, 0, .04, -.05).rotation.x = .9;
      [[0, 0], [.16, -.2], [-.16, -.12], [.07, .1], [-.09, .14]].forEach(([x, d], i) => strand(tail, hair, [[x * .3, .02, -.05], [x * .8, .3, -.3], [x * 2, .16, -.72], [x * 2.6 + .1, -.5 + d, -.86], [x * 3 + .3, -1.15 + d, -.62]], lock(i ? .13 : .2), .6));
      strand(tail, green, [[.04, .06, -.08], [.3, .22, -.2], [.55, .02, -.3], [.62, -.25, -.26]], () => .045, .25);
      const k = sub(b, -.74, .92, .47, .5, 0, .25); limb(k, wrap, [0, -.18, 0], [0, .2, 0], .035, .035); add(k, plate([[-.05, 0], [-.095, .12], [-.03, .5], [.0, .62], [.03, .5], [.095, .12], [.05, 0]], .012, .014), steel(), 0, .22, 0); add(k, ring(.06, .016), steel(), 0, -.25, 0);
      const s = sub(b, .78, .84, .42, .35, -.35, -.2); limb(s, wrap, [0, -.32, 0], [0, .5, 0], .036, .036); add(s, plate([[0, -.06], [.24, .02], [.5, -.12], [.68, -.42], [.56, .02], [.3, .2], [0, .12]], .012, .014), steel(), 0, .5, 0); add(s, ring(.05, .02), gold(), 0, .5, 0).rotation.x = PI / 2;
      plinth(f.group, "#7fa63a"); return f;
    },
    Rammus() {
      const group = new T.Group(), body = sub(group, 0, 0, 0), skin = vinyl("#4f8a38"), belly = vinyl("#b9c274"), shell = vinyl("#5a3a63"), plateM = mat("#cf8a2c", .42, .25, { clearcoat: .5 }), bone = vinyl("#e9c98a"), rim = mat("#8a5a22", .45, .4);
      add(body, ball(), shell, 0, .98, -.16, [.93, .86, .84]); add(body, ball(), belly, 0, .84, .2, [.66, .62, .56]);
      const edge = add(body, ring(.84, .1), plateM, 0, .98, -.06, [1.06, .98, 1]); edge.rotation.x = -.1;
      const up = (a, b2, r, k) => { const n = V(sin(a) * cos(b2), sin(b2), -cos(a) * cos(b2)), p = V(0, .98, -.16).add(V(n.x * .9, n.y * .83, n.z * .81)), q = p.clone().addScaledVector(n, k); cone(body, bone, p.toArray(), q.toArray(), r); const o = add(body, ring(r * .95, .03), rim, ...p.toArray()); o.quaternion.setFromUnitVectors(V(0, 0, 1), n); };
      [[0, .95, .17, .55], [.85, .75, .13, .4], [-.85, .75, .13, .4], [0, .3, .16, .5], [.75, .15, .14, .42], [-.75, .15, .14, .42], [1.35, .35, .11, .32], [-1.35, .35, .11, .32], [0, -.35, .13, .36], [.8, -.42, .11, .3], [-.8, -.42, .11, .3]].forEach(q => up(...q));
      for (const s of [-1, 1]) {
        limb(body, skin, [s * .4, .42, .1], [s * .46, .2, .16], .25, .22); add(body, ball(), skin, s * .47, .13, .28, [.25, .14, .32]); [-1, 0, 1].forEach(i => cone(body, bone, [s * .47 + i * .13, .1, .52], [s * .47 + i * .16, .05, .74], .06));
        limb(body, skin, [s * .72, 1.02, .16], [s * .98, .78, .42], .24, .21); limb(body, skin, [s * .98, .78, .42], [s * .8, .62, .78], .22, .25); [-1, 0, 1].forEach(i => cone(body, bone, [s * .8 + i * .13, .6, .94], [s * .72 + i * .13, .42, 1.18], .075));
        const cuff = add(body, ring(.235, .05), plateM, s * .93, .74, .53); cuff.lookAt(group.localToWorld(V(s * .8, .62, .78)));
      }
      const head = sub(body, 0, 1.42, .42); add(head, ball(), skin, 0, 0, .02, [.44, .37, .4]); add(head, ball(), belly, 0, -.17, .09, [.36, .19, .35]);
      add(head, sweep([[-.33, -.03, .27], [-.2, -.13, .375], [0, -.165, .425], [.2, -.13, .375], [.33, -.03, .27]], u => .017 * (sin(u * PI) * .6 + .5), 1), mat("#2d4a1f", .7));
      for (const s of [-1, 1]) { const e = sub(head, s * .185, .065, .365, 0, s * .42, -s * .32); add(e, ball(), mat("#22331a", .6), 0, 0, -.012, [.125, .085, .04]); add(e, ball(), glow("#ffd23c"), 0, -.008, .012, [.1, .055, .035]); add(e, ball(), mat("#3a2200", .4), -s * .01, -.008, .038, [.018, .045, .016]); }
      const helm = add(head, new T.SphereGeometry(.5, 9, 4, 0, 2 * PI, 0, 1.5), plateM, 0, .03, -.02, [1, .92, .98]); helm.rotation.x = -.2; const lip = add(head, ring(.497, .055), rim, 0, .068, -.02, [1, .98, 1]); lip.rotation.x = PI / 2 - .2;
      const horn = (a, c, r) => { cone(head, bone, a, c, r); const o = add(head, ring(r * .98, .03), rim, ...a); o.quaternion.setFromUnitVectors(V(0, 0, 1), V(...c).sub(V(...a)).normalize()); };
      horn([0, .43, .1], [0, 1.12, .2], .175); horn([.3, .33, .08], [.52, .72, .14], .1); horn([-.3, .33, .08], [-.52, .72, .14], .1); horn([.42, .15, .16], [.72, .28, .27], .075); horn([-.42, .15, .16], [-.72, .28, .27], .075);
      group.scale.setScalar(1.02); plinth(group, "#ffb52e"); return { group, body, head };
    },
    Zaahen() {
      const g1 = gold(), pale = vinyl("#e6cbc2"), tipM = vinyl("#b3202c"), red = Object.assign(cloth("#a3141f"), both), black = cloth("#1b1a24"), f = human({ skin: "#b9bfcf", top: null, legs: black, boots: mat("#6d5230", .4, .7), arms: [[[-.68, 1.03, .02], [-.78, 1.12, .4]], [[.7, 1.02, 0], [.74, .72, .28]]], wide: 1.22, jaw: .24, tall: .1 }), { body: b, head: h } = f;
      for (const s of [-1, 1]) { add(b, ball(), f.sk, s * .15, 1.27, .15, [.17, .13, .11]); add(b, ball(), g1, s * .42, 1.37, 0, [.17, .12, .17]); cone(b, g1, [s * .5, 1.42, 0], [s * .74, 1.62, -.06], .07); cone(b, g1, [s * .46, 1.45, -.06], [s * .56, 1.72, -.12], .055); limb(b, g1, [s * (s < 0 ? .7 : .705), s < 0 ? 1.05 : .94, s < 0 ? .1 : .07], [s * (s < 0 ? .77 : .735), s < 0 ? 1.11 : .76, s < 0 ? .34 : .24], .115, .1); for (let i = 0; i < 3; i++) add(b, ball(), f.sk, s * .075, 1.1 - i * .085, .19 - i * .008, [.07, .042, .035]); }
      add(b, sweep([[-.42, 1.43, .06], [-.22, 1.38, .22], [0, 1.27, .285], [.22, 1.38, .22], [.42, 1.43, .06]], u => .05 * (sin(u * PI) * .4 + .7), .5), g1); [[-.2, 1.37, .24, -.2, 1.19, .28], [.2, 1.37, .24, .2, 1.19, .28], [0, 1.29, .29, 0, 1.06, .27], [-.1, 1.32, .27, -.1, 1.17, .29], [.1, 1.32, .27, .1, 1.17, .29]].forEach(q => cone(b, g1, q.slice(0, 3), q.slice(3), .038, 4)); add(b, new T.OctahedronGeometry(.055), glow("#ff3344"), 0, 1.3, .32);
      const belt = add(b, ring(.3, .055), g1, 0, .92, 0, [1.12, .86, 1]); belt.rotation.x = PI / 2; add(b, plate([[-.16, .1], [0, -.24], [.16, .1], [0, .04]], .03, .02), g1, 0, .92, .28);
      add(b, lathe([[.3, .92], [.38, .7], [.46, .42], [.5, .3]], .75, 2 * PI - 1.5), Object.assign(cloth("#23202c"), both), 0, 0, 0, [1.08, 1, .92]); add(b, sweep([[0, .9, .27], [0, .65, .36], [.03, .34, .36], [0, .2, .42]], u => .13 * (1 - u * .35), .1), red);
      for (const s of [-1, 1]) strand(b, red, [[s * .24, 1.36, -.2], [s * .42, 1.05, -.42], [s * .6, .6, -.5], [s * .78, .2, -.42]], lock(.24), .14, V(0, 0, 1));
      eyes(h, { iris: "#d6263a", brow: "#a88780", tilt: -.34, y: -.05 }); nose(h, f.sk); mouth(h, "#6c5564", .012); add(h, new T.OctahedronGeometry(.05), glow("#ff3344"), 0, .2, front(0, .2) + .012, [.8, 1.3, .6]); add(h, sweep([[-.3, .33, .32], [-.13, .24, .47], [0, .13, .52], [.13, .24, .47], [.3, .33, .32]], () => .02, .7), g1);
      skull(h, pale, { tip: -.78, out: .04 }); [[-.42, -.1], [.42, -.1], [-.26, -.3], [.26, -.3], [0, -.36]].forEach(([x, z], i) => { const y = i < 2 ? 1 : 1.12; strand(h, pale, [[x * .6, .4, z + .15], [x * 1.18, .1, z - .12], [x * 1.3, -.45, z - .18]], u => .17 * (.7 + .3 * sin(u * PI)), .5); strand(h, tipM, [[x * 1.29, -.38, z - .18], [x * 1.45, -.72 * y, z - .2], [x * 1.75, -1.12 * y, z - .1]], lock(.15), .5); });
      for (const s of [-1, 1]) { add(h, sweep([[s * .3, .4, -.05], [s * .5, .62, -.1], [s * .53, .95, -.1], [s * .3, 1.25, -.05]], u => .1 * (1 - u) ** .8 + .003, .7), g1); add(h, sweep([[s * .4, .28, -.08], [s * .62, .4, -.14], [s * .74, .62, -.16]], u => .06 * (1 - u) + .002, .7), g1); }
      const w = sub(b, -.78, 1.14, .46, 0, .3, .16); limb(w, dark(), [0, -1.05, 0], [0, .75, 0], .036, .036); [-.35, .3, .62].forEach(y => { add(w, ring(.045, .022), g1, 0, y, 0).rotation.x = PI / 2; });
      add(w, plate([[-.06, 0], [-.2, .12], [-.3, .5], [-.16, .85], [.1, 1.12], [.04, .75], [.1, .4], [.06, 0]], .03, .022), dark(), 0, .72, 0); add(w, plate([[-.02, .1], [-.12, .22], [-.19, .5], [-.09, .75], [.03, .92], [-.01, .6], [.03, .3]], .075, .008), glow("#e8202f"), 0, .74, 0); add(w, plate([[.04, 0], [.3, .1], [.42, .38], [.2, .25], [.06, .22]], .03, .02), g1, 0, .7, 0); cone(w, g1, [0, -1.05, 0], [0, -1.32, 0], .055, 6);
      plinth(f.group, "#ff3344"); return f;
    },
    Caitlyn() {
      const hair = vinyl("#27245a"), purple = cloth("#4a3b8c"), deep = cloth("#33285f"), leather = mat("#6b4427", .6), g1 = gold(), white = Object.assign(cloth("#f3eee6"), both), f = human({ skin: "#f0c9b0", top: purple, legs: cloth("#2a2747"), boots: leather, arms: [[[-.6, 1.0, .14], [-.3, .98, .46]], [[.62, .98, .1], [.42, 1.08, .5]]], sleeves: null, gloves: leather, jaw: .36 }), { body: b, head: h } = f;
      add(b, lathe([[.13, 1.41], [.17, 1.34], [.2, 1.24]]), white, 0, 0, .02, [1, 1, .95]); add(b, ball(.045), g1, 0, 1.36, .19); add(b, ball(.028), glow("#49b7ff"), 0, 1.36, .23);
      for (const s of [-1, 1]) { add(b, ball(), purple, s * .345, 1.27, 0, [.17, .14, .16]); const c = add(b, ring(.12, .022), g1, s * .43, 1.18, .03); c.rotation.set(1.1, s * .5, 0); const k = add(b, ring(.153, .026), g1, s * .2, .44, 0); k.rotation.x = PI / 2; add(b, new T.BoxGeometry(.09, .08, .04), g1, s * .2, .44, .15); }
      add(b, lathe([[.24, .97], [.36, .82], [.47, .66], [.5, .6]]), Object.assign(deep, both), 0, 0, 0, [1, 1, .9]);
      { const n = 26, g = new T.CylinderGeometry(.44, .56, .16, 52, 1, true), q = g.attributes.position; for (let i = 0; i < q.count; i++) { const a = Math.atan2(q.getZ(i), q.getX(i)), k = 1 + .09 * sin(a * n) * (.5 - q.getY(i) / .16); q.setX(i, q.getX(i) * k); q.setZ(i, q.getZ(i) * k); } g.computeVertexNormals(); add(b, g, white, 0, .585, 0, [1, 1, .9]); }
      const belt = add(b, ring(.255, .042), leather, 0, .95, 0, [1, .84, 1]); belt.rotation.x = PI / 2 + .08; add(b, new T.BoxGeometry(.13, .1, .05), g1, 0, .95, .23); add(b, new T.BoxGeometry(.13, .15, .1), leather, -.28, .88, .1).rotation.y = -.6;
      eyes(h, { iris: "#3f8fd6", brow: "#27245a", tilt: -.16, size: 1.06 }); nose(h, f.sk); mouth(h, "#b34a55", -.012, .06);
      skull(h, hair, { tip: -.55 }); strand(h, hair, [[.05, .45, .33], [-.24, .27, .47], [-.42, 0, .37], [-.43, -.34, .26]], lock(.13)); strand(h, hair, [[.1, .45, .33], [.3, .25, .43], [.45, -.02, .33], [.44, -.36, .24]], lock(.13));
      [[-.36, -.12, .5], [.36, -.12, .5], [-.2, -.34, .2], [.2, -.34, .2], [0, -.4, 0]].forEach(([x, z, o]) => strand(h, hair, [[x * .8, .2, z], [x * 1.25, -.3, z - .1], [x * 1.45, -.85, z - .12], [x * (1.4 + o), -1.32, z + .02]], u => .19 * (1 - u ** 3) ** .8 * (.7 + .3 * sin(u * PI)) + .002, .55));
      const hat = sub(h, 0, .27, -.04, -.1, 0, .09); add(hat, lathe([[0, .04], [.4, .04], [.62, .01], [.77, -.02], [.76, .01], [.62, .05], [.4, .1], [0, .09]]), deep, 0, 0, 0, [1, 1, .95]); add(hat, hard([[.42, .05], [.43, .1], [.53, .62], [.545, .69], [.52, .72], [0, .74]]), purple); const band = add(hat, hard([[.435, .09], [.46, .09], [.485, .22], [.46, .23]]), g1); band.renderOrder = 0; add(hat, ring(.532, .02), g1, 0, .69, 0).rotation.x = PI / 2; add(hat, plate([[-.13, .1], [0, -.03], [.13, .1], [.13, .19], [0, .06], [-.13, .19]], .02, .012), g1, 0, .3, .5).rotation.x = .16;
      const r = sub(b, .02, 1.05, .56, 0, 0, .13), wood = mat("#7a4a28", .45, 0, { clearcoat: .5 }); add(r, plate([[-.02, -.05], [-.5, -.24], [-.56, .0], [-.08, .09]], .05, .025), wood, .72 - .3, 0, 0).rotation.y = PI; limb(r, dark(), [-.05, .04, 0], [.45, .04, 0], .062, .07); const bar = limb(r, g1, [-.05, .05, 0], [-1.12, .05, 0], .046, .04); bar.castShadow = true; const muzzle = add(r, hard([[.0, -.1], [.07, -.1], [.078, .1], [.05, .1], [.05, .04], [0, .04]]), g1, -1.14, .05, 0); muzzle.rotation.z = PI / 2; [-.35, -.7].forEach(x => { add(r, ring(.05, .018), dark(), x, .05, 0).rotation.y = PI / 2; }); limb(r, wood, [-.5, -.02, 0], [-.04, -.02, 0], .042, .055); limb(r, g1, [.02, .19, 0], [.34, .19, 0], .045, .055); const lens = add(r, ball(), glow("#49b7ff"), .39, .19, 0, [.012, .05, .05]); lens.castShadow = false; [.08, .28].forEach(x => limb(r, g1, [x, .08, 0], [x, .16, 0], .018, .018)); limb(r, glow("#3aa0ff"), [.02, .055, .062], [.3, .055, .068], .011, .011);
      plinth(f.group, "#8a7bff"); return f;
    },
    Aphelios() {
      const hair = vinyl("#15172a"), black = cloth("#1d1b2b"), purple = Object.assign(cloth("#57307d"), both), teal = Object.assign(cloth("#7fa9c2"), both), silver = steel(), f = human({ skin: "#d8c3cd", top: black, legs: black, boots: mat("#262a3d", .45, .4), arms: [[[-.6, 1.0, .06], [-.72, .78, .3]], [[.62, 1.02, .08], [.72, 1.16, .45]]], sleeves: black, gloves: mat("#11121c", .5), jaw: .32 }), { body: b, head: h } = f;
      add(b, lathe([[.33, 1.32], [.36, 1.1], [.38, .8], [.46, .48], [.52, .32]], .62, 2 * PI - 1.24), teal, 0, 0, -.02, [1.05, 1, .92]); add(b, lathe([[.3, 1.32], [.335, 1.1], [.355, .8], [.43, .48], [.48, .34]], .56, 2 * PI - 1.12), purple, 0, 0, -.02, [1.05, 1, .92]);
      add(b, lathe([[.14, 1.36], [.3, 1.4], [.45, 1.34], [.5, 1.2], [.47, 1.16]], .5, 2 * PI - 1), purple, 0, 0, 0, [1.02, 1, .9]); add(b, lathe([[.17, 1.36], [.22, 1.5], [.29, 1.6]], .75, 2 * PI - 1.5), Object.assign(cloth("#2a1b44"), both));
      for (const s of [-1, 1]) { [0, 1].forEach(i => { const o = add(b, plate([[-.11, 0], [0, -.34], [.11, 0], [0, .08]], .015, .014), mat("#a9c4d6", .35, .5), s * (.45 + i * .07), 1.24 - i * .12, .02 - i * .03); o.rotation.set(0, s * 1.15, s * .3); }); strand(b, purple, [[s * .13, 1.35, .2], [s * .2, 1.1, .32], [s * .22, .85, .33]], () => .075, .2, V(0, 0, 1)); }
      add(b, ring(.085, .02), silver, 0, 1.27, .27); add(b, ball(.045), glow("#cfe6ff"), 0, 1.27, .27); const belt = add(b, ring(.25, .03), mat("#8fa6bd", .3, .8), 0, .93, 0, [1, .84, 1]); belt.rotation.x = PI / 2;
      eyes(h, { iris: "#6a5bd0", brow: "#15172a", tilt: -.2 }); nose(h, f.sk); mouth(h, "#8a5a6c", .008, .05); add(h, sweep([[.25, -.14, front(.25, .14) + .002], [.235, -.24, front(.235, .24) - .008], [.19, -.33, front(.19, .33) - .03]], u => .026 * (1 - u) + .002, .5), vinyl("#6b3fa0"));
      skull(h, hair, { tip: -.52, out: .05 }); [[.12, .5, -.06, .4, .5, -.3, .12, .5, -.36, -.16, .4], [.05, .5, -.16, .36, .47, -.42, .06, .38, -.48, -.26, .26], [.16, .5, .08, .38, .52, .02, .2, .56, -.05, .06, .55], [.16, .48, .28, .32, .44, .45, .08, .34, .47, -.2, .22], [.1, .52, -.02, .42, .5, -.14, .2, .55, -.2, -.04, .52]].forEach(([a, y, x1, y1, z1, x2, y2, z2, x3, y3, z3]) => strand(h, hair, [[a, y, .22], [x1, y1, z1], [x2, y2, z2], [x3, y3, z3]], lock(.12), .45));
      [[-.3, .3, -.3], [.3, .3, -.3], [0, .42, -.36], [-.42, 0, -.18], [.42, 0, -.18], [-.18, -.05, -.46], [.18, -.05, -.46]].forEach(([x, y, z]) => strand(h, hair, [[x * .7, y + .12, z * .7], [x * 1.25, y + .06, z * 1.3], [x * 1.55, y - .28, z * 1.42]], lock(.16), .5)); strand(h, hair, [[.02, .5, 0], [.06, .72, -.08], [.2, .8, -.26]], lock(.1), .5);
      const w = sub(b, .74, 1.2, .52, .1, -.5, -.25), arc = (r1, r2, a) => { const p = []; for (let i = 0; i <= 8; i++) { const t = -a + i / 8 * 2 * a; p.push([cos(t) * r1, sin(t) * r1]); } for (let i = 8; i >= 0; i--) { const t = -a + i / 8 * 2 * a, k = 1 - (abs(t) / a) ** 2; p.push([cos(t) * (r1 - r2 * k) - 0, sin(t) * (r1 - r2 * k * .7)]); } return p; };
      add(w, plate(arc(.78, .24, 1.35), .02, .014), mat("#dfe9f7", .2, .7), -.3, 0, 0); add(w, plate(arc(.62, .08, 1.15), .05, .006), glow("#ff4f8b"), -.3, 0, 0); limb(w, dark(), [0, -.2, 0], [0, .2, 0], .034, .034); for (const s of [-1, 1]) limb(w, silver, [0, s * .2, 0], [.27, s * .28, 0], .026, .03); add(w, ball(.06), glow("#ff4f8b"), .3, 0, 0);
      const moon = add(b, plate(arc(.3, .11, 1.9), .012, .01), glow("#9fd4ff"), 0, 1.92, -.78); moon.scale.setScalar(2.1); moon.rotation.z = 2.4; moon.castShadow = false;
      plinth(f.group, "#9fd4ff"); return f;
    },
    "Kha'Zix"() {
      const group = new T.Group(), body = sub(group, 0, 0, 0), shell = mat("#4b2a86", .28, .15, { clearcoat: 1 }), dk = mat("#27184d", .4, .1, { clearcoat: .6 }), light = mat("#8d4fd0", .28, .1, { clearcoat: 1 }), bone = vinyl("#dcd6c8"), fur = vinyl("#c8762a"), wing = mat("#8fd04a", .25, 0, { side: 2, transparent: true, opacity: .82, clearcoat: 1 });
      const pod = (m, x, y, z, s, rx = 0, ry = 0, rz = 0, p = body) => { const o = add(p, ball(), m, x, y, z, s); o.rotation.set(rx, ry, rz); return o; };
      pod(dk, 0, .92, -.06, [.27, .33, .25], .3); pod(shell, 0, 1.24, .02, [.4, .3, .33], .4); [0, 1, 2].forEach(i => pod(light, 0, 1.06 - i * .14, .17 - i * .035, [.2 - i * .025, .07, .1], .2)); pod(shell, 0, .72, -.16, [.27, .2, .26]);
      [[-.5], [-.78], [-1.02]].forEach(([z], i) => pod(i % 2 ? dk : shell, 0, .66 - i * .06, z, [.22 - i * .045, .19 - i * .04, .22], .15)); cone(body, bone, [0, .5, -1.12], [0, .42, -1.42], .06);
      for (const s of [-1, 1]) {
        limb(body, shell, [s * .22, .74, -.05], [s * .5, .74, .22], .15, .11); limb(body, dk, [s * .5, .74, .22], [s * .48, .34, -.1], .1, .07); limb(body, shell, [s * .48, .34, -.1], [s * .46, .08, .14], .07, .065); cone(body, light, [s * .5, .78, .24], [s * .62, 1.02, .36], .07); [-1, 0, 1].forEach(i => cone(body, bone, [s * .46 + i * .07, .06, .18], [s * .46 + i * .11, .02, .4], .035));
        pod(shell, s * .43, 1.36, 0, [.21, .18, .21], 0, 0, s * .4); [[.48, 1.48, -.06, .66, 1.82, -.2], [.56, 1.4, -.1, .88, 1.62, -.28], [.4, 1.5, -.12, .44, 1.82, -.34]].forEach(q => cone(body, bone, [s * q[0], q[1], q[2]], [s * q[3], q[4], q[5]], .05)); [0, 1, 2, 3].forEach(i => cone(body, fur, [s * (.14 + i * .07), 1.44 - i * .02, -.1], [s * (.17 + i * .1), 1.68 - i * .06, -.26], .05, 8));
        limb(body, dk, [s * .5, 1.32, .02], [s * .84, 1.1, .16], .1, .085); limb(body, shell, [s * .84, 1.1, .16], [s * .78, 1.02, .52], .1, .12);
        add(body, sweep([[s * .8, 1.06, .42], [s * .84, 1.0, .74], [s * .74, .72, 1.02], [s * .52, .36, 1.08]], u => .15 * (1 - u ** 1.6) + .003, .32, V(1, 0, 0)), shell); add(body, sweep([[s * .79, .97, .52], [s * .8, .88, .76], [s * .7, .64, .97], [s * .54, .38, 1.06]], u => .062 * (1 - u ** 2) + .002, .9, V(1, 0, 0)), glow("#d64cff")); cone(body, bone, [s * .86, 1.14, .16], [s * 1.02, 1.34, -.04], .055);
        [[.95, 1.0, .1], [.72, .74, -.1]].forEach(([k, len, t]) => { const g = sub(body, s * .12, 1.36, -.24, -.35, s * .55, -s * (.62 - t * 3)); add(g, plate([[0, 0], [.13 * k, .35], [.2 * k, .8 * len], [.08, 1.18 * len], [-.1 * k, .85 * len], [-.12 * k, .35]], .006, .008, true), wing); [-.05, .03, .1].forEach(x => add(g, sweep([[0, .02, .014], [x * .8, .5 * len, .014], [x, .95 * len, .014]], () => .008, 1, V(0, 0, 1), 10, 6), light)); });
      }
      const head = sub(body, 0, 1.6, .3, .12); add(head, headShape(.42, .38), shell, 0, 0, 0, [.92, .95, 1.05]); add(head, sweep([[0, .1, .18], [0, .38, .02], [0, .55, -.3], [0, .56, -.66]], u => .31 * (1 - u ** 1.7) ** .8 + .004, .72, V(1, 0, 0)), light); add(head, sweep([[0, .2, .3], [0, .44, .06], [0, .64, -.3], [0, .62, -.6]], u => .06 * (1 - u) + .003, 1, V(1, 0, 0)), dk);
      for (const s of [-1, 1]) { const e = sub(head, s * .17, -.01, .315, 0, s * .5, s * .5); add(e, ball(), mat("#120a22", .4), 0, 0, -.008, [.13, .075, .04]); add(e, ball(), glow("#c8ff4a"), 0, 0, .012, [.1, .045, .036]); add(head, sweep([[s * .16, -.2, .24], [s * .22, -.36, .38], [s * .07, -.45, .5]], u => .055 * (1 - u) + .003), bone); add(head, sweep([[s * .16, .18, .28], [s * .32, .5, .36], [s * .5, .74, .2], [s * .66, .72, -.05]], u => .022 * (1 - u) + .006), dk); cone(head, light, [s * .3, .02, -.02], [s * .56, .16, -.2], .09); }
      add(head, sweep([[-.1, -.23, .275], [0, -.26, .315], [.1, -.23, .275]], () => .018), glow("#d64cff"));
      group.scale.setScalar(1.12); plinth(group, "#d64cff"); return { group, body, head };
    },
    Swain() {
      const hair = vinyl("#c9ccd4"), coat = Object.assign(cloth("#1d2a2b"), both), lining = Object.assign(cloth("#7a1420"), both), armor = mat("#474c57", .36, .85), edge = mat("#8b8f9a", .3, .9), demon = mat("#ff3a4d", .3, 0, { emissive: "#c4061e", clearcoat: 1 }), f = human({ skin: "#dcb29c", top: armor, legs: cloth("#1a1a22"), boots: mat("#23262e", .4, .6), arms: [[[-.62, .98, .02], [-.56, .72, .34]], [[.66, 1.06, .1], [.62, 1.34, .46]]], sleeves: cloth("#20242c"), gloves: mat("#15171d", .5), wide: 1.15, jaw: .16, tall: .06 }), { body: b, head: h } = f;
      add(b, lathe([[.37, 1.42], [.44, 1.15], [.47, .8], [.58, .4], [.68, .16]], .62, 2 * PI - 1.24), coat, 0, 0, -.06, [1.1, 1, .92]); add(b, lathe([[.35, 1.42], [.42, 1.15], [.45, .8], [.555, .4], [.65, .17]], .58, 2 * PI - 1.16), lining, 0, 0, -.06, [1.1, 1, .92]);
      add(b, lathe([[.2, 1.4], [.3, 1.55], [.42, 1.74], [.46, 1.78]], .95, 2 * PI - 1.9), coat, 0, 0, -.04); add(b, lathe([[.185, 1.4], [.28, 1.55], [.4, 1.73]], .95, 2 * PI - 1.9), lining, 0, 0, -.04);
      for (const s of [-1, 1]) { add(b, ball(), coat, s * .47, 1.34, -.04, [.25, .17, .24]); const e = add(b, ring(.225, .022), edge, s * .5, 1.31, -.04); e.rotation.set(PI / 2, s * .5, 0); [0, 1, 2, 3].forEach(i => { const q = strand(b, coat, [[s * .4, 1.3 - i * .1, -.34], [s * (.72 - i * .02), 1.22 - i * .2, -.48], [s * (.98 - i * .06), .92 - i * .2, -.5]], lock(.1), .2, V(0, 0, 1)); q.castShadow = true; }); }
      [0, 1, 2].forEach(i => add(b, sweep([[-.27 + i * .02, 1.29 - i * .11, .16], [0, 1.23 - i * .11, .285 - i * .02], [.27 - i * .02, 1.29 - i * .11, .16]], () => .022, .7), edge)); const belt = add(b, ring(.29, .045), mat("#3a2a20", .6), 0, .93, 0, [1.05, .82, 1]); belt.rotation.x = PI / 2; add(b, new T.BoxGeometry(.15, .12, .05), edge, 0, .93, .25); [-.2, .2].forEach(x => add(b, new T.BoxGeometry(.11, .13, .08), mat("#2b211a", .7), x, .9, .21).rotation.y = x * 2);
      // the demon hand
      limb(b, demon, [.655, 1.12, .17], [.62, 1.34, .46], .125, .13); add(b, ball(.15), demon, .62, 1.38, .48); [[-.13, .05, .05], [-.05, .12, .09], [.05, .12, .08], [.14, .05, .02]].forEach(([x, y, z]) => add(b, sweep([[.62 + x * .8, 1.43, .5], [.62 + x * 1.5, 1.6 + y * .5, .54 + z], [.62 + x * 1.1, 1.7 + y, .66 + z]], u => .05 * (1 - u) + .004), demon)); [0, 1, 2].forEach(i => add(b, sweep([[.68, 1.12 + i * .06, .14 + i * .08], [.86, 1.0 + i * .05, .06 + i * .06], [.94, 1.14 + i * .07, -.06 + i * .05]], u => .045 * (1 - u) + .003), demon));
      const cane = sub(b, -.56, .72, .38, 0, 0, .04); limb(cane, mat("#1a1512", .4), [0, -.7, 0], [0, .1, 0], .03, .035); add(cane, ball(), edge, 0, .15, 0, [.06, .06, .075]); cone(cane, edge, [0, .15, .05], [0, .12, .19], .035);
      eyes(h, { iris: "#c4122a", brow: "#8f93a0", tilt: -.42, size: .9, y: -.04 }); nose(h, f.sk).scale.set(.045, .06, .055); mouth(h, "#7a4a44", .018, .075); for (const s of [-1, 1]) add(h, sweep([[s * .1, -.17, front(.1, .17) + .001], [s * .17, -.25, front(.17, .25) - .014], [s * .17, -.33, front(.17, .33) - .026]], u => .009 * sin(u * PI) + .002), mat("#b98a76", .8));
      skull(h, hair, { tip: -.74, out: .035 }); [[-.34, .1], [-.18, .16], [0, .18], [.18, .16], [.34, .1]].forEach(([x, y]) => strand(h, hair, [[x * .85, y + .24, .36], [x * 1.0, y + .42, .1], [x * 1.05, y + .34, -.3], [x * .95, y - .1, -.56], [x * .8, y - .42, -.52]], lock(.135), .5)); for (const s of [-1, 1]) strand(h, mat("#8b8f99", .5), [[s * .46, .2, .2], [s * .53, .0, .08], [s * .5, -.16, .06]], lock(.07), .5);
      // the raven on his shoulder
      const r = sub(b, -.52, 1.52, -.02, 0, .5, 0), k = mat("#14161d", .35, .1, { clearcoat: .8 }); add(r, ball(), k, 0, .16, -.02, [.13, .15, .2]).rotation.x = -.5; add(r, ball(.105), k, 0, .35, .08); cone(r, edge, [0, .34, .15], [0, .29, .33], .04); for (const s of [-1, 1]) { [0, 1, 2].forEach(i => add(r, ball(), glow("#ff2b3f"), s * (.075 - i * .01), .39 - i * .035, .13 + i * .018, .014)); strand(r, k, [[s * .1, .24, .02], [s * .17, .12, -.16], [s * .1, -.02, -.4]], lock(.11), .3, V(1, 0, 0)); limb(r, edge, [s * .05, .04, .02], [s * .05, -.06, .04], .015, .015); } strand(r, k, [[0, .08, -.14], [0, -.02, -.36], [0, -.08, -.52]], () => .07, .25, V(1, 0, 0));
      plinth(f.group, "#ff2b3f"); return f;
    },
  };
  // Bright panels to reflect, so metal and shell look solid
  function studio(r) {
    const s = new T.Scene(), panel = (c, k, x, y, z, w, h) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color: new T.Color(c).multiplyScalar(k), side: 2 })); m.position.set(x, y, z); m.lookAt(0, 0, 0); s.add(m); };
    s.background = new T.Color("#252b3a"); panel("#ffffff", 9, 0, 8, 2, 7, 5); panel("#dfe8ff", 6, -8, 2, 3, 2.5, 8); panel("#ffe9d8", 5, 8, 1, 4, 2, 8); panel("#ffffff", 3, 0, 1, 9, 6, 1.2); panel("#5d86ff", 4, 5, -3, -7, 6, 3);
    const p = new T.PMREMGenerator(r), t = p.fromScene(s, .03).texture; p.dispose(); return t;
  }
  return { studio, make };
}
