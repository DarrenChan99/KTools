// Laser Sheet panel. Talks to commands/laser_cmd.py: sends ready, settings, pick and save; receives theme, parts, status and saved.
// Arranging is in pack.js. Python checks the layout again with the exact shapes before it writes a file.
(() => {
const $ = i => document.getElementById(i), v = $('v'), IN = 25.4;
const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const count = (n, w) => `${n} ${w}${n == 1 ? '' : 's'}`;
const send = (action, data) => window.adsk?.fusionSendData ? adsk.fusionSendData(action, JSON.stringify(data || {})) : console.log(action, JSON.stringify(data || {}));

let P = null;                                              // the picked parts with their packing functions
let S = { W: 501.65, H: 279.4, g: 2, name: '', q: [], used: [], put: [], out: [] };
let sel = null, tool = 'box', unit = 'in', warnings = [], told = null, busy = false, past = [], next = [], drag = null, pts = null, mouse = null, pick = 0, down = null, job = null;
const box = laserPack([]).box;

// ---- words while it works, only seen when that takes a while
const WORDS = ['Pondering', 'Deep in thought', 'Chopping', 'Proofing', 'Measuring twice', 'Playing wood Tetris', 'Sniffing sawdust', 'Asking the plywood nicely', 'Squinting at scraps', 'Warming up the pew pew',
  'Counting splinters', 'Rotating it in my head', 'Avoiding the holes', 'Scooting things over', 'Reading the grain', 'Branching out'];
let left = [], word = '', since = -1e9;
const fun = () => { if (performance.now() - since > 1800) { if (!left.length) left = [...WORDS].sort(() => Math.random() - .5); word = left.pop(); since = performance.now(); } return word; };

// ---- undo
const mark = () => { past.push(JSON.stringify(S)); if (past.length > 80) past.shift(); next = []; told = null; };
const swap = (a, b) => { if (!a.length) return; b.push(JSON.stringify(S)); S = JSON.parse(a.pop()); sel = pts = drag = told = job = null; settings(); if (S.todo) again(); show(); };
const settings = () => send('settings', { sheet: [S.W, S.H], gap: S.g });

// ---- lengths: plain numbers use the shown unit; "3 in" or "40 mm" always work
const read = (s, plain) => parseFloat(s) * (/mm/i.test(s) ? 1 : /cm/i.test(s) ? 10 : /in|"/i.test(s) ? IN : plain);
const len = n => unit == 'in' ? +(n / IN).toFixed(2) + ' in' : +n.toFixed(1) + ' mm';

// ---- drawing
const ICON = { sel: 'M4 2l9 7-4 .6 2.300 4.500-2 1-2.300-4.600L4 13.500z', box: 'M2.500 4h12v9h-12z', shape: 'M3 12L5 4l6-1.500 3.500 5L11 14z', undo: 'M6 3L2.500 6.500 6 10M3 6.500h7a4 4 0 010 8H7',
  redo: 'M11 3l3.500 3.500L11 10M14 6.500H7a4 4 0 000 8h3', pack: 'M2.500 2.500h5v12h-5zM9.500 2.500h5v5h-5zM9.500 9.500h5v5h-5z' };
const g = k => `<svg viewBox="0 0 17 17" aria-hidden="true"><path d="${ICON[k]}"/></svg>`;
const paths = new WeakMap(), d = L => { let t = paths.get(L); if (!t) paths.set(L, t = L.map(l => 'M' + l.map(p => p[0].toFixed(2) + ' ' + p[1].toFixed(2)).join('L') + 'Z').join('')); return t; };
// Change only the shapes that differ from last time: redrawing hundreds of parts for every mouse move is slow.
const drawn = {}, layer = (id, items) => {
  const was = drawn[id] || [], el = $(id);
  while (el.children.length > items.length) el.lastChild.remove();
  const n = el.children.length;
  for (let j = 0; j < n; j++) if (was[j] !== items[j]) el.children[j].outerHTML = items[j];
  if (items.length > n) el.insertAdjacentHTML('beforeend', items.slice(n).join(''));
  drawn[id] = items;
};
let frame = 0;
const soon = () => { frame ||= requestAnimationFrame(() => { frame = 0; draw(); }); };
const scale = () => Math.max(S.W, S.H * 1.5) / 500;
const draw = () => {
  const k = scale(), M = 20 * k, put = job ? job.J.put : S.put, bad = P && !job ? P.problems(S) : [], T = (x, y, t, q = '') => `<text style="font-size:${9 * k}px" x="${x}" y="${y}" ${q}>${t}</text>`;
  v.classList.toggle('draw', tool != 'sel');
  let h = `<defs><pattern id="hx" width="${7 * k}" height="${7 * k}" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="${7 * k}" height="${7 * k}" fill="#c9ced3"/><path d="M0 0V${7 * k}" stroke="#a3abb3" stroke-width="${1.5 * k}"/></pattern></defs><rect class="wood" width="${S.W}" height="${S.H}" stroke-width="${k}"/>`;
  // rulers: about 20 numbers at most
  const one = unit == 'in' ? IN : 1, every = [1, 2, 5, 10, 20, 50, 100, 200, 500].find(n => Math.max(S.W, S.H) / (n * one) <= 26) || 1000;
  const ticks = (n, hz) => { let o = ''; for (let i = 0; i * every * one <= n + .01; i++) { const p = i * every * one; o += `<path stroke="var(--deskink)" stroke-width="${.7 * k}" d="${hz ? `M${p} ${-2 * k}v${-4 * k}` : `M${-2 * k} ${p}h${-4 * k}`}"/>` + (hz ? T(p, -8 * k, i * every, 'text-anchor="middle"') : T(-8 * k, p + 3 * k, i * every, 'text-anchor="end"')); } return o; };
  h += ticks(S.W, 1) + ticks(S.H, 0);
  const on = (kind, j) => sel?.k == kind && sel.j == j;
  const used = S.used.map((u, j) => `<path class="gone ${on('u', j) ? 'on' : ''}" data-u="${j}" stroke-width="${(on('u', j) ? 2.4 : 1) * k}" d="${d([u])}"/>`), back = h;
  const parts = put.map((p, j) => `<path class="part ${bad[j] ? 'no' : on('p', j) ? 'on' : ''}" data-p="${j}" stroke-width="${(on('p', j) ? 2 : 1.1) * k}" d="${d(P.at(p))}"/>`);
  h = '';
  if (sel?.k == 'u' && S.used[sel.j]) {
    const [a, b, c, e] = box(S.used[sel.j]), s = 9 * k;
    h += [[a, b], [c, b], [c, e], [a, e]].map(([x, y], i) => `<rect class="h ${i % 2 ? 'x' : ''}" data-h="${i}" x="${x - s / 2}" y="${y - s / 2}" width="${s}" height="${s}" stroke-width="${1.5 * k}"/>`).join('');
  }
  if (drag?.k == 'box' && mouse) {
    const [a, b, c, e] = box([drag.a, mouse]), t = `${len(c - a)} × ${len(e - b)}`, w = t.length * 5 * k + 10 * k, x = Math.min(c + 6 * k, S.W - w), y = Math.min(e + 6 * k, S.H - 14 * k);
    h += `<rect x="${a}" y="${b}" width="${c - a}" height="${e - b}" fill="url(#hx)" stroke="var(--blue)" stroke-width="${2 * k}"/><rect x="${x}" y="${y}" width="${w}" height="${14 * k}" rx="${2 * k}" fill="var(--panel)" stroke="var(--blue)" stroke-width="${.6 * k}"/>` + T(x + 5 * k, y + 10 * k, t, 'class="n"');
  }
  if (pts) {
    const near = pts.length > 2 && mouse && Math.hypot(mouse[0] - pts[0][0], mouse[1] - pts[0][1]) < 9 * k;
    h += `<path d="M${[...pts, ...(mouse && !drag ? [mouse] : [])].map(p => p.join(' ')).join('L')}" fill="#a3abb3" fill-opacity=".6" stroke="var(--blue)" stroke-width="${2 * k}"/><circle cx="${pts[0][0]}" cy="${pts[0][1]}" r="${(near ? 6 : 4) * k}" fill="${near ? 'var(--blue)' : 'var(--panel)'}" stroke="var(--blue)" stroke-width="${1.5 * k}"/>`;
  }
  v.setAttribute('viewBox', `${-M - 4 * k} ${-M} ${S.W + M + 14 * k} ${S.H + M + 8 * k}`);
  if (drawn.back !== back) $('back').innerHTML = drawn.back = back;
  layer('used', used); layer('parts', parts); $('top').innerHTML = h;
};

const thumb = i => { const t = P.turned(i, 0), m = Math.max(t.w, t.h); return `<svg viewBox="${(t.w - m) / 2 - m / 20} ${(t.h - m) / 2 - m / 20} ${m * 1.1} ${m * 1.1}" aria-hidden="true"><path class="part" style="cursor:default" stroke-width="${m / 28}" d="${d(t.L)}"/></svg>`; };
const HINT = { sel: 'Drag a part or used area to move it. Press R to turn a part, Delete to remove.', box: 'Drag a box over wood that is already gone. Click a part or area to select it, then drag to move it.',
  shape: 'Draw around the gone wood in one stroke, or click each corner and finish on the first one.' };
const status = bad => {
  if (job) return ['', `${fun()}...  ${job.J.put.length} of ${S.q.reduce((a, b) => a + b, 0)} placed`];
  if (busy) return ['', fun() + '...'];
  if (told) return [told.bad ? 'bad' : told.busy ? '' : 'ok', told.text];
  if (!P) return ['', fun() + '...'];                      // the parts are on their way from Fusion
  if (bad.length) return ['bad', `${count(bad.length, 'part')} in red: ${[...new Set(bad)].join(', ')}. Move ${bad.length == 1 ? 'it' : 'them'} or press Arrange again.`];
  if (S.out.length) return ['bad', `${count(S.out.length, 'part')} won't fit on this wood.`];
  return ['', S.put.length ? (S.put.length == 1 ? 'The part fits.' : `All ${S.put.length} parts fit.`) : 'No parts yet. Add copies.'];
};
const ready = bad => S.put.length && !bad.length && !busy && !job;
const footer = (cls, text) => { const s = document.querySelector('[role=status]'); s.className = 'say ' + cls; s.toggleAttribute('data-working', !!(job || busy)); s.textContent = text; };
const panels = () => {
  const a = document.activeElement, focus = a?.id, bad = P && !job ? P.problems(S).filter(Boolean) : [];
  if (a?.matches?.('input') && a.value !== a.defaultValue) {     // someone is typing: leave the fields alone, they are redrawn when that is done
    footer(...status(bad)); $('save').disabled = !ready(bad); return;
  }
  const F = (id, l, n) => `<label>${l}<input id="${id}" value="${esc(len(n))}" autocomplete="off"></label>`;
  $('bar').innerHTML = [['sel', 'Move'], ['box', 'Used box'], ['shape', 'Used shape']].map(([k, n]) => `<button class="b" id="t-${k}" data-tool="${k}" aria-pressed="${tool == k}">${g(k)}${n}</button>`).join('') +
    `<span class="gap"></span><button class="b" id="undo" aria-label="Undo" title="Undo" ${past.length ? '' : 'disabled'}>${g('undo')}</button><button class="b" id="redo" aria-label="Redo" title="Redo" ${next.length ? '' : 'disabled'}>${g('redo')}</button><button class="b" id="pack" title="Pack every part again, including ones you moved" ${P ? '' : 'disabled'}>${g('pack')}Arrange again</button>`;
  $('hint').textContent = HINT[tool];
  let h = warnings.map(w => `<div class="say warn">${esc(w)}</div>`).join('');
  if (sel?.k == 'u' && S.used[sel.j]) {
    const [a, b, c, e] = box(S.used[sel.j]);
    h += `<section><h3>Used area</h3><div class="two">${F('ux', 'From left', a)}${F('uy', 'From top', b)}${F('uw', 'Width', c - a)}${F('uh', 'Height', e - b)}</div><div class="row"><button class="b" id="del">Delete</button></div></section>`;
  } else if (sel?.k == 'p' && S.put[sel.j]) {
    const p = S.put[sel.j];
    h += `<section><h3>${esc(P.parts[p.i].name)}</h3><div class="two">${F('px', 'From left', p.x)}${F('py', 'From top', p.y)}</div><div class="row"><button class="b" id="turn">Turn 90°</button><button class="b" id="del">Remove</button></div></section>`;
  }
  h += `<section><h3>Wood</h3><div class="two">${F('W', 'Width', S.W)}${F('H', 'Height', S.H)}</div><div class="two"><label>Gap<input id="g" value="${+S.g.toFixed(2)} mm" autocomplete="off"></label><label>Units<button class="b" id="unit" style="min-height:31px">${unit == 'in' ? 'Inches' : 'Millimeters'}</button></label></div></section>`;
  if (P) h += `<section><h3>Copies</h3>${P.parts.map((p, i) => { const o = S.out.filter(x => x == i).length, n = esc(p.name); return `<div class="p">${thumb(i)}<span>${n}${o ? `<small>${o} won't fit</small>` : ''}</span><span class="q"><button id="m${i}" data-q="${i}" data-d="-1" aria-label="One fewer ${n}">−</button><input id="c${i}" inputmode="numeric" maxlength="4" value="${S.q[i]}" aria-label="Copies of ${n}" autocomplete="off"><button id="a${i}" data-q="${i}" data-d="1" aria-label="One more ${n}">+</button></span></div>`; }).join('')}</section>`;
  const [cls, text] = status(bad), all = S.put.length + S.out.length;
  $('side').innerHTML = h;
  $('foot').innerHTML = `<div class="say ${cls}" role="status" ${job || busy ? 'data-working' : ''} aria-live="${job || busy ? 'off' : 'polite'}">${esc(text)}</div><label>File<input id="name" value="${esc(S.name)}" placeholder="laser sheet" autocomplete="off"></label><button class="b" id="pick">Pick parts</button><button class="b go" id="save" ${ready(bad) ? '' : 'disabled'}>${S.out.length && !job ? `Save ${S.put.length} of ${all} parts` : 'Save DXF'}</button>`;
  if (focus) $(focus)?.focus();
};
const show = () => { panels(); draw(); };

// ---- edits
// Quick jobs finish before the next frame. Longer ones run in slices, and the parts land on the sheet as they are placed.
const SLICE = 24;
const again = all => {
  job = null;
  if (!P) return;
  S.todo = all || S.todo == 2 ? 2 : 1;                     // kept in the undo steps: a layout that was not finished is made again
  const p = sel?.k == 'p' ? S.put[sel.j] : null, me = { it: P.packing(S, S.todo == 2), J: null, p };
  if (p) sel = null;
  if (slice(me)) return;
  job = me; since = -1e9;
  let seen = performance.now();
  requestAnimationFrame(function go() {
    if (job !== me) return;                                // something changed: a newer job took over
    if (slice(me)) { job = null; return show(); }
    if (performance.now() - seen > 120) { seen = performance.now(); footer(...status([])); draw(); }
    requestAnimationFrame(go);
  });
};
const slice = me => {
  const end = performance.now() + SLICE;
  let n;
  do n = me.it.next(); while (!n.done && performance.now() < end);
  me.J = n.value;
  if (!n.done) return false;
  S.put = me.J.put; S.out = me.J.out; delete S.todo;
  if (me.p && !sel) { const j = S.put.indexOf(me.p); sel = j < 0 ? null : { k: 'p', j }; }
  return true;
};
const fit = (j, x, y, w, h) => { const [a, b, c, e] = box(S.used[j]); S.used[j] = S.used[j].map(p => [x + (p[0] - a) * w / (c - a || 1), y + (p[1] - b) * h / (e - b || 1)]); };
const remove = () => { if (!sel) return; mark(); if (sel.k == 'u') S.used.splice(sel.j, 1); else { S.q[S.put[sel.j].i]--; S.put.splice(sel.j, 1); } sel = null; again(); show(); };
const turn = () => { if (sel?.k != 'p') return; mark(); const p = S.put[sel.j], o = P.turned(p.i, p.a); p.a = (p.a + 90) % 360; const n = P.turned(p.i, p.a); p.x += (o.w - n.w) / 2; p.y += (o.h - n.h) / 2; p.pin = 1; show(); };
const addUsed = u => { const [a, b, c, e] = box(u); if (c - a < 1 || e - b < 1) return; mark(); S.used.push(u); sel = { k: 'u', j: S.used.length - 1 }; again(); };
const close = () => { const p = pts; pts = null; if (p?.length > 2) addUsed(p); show(); };
const xy = e => {                                          // drawing snaps to the edge of the wood
  const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(v.getScreenCTM().inverse()), s = (n, m) => n < 5 ? 0 : n > m - 5 ? m : n;
  return tool == 'sel' || drag?.k == 'move' ? [p.x, p.y] : [s(p.x, S.W), s(p.y, S.H)];
};
v.onpointerdown = e => {
  if (e.button) return;
  document.activeElement?.blur(); v.setPointerCapture(e.pointerId);
  const t = e.target.dataset, m = mouse = xy(e), hit = t.p && !job ? { k: 'p', j: +t.p } : t.u ? { k: 'u', j: +t.u } : null;
  if (t.h && !pts) { drag = { k: 'size', c: +t.h, j: sel.j, b: box(S.used[sel.j]) }; return; }
  if (tool == 'shape') {
    if (pts?.length > 2 && Math.hypot(m[0] - pts[0][0], m[1] - pts[0][1]) < 9 * scale()) return close();
    if (pts) pts.push(m); else pts = [m];
    drag = { k: 'pen', n: 0 }; draw(); return;
  }
  if (tool == 'box' && !(hit && sel && hit.k == sel.k && hit.j == sel.j)) { drag = { k: 'box', a: m, hit }; return; }
  sel = hit;
  if (hit) drag = { k: 'move', m: [e.clientX, e.clientY], from: new DOMPoint(e.clientX, e.clientY).matrixTransform(v.getScreenCTM().inverse()), o: JSON.parse(JSON.stringify(hit.k == 'p' ? S.put[hit.j] : S.used[hit.j])) };
  show();
};
v.onpointermove = e => {
  const m = mouse = xy(e);
  if (!drag) { if (pts) soon(); return; }
  if (drag.k == 'pen') { const l = pts[pts.length - 1]; if (Math.hypot(m[0] - l[0], m[1] - l[1]) > 2 * scale()) { pts.push(m); drag.n++; } }
  if (drag.k == 'move') {
    if (!drag.on) { if (Math.hypot(e.clientX - drag.m[0], e.clientY - drag.m[1]) < 3) return; drag.on = 1; mark(); }
    const dx = m[0] - drag.from.x, dy = m[1] - drag.from.y;
    if (sel.k == 'p') Object.assign(S.put[sel.j], { x: drag.o.x + dx, y: drag.o.y + dy, pin: 1 }); else S.used[sel.j] = drag.o.map(p => [p[0] + dx, p[1] + dy]);
  }
  if (drag.k == 'size') {
    if (!drag.on) { drag.on = 1; mark(); }
    const [a, b, c, f] = drag.b, l = drag.c == 0 || drag.c == 3, t = drag.c < 2, x0 = l ? Math.min(m[0], c - 1) : a, x1 = l ? c : Math.max(m[0], a + 1), y0 = t ? Math.min(m[1], f - 1) : b, y1 = t ? f : Math.max(m[1], b + 1);
    fit(drag.j, x0, y0, x1 - x0, y1 - y0);
  }
  soon();
};
v.onpointerup = () => {
  const D = drag; drag = null;
  if (!D) return;
  if (D.k == 'box') { const [a, b, c, e] = box([D.a, mouse]); if (c - a < 1 || e - b < 1) sel = D.hit; else addUsed([[a, b], [c, b], [c, e], [a, e]]); }
  else if (D.k == 'pen') { if (D.n > 5) return close(); draw(); return; }
  else if (D.on && (D.k == 'size' || sel.k == 'u')) again();
  show();
};
v.onpointercancel = () => { drag = pts = null; show(); };

// Leaving a field redraws the button under the mouse, and the browser then drops the click: press the new button instead.
// Save only goes ahead when the layout is still the one that was on screen.
document.body.addEventListener('pointerdown', e => { const b = e.target.closest('button'); down = b && { b, put: JSON.stringify(S.put) }; }, true);
document.body.addEventListener('pointerup', e => {
  const D = down, b = document.elementFromPoint(e.clientX, e.clientY)?.closest('button'); down = null;
  if (D && !D.b.isConnected && b?.id == D.b.id && (b.id != 'save' || JSON.stringify(S.put) == D.put)) b.click();
}, true);
document.body.onclick = e => {
  const b = e.target.closest('button'), i = b?.id;
  if (!b) return;
  if (b.dataset.tool) { tool = b.dataset.tool; pts = null; show(); }
  else if (b.dataset.q) { const k = +b.dataset.q, n = S.q[k] + +b.dataset.d; if (n < 0) return; mark(); S.q[k] = n; again(); show(); }
  else if (i == 'undo') swap(past, next); else if (i == 'redo') swap(next, past);
  else if (i == 'pack') { mark(); sel = null; again(true); show(); }
  else if (i == 'del') remove(); else if (i == 'turn') turn();
  else if (i == 'unit') { unit = unit == 'in' ? 'mm' : 'in'; show(); }
  else if (i == 'pick') send('pick');
  else if (i == 'save') { busy = true; told = null; since = -1e9; panels(); send('save', { pick, name: S.name, sheet: [S.W, S.H], gap: S.g, used: S.used, poses: P.poses(S) }); }
};
document.body.onchange = e => {
  const i = e.target.id, t = e.target.value;
  if (i == 'name') { S.name = t; told = null; return panels(); }
  if (/^c\d/.test(i)) { const n = parseInt(t, 10); if (n >= 0) { mark(); S.q[+i.slice(1)] = n; again(); } return show(); }
  const n = read(t, i == 'g' ? 1 : unit == 'in' ? IN : 1), least = { W: 20, H: 20, uw: 1, uh: 1 }[i] ?? 0;
  if (!(n >= least) || n > 3000 || (i == 'g' && n > 50)) return show();
  mark();
  if (i == 'W' || i == 'H' || i == 'g') { S[i] = n; settings(); }
  else if (i[0] == 'u') { const [a, b, c, f] = box(S.used[sel.j]), r = { ux: a, uy: b, uw: c - a, uh: f - b }; r[i] = n; fit(sel.j, r.ux, r.uy, r.uw, r.uh); }
  else { const p = S.put[sel.j]; p[i[1]] = n; p.pin = 1; return show(); }
  again(); show();
};
document.body.addEventListener('focusin', e => { if (/^c\d/.test(e.target.id)) e.target.select(); });
addEventListener('keydown', e => {
  if (e.target.matches('input')) { if (e.key == 'Enter') e.target.blur(); return; }
  const k = e.key.toLowerCase(), cmd = e.ctrlKey || e.metaKey;
  if (cmd && k == 'z') { e.preventDefault(); e.shiftKey ? swap(next, past) : swap(past, next); }
  else if (cmd && k == 'y') { e.preventDefault(); swap(next, past); }
  else if (cmd) return;
  else if (k == 'escape') { pts = drag = sel = null; show(); }
  else if (k == 'enter' && pts) { e.preventDefault(); close(); }
  else if (sel && (k == 'delete' || k == 'backspace')) { e.preventDefault(); remove(); }
  else if (sel && k == 'r') turn();
  else if (sel?.k == 'p' && k.startsWith('arrow')) { e.preventDefault(); mark(); const s = e.shiftKey ? 10 : 1, p = S.put[sel.j]; p.x += s * ((k == 'arrowright') - (k == 'arrowleft')); p.y += s * ((k == 'arrowdown') - (k == 'arrowup')); p.pin = 1; show(); }
});

// ---- from Python
let first = true;
const FROM = {
  theme: x => document.documentElement.dataset.theme = x.name,
  parts: x => {                                            // picking again keeps the wood and its used areas
    pick = x.pick;
    job = null; delete S.todo; P = laserPack(x.parts); warnings = x.warnings || [];
    if (first) { [S.W, S.H] = x.sheet; S.g = x.gap; first = false; }
    Object.assign(S, { q: x.parts.map(p => p.copies), put: [], out: [] });
    past = []; next = []; sel = pts = drag = told = null; busy = false;
    again(true); show();
  },
  status: x => { busy = !!x.busy; told = x.text ? { text: x.text, bad: x.error, busy: x.busy } : null; show(); },
  saved: x => { busy = false; told = { text: `Saved "${x.file}" to Downloads: ${count(x.count, 'part')}.${x.note ? ' ' + x.note : ''}` }; show(); },
};
window.fusionJavaScriptHandler = { handle(action, data) { try { FROM[action]?.(JSON.parse(data || '{}')); } catch (err) { console.error(err); } return 'OK'; } };
show();
// Fusion adds window.adsk a moment after the page loads
(function hello(n) { if (window.adsk?.fusionSendData || n > 40) send('ready'); else setTimeout(hello, 50, n + 1); })(0);
})();
