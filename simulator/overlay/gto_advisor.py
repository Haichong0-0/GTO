"""GTO advisor: bridges engine APIs to produce live analysis.

The trained strategy is heads-up (2 players), but the simulator supports 2-9.
This module maps multi-player game states to the closest heads-up equivalent
by trying multiple key lookup strategies:
  1. Exact action history match
  2. Simplified history (only human's and last aggressor's actions)
  3. Street-start key (empty history for current street)
  4. Both player perspectives (0 and 1)
"""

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
            except Exception as e:
                print(f"[GTOAdvisor] Failed to load strategy: {e}")

    def _try_lookup(self, bucket: int, street: Street, action_history_keys: tuple[str, ...]) -> tuple | None:
        """Try multiple key variations to find a matching info set.

        The trained model is heads-up, so multi-player histories won't match
        exactly. We try progressively simpler keys until we find a match.
        """
        if self._store is None:
            return None

        street_val = street.value

        # Build candidate keys to try, in order of specificity
        candidates = []

        # 1. Exact match for both player perspectives
        for p in (0, 1):
            candidates.append((p, street_val, bucket, action_history_keys))

        # 2. Simplified: keep only check/call/bet/fold actions, skip player-specific history
        #    Map multi-player actions to heads-up equivalents
        simplified = self._simplify_history(action_history_keys)
        if simplified != action_history_keys:
            for p in (0, 1):
                candidates.append((p, street_val, bucket, simplified))

        # 3. Truncated: try just the last few actions
        for length in (4, 3, 2, 1):
            if len(action_history_keys) > length:
                truncated = action_history_keys[-length:]
                for p in (0, 1):
                    candidates.append((p, street_val, bucket, truncated))

        # 4. Empty history (street-start position) — always exists in trained model
        for p in (0, 1):
            candidates.append((p, street_val, bucket, ()))

        # 5. For postflop streets, try a heads-up continuation line
        #    The solver's typical history is ('C', 'c') for preflop limp, then postflop
        if street_val > 0:
            # Typical preflop history that leads to seeing a flop
            preflop_lines = [('C', 'c'), ('c',)]
            for pf_line in preflop_lines:
                for p in (0, 1):
                    candidates.append((p, street_val, bucket, pf_line))

        # Try each candidate
        for key in candidates:
            if key in self._store:
                return key

        return None

    def _simplify_history(self, history: tuple[str, ...]) -> tuple[str, ...]:
        """Simplify multi-player action history to heads-up equivalent.

        Keeps the action types but collapses multiple calls/checks.
        """
        if not history:
            return history

        simplified = []
        for h in history:
            if h in ('f',):
                continue  # Skip folds from other players
            simplified.append(h)

        return tuple(simplified)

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

        # Strategy lookup with fuzzy matching
        if self._store is not None:
            matched_key = self._try_lookup(result.bucket, street, action_history_keys)

            if matched_key is not None:
                info = self._store.get_or_create(matched_key, 0)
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
