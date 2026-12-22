// Draws the Design Review hover picture: node design/art-src/review_toolclip.cjs   (needs Playwright; not used by the add-in)
const {chromium} = require('playwright'), path = require('path');
const tag = (x, y, w, t) => `<rect x="${x}" y="${y}" width="${w}" height="34" rx="6" fill="#fff" stroke="#c0392b" stroke-width="2"/><text x="${x + w / 2}" y="${y + 24}" text-anchor="middle" fill="#a3281f">${t}</text>`;
const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="600" height="400" viewBox="0 0 600 400" font-family="Arial, sans-serif" font-size="20" font-weight="700">
<defs><linearGradient id="b" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#eef2f9"/><stop offset="1" stop-color="#d8e2ee"/></linearGradient>
<linearGradient id="p" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fafbfc"/><stop offset="1" stop-color="#ccd4dc"/></linearGradient>
<linearGradient id="m" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8fcdf5"/><stop offset="1" stop-color="#4fa8e8"/></linearGradient>
<clipPath id="plate"><rect x="50" y="110" width="370" height="220" rx="16"/></clipPath></defs>
<rect width="600" height="400" fill="url(#b)"/>
<path fill="url(#p)" stroke="#56616c" stroke-width="3" fill-rule="evenodd" d="M66 110H404a16 16 0 0 1 16 16V314a16 16 0 0 1-16 16H66a16 16 0 0 1-16-16V126a16 16 0 0 1 16-16Z
M96 210h64a8 8 0 0 1 8 8v74a8 8 0 0 1-8 8H96a8 8 0 0 1-8-8v-74a8 8 0 0 1 8-8Z M184 210h64a8 8 0 0 1 8 8v74a8 8 0 0 1-8 8h-64a8 8 0 0 1-8-8v-74a8 8 0 0 1 8-8Z
M102 155a16 16 0 1 0 32 0a16 16 0 1 0-32 0Z M222 155a16 16 0 1 0 32 0a16 16 0 1 0-32 0Z"/>
<rect x="340" y="170" width="200" height="120" rx="12" fill="url(#m)" stroke="#1a62a0" stroke-width="3"/>
<g clip-path="url(#plate)"><rect x="340" y="170" width="200" height="120" rx="12" fill="#e2574c" fill-opacity=".8" stroke="#a3281f" stroke-width="3"/></g>
<rect x="168" y="214" width="8" height="82" fill="#e2574c"/><circle cx="238" cy="155" r="16" fill="none" stroke="#c0392b" stroke-width="5"/>
<g stroke="#c0392b" stroke-width="2.500" fill="none"><path d="M172 296V348"/><path d="M238 139V74"/><path d="M380 170V74"/></g>
${tag(98, 348, 148, 'Thin: 0.8 mm')}${tag(170, 40, 126, 'Ø4.00 (M4)')}${tag(330, 40, 104, 'Overlap')}</svg>`;
(async () => {
  const b = await chromium.launch(), out = path.join(__dirname, '../../resources/review/');
  for (const [name, s] of [['toolclip.png', .5], ['toolclip@2x.png', 1]]) {
    const p = await b.newPage({viewport: {width: 600 * s, height: 400 * s}});
    await p.setContent(`<body style="margin:0">${svg.replace('width="600" height="400"', `width="${600 * s}" height="${400 * s}" style="display:block"`)}</body>`);
    await p.screenshot({path: out + name});
  }
  await b.close();
})();
