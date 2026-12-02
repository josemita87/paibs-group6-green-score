"""Place one family of products around a chosen product, for display.

The demo ranks substitutes by the cosine of the stored 384-dimension vectors.
That number is invisible on screen, so this module turns it into a position.
Each product gets a radius and an angle inside a unit disc:

* The radius is the cosine distance to the chosen product, divided by the
  largest distance in the family. It is the real ranking quantity, rescaled.
  Nearer the centre means the encoder rates the product as more similar.
* The angle comes from a two-component principal projection of the same
  vectors. It separates the dots so that they do not overlap. It carries no
  claim: two products at the same radius are equally similar whatever their
  angle.

``numpy`` is the only dependency. The projection is deterministic: the sign of
each component is fixed by its largest coordinate, so the same catalog always
produces the same picture.
"""
import math

import numpy as np


def _unit_rows(matrix, indices):
    """The named rows of the stored matrix as float unit vectors."""
    rows = np.asarray(matrix, dtype=np.float64)[list(indices)]
    return rows / np.linalg.norm(rows, axis=1, keepdims=True)


def _angles(vectors):
    """One angle per vector, from a sign-fixed two-component projection."""
    if len(vectors) < 2:
        return np.zeros(len(vectors))
    centred = vectors - vectors.mean(axis=0)
    left, values, right = np.linalg.svd(centred, full_matrices=False)
    plane = (left[:, :2] * values[:2])[:, :2]
    if plane.shape[1] < 2:                       # a family of two products spans one axis
        plane = np.column_stack([plane[:, 0], np.zeros(len(plane))])
    for axis in range(2):
        column = plane[:, axis]
        if column[int(np.argmax(np.abs(column)))] < 0:
            plane[:, axis] = -column
    return np.arctan2(plane[:, 1], plane[:, 0])


def disc(catalog, group_id, limit=None):
    """Every product of one family, placed around ``group_id``.

    Returns a list of dictionaries with the keys ``group_id``, ``x``, ``y``,
    ``radius`` and ``cosine``. ``x`` and ``y`` lie in [-1, 1] and the chosen
    product sits at the origin with radius 0.0 and cosine 1.0. The list is
    ordered from the outermost product to the centre, so a renderer that draws
    it in order paints the nearest neighbours last and leaves them on top.

    ``limit`` keeps only the nearest that many products, the centre included.
    """
    family = catalog.rows[group_id]['family']
    members = sorted(gid for gid, row in catalog.rows.items() if row['family'] == family)
    if group_id not in members:
        raise KeyError(f'{group_id} is not a displayed product')
    rows_of = catalog.encoder.row_of
    angles = _angles(_unit_rows(catalog.encoder.matrix, (rows_of[gid] for gid in members)))
    cosines = [1.0 if gid == group_id else catalog.encoder.cosine(group_id, gid) for gid in members]
    furthest = max(1.0 - value for value in cosines) or 1.0

    points = []
    for gid, angle, cosine in zip(members, angles, cosines):
        radius = 0.0 if gid == group_id else (1.0 - cosine) / furthest
        points.append({'group_id': gid, 'cosine': cosine, 'radius': radius,
                       'x': radius * math.cos(angle), 'y': radius * math.sin(angle)})
    points.sort(key=lambda point: (-point['radius'], point['group_id']))
    return points[-limit:] if limit else points


def _scores(catalog, family=None):
    """The environmental scores of one family, or of every displayed product."""
    return [row['environmental_score'] for row in catalog.rows.values()
            if family is None or row['family'] == family]


def better_than(catalog, family, score):
    """Share of the displayed products scoring below ``score``.

    ``family`` names one family; ``None`` covers every displayed product.
    Returns a float in [0, 1]. A product equal to the score does not count as
    below it, so the best product does not reach 1.0 when another ties with it.
    """
    scores = _scores(catalog, family)
    if not scores:
        return 0.0
    return sum(value < score for value in scores) / len(scores)


def score_band(catalog, family, buckets=24):
    """A histogram of the environmental scores of one family.

    ``family`` names one family; ``None`` covers every displayed product.
    Returns ``(low, high, counts)``: the lowest and highest score and one count
    per equal-width bucket between them. The highest score falls in the last
    bucket rather than past the end.
    """
    scores = sorted(_scores(catalog, family))
    if not scores:
        return 0.0, 0.0, [0] * buckets
    low, high = float(scores[0]), float(scores[-1])
    width = (high - low) / buckets or 1.0
    counts = [0] * buckets
    for value in scores:
        counts[min(int((value - low) / width), buckets - 1)] += 1
    return low, high, counts


def _family_plane(vectors, families):
    """Orthonormal axes of the plane through the average vector of each family.

    The first axis runs from the last family's average to the first; the second
    is what remains of the run to the second family after removing the first
    axis. Both come from the sorted family names, so the plane is the same on
    every machine and carries no arbitrary sign.
    """
    names = sorted(set(families))
    means = np.array([vectors[families == name].mean(axis=0) for name in names])
    first = means[0] - means[-1]
    first = first / np.linalg.norm(first)
    second = means[1] - means[-1]
    second = second - (second @ first) * first
    return first, second / np.linalg.norm(second)


def galaxy(catalog):
    """Every displayed product on the plane through the three family averages.

    Returns a list of dictionaries with ``group_id``, ``family``, ``x`` and
    ``y``. Both coordinates lie in [-1, 1]. The plane is the one that holds the
    three family averages, so what separates on screen is what separates those
    averages in the full 384 dimensions. It is a projection: two products drawn
    close together may still be far apart along the directions it drops.
    """
    members = sorted(catalog.rows)
    rows_of = catalog.encoder.row_of
    vectors = _unit_rows(catalog.encoder.matrix, (rows_of[gid] for gid in members))
    families = np.array([catalog.rows[gid]['family'] for gid in members])
    first, second = _family_plane(vectors, families)
    plane = np.column_stack([vectors @ first, vectors @ second])
    plane -= plane.mean(axis=0)
    plane /= np.abs(plane).max() or 1.0
    return [{'group_id': gid, 'family': family, 'x': float(x), 'y': float(y)}
            for gid, family, (x, y) in zip(members, families, plane)]


def family_neighbour_rate(catalog):
    """Share of displayed products whose nearest other product shares its family.

    The encoder read a product name and its ingredient text. It was never given
    the family, so this measures how far that text alone carries the grouping.
    """
    members = sorted(catalog.rows)
    rows_of = catalog.encoder.row_of
    vectors = _unit_rows(catalog.encoder.matrix, (rows_of[gid] for gid in members))
    families = np.array([catalog.rows[gid]['family'] for gid in members])
    similarity = vectors @ vectors.T
    np.fill_diagonal(similarity, -2.0)
    nearest = similarity.argmax(axis=1)
    return float((families[nearest] == families).mean())
