"""Card abstraction: maps hands to buckets to reduce information set space."""

from __future__ import annotations

import random
from gto.core.card import card_rank, card_suit
from gto.core.constants import NUM_RANKS
from gto.game.state import Street
from gto.abstraction.ehs import expected_hand_strength


# Preflop canonical ordering: 169 classes
# Pairs: AA(0), KK(1), ..., 22(12) = 13
# Suited: AKs(13), AQs(14), ..., 32s(90) = 78
# Offsuit: AKo(91), AQo(92), ..., 32o(168) = 78
# Total = 169

def _preflop_bucket(hole_cards: tuple[int, int]) -> int:
    """Map hole cards to one of 169 canonical preflop classes."""
    r0, r1 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    s0, s1 = card_suit(hole_cards[0]), card_suit(hole_cards[1])

    # Ensure higher rank first
    if r0 < r1:
        r0, r1 = r1, r0
        s0, s1 = s1, s0

    suited = s0 == s1

    if r0 == r1:
        # Pair: index 0 (AA) through 12 (22)
        return NUM_RANKS - 1 - r0
    elif suited:
        # Suited non-pair
        # Row = higher rank (from A=12 down), col = lower rank
        row = NUM_RANKS - 1 - r0  # 0=A, 1=K, ...
        col = r0 - r1 - 1  # offset within row
        # Sum of previous rows
        idx = 13  # skip pairs
        for i in range(row):
            idx += (NUM_RANKS - 1 - i - 1)  # combos in row i
        return idx + col
    else:
        # Offsuit non-pair
        row = NUM_RANKS - 1 - r0
        col = r0 - r1 - 1
        idx = 13 + 78  # skip pairs + suited
        for i in range(row):
            idx += (NUM_RANKS - 1 - i - 1)
        return idx + col


class CardAbstraction:
    """Maps hands to abstract buckets."""

    def __init__(
        self,
        postflop_buckets: int = 50,
        ehs_samples: int = 300,
        seed: int = 42,
    ):
        self.postflop_buckets = postflop_buckets
        self.ehs_samples = ehs_samples
        self._rng = random.Random(seed)

    def bucket(self, hole_cards: tuple[int, int], board: tuple[int, ...], street: Street) -> int:
        """Map a hand to its abstract bucket."""
        if street == Street.PREFLOP:
            return _preflop_bucket(hole_cards)

        # Postflop: quantize EHS into buckets
        ehs = expected_hand_strength(
            hole_cards, board, n_samples=self.ehs_samples, rng=self._rng
        )
        # Quantize [0,1] into postflop_buckets
        bucket = int(ehs * self.postflop_buckets)
        return min(bucket, self.postflop_buckets - 1)
