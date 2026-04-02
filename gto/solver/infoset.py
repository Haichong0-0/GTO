"""Information set storage for CFR+."""

from __future__ import annotations

import numpy as np


class InfoSetData:
    """Stores regret and strategy sums for one information set."""

    __slots__ = ('regret_sum', 'strategy_sum', 'num_actions')

    def __init__(self, num_actions: int):
        self.num_actions = num_actions
        self.regret_sum = np.zeros(num_actions, dtype=np.float64)
        self.strategy_sum = np.zeros(num_actions, dtype=np.float64)

    def current_strategy(self) -> np.ndarray:
        """Regret-matching: normalize positive regrets to get current strategy.

        If all regrets <= 0, returns uniform distribution.
        """
        positive = np.maximum(self.regret_sum, 0)
        total = positive.sum()
        if total > 0:
            return positive / total
        return np.full(self.num_actions, 1.0 / self.num_actions)

    def average_strategy(self) -> np.ndarray:
        """Return the time-averaged strategy (converged Nash output)."""
        total = self.strategy_sum.sum()
        if total > 0:
            return self.strategy_sum / total
        return np.full(self.num_actions, 1.0 / self.num_actions)


class InfoSetStore:
    """Dictionary-based information set storage.

    Key: hashable tuple (typically (player, card_bucket, action_history))
    Value: InfoSetData
    """

    def __init__(self):
        self._store: dict[tuple, InfoSetData] = {}

    def get_or_create(self, key: tuple, num_actions: int) -> InfoSetData:
        """Retrieve existing InfoSetData or create a new one."""
        data = self._store.get(key)
        if data is None:
            data = InfoSetData(num_actions)
            self._store[key] = data
        return data

    def __len__(self) -> int:
        return len(self._store)

    def __contains__(self, key: tuple) -> bool:
        return key in self._store

    def items(self):
        return self._store.items()

    def memory_usage_mb(self) -> float:
        """Estimate memory usage in megabytes."""
        total_bytes = 0
        for data in self._store.values():
            # Two float64 arrays
            total_bytes += data.regret_sum.nbytes + data.strategy_sum.nbytes
        return total_bytes / (1024 * 1024)
