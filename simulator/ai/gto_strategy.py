"""GTO strategy: uses trained CFR+ strategy when available, falls back to TAG."""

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
        key = (0, street.value, bucket, history_keys)  # player index 0 (approximation)

        if key not in self._store:
            return self._fallback.choose_action(player, table, legal_actions)

        info = self._store.get_or_create(key, len(legal_actions))
        avg_strategy = info.average_strategy()

        if len(avg_strategy) != len(legal_actions):
            return self._fallback.choose_action(player, table, legal_actions)

        # Sample from the strategy distribution
        idx = self._rng.choices(range(len(legal_actions)), weights=avg_strategy, k=1)[0]
        return legal_actions[idx]
