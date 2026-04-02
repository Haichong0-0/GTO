"""Mutable multi-player table state for the poker simulator."""

from __future__ import annotations

from gto.core.card import Deck
from gto.core import hand_eval
from gto.game.action import Action, ActionType, FOLD, CHECK
from gto.game.state import Street
from simulator.game.player import Player, PlayerStatus
from simulator.game.pot import SidePot, calculate_side_pots


class TableState:
    """Mutable state for a 2-9 player NLHE table."""

    def __init__(
        self,
        players: list[Player],
        small_blind: int = 1,
        big_blind: int = 2,
        seed: int = 42,
    ):
        self.players = players
        self.small_blind = small_blind
        self.big_blind = big_blind
        self.deck = Deck(seed)
        self.dealer_seat: int = 0
        self.community_cards: list[int] = []
        self.pot: int = 0
        self.street = Street.PREFLOP
        self.current_actor_idx: int = 0
        self.min_raise: int = big_blind
        self.last_raise_size: int = big_blind
        self.current_bet: int = 0  # highest bet on this street
        self.hand_over: bool = True
        self.action_log: list[tuple[str, Action]] = []  # (player_name, action)
        self.showdown_results: list[tuple[Player, int, str]] | None = None  # (player, rank, hand_name)
        self.winners: list[tuple[Player, int]] | None = None  # (player, chips_won)
        self._acted_since_last_raise: set[int] = set()
        self._num_raises: int = 0

    @property
    def active_players(self) -> list[Player]:
        """Players still in the hand (not folded/eliminated)."""
        return [p for p in self.players if p.is_in_hand]

    @property
    def players_who_can_act(self) -> list[Player]:
        """Players who can still make decisions (not all-in or folded)."""
        return [p for p in self.players if p.can_act]

    @property
    def current_player(self) -> Player | None:
        if self.hand_over:
            return None
        return self.players[self.current_actor_idx]

    def _seat_order_from(self, start_seat: int) -> list[int]:
        """Get seat indices in clockwise order starting from start_seat."""
        n = len(self.players)
        return [(start_seat + i) % n for i in range(n)]

    def _next_active_seat(self, from_seat: int) -> int | None:
        """Find next seat that can act, clockwise from from_seat."""
        n = len(self.players)
        for i in range(1, n + 1):
            idx = (from_seat + i) % n
            if self.players[idx].can_act:
                return idx
        return None

    def _sb_seat(self) -> int:
        """Small blind seat."""
        if len(self.active_players) == 2:
            return self.dealer_seat  # heads-up: dealer is SB
        order = self._seat_order_from(self.dealer_seat)
        for s in order[1:]:
            if self.players[s].status != PlayerStatus.ELIMINATED:
                return s
        return self.dealer_seat

    def _bb_seat(self) -> int:
        """Big blind seat."""
        sb = self._sb_seat()
        order = self._seat_order_from(sb)
        for s in order[1:]:
            if self.players[s].status != PlayerStatus.ELIMINATED:
                return s
        return sb

    def start_hand(self) -> None:
        """Begin a new hand: reset, post blinds, deal."""
        self.hand_over = False
        self.community_cards = []
        self.pot = 0
        self.street = Street.PREFLOP
        self.action_log = []
        self.showdown_results = None
        self.winners = None
        self._num_raises = 0

        for p in self.players:
            p.reset_for_hand()

        # Shuffle and deal
        self.deck.reset()
        self.deck.shuffle()

        # Deal hole cards
        active_seats = [p.seat for p in self.players if p.status != PlayerStatus.ELIMINATED]
        for seat in active_seats:
            self.players[seat].hole_cards = self.deck.deal(2)

        # Post blinds
        sb_seat = self._sb_seat()
        bb_seat = self._bb_seat()

        sb_actual = self.players[sb_seat].place_bet(self.small_blind)
        bb_actual = self.players[bb_seat].place_bet(self.big_blind)
        self.pot = sb_actual + bb_actual
        self.current_bet = self.big_blind
        self.min_raise = self.big_blind
        self.last_raise_size = self.big_blind

        # First to act preflop: left of BB
        first = self._next_active_seat(bb_seat)
        if first is None:
            self.hand_over = True
            return
        self.current_actor_idx = first
        self._acted_since_last_raise = set()

    def legal_actions(self) -> list[Action]:
        """Legal actions for the current player."""
        if self.hand_over:
            return []

        player = self.current_player
        if player is None or not player.can_act:
            return []

        actions: list[Action] = []
        to_call = self.current_bet - player.bet_this_street
        stack = player.chips

        if to_call > 0:
            actions.append(FOLD)
            if to_call >= stack:
                actions.append(Action(ActionType.CALL, stack))
            else:
                actions.append(Action(ActionType.CALL, to_call))
                # Raise
                min_raise_to = self.current_bet + self.last_raise_size
                min_raise_amount = min_raise_to - player.bet_this_street
                if min_raise_amount < stack:
                    actions.append(Action(ActionType.RAISE, min_raise_amount))
                if stack > to_call:
                    actions.append(Action(ActionType.ALL_IN, stack))
        else:
            actions.append(CHECK)
            min_bet = self.big_blind
            if min_bet < stack:
                actions.append(Action(ActionType.BET, min_bet))
            if stack > 0:
                actions.append(Action(ActionType.ALL_IN, stack))

        return actions

    def apply_action(self, action: Action) -> None:
        """Apply an action from the current player."""
        player = self.current_player
        if player is None:
            return

        self.action_log.append((player.name, action))

        if action.type == ActionType.FOLD:
            player.status = PlayerStatus.FOLDED

        elif action.type in (ActionType.CHECK, ActionType.CALL):
            if action.type == ActionType.CALL:
                actual = player.place_bet(action.amount)
                self.pot += actual

        elif action.type in (ActionType.BET, ActionType.RAISE, ActionType.ALL_IN):
            old_bet = player.bet_this_street
            actual = player.place_bet(action.amount)
            self.pot += actual
            new_bet = player.bet_this_street
            raise_size = new_bet - self.current_bet
            if raise_size > 0:
                self.last_raise_size = max(raise_size, self.last_raise_size)
                self.current_bet = new_bet
                self._acted_since_last_raise = {player.seat}
                self._num_raises += 1
            else:
                self._acted_since_last_raise.add(player.seat)
        else:
            self._acted_since_last_raise.add(player.seat)

        if action.type not in (ActionType.BET, ActionType.RAISE, ActionType.ALL_IN):
            self._acted_since_last_raise.add(player.seat)

        # Check if hand is over (only 1 player left)
        in_hand = self.active_players
        if len(in_hand) <= 1:
            self._end_hand_fold(in_hand[0] if in_hand else None)
            return

        # Advance to next player or next street
        self._advance()

    def _advance(self) -> None:
        """Advance to next player or next street."""
        if self._is_betting_complete():
            self._next_street()
        else:
            next_seat = self._next_active_seat(self.current_actor_idx)
            if next_seat is None:
                self._next_street()
            else:
                self.current_actor_idx = next_seat

    def _is_betting_complete(self) -> bool:
        """Check if the current betting round is over."""
        can_act = self.players_who_can_act
        if not can_act:
            return True

        # All active players must have acted since the last raise
        # and all bets must be equal
        for p in can_act:
            if p.seat not in self._acted_since_last_raise:
                return False
            if p.bet_this_street != self.current_bet:
                return False
        return True

    def _next_street(self) -> None:
        """Advance to the next street or showdown."""
        # Reset street bets
        for p in self.players:
            p.reset_street_bet()
        self.current_bet = 0
        self.last_raise_size = self.big_blind
        self._acted_since_last_raise = set()
        self._num_raises = 0

        # Check if everyone is all-in (no more betting)
        can_act = self.players_who_can_act
        all_in_or_done = len(can_act) <= 1

        if self.street == Street.PREFLOP:
            self.street = Street.FLOP
            self.community_cards.extend(self.deck.deal(3))
        elif self.street == Street.FLOP:
            self.street = Street.TURN
            self.community_cards.extend(self.deck.deal(1))
        elif self.street == Street.TURN:
            self.street = Street.RIVER
            self.community_cards.extend(self.deck.deal(1))
        elif self.street == Street.RIVER:
            self._showdown()
            return

        if all_in_or_done:
            # No more betting possible, run out remaining streets
            self._next_street()
            return

        # First to act postflop: first active player left of dealer
        first = self._next_active_seat(self.dealer_seat)
        if first is None:
            self._showdown()
        else:
            self.current_actor_idx = first

    def _end_hand_fold(self, winner: Player | None) -> None:
        """End hand because everyone else folded."""
        self.hand_over = True
        if winner:
            winner.chips += self.pot
            self.winners = [(winner, self.pot)]
        self.pot = 0

    def _showdown(self) -> None:
        """Evaluate hands and award pots."""
        self.hand_over = True
        in_hand = self.active_players
        board = self.community_cards

        # Evaluate all hands
        results = []
        for p in in_hand:
            rank = hand_eval.evaluate(p.hole_cards, board)
            hand_name = hand_eval.rank_to_string(rank)
            results.append((p, rank, hand_name))
        self.showdown_results = results

        # Calculate side pots
        investments = [
            (p.seat, p.total_invested, p.is_in_hand)
            for p in self.players
        ]
        side_pots = calculate_side_pots(investments)

        # Award each pot
        self.winners = []
        for sp in side_pots:
            eligible = [(p, rank) for p, rank, _ in results if p.seat in sp.eligible_seats]
            if not eligible:
                continue
            best_rank = min(rank for _, rank in eligible)
            pot_winners = [p for p, rank in eligible if rank == best_rank]
            share = sp.amount // len(pot_winners)
            remainder = sp.amount % len(pot_winners)
            for i, p in enumerate(pot_winners):
                won = share + (1 if i < remainder else 0)
                p.chips += won
                self.winners.append((p, won))

        self.pot = 0

    def rotate_dealer(self) -> None:
        """Move dealer button to next non-eliminated player."""
        n = len(self.players)
        for i in range(1, n + 1):
            idx = (self.dealer_seat + i) % n
            if self.players[idx].status != PlayerStatus.ELIMINATED:
                self.dealer_seat = idx
                return
