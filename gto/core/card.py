"""Card representation and deck management.

Cards are integers 0-51:
    card = rank * 4 + suit
    rank: 0=2, 1=3, ..., 12=A
    suit: 0=c, 1=d, 2=h, 3=s
"""

from __future__ import annotations

import random
from gto.core.constants import RANKS, SUITS, NUM_CARDS


def card_to_int(rank_char: str, suit_char: str) -> int:
    """Convert rank char ('2'-'A') and suit char ('c','d','h','s') to int."""
    return RANKS.index(rank_char) * 4 + SUITS.index(suit_char)


def int_to_str(card: int) -> str:
    """Convert card int to string like 'Ah', 'Tc'."""
    return RANKS[card // 4] + SUITS[card % 4]


def parse_card(s: str) -> int:
    """Parse a 2-char card string like 'Ah' to int."""
    return card_to_int(s[0], s[1])


def parse_cards(s: str) -> list[int]:
    """Parse a string of card pairs like 'AhKd' to list of ints."""
    return [parse_card(s[i:i+2]) for i in range(0, len(s), 2)]


def card_rank(card: int) -> int:
    return card // 4


def card_suit(card: int) -> int:
    return card % 4


class Deck:
    """Shuffleable deck that deals cards."""

    def __init__(self, seed: int | None = None):
        self._rng = random.Random(seed)
        self._cards = list(range(NUM_CARDS))
        self._idx = 0

    def shuffle(self) -> None:
        self._rng.shuffle(self._cards)
        self._idx = 0

    def deal(self, n: int) -> list[int]:
        cards = self._cards[self._idx:self._idx + n]
        self._idx += n
        return cards

    def deal_excluding(self, n: int, excluded: set[int]) -> list[int]:
        """Deal n cards not in the excluded set."""
        result = []
        while len(result) < n:
            c = self._cards[self._idx]
            self._idx += 1
            if c not in excluded:
                result.append(c)
        return result

    def reset(self, seed: int | None = None) -> None:
        if seed is not None:
            self._rng = random.Random(seed)
        self._cards = list(range(NUM_CARDS))
        self._idx = 0
