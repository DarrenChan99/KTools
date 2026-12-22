// Laser Sheet: arranging parts on a sheet. No page code here, so tools/check_laser.cjs can run it in Node.
// Everything is mm, x right, y down. State S: W, H (sheet), g (gap), used (polygons), q (copies of each part),
// put ({i, a, x, y, pin}: part, degrees, left and top of its box, moved by hand), out (parts that do not fit).
function laserPack(parts) {
  const EPS = .01, memo = {}, probe = {}, shapes = new WeakMap(), boxes = new WeakMap();
  const box = L => { let a = 1e9, b = 1e9, c = -1e9, d = -1e9; for (const [x, y] of L) { a = Math.min(a, x); b = Math.min(b, y); c = Math.max(c, x); d = Math.max(d, y); } return [a, b, c, d]; };
  const kept = l => { let b = boxes.get(l); if (!b) boxes.set(l, b = box(l)); return b; };

  // a part turned about its own 0, 0, then moved so its box starts at 0, 0; ox and oy are that move
  const turned = (i, a) => memo[i + '/' + a] ??= (() => {
    const t = a * Math.PI / 180, c = Math.cos(t), s = Math.sin(t), L = parts[i].loops.map(l => l.map(([x, y]) => [x * c - y * s, x * s + y * c])), [x0, y0, x1, y1] = box(L[0]);
    return { L: L.map(l => l.map(([x, y]) => [x - x0, y - y0])), w: x1 - x0, h: y1 - y0, ox: x0, oy: y0 };
  })();
  const at = p => {
    const k = [p.i, p.a, p.x, p.y].join('/'); let c = shapes.get(p);
    if (c?.k != k) shapes.set(p, c = { k, L: turned(p.i, p.a).L.map(l => l.map(([x, y]) => [x + p.x, y + p.y])) });
    return c.L;
  };

  // ---- distances
  const pd = (p, a, b) => { const dx = b[0] - a[0], dy = b[1] - a[1], q = dx * dx + dy * dy, t = q ? Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / q)) : 0; return Math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy); };
  const side = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const sd = (a, b, c, d) => side(a, b, c) * side(a, b, d) < 0 && side(c, d, a) * side(c, d, b) < 0 ? 0 : Math.min(pd(a, c, d), pd(b, c, d), pd(c, a, b), pd(d, a, b));
  // one loop alone counts turns, so an area drawn round twice in one stroke is still filled, as it is shown
  const inside = (L, p) => { let n = 0, w = 0; for (const l of L) for (let i = 0, j = l.length - 1; i < l.length; j = i++) { const a = l[i], b = l[j]; if (a[1] > p[1] != b[1] > p[1] && p[0] < (b[0] - a[0]) * (p[1] - a[1]) / (b[1] - a[1]) + a[0]) { n++; w += a[1] > b[1] ? 1 : -1; } } return L.length > 1 ? n % 2 == 1 : w != 0; };
  // true when A's material comes within g of B's; a part may lie inside another part's opening
  const hits = (A, B, g) => {
    const a = kept(A[0]), b = kept(B[0]);
    if (a[0] > b[2] + g || b[0] > a[2] + g || a[1] > b[3] + g || b[1] > a[3] + g) return false;
    for (const l of A) for (let i = 0, j = l.length - 1; i < l.length; j = i++) {
      const p = l[j], q = l[i], x0 = Math.min(p[0], q[0]) - g, x1 = Math.max(p[0], q[0]) + g, y0 = Math.min(p[1], q[1]) - g, y1 = Math.max(p[1], q[1]) + g;
      if (x0 > b[2] || x1 < b[0] || y0 > b[3] || y1 < b[1]) continue;
      for (const m of B) for (let u = 0, w = m.length - 1; u < m.length; w = u++) {
        const c = m[w], d = m[u];
        if (Math.min(c[0], d[0]) > x1 || Math.max(c[0], d[0]) < x0 || Math.min(c[1], d[1]) > y1 || Math.max(c[1], d[1]) < y0) continue;
        if (sd(p, q, c, d) < g) return true;
      }
    }
    return inside(B, A[0][0]) || inside(A, B[0][0]);
  };
  const need = S => Math.max(EPS * 2, S.g - EPS);        // never 0: core/laser.py refuses parts that touch
  const wrong = (p, S, others) => {
    const g = need(S), t = turned(p.i, p.a), A = at(p);
    return p.x < g || p.y < g || p.x + t.w > S.W - g || p.y + t.h > S.H - g ? 'off the wood' : S.used.some(u => hits(A, [u], g)) ? 'on a used area' :
      (others || S.put).some(o => o !== p && hits(A, at(o), g)) ? 'too close to another part' : '';
  };

  // ---- packing: a 1 mm map of what is taken; biggest part first, pushed left so the leftover wood stays in one piece
  const points = (i, a) => probe[i + '/' + a] ??= (() => {
    const { L, w, h } = turned(i, a), o = [];
    for (const l of L) l.forEach((p, k) => { const q = l[(k + 1) % l.length], n = Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) / 2.5); for (let t = 0; t < n; t++) o.push([p[0] + (q[0] - p[0]) * t / n, p[1] + (q[1] - p[1]) * t / n]); });
    for (let x = 3; x < w; x += 4) for (let y = 3; y < h; y += 4) if (inside(L, [x, y])) o.push([x, y]);
    // points far apart first, so a bad spot is rejected quickly
    return o.map((p, k) => [k * 7919 % o.length, p]).sort((a, b) => a[0] - b[0]).map(e => e[1].map(Math.round));
  })();
  // A generator: it stops often, so the page can stay smooth on a slow computer. J.put grows while it works.
  function* packing(S, all) {
    const J = { ...S, used: [...S.used], put: [], out: [] }, keep = J.put;
    if (!all) for (const p of S.put) if (p.pin && keep.filter(k => k.i == p.i).length < S.q[p.i] && !wrong(p, J)) keep.push(p);
    const W = Math.ceil(S.W) + 1, H = Math.ceil(S.H) + 1, map = new Uint8Array(W * H), r = S.g + .8, m0 = Math.max(1, Math.ceil(S.g));
    const stamp = L => {
      // the edges first, then row by row: between two marked cells everything is inside or everything is outside
      const [a, b, c, d] = box(L[0]), X = Math.max(0, Math.floor(a - r)), Y = Math.max(0, Math.floor(b - r)), X1 = Math.min(W - 1, Math.floor(c + r)), Y1 = Math.min(H - 1, Math.floor(d + r)), w = X1 - X + 1;
      if (w < 1 || Y1 < Y) return;
      const now = new Uint8Array(w * (Y1 - Y + 1));
      for (const l of L) for (let i = 0, j = l.length - 1; i < l.length; j = i++) {
        const p = l[j], q = l[i], x0 = Math.max(X, Math.floor(Math.min(p[0], q[0]) - r)), x1 = Math.min(X1, Math.max(p[0], q[0]) + r), y1 = Math.min(Y1, Math.max(p[1], q[1]) + r);
        for (let y = Math.max(Y, Math.floor(Math.min(p[1], q[1]) - r)); y <= y1; y++) for (let x = x0; x <= x1; x++) { const k = (y - Y) * w + x - X; if (!now[k] && pd([x, y], p, q) < r) now[k] = 1; }
      }
      for (let y = Y; y <= Y1; y++) for (let x = X, fill = 0, ask = true; x <= X1; x++) {
        if (now[(y - Y) * w + x - X]) { map[y * W + x] = 1; ask = true; continue; }
        if (ask) { fill = inside(L, [x, y]); ask = false; }
        if (fill) map[y * W + x] = 1;
      }
    };
    for (const u of J.used) { stamp([u]); yield J; }
    for (const p of [...keep]) { stamp(at(p)); yield J; }
    const todo = [], size = i => { const t = turned(i, 0); return t.w * t.h; }, full = new Set(), from = {};
    S.q.forEach((q, i) => { for (let k = keep.filter(p => p.i == i).length; k < q; k++) todo.push(i); });
    todo.sort((a, b) => size(b) - size(a) || a - b);
    for (const i of todo) {
      if (full.has(i)) { J.out.push(i); continue; }
      let best = null;
      for (const a of [0, 90, 180, 270]) {
        const t = turned(i, a), pt = points(i, a), mx = S.W - S.g - t.w, my = S.H - S.g - t.h, key = i + '/' + a;
        let x = from[key] ?? m0;                           // the map only fills up, so a repeat starts where the last one landed
        scan: for (; x <= mx && (!best || x + t.w < best.e - .5); x++) {
          yield J;
          spot: for (let y = m0; y <= my; y++) {
            for (const [u, v] of pt) if (map[(y + v) * W + x + u]) continue spot;
            const p = { i, a, x, y };
            if (wrong(p, J)) continue;
            best = { e: x + t.w, p }; break scan;
          }
        }
        from[key] = x;
      }
      if (best) { J.put.push(best.p); stamp(at(best.p)); } else { full.add(i); J.out.push(i); }
    }
    return J;
  }
  const pack = (S, all) => { const it = packing(S, all); let n; do n = it.next(); while (!n.done); S.put = n.value.put; S.out = n.value.out; };

  // ---- what is wrong with each part. While one is dragged the others stay put, so pairs that did not change are remembered.
  const pairs = new WeakMap(), touch = (A, B, key, g) => {
    let m = pairs.get(A); if (!m) pairs.set(A, m = new WeakMap());
    let c = m.get(key); if (c?.g !== g) m.set(key, c = { g, hit: hits(A, B, g) });
    return c.hit;
  };
  const problems = S => {
    const g = need(S), all = S.put.map((p, j) => { const L = at(p); return { p, j, L, b: kept(L[0]) }; }), out = all.map(({ p, L }) => {
      const t = turned(p.i, p.a);
      return p.x < g || p.y < g || p.x + t.w > S.W - g || p.y + t.h > S.H - g ? 'off the wood' : S.used.some(u => touch(L, [u], u, g)) ? 'on a used area' : '';
    });
    all.sort((a, b) => a.b[0] - b.b[0]);                   // left to right: stop at the first part that starts too far right
    all.forEach((a, k) => { for (let n = k + 1; n < all.length && all[n].b[0] <= a.b[2] + g; n++) {
      const b = all[n];
      if (b.b[1] > a.b[3] + g || a.b[1] > b.b[3] + g || (out[a.j] && out[b.j]) || !touch(a.L, b.L, b.L, g)) continue;
      out[a.j] ||= 'too close to another part'; out[b.j] ||= 'too close to another part';
    } });
    return out;
  };
  return { parts, box, turned, at, wrong, pack, packing, problems,
    // for core/laser.py: turn about the part's own 0, 0, then move
    poses: S => S.put.map(p => { const t = turned(p.i, p.a); return [p.i, p.x - t.ox, p.y - t.oy, p.a]; }) };
}
