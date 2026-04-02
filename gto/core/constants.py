"""Constants for poker engine."""

RANKS = "23456789TJQKA"
SUITS = "cdhs"  # clubs, diamonds, hearts, spades

NUM_RANKS = 13
NUM_SUITS = 4
NUM_CARDS = 52

# Hand ranking classes (lower = better)
HAND_CLASS_STRAIGHT_FLUSH = 0
HAND_CLASS_FOUR_OF_A_KIND = 1
HAND_CLASS_FULL_HOUSE = 2
HAND_CLASS_FLUSH = 3
HAND_CLASS_STRAIGHT = 4
HAND_CLASS_THREE_OF_A_KIND = 5
HAND_CLASS_TWO_PAIR = 6
HAND_CLASS_ONE_PAIR = 7
HAND_CLASS_HIGH_CARD = 8

HAND_CLASS_NAMES = [
    "Straight Flush",
    "Four of a Kind",
    "Full House",
    "Flush",
    "Straight",
    "Three of a Kind",
    "Two Pair",
    "One Pair",
    "High Card",
]
