"""Calling Station strategy: calls almost everything, rarely raises."""

from __future__ import annotations

import random

from gto.game.action import Action, ActionType
from gto.game.state import Street
from gto.abstraction.ehs import expected_hand_strength
from simulator.ai.base_strategy import BaseStrategy
from simulator.ai.hand_ranges import hand_percentile
from simulator.game.player import Player
from simulator.game.table_state import TableState


class CallingStationStrategy(BaseStrategy):

    def __init__(self, seed: int | None = None):
        self._rng = random.Random(seed)

    def choose_action(
        self, player: Player, table: TableState, legal_actions: list[Action]
    ) -> Action:
        if table.street == Street.PREFLOP:
            return self._preflop(player, table, legal_actions)
        return self._postflop(player, table, legal_actions)

    def _preflop(self, player: Player, table: TableState, actions: list[Action]) -> Action:
        pct = hand_percentile(player.hole_cards)
        if pct <= 0.60:
            return self._find_action(actions, ActionType.CALL, ActionType.CHECK) or actions[0]
        check = self._find_action(actions, ActionType.CHECK)
        if check:
            return check
        return self._find_action(actions, ActionType.FOLD) or actions[0]

    def _postflop(self, player: Player, table: TableState, actions: list[Action]) -> Action:
        ehs = expected_hand_strength(
            tuple(player.hole_cards), tuple(table.community_cards),
            n_samples=200, rng=self._rng,
        )

        if ehs > 0.85:
            # Monster: raise
            bet = self._find_action(actions, ActionType.RAISE, ActionType.BET)
            if bet:
                return Action(bet.type, max(bet.amount, int(table.pot * 0.5)))
            return self._find_action(actions, ActionType.CALL, ActionType.CHECK) or actions[0]

        if ehs > 0.25:
            # Mediocre or decent: call
            return self._find_action(actions, ActionType.CALL, ActionType.CHECK) or actions[0]

        # Very weak: check if free, otherwise still often call
        check = self._find_action(actions, ActionType.CHECK)
        if check:
            return check
        if self._rng.random() < 0.4:
            return self._find_action(actions, ActionType.CALL) or actions[0]
        return self._find_action(actions, ActionType.FOLD) or actions[0]
