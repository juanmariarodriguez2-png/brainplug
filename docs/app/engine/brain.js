// Geometry for the brain-shaped point cloud, the nervous system below it and the spiral galaxy.
// A port of brainplug/brain.py: x = left/right, y = up, z = front (+) / back (-).

const HEMISPHERES = [[[-0.30, 0.15, 0.00], [0.52, 0.62, 0.95]], [[0.30, 0.15, 0.00], [0.52, 0.62, 0.95]]];
const TEMPORAL = [[[-0.50, -0.22, 0.18], [0.30, 0.30, 0.55]], [[0.50, -0.22, 0.18], [0.30, 0.30, 0.55]]];
const CEREBELLUM = [[0.0, -0.40, -0.62], [0.52, 0.24, 0.32]];
// Brainstem and spinal cord, with the spine's natural curves; nerves leave it in each app's direction.
const CORD_TOP = -0.30, CORD_LENGTH = 2.6, CORD_SAMPLES = 48;
const NERVE_AZIMUTH = [160, 20, 205, -25, 130, 50, 230, -50, 115, 65, 245, -65];
const CEREBRUM = [...HEMISPHERES, ...TEMPORAL];
export const GALAXY_RADIUS = 1.9;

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
export const insideCerebrum = (x, y, z, skip = -1) => CEREBRUM.some((e, i) => i !== skip && inEllipsoid(x, y, z, e));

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

/** Centre and radius of the spinal cord at u (0 = top, under the brain; 1 = bottom). */
export function cordAt(u) {
  const y = CORD_TOP - CORD_LENGTH * u;
  const z = -0.22 - 0.18 * u + 0.06 * Math.sin(3 * Math.PI * u);
  const r = (0.13 - 0.06 * u) * Math.min(1, Math.max(0.35, (1 - u) / 0.08));
  return [[0, y, z], r];
}

/** The cord as a polyline from top to bottom: [x, y, z, radius] per sample. */
export const cord = () => Array.from({ length: CORD_SAMPLES }, (_, i) => {
  const [c, r] = cordAt(i / (CORD_SAMPLES - 1));
  return [...c, r];
});

/** Where month m (0 = oldest) sits on the cord: the newest month just under the brain. */
export const vertebraU = (m, months) => 1 - (0.03 + 0.85 * (m + 0.5) / Math.max(1, months));  // the first ring sits below the cerebellum

/** One ring per month: [x, y, z, ring radius]. */
export const vertebrae = months => Array.from({ length: months }, (_, m) => {
  const [c, r] = cordAt(vertebraU(m, months));
  return [...c, 1.7 * r];
});

/** The nerve leaving month m's vertebra for the app ranked `rank`: [root, bend, tip], level at first and
 *  drooping outwards (more so lower down, like the nerves to the legs), longer when you wrote more. */
export function nerve(m, months, rank, count, most) {
  const u = vertebraU(m, months), [c, r] = cordAt(u);
  const az = (NERVE_AZIMUTH[rank % NERVE_AZIMUTH.length] + 7 * Math.floor(rank / NERVE_AZIMUTH.length)
    + 9 * Math.sin(2.3 * m + 1.7 * rank)) * Math.PI / 180;
  const dx = Math.cos(az), dz = Math.sin(az), length = 0.18 + 0.72 * Math.sqrt(count / Math.max(1, most));
  const root = [c[0] + dx * r, c[1], c[2] + dz * r];
  return [root,
    [root[0] + dx * 0.55 * length, root[1] - 0.05 * length, root[2] + dz * 0.55 * length],
    [root[0] + dx * 0.95 * length, root[1] - (0.3 + 0.3 * u) * length, root[2] + dz * 0.95 * length]];
}

/** The point at s in [0, 1] along a nerve (a quadratic Bezier curve). */
export const alongNerve = ([a, b, c], s) => [0, 1, 2].map(i => (1 - s) ** 2 * a[i] + 2 * (1 - s) * s * b[i] + s ** 2 * c[i]);

const unit = rng => {
  const d = [rng.normal(), rng.normal(), rng.normal()], len = Math.hypot(...d) + 1e-9;
  return d.map(v => v / len);
};
const folds = ([x, y, z], freq) => Math.sin(freq * x + 2.1 * Math.sin(1.7 * freq * z))
  * Math.sin(freq * 0.9 * y + 1.3 * Math.cos(1.3 * freq * x)) + 0.5 * Math.sin(freq * 1.9 * z + 0.7 * y);

function ellipsoidSurface(n, [c, r], rng, freq = 9, depth = 0.05) {
  const out = [];
  for (let i = 0; i < n; i++) {
    const d = unit(rng), f = folds(d, freq);
    if (f > -0.15) out.push([0, 1, 2].map(a => c[a] + d[a] * r[a] * (1 + depth * f)));  // keep the ridges
  }
  return out;
}

/** Decorative outline of the brain: surface points with fake folds. */
export function shell(n = 15000, seed = 3) {
  const rng = makeRng(seed);
  const parts = [];
  for (const h of HEMISPHERES) {
    parts.push(...ellipsoidSurface(Math.floor(n * 0.36), h, rng)
      .filter(p => !(Math.abs(p[0]) < 0.05 && p[1] > -0.1) && Math.sign(p[0]) === Math.sign(h[0][0])));
  }
  TEMPORAL.forEach((t, i) => {
    parts.push(...ellipsoidSurface(Math.floor(n * 0.08), t, rng, 11).filter(p => !insideCerebrum(p[0], p[1], p[2], 2 + i)));
  });
  const [c, r] = CEREBELLUM;
  for (let i = 0, m = Math.floor(n * 0.12); i < m; i++) {
    const d = unit(rng), folia = 1 + 0.06 * Math.sin(38 * d[1]);
    const p = [0, 1, 2].map(a => c[a] + d[a] * r[a] * folia);
    if (!insideCerebrum(...p)) parts.push(p);
  }
  return parts;
}

/** One spiral arm per topic; `when` is 0..1, so the galaxy grows outwards in time. */
export function galaxy(labels, when, k, rng) {
  return Array.from(labels, (label, i) => {
    let rho = 0.42 + (GALAXY_RADIUS - 0.42) * when[i] ** 0.8;
    const angle = 2 * Math.PI * label / Math.max(1, k) + 1.75 * rho + rng.normal(0.13);
    rho += rng.normal(0.035 + 0.03 * rho);
    const y = rng.normal(0.05) * (1.25 - 0.4 * rho / GALAXY_RADIUS);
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
