"""Abstract base class for AI strategies."""

from __future__ import annotations

from abc import ABC, abstractmethod

from gto.game.action import Action
from simulator.game.player import Player
from simulator.game.table_state import TableState


class BaseStrategy(ABC):

    @abstractmethod
    def choose_action(
        self,
        player: Player,
        table: TableState,
        legal_actions: list[Action],
    ) -> Action:
        """Choose an action from the legal actions."""
        ...

    def _find_action(self, legal_actions: list[Action], *types) -> Action | None:
        """Find the first action matching one of the given types."""
        from gto.game.action import ActionType
        for a in legal_actions:
            if a.type in types:
                return a
        return None

    def _make_bet(self, legal_actions: list[Action], amount: int) -> Action:
        """Create a bet/raise action of the given amount, clamped to legal range."""
        from gto.game.action import ActionType, Action as Act
        for a in legal_actions:
            if a.type == ActionType.ALL_IN:
                if amount >= a.amount:
                    return a
        for a in legal_actions:
            if a.type in (ActionType.BET, ActionType.RAISE):
                return Act(a.type, max(a.amount, min(amount, a.amount * 10)))
        # Fallback to all-in
        for a in legal_actions:
            if a.type == ActionType.ALL_IN:
                return a
        return legal_actions[0]
