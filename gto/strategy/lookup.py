"""Strategy lookup for querying trained strategies at play time."""

from __future__ import annotations

from gto.core.card import parse_cards
from gto.game.state import Street
from gto.abstraction.card_abstraction import CardAbstraction
from gto.solver.infoset import InfoSetStore
from gto.strategy.export import load_strategy


class StrategyLookup:
    """Query a trained strategy for play decisions."""

    def __init__(self, strategy_path: str, card_abstraction: CardAbstraction | None = None):
        loaded = load_strategy(strategy_path)
        if isinstance(loaded, InfoSetStore):
            self.store = loaded
        else:
            self.store = None
            self._json_strategies = loaded
        self.card_abs = card_abstraction or CardAbstraction()

    def get_strategy(
        self,
        hole_cards: tuple[int, int],
        board: tuple[int, ...],
        action_history_keys: tuple[str, ...],
        player: int,
    ) -> dict[int, float]:
        """Return action index -> probability mapping."""
        street = Street.PREFLOP
        if len(board) >= 5:
            street = Street.RIVER
        elif len(board) >= 4:
            street = Street.TURN
        elif len(board) >= 3:
            street = Street.FLOP

        bucket = self.card_abs.bucket(hole_cards, board, street)
        key = (player, street.value, bucket, action_history_keys)

        if self.store is not None:
            if key not in self.store:
                return {}
            info = self.store.get_or_create(key, 0)
            avg = info.average_strategy()
            return {i: float(avg[i]) for i in range(len(avg))}
        else:
            str_key = str(key)
            if str_key in self._json_strategies:
                probs = self._json_strategies[str_key]
                return {i: p for i, p in enumerate(probs)}
            return {}
