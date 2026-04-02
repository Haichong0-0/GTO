"""GTO advisor: bridges engine APIs to produce live analysis."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from gto.game.state import Street
from gto.abstraction.card_abstraction import CardAbstraction
from gto.abstraction.ehs import expected_hand_strength
from gto.core import hand_eval


@dataclass
class GTOAnalysis:
    ehs: float = 0.5
    bucket: int = 0
    action_probabilities: dict[str, float] = field(default_factory=dict)
    recommended_action: str = ""
    hand_class: str = ""
    has_trained_strategy: bool = False


class GTOAdvisor:
    """Computes GTO analysis for the human player's current situation."""

    def __init__(self, strategy_path: Optional[str] = None):
        self._card_abs = CardAbstraction()
        self._store = None

        if strategy_path:
            try:
                from gto.strategy.export import load_strategy
                from gto.solver.infoset import InfoSetStore
                loaded = load_strategy(strategy_path)
                if isinstance(loaded, InfoSetStore):
                    self._store = loaded
            except Exception:
                pass

    def analyze(
        self,
        hole_cards: tuple[int, int],
        board: tuple[int, ...],
        action_history_keys: tuple[str, ...],
        street: Street,
        player: int = 0,
    ) -> GTOAnalysis:
        """Produce a full GTO analysis for the current situation."""
        result = GTOAnalysis()

        # EHS
        result.ehs = expected_hand_strength(hole_cards, board, n_samples=300)

        # Card bucket
        result.bucket = self._card_abs.bucket(hole_cards, board, street)

        # Hand class (postflop only)
        if len(board) >= 3:
            rank = hand_eval.evaluate(list(hole_cards), list(board))
            result.hand_class = hand_eval.rank_to_string(rank)
        else:
            result.hand_class = "Preflop"

        # Strategy lookup
        if self._store is not None:
            key = (player, street.value, result.bucket, action_history_keys)
            if key in self._store:
                info = self._store.get_or_create(key, 0)
                avg = info.average_strategy()
                result.has_trained_strategy = True

                # Map to action labels
                action_labels = ["fold", "check/call"]
                for i in range(2, len(avg)):
                    action_labels.append(f"bet/raise #{i-1}")
                if len(avg) > len(action_labels):
                    action_labels.extend([f"action_{i}" for i in range(len(action_labels), len(avg))])

                for i, prob in enumerate(avg):
                    if i < len(action_labels):
                        result.action_probabilities[action_labels[i]] = float(prob)

                # Recommended action
                if result.action_probabilities:
                    result.recommended_action = max(
                        result.action_probabilities,
                        key=result.action_probabilities.get,
                    )

        return result
