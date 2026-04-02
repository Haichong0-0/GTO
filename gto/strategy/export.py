"""Strategy serialization."""

from __future__ import annotations

import json
import pickle
import numpy as np
from gto.solver.infoset import InfoSetStore


def save_strategy(store: InfoSetStore, path: str) -> None:
    """Save average strategies to a file.

    Saves as pickle for full fidelity, or JSON for human readability.
    """
    if path.endswith('.json'):
        strategies = {}
        for key, data in store.items():
            avg = data.average_strategy()
            str_key = str(key)
            strategies[str_key] = avg.tolist()
        with open(path, 'w') as f:
            json.dump(strategies, f, indent=2)
    else:
        with open(path, 'wb') as f:
            pickle.dump(store, f)


def load_strategy(path: str) -> InfoSetStore | dict:
    """Load a saved strategy file."""
    if path.endswith('.json'):
        with open(path) as f:
            return json.load(f)
    else:
        with open(path, 'rb') as f:
            return pickle.load(f)
