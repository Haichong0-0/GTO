"""Poker actions."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class ActionType(Enum):
    FOLD = "fold"
    CHECK = "check"
    CALL = "call"
    BET = "bet"
    RAISE = "raise"
    ALL_IN = "allin"


@dataclass(frozen=True)
class Action:
    type: ActionType
    amount: int = 0  # chip amount for bet/raise/all-in; 0 for fold/check/call

    def __repr__(self) -> str:
        if self.type in (ActionType.FOLD, ActionType.CHECK):
            return self.type.value
        if self.type == ActionType.CALL:
            return f"call:{self.amount}"
        return f"{self.type.value}:{self.amount}"

    def to_key(self) -> str:
        """Compact string for use in information set keys."""
        if self.type in (ActionType.FOLD, ActionType.CHECK):
            return self.type.value[0]  # 'f' or 'c'
        if self.type == ActionType.CALL:
            return "C"
        if self.type == ActionType.ALL_IN:
            return "A"
        # bet/raise: encode as fraction bucket (handled by caller)
        return f"b{self.amount}"


# Common actions
FOLD = Action(ActionType.FOLD)
CHECK = Action(ActionType.CHECK)
