"""A few-shot preference model and its independent, participant-held-out benchmark.

Run python -m flat.learning to reproduce (only the small behavioural TSVs).
Reference: Sugawara et al. 2026, doi:10.1038/s41597-026-07323-y, OpenNeuro
ds007267 v1.1.1 (CC0). No images, demographics or brain data are used.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.request import urlopen

import numpy as np

REVISION = "e44a0c6ad703a0e82e10c5c1a8dffaed854cbe28"
DIGEST = "ea1e39f680f977ce625da465c56e63e1538e274bef30c27b12501f311b74a715"
PARAMS = (0.5, 10.0)


def features(macros):
    """Fixed transform of protein, fat, carbohydrate grams per 100 g."""
    return np.log1p(np.asarray(macros, dtype=float)) / 2


def kernel(x, y, width):
    squared = ((x[:, None, :] - y[None, :, :]) ** 2).sum(axis=2)
    return np.exp(-squared / (2 * width**2))


def predict(train, labels, candidates, params=PARAMS):
    """Fit kernel ridge regression to a single diner's votes, then score candidates."""
    width, penalty = params
    x = features(train)
    y = np.asarray(labels, dtype=float)
    if len(y) == 0:
        return np.zeros(len(candidates))
    # Zero is the neutral prior, including when a diner has only positive votes.
    weights = np.linalg.solve(kernel(x, x, width) + penalty * np.eye(len(y)), y)
    return kernel(features(candidates), x, width) @ weights


def recipe_vectors(data):
    items = data["items"]
    return {
        key: [
            sum(items[n]["nutrients"][f] * g for n, g in r["parts"].items())
            / sum(r["parts"].values())
            for f in ("protein", "fat", "carbs")
        ]
        for key, r in data["recipes"].items()
    }


def scores(ratings, data):
    vectors = recipe_vectors(data)
    values = predict(
        [vectors[k] for k in ratings], list(ratings.values()), list(vectors.values())
    )
    return dict(zip(vectors, values.tolist(), strict=True))


def extract():
    rows = []
    for user in range(1, 32):
        sub = f"sub-{user:03d}"
        for run in range(1, 5):
            path = f"{sub}/ses-01/func/{sub}_ses-01_task-food_run-{run:02d}_events.tsv"
            url = f"https://raw.githubusercontent.com/OpenNeuroDatasets/ds007267/{REVISION}/{path}"
            with urlopen(url, timeout=45) as response:
                lines = response.read().decode().strip().splitlines()
            for line in lines[1:]:
                fields = line.split("\t")
                if fields[3] == "valuation":
                    rows.append(
                        "\t".join(
                            [str(user), str(run), fields[4], fields[5], *fields[9:13]]
                        )
                    )
    return "\n".join(rows).encode()


def load(raw):
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unexpected behavioural extract")
    table = np.loadtxt(raw.splitlines())
    people = {}
    for user in range(1, 32):
        rows = table[table[:, 0] == user]
        ids = rows[:, 2].astype(int)
        if len(set(ids)) != len(ids) or (rows[:, 4] <= 0).any():
            raise ValueError("Invalid or repeated item within participant")
        people[user] = (
            ids,
            100 * rows[:, 5:8] / rows[:, 4, None],
            np.where(rows[:, 3] >= 3, 1, -1),
        )
    return people


def metric(y, s):
    """Binary NDCG and precision at ten, averaging tied scores analytically."""
    order = np.argsort(-s, kind="stable")
    relevance = (y[order] > 0).astype(float)
    sorted_s = s[order]
    for group in np.split(np.arange(len(y)), np.flatnonzero(np.diff(sorted_s)) + 1):
        if group[0] >= 10:
            break
        relevance[group] = relevance[group].mean()
    w = 1 / np.log2(np.arange(2, 12))
    ideal = w[: int((y > 0).sum())].sum()
    return np.array(
        [relevance[:10] @ w / ideal if ideal else 0.0, relevance[:10].mean()]
    )


def benchmark(people):
    dev = [people[i] for i in range(1, 16)]

    def evaluate(params, person):
        _, x, y = person
        return metric(y[15:], predict(x[:15], y[:15], x[15:], params))

    grid = [(w, l) for w in (0.25, 0.5, 1.0, 2.0) for l in (0.1, 1.0, 10.0)]
    params = max(grid, key=lambda p: np.mean([evaluate(p, u)[0] for u in dev]))
    print("Selected on development users", params)
    # A stronger item-ID baseline has access to other people's votes for the same photo.
    totals = np.zeros(569)
    counts = np.zeros(569)
    for ids, _, y in dev:
        totals[ids] += y
        counts[ids] += 1
    popularity = totals / (counts + 2)
    results = []
    for i in range(16, 32):
        ids, x, y = people[i]
        z = x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-12)
        results.append(
            [
                metric(y[15:], np.zeros(len(y) - 15)),
                metric(y[15:], z[15:] @ z[:15].T @ y[:15]),
                metric(y[15:], popularity[ids[15:]]),
                evaluate(params, people[i]),
            ]
        )
    a = np.asarray(results)
    print("Held out", sum(len(people[i][0]) - 15 for i in range(16, 32)))
    print("Random, cosine, popularity, kernel ridge (NDCG@10, P@10)")
    print(a.mean(axis=0))
    rng = np.random.default_rng(42)
    idx = rng.integers(16, size=(10000, 16))
    for j in range(3):
        delta = a[:, 3, 0] - a[:, j, 0]
        print(
            "Difference vs baseline",
            j,
            delta.mean(),
            "95% paired bootstrap",
            np.quantile(delta[idx].mean(axis=1), [0.025, 0.975]),
        )
    return params


if __name__ == "__main__":
    import sys

    raw = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else extract()
    if benchmark(load(raw)) != PARAMS:
        raise ValueError("Selected parameters differ from the app")
