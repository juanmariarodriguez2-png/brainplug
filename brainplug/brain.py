"""Geometry for the brain-shaped point cloud.

Coordinates: x = left/right, y = up, z = front (+) / back (-).
The items sit inside a few ellipsoids (hemispheres and temporal lobes) and the messages
along a curved spinal cord. The viewer (templates/viewer.html) draws the cortex, the
cerebellum and the cord around them.
"""

from __future__ import annotations

import numpy as np

# (center, radii)
HEMISPHERES = [
    (np.array([-0.30, 0.15, 0.00]), np.array([0.52, 0.62, 0.95])),
    (np.array([0.30, 0.15, 0.00]), np.array([0.52, 0.62, 0.95])),
]
TEMPORAL = [
    (np.array([-0.50, -0.22, 0.18]), np.array([0.30, 0.30, 0.55])),
    (np.array([0.50, -0.22, 0.18]), np.array([0.30, 0.30, 0.55])),
]

# Brainstem + spinal cord as a polyline with a radius per vertex.
SPINE_PATH = np.array([
    [0.0, -0.30, -0.22],
    [0.0, -0.70, -0.32],
    [0.0, -1.05, -0.40],
    [0.0, -1.40, -0.45],
    [0.0, -1.85, -0.44],
])
SPINE_RADIUS = np.array([0.13, 0.12, 0.09, 0.07, 0.06])

CEREBRUM = HEMISPHERES + TEMPORAL


def _in_ellipsoid(p: np.ndarray, center: np.ndarray, radii: np.ndarray) -> np.ndarray:
    return (((p - center) / radii) ** 2).sum(axis=-1) <= 1.0


def inside_cerebrum(p: np.ndarray) -> np.ndarray:
    p = np.atleast_2d(p)
    mask = np.zeros(len(p), dtype=bool)
    for c, r in CEREBRUM:
        mask |= _in_ellipsoid(p, c, r)
    return mask


def sample_cerebrum(n: int, rng: np.random.Generator) -> np.ndarray:
    """Uniform random points inside the cerebrum (rejection sampling)."""
    lo, hi = np.array([-0.85, -0.55, -0.98]), np.array([0.85, 0.80, 0.98])
    out = []
    while sum(len(o) for o in out) < n:
        cand = rng.uniform(lo, hi, size=(n * 3, 3))
        out.append(cand[inside_cerebrum(cand)])
    return np.vstack(out)[:n]


def spine_curve(t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Point and radius along the spine for t in [0, 1] (0 = bottom, 1 = top)."""
    s = (1.0 - np.asarray(t)) * (len(SPINE_PATH) - 1)
    i = np.clip(np.floor(s).astype(int), 0, len(SPINE_PATH) - 2)
    f = (s - i)[:, None]
    pts = SPINE_PATH[i] * (1 - f) + SPINE_PATH[i + 1] * f
    rad = SPINE_RADIUS[i] * (1 - f[:, 0]) + SPINE_RADIUS[i + 1] * f[:, 0]
    return pts, rad


def spine_points(n: int, rng: np.random.Generator, jitter: float = 0.8,
                 t: np.ndarray | None = None) -> np.ndarray:
    t = rng.random(n) if t is None else np.asarray(t)
    pts, rad = spine_curve(t)
    ang = rng.uniform(0, 2 * np.pi, len(t))
    r = rad * np.sqrt(rng.random(len(t))) * jitter
    pts = pts.copy()
    pts[:, 0] += r * np.cos(ang)
    pts[:, 2] += r * np.sin(ang)
    return pts


def anchors(k: int, seed: int = 11) -> np.ndarray:
    """k well-spread points inside the cerebrum (farthest-point sampling)."""
    rng = np.random.default_rng(seed)
    cand = sample_cerebrum(4000, rng)
    # Stay away from the very edge so clusters have room around them.
    cand = cand[inside_cerebrum(cand * 1.18)]
    chosen = [cand[np.argmax(cand[:, 1])]]
    dist = np.linalg.norm(cand - chosen[0], axis=1)
    for _ in range(1, k):
        nxt = cand[np.argmax(dist)]
        chosen.append(nxt)
        dist = np.minimum(dist, np.linalg.norm(cand - nxt, axis=1))
    return np.array(chosen)


def place_cluster(anchor: np.ndarray, local: np.ndarray, radius: float,
                  rng: np.random.Generator) -> np.ndarray:
    """Put a cluster's points around its anchor and keep them inside the brain."""
    pts = anchor + local * radius + rng.normal(scale=radius * 0.15, size=local.shape)
    for _ in range(12):
        out = ~inside_cerebrum(pts * 1.02)  # small margin, so rounding never pushes a point out
        if not out.any():
            break
        pts[out] = anchor + (pts[out] - anchor) * 0.7
    return pts


# --------------------------------------------------------------------------- #
# galaxy layout: the same points, arranged as a spiral galaxy
# --------------------------------------------------------------------------- #
GALAXY_RADIUS = 1.9
# Like the Milky Way: a central bar, and arms that wind out from it. The viewer draws the same
# spiral around the items (templates/viewer.html).
ARMS, WIND, BAR = 4, 4.2, 0.5


def galaxy(labels: np.ndarray, when: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    """Topics side by side in the arms of a barred spiral, old ideas near the bar and new ones
    at the rim. The radius follows the order of the dates (``when``), not the time between
    them, so a record written mostly this month still fills the whole galaxy."""
    n = len(labels)
    labels = np.asarray(labels)
    order = np.argsort(np.argsort(when, kind="stable"), kind="stable")
    rho = BAR + (GALAXY_RADIUS - BAR) * ((order + 0.5) / max(1, n)) ** 0.8
    rho = rho + rng.normal(scale=0.012 + 0.012 * rho, size=n)
    lanes = int(np.ceil(k / ARMS))  # each arm carries every fourth topic, each in its own lane
    lane = (labels // ARMS - (lanes - 1) / 2) * 0.66 / max(1, lanes)
    angle = 2 * np.pi * (labels % ARMS) / ARMS + lane + rng.normal(scale=0.12, size=n)
    angle -= WIND * np.log(rho / BAR)
    y = rng.normal(scale=0.035, size=n) * (1.25 - 0.4 * rho / GALAXY_RADIUS)
    return np.column_stack([rho * np.cos(angle), y, rho * np.sin(angle)])


def galaxy_core(when: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The bright bar of the galaxy: every message you wrote, oldest in the centre."""
    n = len(when)
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    r = (0.08 + 0.38 * np.asarray(when) ** 0.6) * rng.random(n) ** 0.35
    return d * r[:, None] * [1.0, 0.25, 0.32]
