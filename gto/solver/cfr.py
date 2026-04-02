"""CFR+ (Counterfactual Regret Minimization Plus) solver.

This module implements the core CFR+ algorithm with external sampling
for traversing the NLHE game tree.
"""

from __future__ import annotations

import random
from typing import Callable, Optional

import numpy as np

from gto.solver.infoset import InfoSetStore


class CFRPlus:
    """Generic CFR+ solver that works with any game abstraction.

    The solver is decoupled from NLHE specifics via callback functions,
    making it testable on toy games (Kuhn, Leduc) and full NLHE.
    """

    def __init__(self, infoset_store: InfoSetStore):
        self.store = infoset_store

    def train_iteration(
        self,
        initial_state,
        get_actions: Callable,
        apply_action: Callable,
        is_terminal: Callable,
        get_payoff: Callable,
        get_infoset_key: Callable,
        is_chance: Callable,
        sample_chance: Callable,
        iteration: int,
        traversing_player: int,
    ) -> float:
        """Run one CFR+ traversal from the initial state.

        Args:
            initial_state: The root game state.
            get_actions: state -> list of actions
            apply_action: (state, action) -> new_state
            is_terminal: state -> bool
            get_payoff: (state, player) -> float
            get_infoset_key: (state, player) -> tuple key
            is_chance: state -> bool
            sample_chance: state -> new_state (sample one chance outcome)
            iteration: current iteration number (for linear averaging)
            traversing_player: which player we're computing regrets for

        Returns:
            Expected value for the traversing player.
        """
        return self._cfr(
            initial_state, 1.0, 1.0,
            get_actions, apply_action, is_terminal, get_payoff,
            get_infoset_key, is_chance, sample_chance,
            iteration, traversing_player,
        )

    def _cfr(
        self,
        state,
        p0_reach: float,
        p1_reach: float,
        get_actions, apply_action, is_terminal, get_payoff,
        get_infoset_key, is_chance, sample_chance,
        iteration: int,
        traversing_player: int,
    ) -> float:
        # Terminal node: return payoff
        if is_terminal(state):
            return get_payoff(state, traversing_player)

        # Chance node: sample one outcome and continue
        if is_chance(state):
            new_state = sample_chance(state)
            return self._cfr(
                new_state, p0_reach, p1_reach,
                get_actions, apply_action, is_terminal, get_payoff,
                get_infoset_key, is_chance, sample_chance,
                iteration, traversing_player,
            )

        # Action node
        player = state.acting_player
        actions = get_actions(state)
        num_actions = len(actions)

        if num_actions == 0:
            return get_payoff(state, traversing_player)

        key = get_infoset_key(state, player)
        info = self.store.get_or_create(key, num_actions)
        strategy = info.current_strategy()

        if player == traversing_player:
            # Traverse all actions, compute counterfactual regrets
            action_values = np.zeros(num_actions)

            for i, action in enumerate(actions):
                new_state = apply_action(state, action)

                if player == 0:
                    action_values[i] = self._cfr(
                        new_state, p0_reach * strategy[i], p1_reach,
                        get_actions, apply_action, is_terminal, get_payoff,
                        get_infoset_key, is_chance, sample_chance,
                        iteration, traversing_player,
                    )
                else:
                    action_values[i] = self._cfr(
                        new_state, p0_reach, p1_reach * strategy[i],
                        get_actions, apply_action, is_terminal, get_payoff,
                        get_infoset_key, is_chance, sample_chance,
                        iteration, traversing_player,
                    )

            # Node value = weighted sum of action values
            node_value = (strategy * action_values).sum()

            # Counterfactual regrets
            opp_reach = p1_reach if player == 0 else p0_reach
            regrets = opp_reach * (action_values - node_value)

            # CFR+ update: add regrets then floor at 0
            info.regret_sum += regrets
            np.maximum(info.regret_sum, 0, out=info.regret_sum)

            return node_value
        else:
            # Opponent node: sample according to strategy (or traverse all)
            # For external sampling: traverse all opponent actions weighted
            action_values = np.zeros(num_actions)

            for i, action in enumerate(actions):
                new_state = apply_action(state, action)

                if player == 0:
                    action_values[i] = self._cfr(
                        new_state, p0_reach * strategy[i], p1_reach,
                        get_actions, apply_action, is_terminal, get_payoff,
                        get_infoset_key, is_chance, sample_chance,
                        iteration, traversing_player,
                    )
                else:
                    action_values[i] = self._cfr(
                        new_state, p0_reach, p1_reach * strategy[i],
                        get_actions, apply_action, is_terminal, get_payoff,
                        get_infoset_key, is_chance, sample_chance,
                        iteration, traversing_player,
                    )

            node_value = (strategy * action_values).sum()

            # Update strategy sum (for computing average strategy)
            # CFR+ uses linear averaging: weight by iteration
            my_reach = p0_reach if player == 0 else p1_reach
            info.strategy_sum += my_reach * strategy * iteration

            return node_value
