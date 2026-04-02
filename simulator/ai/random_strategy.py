"""Random strategy: picks uniformly from legal actions."""

from __future__ import annotations

import random

from gto.game.action import Action, ActionType
from simulator.ai.base_strategy import BaseStrategy
from simulator.game.player import Player
from simulator.game.table_state import TableState


class RandomStrategy(BaseStrategy):

    def __init__(self, seed: int | None = None):
        self._rng = random.Random(seed)

    def choose_action(
        self, player: Player, table: TableState, legal_actions: list[Action]
    ) -> Action:
        action = self._rng.choice(legal_actions)
        # For bet/raise, randomize the amount
        if action.type in (ActionType.BET, ActionType.RAISE):
            min_amt = action.amount
            max_amt = player.chips
            if max_amt > min_amt:
                amount = self._rng.randint(min_amt, max_amt)
                return Action(action.type, amount)
        return action
