"""Tests for card representation."""

from gto.core.card import card_to_int, int_to_str, parse_card, parse_cards, Deck


def test_card_encoding():
    # 2c = rank 0, suit 0 = 0
    assert card_to_int('2', 'c') == 0
    # Ah = rank 12, suit 2 = 50
    assert card_to_int('A', 'h') == 50
    # As = rank 12, suit 3 = 51
    assert card_to_int('A', 's') == 51


def test_card_roundtrip():
    for i in range(52):
        s = int_to_str(i)
        assert parse_card(s) == i


def test_parse_cards():
    cards = parse_cards("AhKd")
    assert len(cards) == 2
    assert cards[0] == card_to_int('A', 'h')
    assert cards[1] == card_to_int('K', 'd')


def test_deck_deal():
    deck = Deck(seed=42)
    deck.shuffle()
    cards = deck.deal(5)
    assert len(cards) == 5
    assert len(set(cards)) == 5  # all unique


def test_deck_deal_excluding():
    deck = Deck(seed=42)
    deck.shuffle()
    excluded = {0, 1, 2, 3}
    cards = deck.deal_excluding(5, excluded)
    assert len(cards) == 5
    assert all(c not in excluded for c in cards)
