"""Action abstraction: discretize bet sizes into pot fractions."""

from __future__ import annotations

from dataclasses import dataclass, field
from gto.game.action import Action, ActionType, FOLD, CHECK
from gto.game.state import GameState, Street


@dataclass
class ActionAbstraction:
    """Configurable bet/raise sizing as pot fractions."""

    bet_sizes: list[float] = field(default_factory=lambda: [0.5, 1.0])
    raise_sizes: list[float] = field(default_factory=lambda: [1.0])
    allow_allin: bool = True
    max_raises_per_street: int = 3

    def get_actions(self, state: GameState) -> list[Action]:
        """Return abstract actions available in this state."""
        if state.is_terminal:
            return []

        actions: list[Action] = []
        to_call = state._to_call()
        player_stack = state.stacks[state.acting_player]
        current_bet = state.bets[state.acting_player]

        if to_call > 0:
            # Facing a bet/raise
            actions.append(FOLD)

            if to_call >= player_stack:
                # Can only call all-in
                actions.append(Action(ActionType.CALL, player_stack))
                return actions

            actions.append(Action(ActionType.CALL, to_call))

            # Cap raises to limit tree depth
            if state.num_raises_street >= self.max_raises_per_street:
                return actions

            # Raise sizes as pot fractions
            pot_after_call = state.pot + to_call
            opp_bet = state.bets[1 - state.acting_player]
            min_raise_to = state._min_raise()

            seen_amounts = set()
            for frac in self.raise_sizes:
                # Raise TO = opponent's bet + frac * pot_after_call
                raise_to = int(opp_bet + frac * pot_after_call)
                raise_to = max(raise_to, min_raise_to)
                raise_amount = raise_to - current_bet

                if raise_amount > player_stack:
                    continue
                if raise_amount == player_stack:
                    continue  # will be added as all-in
                if raise_amount <= to_call:
                    continue
                if raise_amount in seen_amounts:
                    continue
                seen_amounts.add(raise_amount)
                actions.append(Action(ActionType.RAISE, raise_amount))

            # All-in
            if self.allow_allin and player_stack > to_call:
                if player_stack not in seen_amounts:
                    actions.append(Action(ActionType.ALL_IN, player_stack))

        else:
            # No bet to face
            actions.append(CHECK)

            pot = state.pot
            min_bet = state.blinds[1]

            seen_amounts = set()
            for frac in self.bet_sizes:
                bet_amount = max(int(frac * pot), min_bet)
                if bet_amount > player_stack:
                    continue
                if bet_amount == player_stack:
                    continue  # will be added as all-in
                if bet_amount in seen_amounts:
                    continue
                seen_amounts.add(bet_amount)
                actions.append(Action(ActionType.BET, bet_amount))

            # All-in
            if self.allow_allin and player_stack >= min_bet:
                if player_stack not in seen_amounts:
                    actions.append(Action(ActionType.ALL_IN, player_stack))

        return actions
