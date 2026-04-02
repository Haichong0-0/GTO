"""Tests for game state logic."""

from gto.core.card import parse_cards
from gto.game.action import Action, ActionType, FOLD, CHECK
from gto.game.state import GameState, Street


def test_preflop_creation():
    state = GameState.create_preflop(
        stacks=(200, 200),
        blinds=(1, 2),
        hole_cards=(tuple(parse_cards("AhKh")), tuple(parse_cards("QdJd"))),
    )
    assert state.pot == 3
    assert state.stacks == (199, 198)
    assert state.bets == (1, 2)
    assert state.acting_player == 0  # SB first preflop
    assert state.street == Street.PREFLOP


def test_fold():
    state = GameState.create_preflop(
        stacks=(200, 200),
        blinds=(1, 2),
        hole_cards=(tuple(parse_cards("AhKh")), tuple(parse_cards("QdJd"))),
    )
    folded = state.apply_action(FOLD)
    assert folded.is_terminal
    assert folded.folded_player == 0
    # BB wins - payoff for BB should be positive
    assert folded.payoff(1) > 0
    assert folded.payoff(0) < 0


def test_call_preflop():
    state = GameState.create_preflop(
        stacks=(200, 200),
        blinds=(1, 2),
        hole_cards=(tuple(parse_cards("AhKh")), tuple(parse_cards("QdJd"))),
    )
    # SB calls (limps)
    called = state.apply_action(Action(ActionType.CALL, 1))
    assert not called.is_terminal
    assert called.pot == 4
    assert called.acting_player == 1  # BB's turn


def test_raise_and_call():
    state = GameState.create_preflop(
        stacks=(200, 200),
        blinds=(1, 2),
        hole_cards=(tuple(parse_cards("AhKh")), tuple(parse_cards("QdJd"))),
    )
    # SB raises to 6 (amount = 5 more)
    raised = state.apply_action(Action(ActionType.RAISE, 5))
    assert raised.pot == 8  # 1+2+5
    assert raised.acting_player == 1

    # BB calls
    called = raised.apply_action(Action(ActionType.CALL, 4))
    assert called.is_terminal or called.street == Street.FLOP


def test_check_check_postflop():
    state = GameState.create_preflop(
        stacks=(200, 200),
        blinds=(1, 2),
        hole_cards=(tuple(parse_cards("AhKh")), tuple(parse_cards("QdJd"))),
    )
    # SB calls
    state = state.apply_action(Action(ActionType.CALL, 1))
    # BB checks
    state = state.apply_action(CHECK)
    # Should advance to flop
    assert state.street == Street.FLOP

    # Deal flop
    state = state.deal_board(tuple(parse_cards("Ts9h2c")))
    assert len(state.board) == 3

    # Check-check on flop
    state = state.apply_action(CHECK)
    state = state.apply_action(CHECK)
    assert state.street == Street.TURN


def test_full_hand_to_showdown():
    state = GameState.create_preflop(
        stacks=(100, 100),
        blinds=(1, 2),
        hole_cards=(tuple(parse_cards("AhKh")), tuple(parse_cards("QdJd"))),
    )
    # SB calls
    state = state.apply_action(Action(ActionType.CALL, 1))
    # BB checks
    state = state.apply_action(CHECK)
    # Flop
    state = state.deal_board(tuple(parse_cards("Ts9h2c")))
    state = state.apply_action(CHECK)
    state = state.apply_action(CHECK)
    # Turn
    state = state.deal_board(tuple(parse_cards("3d")))
    state = state.apply_action(CHECK)
    state = state.apply_action(CHECK)
    # River
    state = state.deal_board(tuple(parse_cards("7s")))
    state = state.apply_action(CHECK)
    state = state.apply_action(CHECK)

    assert state.is_terminal
    # AhKh should beat QdJd on this board
    payoff_0 = state.payoff(0)
    payoff_1 = state.payoff(1)
    assert payoff_0 == -payoff_1  # zero-sum
