"""Pygame main loop and game state machine."""

from __future__ import annotations

import random
import sys
import time
from enum import Enum
from typing import Optional

import pygame

from gto.game.action import Action, ActionType
from gto.game.state import Street
from gto.core.card import int_to_str
from gto.core import hand_eval
from simulator.game.player import Player, PlayerStatus
from simulator.game.table_state import TableState
from simulator.game.hand_manager import HandManager
from simulator.ai.base_strategy import BaseStrategy
from simulator.ai.random_strategy import RandomStrategy
from simulator.ai.tag_strategy import TAGStrategy
from simulator.ai.lag_strategy import LAGStrategy
from simulator.ai.calling_station import CallingStationStrategy
from simulator.ai.gto_strategy import GTOStrategy
from simulator.gui.layout import Layout
from simulator.gui.renderer import Renderer
from simulator.gui.action_panel import ActionPanel
from simulator.gui.gto_panel import GTOPanel
from simulator.overlay.gto_advisor import GTOAdvisor, GTOAnalysis


class GamePhase(Enum):
    DEALING = "dealing"
    BETTING = "betting"
    WAITING_FOR_HUMAN = "waiting"
    AI_THINKING = "ai_thinking"
    SHOWDOWN = "showdown"
    BETWEEN_HANDS = "between"
    GAME_OVER = "game_over"


STRATEGY_MAP = {
    "random": lambda s: RandomStrategy(seed=s),
    "tag": lambda s: TAGStrategy(seed=s),
    "lag": lambda s: LAGStrategy(seed=s),
    "calling_station": lambda s: CallingStationStrategy(seed=s),
    "station": lambda s: CallingStationStrategy(seed=s),
}


