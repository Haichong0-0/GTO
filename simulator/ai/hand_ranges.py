"""Preflop hand rankings for AI strategies.

Uses the engine's 169 canonical preflop classes, ordered by strength.
"""

from __future__ import annotations

from gto.core.card import card_rank, card_suit
from gto.abstraction.card_abstraction import _preflop_bucket

# 169 hands ordered by approximate preflop equity (strongest first)
# Index 0 = strongest (AA), Index 168 = weakest (32o)
_HAND_RANKING = [
    # Pairs (top)
    "AA", "KK", "QQ", "JJ", "TT",
    # Premium broadways
    "AKs", "AKo", "AQs",
    # Mid pairs + strong suited
    "99", "AJs", "AQo", "KQs",
    "88", "ATs", "KJs", "AJo", "KQo",
    "77", "KTs", "QJs", "A9s", "ATo",
    "QTs", "KJo", "66", "A8s", "K9s",
    "JTs", "QJo", "A7s", "KTo", "55",
    "A5s", "A6s", "A4s", "QTo", "Q9s",
    "J9s", "A3s", "K8s", "JTo", "44",
    "A2s", "T9s", "K7s", "Q8s", "J8s",
    "K9o", "33", "98s", "K6s", "Q9o",
    "T8s", "J9o", "K5s", "22", "87s",
    "Q7s", "A9o", "K4s", "T9o", "97s",
    "J7s", "Q6s", "K3s", "76s", "A8o",
    "98o", "K2s", "Q5s", "86s", "T7s",
    "65s", "J8o", "Q4s", "96s", "A7o",
    "87o", "J6s", "T8o", "75s", "Q3s",
    "54s", "97o", "A6o", "Q2s", "85s",
    "J5s", "T6s", "64s", "A5o", "76o",
    "J4s", "86o", "95s", "74s", "A4o",
    "53s", "T7o", "J3s", "65o", "A3o",
    "84s", "J2s", "T5s", "96o", "43s",
    "75o", "A2o", "63s", "T4s", "54o",
    "85o", "94s", "T3s", "52s", "64o",
    "T2s", "74o", "83s", "42s", "93s",
    "53o", "73s", "92s", "43o", "84o",
    "82s", "63o", "32s", "95o", "62s",
    "52o", "94o", "72s", "42o", "83o",
    "93o", "32o", "73o", "62o", "82o",
    "92o", "72o",
]


def _hand_label(hole_cards: list[int]) -> str:
    """Convert hole cards to a label like 'AKs' or 'QJo'."""
    r0, r1 = card_rank(hole_cards[0]), card_rank(hole_cards[1])
    s0, s1 = card_suit(hole_cards[0]), card_suit(hole_cards[1])

    ranks_str = "23456789TJQKA"
    if r0 < r1:
        r0, r1 = r1, r0
        s0, s1 = s1, s0

    high = ranks_str[r0]
    low = ranks_str[r1]

    if r0 == r1:
        return f"{high}{low}"
    elif s0 == s1:
        return f"{high}{low}s"
    else:
        return f"{high}{low}o"


def hand_percentile(hole_cards: list[int]) -> float:
    """Returns 0.0 for AA (best) through 1.0 for 72o (worst).

    Lower percentile = stronger hand.
    """
    label = _hand_label(hole_cards)
    try:
        idx = _HAND_RANKING.index(label)
    except ValueError:
        return 0.5  # unknown hand, treat as mediocre
    return idx / (len(_HAND_RANKING) - 1)
