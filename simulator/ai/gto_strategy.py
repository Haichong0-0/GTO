"""GTO strategy: uses trained CFR+ strategy when available, falls back to TAG.

The trained strategy is heads-up, so multi-player action histories may not
match exactly. This strategy tries multiple key lookup approaches to find
the closest matching info set, falling back to TAG when no match is found.
"""

from __future__ import annotations

import random
from typing import Optional

import numpy as np

from gto.game.action import Action, ActionType
from gto.game.state import Street
from gto.abstraction.card_abstraction import CardAbstraction
from gto.abstraction.ehs import expected_hand_strength
from simulator.ai.base_strategy import BaseStrategy
from simulator.ai.tag_strategy import TAGStrategy
from simulator.game.player import Player
from simulator.game.table_state import TableState


class GTOStrategy(BaseStrategy):
    """Uses trained strategy probabilities, falls back to TAG if unavailable."""

    def __init__(
        self,
        strategy_path: Optional[str] = None,
        seed: int | None = None,
    ):
        self._rng = random.Random(seed)
        self._fallback = TAGStrategy(seed=seed)
        self._store = None
        self._card_abs = CardAbstraction()

        if strategy_path:
            try:
                from gto.strategy.export import load_strategy
                from gto.solver.infoset import InfoSetStore
                loaded = load_strategy(strategy_path)
                if isinstance(loaded, InfoSetStore):
                    self._store = loaded
            except Exception:
                pass

    def _try_lookup(self, bucket: int, street_val: int, history_keys: tuple[str, ...]):
        """Try multiple key variations to find a matching info set."""
        if self._store is None:
            return None

        candidates = []

        # Exact match both perspectives
        for p in (0, 1):
            candidates.append((p, street_val, bucket, history_keys))

        # Skip folds from other players
        simplified = tuple(h for h in history_keys if h != 'f')
        if simplified != history_keys:
            for p in (0, 1):
                candidates.append((p, street_val, bucket, simplified))

        # Truncated history
        for length in (4, 3, 2, 1):
            if len(history_keys) > length:
                for p in (0, 1):
                    candidates.append((p, street_val, bucket, history_keys[-length:]))

        # Empty history
        for p in (0, 1):
            candidates.append((p, street_val, bucket, ()))

        # Postflop continuation lines
        if street_val > 0:
            for pf_line in (('C', 'c'), ('c',)):
                for p in (0, 1):
                    candidates.append((p, street_val, bucket, pf_line))

        for key in candidates:
            if key in self._store:
                return key
        return None

    def choose_action(
        self, player: Player, table: TableState, legal_actions: list[Action]
    ) -> Action:
        if self._store is None:
            return self._fallback.choose_action(player, table, legal_actions)

        # Build info set key
        street = table.street
        hole = tuple(player.hole_cards)
        board = tuple(table.community_cards)
        bucket = self._card_abs.bucket(hole, board, street)

        # Build action history keys from table log
        history_keys = tuple(a.to_key() for _, a in table.action_log)

        # Try to find a matching key
        matched_key = self._try_lookup(bucket, street.value, history_keys)
        if matched_key is None:
            return self._fallback.choose_action(player, table, legal_actions)

        info = self._store.get_or_create(matched_key, len(legal_actions))
        avg_strategy = info.average_strategy()

        if len(avg_strategy) != len(legal_actions):
            # Map trained strategy to available actions
            # Trained model typically has: [fold, check/call, bet1, bet2, ...]
            # Simulator may have different count
            if len(avg_strategy) < len(legal_actions):
                # Pad with zeros, distribute remainder equally
                padded = np.zeros(len(legal_actions))
                padded[:len(avg_strategy)] = avg_strategy
                avg_strategy = padded
            else:
                # Truncate and renormalize
                avg_strategy = avg_strategy[:len(legal_actions)]

            total = avg_strategy.sum()
            if total > 0:
                avg_strategy = avg_strategy / total
            else:
                avg_strategy = np.full(len(legal_actions), 1.0 / len(legal_actions))

        # Sample from the strategy distribution
        idx = self._rng.choices(range(len(legal_actions)), weights=avg_strategy, k=1)[0]
        return legal_actions[idx]
