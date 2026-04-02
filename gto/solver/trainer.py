"""Training orchestrator for CFR+ on NLHE."""

from __future__ import annotations

import os
import pickle
import random
import time
from typing import Optional

import numpy as np
from tqdm import trange

from gto.core.card import Deck
from gto.core.constants import NUM_CARDS
from gto.game.action import Action, ActionType
from gto.game.state import GameState, Street
from gto.abstraction.card_abstraction import CardAbstraction
from gto.abstraction.action_abstraction import ActionAbstraction
from gto.solver.infoset import InfoSetStore
from gto.solver.cfr import CFRPlus


class NLHETrainer:
    """Orchestrates CFR+ training for heads-up NLHE."""

    def __init__(
        self,
        stacks: tuple[int, int] = (200, 200),
        blinds: tuple[int, int] = (1, 2),
        card_abstraction: Optional[CardAbstraction] = None,
        action_abstraction: Optional[ActionAbstraction] = None,
        seed: int = 42,
    ):
        self.stacks = stacks
        self.blinds = blinds
        self.card_abs = card_abstraction or CardAbstraction()
        self.action_abs = action_abstraction or ActionAbstraction()
        self.store = InfoSetStore()
        self.cfr = CFRPlus(self.store)
        self._rng = random.Random(seed)
        self._deck_cards = list(range(NUM_CARDS))
        # Per-iteration precomputed buckets: (player, street) -> bucket
        self._precomputed_buckets: dict[tuple[int, int], int] = {}

    def _deal_hand(self) -> tuple[tuple[int, int], tuple[int, int], list[int]]:
        """Deal hole cards and a full 5-card board."""
        self._rng.shuffle(self._deck_cards)
        p0 = (self._deck_cards[0], self._deck_cards[1])
        p1 = (self._deck_cards[2], self._deck_cards[3])
        board = self._deck_cards[4:9]
        return p0, p1, board

    def _precompute_buckets(
        self,
        p0_cards: tuple[int, int],
        p1_cards: tuple[int, int],
        board: list[int],
    ) -> None:
        """Precompute card abstraction buckets for all streets and both players."""
        self._precomputed_buckets.clear()
        for player, hole in enumerate((p0_cards, p1_cards)):
            # Preflop
            self._precomputed_buckets[(player, Street.PREFLOP)] = \
                self.card_abs.bucket(hole, (), Street.PREFLOP)
            # Flop
            flop = tuple(board[:3])
            self._precomputed_buckets[(player, Street.FLOP)] = \
                self.card_abs.bucket(hole, flop, Street.FLOP)
            # Turn
            turn = tuple(board[:4])
            self._precomputed_buckets[(player, Street.TURN)] = \
                self.card_abs.bucket(hole, turn, Street.TURN)
            # River
            river = tuple(board[:5])
            self._precomputed_buckets[(player, Street.RIVER)] = \
                self.card_abs.bucket(hole, river, Street.RIVER)

    def _get_actions(self, state: GameState) -> list[Action]:
        return self.action_abs.get_actions(state)

    def _apply_action(self, state: GameState, action: Action) -> GameState:
        return state.apply_action(action)

    def _is_terminal(self, state: GameState) -> bool:
        return state.is_terminal

    def _get_payoff(self, state: GameState, player: int) -> float:
        return state.payoff(player)

    def _is_chance(self, state: GameState) -> bool:
        return state.is_chance_node

    def _get_infoset_key(self, state: GameState, player: int) -> tuple:
        bucket = self._precomputed_buckets[(player, state.street)]
        history_key = tuple(a.to_key() for a in state.history)
        return (player, state.street.value, bucket, history_key)

    def train(
        self,
        n_iterations: int = 10000,
        checkpoint_every: int = 5000,
        checkpoint_dir: str = "checkpoints",
        log_every: int = 1000,
    ) -> None:
        """Run CFR+ training."""
        if checkpoint_dir:
            os.makedirs(checkpoint_dir, exist_ok=True)

        print(f"Starting CFR+ training: {n_iterations} iterations")
        print(f"Stacks: {self.stacks}, Blinds: {self.blinds}")
        print(f"Bet sizes: {self.action_abs.bet_sizes}, Raise sizes: {self.action_abs.raise_sizes}")
        print()

        start_time = time.time()
        ev_sum = [0.0, 0.0]

        for i in trange(1, n_iterations + 1, desc="CFR+ Training"):
            p0_cards, p1_cards, board = self._deal_hand()

            # Precompute all buckets once per deal (instead of per-node)
            self._precompute_buckets(p0_cards, p1_cards, board)

            for traverser in (0, 1):
                state = GameState.create_preflop(
                    stacks=self.stacks,
                    blinds=self.blinds,
                    hole_cards=(p0_cards, p1_cards),
                )
                self._current_board = board

                def sample_chance(s: GameState) -> GameState:
                    n = s.cards_to_deal()
                    board_so_far = len(s.board)
                    new_cards = tuple(self._current_board[board_so_far:board_so_far + n])
                    return s.deal_board(new_cards)

                ev = self.cfr.train_iteration(
                    initial_state=state,
                    get_actions=self._get_actions,
                    apply_action=self._apply_action,
                    is_terminal=self._is_terminal,
                    get_payoff=self._get_payoff,
                    get_infoset_key=self._get_infoset_key,
                    is_chance=self._is_chance,
                    sample_chance=sample_chance,
                    iteration=i,
                    traversing_player=traverser,
                )
                ev_sum[traverser] += ev

            if i % log_every == 0:
                elapsed = time.time() - start_time
                avg_ev0 = ev_sum[0] / i
                avg_ev1 = ev_sum[1] / i
                print(f"\n  Iter {i}: "
                      f"EV(SB)={avg_ev0:+.4f} EV(BB)={avg_ev1:+.4f} | "
                      f"InfoSets={len(self.store):,} | "
                      f"Mem={self.store.memory_usage_mb():.1f}MB | "
                      f"Time={elapsed:.1f}s")

            if checkpoint_dir and i % checkpoint_every == 0:
                path = os.path.join(checkpoint_dir, f"checkpoint_{i}.pkl")
                self.save_checkpoint(path)
                print(f"\n  Checkpoint saved: {path}")

        elapsed = time.time() - start_time
        print(f"\nTraining complete in {elapsed:.1f}s")
        print(f"Total information sets: {len(self.store):,}")
        print(f"Memory usage: {self.store.memory_usage_mb():.1f} MB")

    def save_checkpoint(self, path: str) -> None:
        """Save training state to disk."""
        with open(path, 'wb') as f:
            pickle.dump({
                'store': self.store,
                'stacks': self.stacks,
                'blinds': self.blinds,
            }, f)

    def load_checkpoint(self, path: str) -> None:
        """Load training state from disk."""
        with open(path, 'rb') as f:
            data = pickle.load(f)
            self.store = data['store']
            self.cfr = CFRPlus(self.store)

    def get_strategy(
        self, hole_cards: tuple[int, int], board: tuple[int, ...],
        history: tuple[Action, ...], player: int
    ) -> dict[str, float]:
        """Look up the average strategy for a specific spot."""
        street = Street.PREFLOP
        if len(board) >= 5:
            street = Street.RIVER
        elif len(board) >= 4:
            street = Street.TURN
        elif len(board) >= 3:
            street = Street.FLOP

        bucket = self.card_abs.bucket(hole_cards, board, street)
        history_key = tuple(a.to_key() for a in history)
        key = (player, street.value, bucket, history_key)

        if key not in self.store:
            return {}

        info = self.store.get_or_create(key, 0)
        avg = info.average_strategy()

        # Build a mock state to get action labels
        state = GameState.create_preflop(
            stacks=self.stacks, blinds=self.blinds,
            hole_cards=((0, 1), (2, 3)),  # dummy
        )
        for action in history:
            state = state.apply_action(action)

        actions = self.action_abs.get_actions(state)
        if len(actions) != len(avg):
            return {f"action_{i}": float(avg[i]) for i in range(len(avg))}

        return {repr(a): float(avg[i]) for i, a in enumerate(actions)}