class App:
    """Main application: runs the Pygame loop and orchestrates the game."""

    def __init__(
        self,
        num_players: int = 6,
        starting_chips: int = 1000,
        small_blind: int = 5,
        big_blind: int = 10,
        strategy_path: Optional[str] = None,
        ai_strategies: Optional[list[str]] = None,
        player_chips: Optional[list[int]] = None,
        seed: Optional[int] = None,
        width: int = 1280,
        height: int = 800,
    ):
        pygame.init()
        self.width = width
        self.height = height
        self.screen = pygame.display.set_mode((width, height), pygame.RESIZABLE)
        pygame.display.set_caption("GTO Poker Simulator")
        self.clock = pygame.time.Clock()

        # Master RNG seed — each component derives its own seed from this
        if seed is None:
            seed = int(time.time() * 1000) % (2**31)
        self._master_seed = seed
        master_rng = random.Random(seed)

        # Create players
        players: list[Player] = []
        strategies_list = ai_strategies or []

        # Per-player chip amounts (fall back to starting_chips)
        def _chips_for(seat: int) -> int:
            if player_chips and seat < len(player_chips):
                return player_chips[seat]
            return starting_chips

        # Human at seat 0
        players.append(Player(0, "YOU", _chips_for(0), is_human=True, strategy_name="human"))

        # AI players
        default_strats = ["tag", "lag", "calling_station", "random", "tag", "lag", "random", "calling_station"]
        for i in range(1, num_players):
            strat_name = strategies_list[i - 1] if i - 1 < len(strategies_list) else default_strats[i - 1]
            name = f"{strat_name.upper()[:6]}_{i}"
            players.append(Player(i, name, _chips_for(i), is_human=False, strategy_name=strat_name))

        # Table — derive a unique seed for the deck
        table_seed = master_rng.randint(0, 2**31 - 1)
        self.table = TableState(players, small_blind, big_blind, seed=table_seed)
        self.hand_manager = HandManager(self.table)

        # Strategy path
        self.strategy_path = strategy_path

        # AI strategies — each gets a unique derived seed
        self.strategies: dict[str, BaseStrategy] = {}
        for i, p in enumerate(players):
            if not p.is_human and p.strategy_name not in self.strategies:
                ai_seed = master_rng.randint(0, 2**31 - 1)
                if p.strategy_name == "gto":
                    self.strategies[p.strategy_name] = GTOStrategy(strategy_path, seed=ai_seed)
                elif p.strategy_name in STRATEGY_MAP:
                    self.strategies[p.strategy_name] = STRATEGY_MAP[p.strategy_name](ai_seed)
                else:
                    self.strategies[p.strategy_name] = RandomStrategy(seed=ai_seed)

        # GUI components
        self.gto_panel = GTOPanel()
        self.action_panel = ActionPanel()
        self.renderer = Renderer()
        self.gto_advisor = GTOAdvisor(strategy_path)

        # State
        self.phase = GamePhase.BETWEEN_HANDS
        self.message = "Press SPACE to start"
        self.ai_timer = 0
        self.ai_delay = 500  # ms between AI actions
        self.showdown_timer = 0
        self.showdown_delay = 3000  # ms to show showdown
        self.deal_timer = 0
        self.gto_analysis: Optional[GTOAnalysis] = None

    def run(self) -> None:
        """Main game loop."""
        running = True
        while running:
            dt = self.clock.tick(60)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.VIDEORESIZE:
                    self.width, self.height = event.w, event.h
                    self.screen = pygame.display.set_mode((self.width, self.height), pygame.RESIZABLE)
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_g:
                        self.gto_panel.toggle()
                    elif event.key == pygame.K_q:
                        self._print_gto_query()
                    elif event.key == pygame.K_SPACE:
                        if self.phase in (GamePhase.BETWEEN_HANDS, GamePhase.GAME_OVER):
                            self._start_hand()
                    elif event.key == pygame.K_ESCAPE:
                        running = False
                elif event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
                    if self.phase == GamePhase.WAITING_FOR_HUMAN:
                        layout = self._get_layout()
                        action = self.action_panel.handle_event(event, layout.action_panel_rect)
                        if action is not None:
                            self.table.apply_action(action)
                            self.gto_analysis = None
                            self._advance_game()

            # AI thinking
            if self.phase == GamePhase.AI_THINKING:
                self.ai_timer += dt
                if self.ai_timer >= self.ai_delay:
                    self.ai_timer = 0
                    self._do_ai_action()

            # Showdown display timer
            if self.phase == GamePhase.SHOWDOWN:
                self.showdown_timer += dt
                if self.showdown_timer >= self.showdown_delay:
                    self.phase = GamePhase.BETWEEN_HANDS
                    self.message = "Press SPACE for next hand"

            # Draw
            self._draw()

        pygame.quit()

    def _get_layout(self) -> Layout:
        return Layout(self.width, self.height, len(self.table.players), self.gto_panel.visible)

    def _start_hand(self) -> None:
        if not self.hand_manager.enough_players():
            self.phase = GamePhase.GAME_OVER
            self.message = "Game Over!"
            return

        self.hand_manager.start_new_hand()
        self.message = ""
        self.gto_analysis = None
        self._advance_game()

    def _advance_game(self) -> None:
        """Determine the next phase after an action."""
        if self.table.hand_over:
            self._handle_hand_over()
            return

        player = self.table.current_player
        if player is None:
            self._handle_hand_over()
            return

        if player.is_human:
            self.phase = GamePhase.WAITING_FOR_HUMAN
            legal = self.table.legal_actions()
            self.action_panel.update(legal, self.table.pot, player.chips, self.table.big_blind)
            # Compute GTO analysis
            self.gto_analysis = self.gto_advisor.analyze(
                tuple(player.hole_cards),
                tuple(self.table.community_cards),
                tuple(a.to_key() for _, a in self.table.action_log),
                self.table.street,
            )
        else:
            self.phase = GamePhase.AI_THINKING
            self.ai_timer = 0

    def _do_ai_action(self) -> None:
        """Execute one AI action."""
        player = self.table.current_player
        if player is None or player.is_human:
            self._advance_game()
            return

        legal = self.table.legal_actions()
        if not legal:
            return

        strategy = self.strategies.get(player.strategy_name)
        if strategy is None:
            strategy = RandomStrategy()

        action = strategy.choose_action(player, self.table, legal)

        # Clamp bet/raise amounts to legal range
        if action.type in (ActionType.BET, ActionType.RAISE):
            min_amt = legal[0].amount
            for a in legal:
                if a.type == action.type:
                    min_amt = a.amount
                    break
            action = Action(action.type, max(min_amt, min(action.amount, player.chips)))

        self.table.apply_action(action)
        self._advance_game()

    def _handle_hand_over(self) -> None:
        """Handle end of hand: showdown or fold."""
        if self.table.winners:
            parts = []
            for p, amount in self.table.winners:
                parts.append(f"{p.name} wins ${amount:,}")
            self.message = " | ".join(parts)

            if self.table.showdown_results:
                self.phase = GamePhase.SHOWDOWN
                self.showdown_timer = 0
            else:
                self.phase = GamePhase.BETWEEN_HANDS
                self.message += " - Press SPACE"
        else:
            self.phase = GamePhase.BETWEEN_HANDS
            self.message = "Press SPACE for next hand"

        self.action_panel.enabled = False

    def _print_gto_query(self) -> None:
        """Print current GTO analysis to console (Q key)."""
        human = self.table.players[0]
        if not human.hole_cards:
            print("\n[GTO Query] No cards dealt yet.\n")
            return

        hole = tuple(human.hole_cards)
        board = tuple(self.table.community_cards)

        street_names = {
            Street.PREFLOP: "PREFLOP", Street.FLOP: "FLOP",
            Street.TURN: "TURN", Street.RIVER: "RIVER",
        }

        # Compute fresh analysis
        history_keys = tuple(a.to_key() for _, a in self.table.action_log)
        analysis = self.gto_advisor.analyze(hole, board, history_keys, self.table.street)

        hand_str = " ".join(int_to_str(c) for c in hole)
        board_str = " ".join(int_to_str(c) for c in board) if board else "(none)"

        print("\n" + "=" * 40)
        print("  GTO Analysis (Q)")
        print("=" * 40)
        print(f"  Hand      : {hand_str}")
        print(f"  Board     : {board_str}")
        print(f"  Street    : {street_names.get(self.table.street, '?')}")
        print(f"  EHS       : {analysis.ehs:.1%}")
        print(f"  Bucket    : {analysis.bucket}")
        print(f"  Hand Class: {analysis.hand_class}")
        print("-" * 40)

        if analysis.has_trained_strategy and analysis.action_probabilities:
            print("  Action Probabilities:")
            sorted_actions = sorted(
                analysis.action_probabilities.items(),
                key=lambda kv: kv[1], reverse=True,
            )
            for name, prob in sorted_actions:
                bar = "\u2588" * int(prob * 25)
                marker = " *" if name == analysis.recommended_action else ""
                print(f"    {name.upper():<16s} {prob:6.1%}  {bar}{marker}")
            print(f"\n  Recommended: {analysis.recommended_action.upper()}")
        else:
            print("  No trained strategy loaded.")
            print("  Showing EHS and bucket only.")
            print("  Load a strategy: --strategy <path>.pkl")

        print("=" * 40 + "\n")

    def _draw(self) -> None:
        layout = self._get_layout()

        show_all = self.phase == GamePhase.SHOWDOWN
        self.renderer.draw(self.screen, self.table, layout, show_all_cards=show_all, message=self.message)

        # Action panel (only when human's turn)
        if self.phase == GamePhase.WAITING_FOR_HUMAN:
            self.action_panel.draw(self.screen, layout.action_panel_rect)

        # GTO panel
        if self.gto_panel.visible:
            human = self.table.players[0]
            self.gto_panel.draw(
                self.screen,
                layout.gto_panel_rect(),
                self.gto_analysis,
                hole_cards=human.hole_cards if human.hole_cards else None,
            )

        pygame.display.flip()
