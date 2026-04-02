"""Hand evaluation wrapping the treys library.

Provides a consistent interface for evaluating poker hands.
Lower rank = stronger hand.
"""

from __future__ import annotations

from treys import Card as TreysCard, Evaluator as TreysEvaluator
from gto.core.constants import RANKS, SUITS

_evaluator = TreysEvaluator()

# Map our suit indices to treys suit chars
_SUIT_MAP = {0: 'c', 1: 'd', 2: 'h', 3: 's'}


def _to_treys(card: int) -> int:
    """Convert our card int to treys card int."""
    rank_char = RANKS[card // 4]
    suit_char = _SUIT_MAP[card % 4]
    return TreysCard.new(rank_char + suit_char)


def evaluate(hole_cards: list[int], board: list[int]) -> int:
    """Evaluate a hand. Returns rank (1=best, 7462=worst).

    Args:
        hole_cards: List of 2 card ints (player's hole cards).
        board: List of 3-5 card ints (community cards).

    Returns:
        Hand rank where lower is better.
    """
    treys_hole = [_to_treys(c) for c in hole_cards]
    treys_board = [_to_treys(c) for c in board]
    return _evaluator.evaluate(treys_board, treys_hole)


def hand_rank_class(rank: int) -> int:
    """Map hand rank to class index (0=straight flush, 8=high card)."""
    return _evaluator.get_rank_class(rank)


def rank_to_string(rank: int) -> str:
    """Human-readable hand class name for a rank."""
    return _evaluator.class_to_string(hand_rank_class(rank))


def compare_hands(
    hole_cards_0: list[int],
    hole_cards_1: list[int],
    board: list[int],
) -> int:
    """Compare two hands on a board.

    Returns:
        -1 if player 0 wins, 1 if player 1 wins, 0 if tie.
    """
    r0 = evaluate(hole_cards_0, board)
    r1 = evaluate(hole_cards_1, board)
    if r0 < r1:
        return -1  # player 0 wins (lower rank is better)
    elif r0 > r1:
        return 1
    return 0
