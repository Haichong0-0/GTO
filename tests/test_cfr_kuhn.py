"""Validate CFR+ on Kuhn Poker - a game with a known Nash equilibrium.

Kuhn Poker:
- 3-card deck: J(0), Q(1), K(2)
- Each player antes 1 chip and receives 1 card
- Player 0 acts first: check or bet(1)
- If check: Player 1 can check (showdown) or bet(1)
  - If bet: Player 0 can fold or call
- If bet: Player 1 can fold or call
- Higher card wins at showdown

Known Nash equilibrium (one of many, but with alpha=1/3):
- Player 0 with J: bet with prob alpha (bluff), check and fold to bet
- Player 0 with Q: always check, call with prob 1/3
- Player 0 with K: bet with prob 3*alpha, always call
- Player 1 with J: always fold to bet
- Player 1 with Q: fold to bet
- Player 1 with K: always bet after check, always call
"""

import itertools
import random
from dataclasses import dataclass
from typing import Optional

from gto.solver.infoset import InfoSetStore
from gto.solver.cfr import CFRPlus


# Simple Kuhn state
@dataclass(frozen=True)
class KuhnState:
    cards: tuple[int, int]  # (p0_card, p1_card)
    history: tuple[str, ...] = ()  # sequence of 'c' (check), 'b' (bet), 'f' (fold), 'k' (call)
    acting_player: int = 0
    is_terminal: bool = False
    pot: tuple[int, int] = (1, 1)  # antes


def kuhn_actions(state: KuhnState) -> list[str]:
    if state.is_terminal:
        return []
    h = state.history
    if len(h) == 0:
        return ['c', 'b']  # check or bet
    if h == ('c',):
        return ['c', 'b']  # check or bet
    if h[-1] == 'b':
        return ['f', 'k']  # fold or call
    return []


def kuhn_apply(state: KuhnState, action: str) -> KuhnState:
    h = state.history + (action,)
    pot = list(state.pot)
    p = state.acting_player

    if action == 'b':
        pot[p] += 1

    if action == 'k':
        pot[p] += 1

    terminal = False
    # Terminal conditions
    if h == ('c', 'c'):  # check-check
        terminal = True
    elif h[-1] == 'f':  # someone folded
        terminal = True
    elif h == ('b', 'k'):  # bet-call
        terminal = True
    elif h == ('c', 'b', 'k'):  # check-bet-call
        terminal = True
    elif h == ('c', 'b', 'f'):  # check-bet-fold
        terminal = True

    next_player = 1 - p

    return KuhnState(
        cards=state.cards,
        history=h,
        acting_player=next_player,
        is_terminal=terminal,
        pot=tuple(pot),
    )


def kuhn_payoff(state: KuhnState, player: int) -> float:
    h = state.history
    p0_card, p1_card = state.cards

    if h[-1] == 'f':
        # The player who folded loses
        folder = 1 - state.acting_player  # acting_player was toggled after fold
        winner = 1 - folder
        if player == winner:
            return state.pot[1 - winner]  # winner gains loser's contribution
        else:
            return -state.pot[player]

    # Showdown
    winner = 0 if p0_card > p1_card else 1
    if player == winner:
        return state.pot[1 - winner]
    else:
        return -state.pot[player]


def kuhn_infoset_key(state: KuhnState, player: int) -> tuple:
    card = state.cards[player]
    return (player, card, state.history)


def run_kuhn_cfr(n_iterations: int = 50000) -> InfoSetStore:
    """Run CFR+ on Kuhn poker and return the info set store."""
    store = InfoSetStore()
    cfr = CFRPlus(store)
    rng = random.Random(42)

    all_deals = list(itertools.permutations([0, 1, 2], 2))

    for i in range(1, n_iterations + 1):
        deal = rng.choice(all_deals)

        for traverser in (0, 1):
            state = KuhnState(cards=deal)

            cfr.train_iteration(
                initial_state=state,
                get_actions=kuhn_actions,
                apply_action=kuhn_apply,
                is_terminal=lambda s: s.is_terminal,
                get_payoff=kuhn_payoff,
                get_infoset_key=kuhn_infoset_key,
                is_chance=lambda s: False,
                sample_chance=lambda s: s,
                iteration=i,
                traversing_player=traverser,
            )

    return store


def test_kuhn_convergence():
    """Test that CFR+ converges to known Nash equilibrium on Kuhn poker."""
    store = run_kuhn_cfr(50000)

    # Print all strategies
    print("\nKuhn Poker CFR+ Results:")
    print("=" * 60)

    card_names = {0: 'J', 1: 'Q', 2: 'K'}

    for key, data in sorted(store.items()):
        player, card, history = key
        avg = data.average_strategy()
        card_name = card_names[card]
        history_str = ''.join(history) if history else 'root'
        actions = kuhn_actions(KuhnState(cards=(0, 0), history=history, acting_player=player))
        action_strs = [f"{a}={avg[i]:.3f}" for i, a in enumerate(actions)]
        print(f"  P{player} {card_name} [{history_str}]: {', '.join(action_strs)}")

    # Check key equilibrium properties
    # Player 0 with K at root: should bet frequently (3*alpha = 1.0 with alpha=1/3)
    p0_K_root = store.get_or_create((0, 2, ()), 2)
    p0_K_avg = p0_K_root.average_strategy()
    print(f"\nP0 with K at root: check={p0_K_avg[0]:.3f}, bet={p0_K_avg[1]:.3f}")

    # Player 0 with J at root: should bet with alpha ~= 1/3
    p0_J_root = store.get_or_create((0, 0, ()), 2)
    p0_J_avg = p0_J_root.average_strategy()
    print(f"P0 with J at root: check={p0_J_avg[0]:.3f}, bet={p0_J_avg[1]:.3f}")

    # Player 1 with K facing bet: should always call
    p1_K_bet = store.get_or_create((1, 2, ('b',)), 2)
    p1_K_avg = p1_K_bet.average_strategy()
    print(f"P1 with K facing bet: fold={p1_K_avg[0]:.3f}, call={p1_K_avg[1]:.3f}")

    # Player 1 with J facing bet: should always fold
    p1_J_bet = store.get_or_create((1, 0, ('b',)), 2)
    p1_J_avg = p1_J_bet.average_strategy()
    print(f"P1 with J facing bet: fold={p1_J_avg[0]:.3f}, call={p1_J_avg[1]:.3f}")

    # Assertions (with tolerance for convergence)
    assert p1_K_avg[1] > 0.95, f"P1 with K should always call, got {p1_K_avg[1]:.3f}"
    assert p1_J_avg[0] > 0.85, f"P1 with J should mostly fold, got {p1_J_avg[0]:.3f}"
    assert p0_K_avg[1] > 0.5, f"P0 with K should bet frequently, got {p0_K_avg[1]:.3f}"
    # P0 J bluff frequency should be around 1/3
    assert 0.0 < p0_J_avg[1] < 0.6, f"P0 with J bluff should be ~1/3, got {p0_J_avg[1]:.3f}"

    print("\nAll Kuhn poker equilibrium checks passed!")


if __name__ == "__main__":
    test_kuhn_convergence()
