"""Tight-Aggressive (TAG) strategy."""

from __future__ import annotations

import random

from gto.game.action import Action, ActionType
from gto.game.state import Street
from gto.abstraction.ehs import expected_hand_strength
from simulator.ai.base_strategy import BaseStrategy
from simulator.ai.hand_ranges import hand_percentile
from simulator.game.player import Player
from simulator.game.table_state import TableState


class TAGStrategy(BaseStrategy):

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

        if pct <= 0.10:
            # Top 10%: raise
            bet = self._find_action(actions, ActionType.RAISE, ActionType.BET)
            if bet:
                amount = table.big_blind * 3
                return Action(bet.type, max(bet.amount, amount))
            return self._find_action(actions, ActionType.CALL) or actions[0]

        if pct <= 0.25:
            # Top 25%: call
            call = self._find_action(actions, ActionType.CALL, ActionType.CHECK)
            return call or actions[0]

        # Weak hand: fold (or check if free)
        check = self._find_action(actions, ActionType.CHECK)
        if check:
            return check
        return self._find_action(actions, ActionType.FOLD) or actions[0]

    def _postflop(self, player: Player, table: TableState, actions: list[Action]) -> Action:
        ehs = expected_hand_strength(
            tuple(player.hole_cards), tuple(table.community_cards),
            n_samples=200, rng=self._rng,
        )

        if ehs > 0.8:
            # Strong: bet/raise 66% pot
            bet = self._find_action(actions, ActionType.BET, ActionType.RAISE)
            if bet:
                amount = max(bet.amount, int(table.pot * 0.66))
                return Action(bet.type, min(amount, player.chips))
            return self._find_action(actions, ActionType.CALL, ActionType.CHECK) or actions[0]

        if ehs > 0.5:
            # Medium: check/call
            return self._find_action(actions, ActionType.CHECK, ActionType.CALL) or actions[0]

        # Weak: fold (or check if free)
        check = self._find_action(actions, ActionType.CHECK)
        if check:
            return check
        return self._find_action(actions, ActionType.FOLD) or actions[0]
