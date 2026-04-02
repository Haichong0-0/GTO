"""Player representation for the poker simulator."""

from __future__ import annotations

from enum import Enum


class PlayerStatus(Enum):
    ACTIVE = "active"
    FOLDED = "folded"
    ALL_IN = "all_in"
    SITTING_OUT = "sitting_out"
    ELIMINATED = "eliminated"


class Player:
    """Mutable player state."""

    def __init__(
        self,
        seat: int,
        name: str,
        chips: int,
        is_human: bool = False,
        strategy_name: str = "random",
    ):
        self.seat = seat
        self.name = name
        self.chips = chips
        self.is_human = is_human
        self.strategy_name = strategy_name
        self.hole_cards: list[int] = []
        self.bet_this_street: int = 0
        self.total_invested: int = 0
        self.status = PlayerStatus.ACTIVE

    def reset_for_hand(self) -> None:
        """Reset per-hand state."""
        self.hole_cards = []
        self.bet_this_street = 0
        self.total_invested = 0
        if self.chips > 0:
            self.status = PlayerStatus.ACTIVE
        else:
            self.status = PlayerStatus.ELIMINATED

    def reset_street_bet(self) -> None:
        """Reset bet tracking for a new street."""
        self.bet_this_street = 0

    def place_bet(self, amount: int) -> int:
        """Place a bet, return actual amount (capped at stack)."""
        actual = min(amount, self.chips)
        self.chips -= actual
        self.bet_this_street += actual
        self.total_invested += actual
        if self.chips == 0:
            self.status = PlayerStatus.ALL_IN
        return actual

    @property
    def is_in_hand(self) -> bool:
        return self.status in (PlayerStatus.ACTIVE, PlayerStatus.ALL_IN)

    @property
    def can_act(self) -> bool:
        return self.status == PlayerStatus.ACTIVE

    def __repr__(self) -> str:
        return f"Player({self.name}, chips={self.chips}, status={self.status.value})"
