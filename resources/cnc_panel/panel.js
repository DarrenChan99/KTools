// CNC Plate panel: draws the state that commands/cnc_job.py sends. The only message back is "save".
const $ = id => document.getElementById(id), page = $('page'), foot = $('foot'), save = $('save');
const send = (action, data) => window.adsk && adsk.fusionSendData(action, JSON.stringify(data || {}));
const el = (tag, text, cls) => { const e = document.createElement(tag); if (text) e.textContent = text; if (cls) e.className = cls; return e; };
const add = (...nodes) => page.append(...nodes);

const WORDS = ['Pondering', 'Deep in thought', 'Making chips', 'Measuring twice', 'Consulting the end mill', 'Herding plates', 'Spinning up', 'Plotting',
  'Calculating feeds', 'Minding the clamps', 'Counting flutes', 'Untangling toolpaths', 'Chasing burrs', 'Playing plate Tetris', 'Zeroing in', 'Bribing the spindle'];
let left = [], timer = 0;
const fun = () => { if (!left.length) left = [...WORDS].sort(() => Math.random() - .5); return left.pop(); };      // no repeats until all are used

const draw = {
  empty() { add(el('p', 'Press CNC Plate on the Solid tab and pick your plates to start a job.', 'soft')); },
  busy(s) {
    const word = el('h1', fun() + '...'), bar = el('div', '', 'bar');
    word.setAttribute('aria-hidden', 'true');                   // screen readers get the real step below
    bar.append(el('i')); add(word, bar, el('p', s.text));
    timer = setInterval(() => { word.textContent = fun() + '...'; }, 2600);
    add(el('p', 'Leave Fusion alone until the checklist appears. Large jobs can take a few minutes.', 'soft'));
  },
  check(s) {
    add(el('h1', s.name));
    const list = el('ul');
    for (const o of s.ops) { const li = el('li', '', 'op' + (o.bit == 4 ? ' four' : '')); li.append(el('i'), el('span', o.name)); list.append(li); }
    add(list, el('h2', 'Look at the plates, then tick'));
    const ticks = ['Every hole, opening and outline has a blue toolpath', 'Tabs hold each plate on all sides', 'Simulate shows no red'];
    if (s.border) ticks.push(`Every clamp fits inside the ${+(s.border / 25.4).toFixed(2)} in (${+s.border.toFixed(1)} mm) border`);
    const tick = (text, cls) => { const l = el('label'), i = el('input'); i.type = 'checkbox'; i.onchange = ready; l.append(i, el('span', text, cls)); add(l); };
    ticks.forEach(t => tick(t));
    if (s.warnings.length) { add(el('h2', 'Not cut as drawn. Tick if that is fine', 'look')); s.warnings.forEach(w => tick(w)); }
    foot.hidden = false; save.textContent = s.files == 1 ? 'Save cut file' : `Save ${s.files} cut files`; ready();
  },
  saved(s) {
    add(el('h1', 'Saved to Downloads'));
    for (const f of s.files) { const d = el('div', '', 'file'); d.append(el('b', f.name), el('span', `${f.bit}: ${f.cuts}`, 'soft')); add(d); }
    add(el('h2', 'At the machine'));
    const o = el('ol'); s.steps.forEach(t => o.append(el('li', t))); add(o);
    add(el('p', 'First time with this tool? Run each file well above the metal before you cut.', 'look'));
  },
  failed(s) {
    add(el('h1', 'Nothing was saved', 'bad'));
    s.text.split('\n').forEach((t, i) => add(el('p', t, i ? 'soft' : '')));
    if (s.retry) { foot.hidden = false; save.textContent = 'Try saving again'; save.disabled = false; }
  },
};
const ready = () => { save.disabled = [...page.querySelectorAll('input')].some(i => !i.checked); };
save.onclick = () => { save.disabled = true; send('save'); };
window.fusionJavaScriptHandler = { handle(action, data) {
  const d = JSON.parse(data || '{}');
  if (action == 'theme') document.documentElement.dataset.theme = d.name;
  if (action == 'state') { clearInterval(timer); foot.hidden = true; page.textContent = ''; page.scrollTop = 0; draw[d.step](d); }
  return 'OK';
} };
// Fusion adds window.adsk a moment after the page loads
const hello = n => window.adsk ? send('ready') : n && setTimeout(hello, 100, n - 1);
draw.empty(); hello(100);
