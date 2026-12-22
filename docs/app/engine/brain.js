// Geometry for the brain-shaped point cloud and for the spiral galaxy.
// A port of brainplug/brain.py: x = left/right, y = up, z = front (+) / back (-).

const HEMISPHERES = [[[-0.30, 0.15, 0.00], [0.52, 0.62, 0.95]], [[0.30, 0.15, 0.00], [0.52, 0.62, 0.95]]];
const TEMPORAL = [[[-0.46, -0.20, 0.16], [0.29, 0.25, 0.50]], [[0.46, -0.20, 0.16], [0.29, 0.25, 0.50]]];
const FLAT = 0.68;  // the underside of the hemispheres is flatter than the top
export const GALAXY_RADIUS = 1.9;
const ARMS = 4, WIND = 2.2;  // the viewer draws the same spiral around the items

/** Small seeded random generator with the few distributions the layout needs. */
export function makeRng(seed) {
  let a = seed >>> 0;
  const random = () => {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  const normal = (scale = 1) => scale * Math.sqrt(-2 * Math.log(random() + 1e-12)) * Math.cos(2 * Math.PI * random());
  return { random, normal, uniform: (lo, hi) => lo + (hi - lo) * random(), int: n => Math.floor(random() * n) };
}

const inEllipsoid = (x, y, z, [c, r]) => ((x - c[0]) / r[0]) ** 2 + ((y - c[1]) / r[1]) ** 2 + ((z - c[2]) / r[2]) ** 2 <= 1;
export const insideCerebrum = (x, y, z) => TEMPORAL.some(e => inEllipsoid(x, y, z, e))
  || HEMISPHERES.some(([c, r]) => inEllipsoid(x, y, z, [c, [r[0], r[1] * (y < c[1] ? FLAT : 1), r[2]]]));

function sampleCerebrum(n, rng) {
  const out = [];
  while (out.length < n) {
    const p = [rng.uniform(-0.85, 0.85), rng.uniform(-0.55, 0.80), rng.uniform(-0.98, 0.98)];
    if (insideCerebrum(...p)) out.push(p);
  }
  return out;
}

/** k well-spread points inside the cerebrum (farthest-point sampling). */
export function anchors(k, seed = 11) {
  const rng = makeRng(seed);
  const cand = sampleCerebrum(4000, rng).filter(p => insideCerebrum(p[0] * 1.18, p[1] * 1.18, p[2] * 1.18));
  const dist2 = (a, b) => (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2;
  const chosen = [cand.reduce((best, p) => (p[1] > best[1] ? p : best))];
  const d = cand.map(p => dist2(p, chosen[0]));
  for (let i = 1; i < k; i++) {
    let far = 0;
    for (let j = 1; j < cand.length; j++) if (d[j] > d[far]) far = j;
    chosen.push(cand[far]);
    for (let j = 0; j < cand.length; j++) d[j] = Math.min(d[j], dist2(cand[j], cand[far]));
  }
  return chosen;
}

/** Put a cluster's points around its anchor and keep them inside the brain. */
export function placeCluster(anchor, local, radius, rng) {
  const pts = local.map(l => [0, 1, 2].map(a => anchor[a] + l[a] * radius + rng.normal(radius * 0.15)));
  for (let round = 0; round < 12; round++) {
    let moved = false;
    for (const p of pts) {
      if (!insideCerebrum(p[0] * 1.02, p[1] * 1.02, p[2] * 1.02)) {
        for (let a = 0; a < 3; a++) p[a] = anchor[a] + (p[a] - anchor[a]) * 0.7;
        moved = true;
      }
    }
    if (!moved) break;
  }
  return pts;
}

const unit = rng => {
  const d = [rng.normal(), rng.normal(), rng.normal()], len = Math.hypot(...d) + 1e-9;
  return d.map(v => v / len);
};
/** Topics along the arms of a spiral, old ideas near the core and new ones at the rim. The radius
 *  follows the order of the dates (`when`), so a record written mostly this month still fills it. */
export function galaxy(labels, when, k, rng) {
  const n = when.length, order = new Array(n);
  Array.from(when, (w, i) => i).sort((a, b) => when[a] - when[b] || a - b).forEach((i, rank) => { order[i] = rank; });
  return Array.from(labels, (label, i) => {
    let rho = 0.42 + (GALAXY_RADIUS - 0.42) * ((order[i] + 0.5) / n) ** 0.75;
    rho += rng.normal(0.02 + 0.02 * rho);
    let angle = 2 * Math.PI * label / Math.max(1, k) + rng.normal(0.16);
    angle -= 0.75 * Math.sin(ARMS * angle) / ARMS;  // pull the topics towards the nearest arm
    angle += WIND * Math.log(rho / 0.3);
    const y = rng.normal(0.04) * (1.25 - 0.4 * rho / GALAXY_RADIUS);
    return [rho * Math.cos(angle), y, rho * Math.sin(angle)];
  });
}

/** The bright core of the galaxy: every message you wrote, oldest in the centre. */
export function galaxyCore(when, rng) {
  return Array.from(when, w => {
    const d = unit(rng), r = (0.04 + 0.27 * w ** 0.6) * rng.random() ** 0.35;
    return [d[0] * r, d[1] * r * 0.55, d[2] * r];
  });
}
