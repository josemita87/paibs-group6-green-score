"""Run one 200 ml product through the exact expo retrieval and selection code."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from basket.showcase import DemoCatalog, compare

if __name__ == '__main__':
    catalog = DemoCatalog()
    original = 365
    replacement, = compare(catalog, [original], [200], [False], 1)
    assert catalog.rows[replacement]['environmental_score'] > catalog.rows[original]['environmental_score']
    assert compare(catalog, [original], [200], [True], 1) == (original,)
    print(f"{catalog.rows[original]['name']} -> {catalog.rows[replacement]['name']}; lock preserved.")
