"""Heads-up No-Limit Hold'em game state.

Immutable game state - apply_action returns a new state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional

from gto.game.action import Action, ActionType, FOLD, CHECK
from gto.core import hand_eval


class Street(IntEnum):
    PREFLOP = 0
    FLOP = 1
    TURN = 2
    RIVER = 3


@dataclass(frozen=True)
class GameState:
    """Snapshot of a heads-up NLHE game state.

    Conventions:
        - Player 0 is small blind (SB), player 1 is big blind (BB).
        - Preflop: SB acts first. Postflop: SB acts first (position).
        - Stacks represent remaining chips (not including current bets).
    """
    stacks: tuple[int, int]
    blinds: tuple[int, int]
    hole_cards: tuple[tuple[int, ...], tuple[int, ...]]
    board: tuple[int, ...]
    pot: int
    bets: tuple[int, int]       # amount each player has put in THIS STREET
    street: Street
    acting_player: int
    history: tuple[Action, ...]
    total_invested: tuple[int, int] = (0, 0)  # total chips invested across all streets
    is_terminal: bool = False
    folded_player: Optional[int] = None
    street_action_count: int = 0  # actions taken on current street
    num_raises_street: int = 0    # number of bets/raises on current street
    last_raiser: Optional[int] = None

    @staticmethod
    def create_preflop(
        stacks: tuple[int, int],
        blinds: tuple[int, int],
        hole_cards: tuple[tuple[int, ...], tuple[int, ...]],
    ) -> GameState:
        """Create the initial preflop state after blinds are posted."""
        sb, bb = blinds
        return GameState(
            stacks=(stacks[0] - sb, stacks[1] - bb),
            blinds=blinds,
            hole_cards=hole_cards,
            board=(),
            pot=sb + bb,
            bets=(sb, bb),
            street=Street.PREFLOP,
            acting_player=0,  # SB acts first preflop
            history=(),
            total_invested=(sb, bb),
            street_action_count=0,
        )

    @property
    def effective_stack(self) -> int:
        """Smaller of the two remaining stacks."""
        return min(self.stacks[0], self.stacks[1])

    def _to_call(self) -> int:
        """Amount the acting player needs to call."""
        return self.bets[1 - self.acting_player] - self.bets[self.acting_player]

    def _min_raise(self) -> int:
        """Minimum legal raise TO amount."""
        # Min raise = previous bet + last raise increment, or BB
        current_bet = max(self.bets)
        if current_bet == 0:
            return self.blinds[1]  # min bet is 1 BB
        # Last raise size
        last_raise_size = abs(self.bets[0] - self.bets[1])
        if last_raise_size < self.blinds[1]:
            last_raise_size = self.blinds[1]
        return current_bet + last_raise_size

    def legal_actions(self) -> list[Action]:
        """Return all legal actions (without abstraction)."""
        if self.is_terminal:
            return []

        actions: list[Action] = []
        to_call = self._to_call()
        player_stack = self.stacks[self.acting_player]
        current_bet = self.bets[self.acting_player]

        if to_call > 0:
            # Facing a bet/raise
            actions.append(FOLD)

            if to_call >= player_stack:
                # Can only call all-in
                actions.append(Action(ActionType.CALL, player_stack))
            else:
                actions.append(Action(ActionType.CALL, to_call))

                # Can raise
                min_raise_to = self._min_raise()
                min_raise_amount = min_raise_to - current_bet
                if min_raise_amount <= player_stack:
                    # All-in is always an option
                    if player_stack > min_raise_amount:
                        actions.append(Action(ActionType.ALL_IN, player_stack))
                    # We'll let action abstraction pick specific raise sizes
                    # For now, just allow min-raise and all-in
                    actions.append(Action(ActionType.RAISE, min_raise_amount))
        else:
            # No bet to face
            actions.append(CHECK)

            # Can bet
            min_bet = self.blinds[1]
            if min_bet <= player_stack:
                if player_stack <= min_bet:
                    actions.append(Action(ActionType.ALL_IN, player_stack))
                else:
                    actions.append(Action(ActionType.BET, min_bet))
                    actions.append(Action(ActionType.ALL_IN, player_stack))

        return actions

    def apply_action(self, action: Action) -> GameState:
        """Return new state after applying action."""
        p = self.acting_player
        opp = 1 - p

        if action.type == ActionType.FOLD:
            # Opponent wins the pot
            return GameState(
                stacks=self.stacks,
                blinds=self.blinds,
                hole_cards=self.hole_cards,
                board=self.board,
                pot=self.pot,
                bets=self.bets,
                street=self.street,
                acting_player=p,
                history=self.history + (action,),
                total_invested=self.total_invested,
                is_terminal=True,
                folded_player=p,
                street_action_count=self.street_action_count + 1,
            )

        if action.type in (ActionType.CHECK, ActionType.CALL):
            call_amount = min(action.amount, self.stacks[p]) if action.type == ActionType.CALL else 0
            new_stacks = list(self.stacks)
            new_stacks[p] -= call_amount
            new_bets = list(self.bets)
            new_bets[p] += call_amount
            new_pot = self.pot + call_amount
            new_count = self.street_action_count + 1
            new_invested = list(self.total_invested)
            new_invested[p] += call_amount

            # Check if street is over
            street_over = False
            if action.type == ActionType.CHECK:
                if self.street == Street.PREFLOP:
                    # BB checking after SB limped
                    street_over = (p == 1 and new_count >= 2)
                else:
                    # Second check closes the street
                    street_over = (new_count >= 2)
            elif action.type == ActionType.CALL:
                # Call always closes the action on this street
                # (unless it's the SB completing preflop and no raise happened)
                if self.street == Street.PREFLOP and new_count == 1 and call_amount == self.blinds[1] - self.blinds[0]:
                    # SB limped (completed to BB) - BB still gets option
                    street_over = False
                else:
                    street_over = True

            if street_over:
                if self.street == Street.RIVER:
                    # Showdown
                    return self._make_showdown(
                        tuple(new_stacks), new_pot, tuple(new_bets),
                        self.history + (action,), tuple(new_invested),
                    )
                else:
                    # Advance to next street (even if all-in, run out the board)
                    return self._advance_street(
                        tuple(new_stacks), new_pot, self.history + (action,),
                        tuple(new_invested),
                    )
            else:
                return GameState(
                    stacks=tuple(new_stacks),
                    blinds=self.blinds,
                    hole_cards=self.hole_cards,
                    board=self.board,
                    pot=new_pot,
                    bets=tuple(new_bets),
                    street=self.street,
                    acting_player=opp,
                    history=self.history + (action,),
                    total_invested=tuple(new_invested),
                    street_action_count=new_count,
                    last_raiser=self.last_raiser,
                )

        if action.type in (ActionType.BET, ActionType.RAISE, ActionType.ALL_IN):
            bet_amount = action.amount
            new_stacks = list(self.stacks)
            new_stacks[p] -= bet_amount
            new_bets = list(self.bets)
            new_bets[p] += bet_amount
            new_pot = self.pot + bet_amount
            new_invested = list(self.total_invested)
            new_invested[p] += bet_amount

            return GameState(
                stacks=tuple(new_stacks),
                blinds=self.blinds,
                hole_cards=self.hole_cards,
                board=self.board,
                pot=new_pot,
                bets=tuple(new_bets),
                street=self.street,
                acting_player=opp,
                history=self.history + (action,),
                total_invested=tuple(new_invested),
                street_action_count=self.street_action_count + 1,
                num_raises_street=self.num_raises_street + 1,
                last_raiser=p,
            )

        raise ValueError(f"Unknown action type: {action.type}")

    def _advance_street(
        self, stacks: tuple[int, int], pot: int, history: tuple[Action, ...],
        total_invested: tuple[int, int] | None = None,
    ) -> GameState:
        """Move to the next street, resetting bets."""
        next_street = Street(self.street + 1)
        return GameState(
            stacks=stacks,
            blinds=self.blinds,
            hole_cards=self.hole_cards,
            board=self.board,  # board cards added by the trainer/chance node
            pot=pot,
            bets=(0, 0),
            street=next_street,
            acting_player=0,  # SB acts first postflop
            history=history,
            total_invested=total_invested or self.total_invested,
            street_action_count=0,
        )

    def deal_board(self, cards: tuple[int, ...]) -> GameState:
        """Return new state with additional board cards dealt."""
        return GameState(
            stacks=self.stacks,
            blinds=self.blinds,
            hole_cards=self.hole_cards,
            board=self.board + cards,
            pot=self.pot,
            bets=self.bets,
            street=self.street,
            acting_player=self.acting_player,
            history=self.history,
            total_invested=self.total_invested,
            street_action_count=self.street_action_count,
            last_raiser=self.last_raiser,
        )

    def _make_showdown(
        self, stacks: tuple[int, int], pot: int, bets: tuple[int, int],
        history: tuple[Action, ...],
        total_invested: tuple[int, int] | None = None,
    ) -> GameState:
        """Create a terminal showdown state."""
        return GameState(
            stacks=stacks,
            blinds=self.blinds,
            hole_cards=self.hole_cards,
            board=self.board,
            pot=pot,
            bets=bets,
            street=self.street,
            acting_player=self.acting_player,
            history=history,
            total_invested=total_invested or self.total_invested,
            is_terminal=True,
            street_action_count=self.street_action_count,
        )

    @property
    def is_chance_node(self) -> bool:
        """True when we need to deal board cards for the current street."""
        if self.is_terminal:
            return False
        expected_board = {Street.PREFLOP: 0, Street.FLOP: 3, Street.TURN: 4, Street.RIVER: 5}
        return len(self.board) < expected_board.get(self.street, 0)

    def cards_to_deal(self) -> int:
        """Number of board cards needed for current street."""
        expected = {Street.PREFLOP: 0, Street.FLOP: 3, Street.TURN: 4, Street.RIVER: 5}
        return expected[self.street] - len(self.board)

    def payoff(self, player: int) -> float:
        """Terminal node payoff for the given player (in chips won/lost).

        Returns profit: positive means chips gained, negative means chips lost.
        Uses total_invested to correctly handle multi-street all-in runouts.
        """
        if not self.is_terminal:
            raise ValueError("Not a terminal state")

        inv = self.total_invested

        if self.folded_player is not None:
            winner = 1 - self.folded_player
            profit = self.pot - inv[winner]  # winner gains opponent's investment
            return profit if player == winner else -inv[player]

        # Showdown
        board = list(self.board)
        if len(board) < 5:
            raise ValueError(f"Showdown requires 5 board cards, got {len(board)}")

        result = hand_eval.compare_hands(
            list(self.hole_cards[0]), list(self.hole_cards[1]), board
        )

        if result == -1:  # player 0 wins
            profit_0 = self.pot - inv[0]
            return profit_0 if player == 0 else -inv[1]
        elif result == 1:  # player 1 wins
            profit_1 = self.pot - inv[1]
            return profit_1 if player == 1 else -inv[0]
        else:  # tie - split pot
            return self.pot / 2 - inv[player]
