"""Tests for hand evaluation."""

from gto.core.card import parse_cards
from gto.core import hand_eval


def test_royal_flush_beats_full_house():
    # Royal flush: AhKhQhJhTh
    royal = parse_cards("AhKhQhJhTh")
    # Full house: AAA KK
    full_house = parse_cards("AcAdAs")
    board_fh = parse_cards("KcKd")

    # Evaluate with 5-card hands
    royal_rank = hand_eval.evaluate(royal[:2], royal[2:])
    # For full house we need a proper setup
    fh_rank = hand_eval.evaluate(full_house[:2], full_house[2:3] + board_fh)

    assert royal_rank < fh_rank  # lower rank = better


def test_compare_aa_vs_kk():
    aa = parse_cards("AcAd")
    kk = parse_cards("KcKd")
    board = parse_cards("2h5s8dTc3h")

    result = hand_eval.compare_hands(aa, kk, board)
    assert result == -1  # AA wins


def test_tie():
    # Same hand on a flush board
    p0 = parse_cards("2c3c")
    p1 = parse_cards("2d3d")
    board = parse_cards("AhKhQhJh9h")  # board flush

    result = hand_eval.compare_hands(p0, p1, board)
    assert result == 0  # tie (both play the board)
