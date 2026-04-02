"""Hand manager: orchestrates the flow of a poker hand."""

from __future__ import annotations

from simulator.game.table_state import TableState
from simulator.game.player import Player


class HandManager:
    """Manages the lifecycle of poker hands at a table."""

    def __init__(self, table: TableState):
        self.table = table
        self.hands_played: int = 0

    def start_new_hand(self) -> None:
        """Rotate dealer and start a new hand."""
        if self.hands_played > 0:
            self.table.rotate_dealer()

        # Remove eliminated players (optional: could keep them seated)
        self.table.start_hand()
        self.hands_played += 1

    @property
    def is_hand_over(self) -> bool:
        return self.table.hand_over

    @property
    def waiting_for_human(self) -> bool:
        if self.table.hand_over:
            return False
        player = self.table.current_player
        return player is not None and player.is_human

    @property
    def current_player(self) -> Player | None:
        return self.table.current_player

    def enough_players(self) -> bool:
        """Check if there are enough non-eliminated players to continue."""
        alive = [p for p in self.table.players if p.chips > 0]
        return len(alive) >= 2
