"""Expected Hand Strength calculation via Monte Carlo sampling."""

from __future__ import annotations

import random
from gto.core import hand_eval
from gto.core.constants import NUM_CARDS


def expected_hand_strength(
    hole_cards: tuple[int, int],
    board: tuple[int, ...],
    n_samples: int = 500,
    rng: random.Random | None = None,
) -> float:
    """Monte Carlo estimate of hand strength: P(win) + 0.5 * P(tie).

    Samples random opponent hands and remaining board cards,
    evaluates both hands, returns win probability in [0.0, 1.0].
    """
    if rng is None:
        rng = random.Random()

    deck = [c for c in range(NUM_CARDS)
            if c not in hole_cards and c not in board]

    wins = 0.0
    total = 0
    board_list = list(board)
    cards_needed = 5 - len(board)

    for _ in range(n_samples):
        rng.shuffle(deck)
        idx = 0

        # Deal remaining board cards
        if cards_needed > 0:
            remaining_board = deck[idx:idx + cards_needed]
            idx += cards_needed
            full_board = board_list + remaining_board
        else:
            full_board = board_list

        # Deal opponent hole cards
        opp_cards = deck[idx:idx + 2]
        idx += 2

        # Evaluate
        my_rank = hand_eval.evaluate(list(hole_cards), full_board)
        opp_rank = hand_eval.evaluate(opp_cards, full_board)

        if my_rank < opp_rank:
            wins += 1.0
        elif my_rank == opp_rank:
            wins += 0.5
        total += 1

    return wins / total if total > 0 else 0.5
