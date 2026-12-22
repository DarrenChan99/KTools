// Laser Sheet packing: random sheets packed by the panel's own code, then checked by core/laser.py, which shares no code with it.
//     node tools/check_laser.cjs [JOBS]
const { execFileSync } = require('child_process'), path = require('path');
const ROOT = path.dirname(__dirname), JOBS = +process.argv[2] || 200;
const python = (code, input) => JSON.parse(execFileSync('python3', ['-c', `
import json, sys
sys.path[:0] = [${JSON.stringify(ROOT)}, ${JSON.stringify(path.join(ROOT, 'tools'))}]
from core import laser
import laser_sample
L = laser_sample.lines
parts = laser_sample.sample()[0] + [
    laser.part('Panel', [L((0, 0), (150, 0), (150, 96), (0, 96)), L((28, 22), (100, 22), (100, 74), (28, 74))]),
    laser.part('Gusset', [L((0, 0), (74, 0), (74, 12), (12, 74), (0, 74)), [('C', (11, 11), 2)]]),
    laser.part('Spacer', [[('C', (0, 0), 19)], [('C', (0, 0), 7)]])]
${code}`], { input: input || '', maxBuffer: 1 << 28 }));
const laserPack = require('vm').runInThisContext(require('fs').readFileSync(path.join(ROOT, 'resources/laser_panel/pack.js'), 'utf8') + ';laserPack');
const P = laserPack(python('print(json.dumps([dict(name=p["name"], loops=laser.outline(p)) for p in parts]))'));

let seed = 7;                                            // the same jobs every time
const R = () => (seed = seed * 16807 % 2147483647) / 2147483647;
const jobs = [], bad = [];
let placed = 0, slowest = 0;
for (let k = 0; k < JOBS; k++) {
  const W = 120 + R() * 500, H = 80 + R() * 350;
  const used = Array.from({ length: R() * 6 | 0 }, () => {
    const cx = R() * W, cy = R() * H, n = (3 + (R() * 9 | 0)) * (k % 4 ? 1 : 2);     // every fourth job: drawn round twice
    return Array.from({ length: n }, (_, i) => { const a = i / n * (k % 4 ? 6.283 : 12.566), r = 3 + R() * 70; return [cx + r * Math.cos(a), cy + r * Math.sin(a)]; });
  });
  const q = P.parts.map(() => R() < .3 ? 0 : R() < .15 ? R() * 60 | 0 : R() * 6 | 0), S = { W, H, g: k % 9 ? R() * 6 : 0, used, q, put: [], out: [] };
  const t = Date.now();
  P.pack(S, true);
  slowest = Math.max(slowest, Date.now() - t);
  placed += S.put.length;
  if (S.put.length + S.out.length !== q.reduce((a, b) => a + b, 0)) bad.push(`job ${k}: ${S.put.length} placed and ${S.out.length} left do not add up`);
  if (P.problems(S).some(Boolean)) bad.push(`job ${k}: the panel's own check disagrees`);
  if (S.put.length) jobs.push({ k, sheet: [W, H], gap: S.g, used, poses: P.poses(S) });
}
for (const [k, why] of python('print(json.dumps([[j["k"], w] for j in json.load(sys.stdin) for w in laser.check(parts, j)]))', JSON.stringify(jobs))) bad.push(`job ${k}: ${why}`);
console.log(bad.slice(0, 20).join('\n') || `slowest ${slowest} ms, ${placed} parts placed`);
console.log(`${JOBS} jobs, ${bad.length} problems`);
process.exit(bad.length ? 1 : 0);
