"""Top-level renderer that orchestrates all GUI components."""

from __future__ import annotations

import pygame
from simulator.game.table_state import TableState
from simulator.gui.layout import Layout
from simulator.gui.colors import BG_DARK, TEXT_WHITE, TEXT_MUTED
from simulator.gui.table_view import draw_table, draw_dealer_button, draw_blind_chip, SB_COLOR, BB_COLOR
from simulator.gui.player_view import draw_player
from simulator.gui.hud import draw_hud


class Renderer:
    """Draws the complete poker table scene."""

    def __init__(self):
        self._font_msg = None

    def draw(
        self,
        surface: pygame.Surface,
        table: TableState,
        layout: Layout,
        show_all_cards: bool = False,
        message: str = "",
    ) -> None:
        """Draw the complete table state."""
        # Background
        surface.fill(BG_DARK)

        # Table felt
        draw_table(surface, layout.table_cx, layout.table_cy, layout.table_rx, layout.table_ry)

        # Seat positions
        seats = layout.seat_positions()

        # Players
        for i, player in enumerate(table.players):
            pos = seats[i]
            card_positions = layout.player_card_positions(pos)
            is_actor = (not table.hand_over and table.current_actor_idx == i)
            draw_player(
                surface, player, pos, card_positions,
                is_current_actor=is_actor,
                is_human=player.is_human,
                show_cards=show_all_cards,
                card_w=layout.card_w, card_h=layout.card_h,
            )

        # Dealer button
        dealer_pos = layout.dealer_button_pos(seats[table.dealer_seat])
        draw_dealer_button(surface, dealer_pos[0], dealer_pos[1])

        # SB / BB blind indicators
        if not table.hand_over:
            sb_seat = table._sb_seat()
            bb_seat = table._bb_seat()
            sb_pos = layout.blind_chip_pos(seats[sb_seat])
            bb_pos = layout.blind_chip_pos(seats[bb_seat])
            draw_blind_chip(surface, sb_pos[0], sb_pos[1], "SB", SB_COLOR)
            draw_blind_chip(surface, bb_pos[0], bb_pos[1], "BB", BB_COLOR)

        # Community cards + pot + street
        num_cc = max(len(table.community_cards), 5)
        cc_positions = layout.community_card_positions(num_cc)
        draw_hud(
            surface,
            table.community_cards,
            cc_positions,
            table.pot,
            layout.pot_position(),
            table.street,
            layout.table_cx,
            layout.card_w, layout.card_h,
        )

        # Action log (last 3 actions)
        if table.action_log:
            log_font = pygame.font.SysFont("arial", 12)
            recent = table.action_log[-3:]
            for i, (name, action) in enumerate(recent):
                text = f"{name}: {action}"
                log_surf = log_font.render(text, True, TEXT_MUTED)
                surface.blit(log_surf, (10, 10 + i * 18))

        # Winner / showdown message
        if message:
            if self._font_msg is None:
                self._font_msg = pygame.font.SysFont("arial", 20, bold=True)
            msg_surf = self._font_msg.render(message, True, TEXT_WHITE)
            msg_rect = msg_surf.get_rect(centerx=layout.table_cx, top=layout.table_cy + layout.table_ry + 15)
            surface.blit(msg_surf, msg_rect)
