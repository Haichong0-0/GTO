"""Loose-Aggressive (LAG) strategy."""

from __future__ import annotations

import random

from gto.game.action import Action, ActionType
from gto.game.state import Street
from gto.abstraction.ehs import expected_hand_strength
from simulator.ai.base_strategy import BaseStrategy
from simulator.ai.hand_ranges import hand_percentile
from simulator.game.player import Player
from simulator.game.table_state import TableState


class LAGStrategy(BaseStrategy):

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

        if pct <= 0.25:
            # Top 25%: raise aggressively
            bet = self._find_action(actions, ActionType.RAISE, ActionType.BET)
            if bet:
                amount = table.big_blind * 3
                return Action(bet.type, max(bet.amount, amount))
            return self._find_action(actions, ActionType.CALL) or actions[0]

        if pct <= 0.40:
            # Call with speculative hands
            return self._find_action(actions, ActionType.CALL, ActionType.CHECK) or actions[0]

        # Fold weak hands (or check if free)
        check = self._find_action(actions, ActionType.CHECK)
        if check:
            return check
        return self._find_action(actions, ActionType.FOLD) or actions[0]

    def _postflop(self, player: Player, table: TableState, actions: list[Action]) -> Action:
        ehs = expected_hand_strength(
            tuple(player.hole_cards), tuple(table.community_cards),
            n_samples=200, rng=self._rng,
        )

        if ehs > 0.6:
            # Strong-ish: bet big (75-100% pot)
            bet = self._find_action(actions, ActionType.BET, ActionType.RAISE)
            if bet:
                frac = self._rng.uniform(0.75, 1.0)
                amount = max(bet.amount, int(table.pot * frac))
                return Action(bet.type, min(amount, player.chips))
            return self._find_action(actions, ActionType.CALL, ActionType.CHECK) or actions[0]

        if ehs > 0.3:
            # Medium: check/call, occasionally bluff
            if self._rng.random() < 0.15:
                bet = self._find_action(actions, ActionType.BET, ActionType.RAISE)
                if bet:
                    amount = max(bet.amount, int(table.pot * 0.75))
                    return Action(bet.type, min(amount, player.chips))
            return self._find_action(actions, ActionType.CHECK, ActionType.CALL) or actions[0]

        # Weak: bluff 30%, otherwise fold
        if self._rng.random() < 0.30:
            bet = self._find_action(actions, ActionType.BET, ActionType.RAISE)
            if bet:
                amount = max(bet.amount, table.pot)
                return Action(bet.type, min(amount, player.chips))

        check = self._find_action(actions, ActionType.CHECK)
        if check:
            return check
        return self._find_action(actions, ActionType.FOLD) or actions[0]
