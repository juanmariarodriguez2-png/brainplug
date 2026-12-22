"""Geometry for the brain-shaped point cloud.

Coordinates: x = left/right, y = up, z = front (+) / back (-).
The items sit inside a few ellipsoids (hemispheres and temporal lobes). The viewer
(templates/viewer.html) draws the cortex and the cerebellum around them.
"""

from __future__ import annotations

import numpy as np

# (center, radii)
HEMISPHERES = [
    (np.array([-0.30, 0.15, 0.00]), np.array([0.52, 0.62, 0.95])),
    (np.array([0.30, 0.15, 0.00]), np.array([0.52, 0.62, 0.95])),
]
TEMPORAL = [
    (np.array([-0.46, -0.20, 0.16]), np.array([0.29, 0.25, 0.50])),
    (np.array([0.46, -0.20, 0.16]), np.array([0.29, 0.25, 0.50])),
]

CEREBRUM = HEMISPHERES + TEMPORAL
FLAT = 0.68  # the underside of the hemispheres is flatter than the top


def _in_ellipsoid(p: np.ndarray, center: np.ndarray, radii: np.ndarray) -> np.ndarray:
    return (((p - center) / radii) ** 2).sum(axis=-1) <= 1.0


def inside_cerebrum(p: np.ndarray) -> np.ndarray:
    p = np.atleast_2d(p)
    mask = np.zeros(len(p), dtype=bool)
    for c, r in HEMISPHERES:
        below = np.where(p[:, 1:2] < c[1], [1.0, FLAT, 1.0], 1.0)
        mask |= _in_ellipsoid(p, c, r * below)
    for c, r in TEMPORAL:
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
ARMS, WIND = 4, 2.2  # the viewer draws the same spiral around the items (templates/viewer.html)


def galaxy(labels: np.ndarray, when: np.ndarray, k: int, rng: np.random.Generator) -> np.ndarray:
    """Topics side by side along the arms of a spiral, old ideas near the core and new ones
    at the rim. The radius follows the order of the dates (``when``), not the time between
    them, so a record written mostly this month still fills the whole galaxy."""
    n = len(labels)
    order = np.argsort(np.argsort(when, kind="stable"), kind="stable")
    rho = 0.42 + (GALAXY_RADIUS - 0.42) * ((order + 0.5) / max(1, n)) ** 0.75
    rho = rho + rng.normal(scale=0.02 + 0.02 * rho, size=n)
    angle = 2 * np.pi * np.asarray(labels) / max(1, k) + rng.normal(scale=0.16, size=n)
    angle -= 0.75 * np.sin(ARMS * angle) / ARMS  # pull the topics towards the nearest arm
    angle += WIND * np.log(rho / 0.3)
    y = rng.normal(scale=0.04, size=n) * (1.25 - 0.4 * rho / GALAXY_RADIUS)
    return np.column_stack([rho * np.cos(angle), y, rho * np.sin(angle)])


def galaxy_core(when: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """The bright core of the galaxy: every message you wrote, oldest in the centre."""
    n = len(when)
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    r = (0.04 + 0.27 * np.asarray(when) ** 0.6) * rng.random(n) ** 0.35
    pts = d * r[:, None]
    pts[:, 1] *= 0.55
    return pts
