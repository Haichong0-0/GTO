"""HUD: community cards, pot display, street indicator."""

from __future__ import annotations

import pygame
from gto.game.state import Street
from simulator.gui.colors import TEXT_WHITE, TEXT_GOLD, POT_GOLD, TEXT_LIGHT
from simulator.gui.card_view import draw_card_row


STREET_NAMES = {
    Street.PREFLOP: "PREFLOP",
    Street.FLOP: "FLOP",
    Street.TURN: "TURN",
    Street.RIVER: "RIVER",
}


def draw_hud(
    surface: pygame.Surface,
    community_cards: list[int],
    card_positions: list[tuple[int, int]],
    pot: int,
    pot_pos: tuple[int, int],
    street: Street,
    table_cx: int,
    card_w: int = 48,
    card_h: int = 68,
) -> None:
    """Draw community cards, pot, and street indicator."""
    # Community cards
    if community_cards:
        draw_card_row(surface, community_cards, card_positions, card_w, card_h, face_up=True)

    # Pot
    if pot > 0:
        font = pygame.font.SysFont("arial", 18, bold=True)
        pot_surf = font.render(f"Pot: ${pot:,}", True, POT_GOLD)
        pot_rect = pot_surf.get_rect(center=pot_pos)
        surface.blit(pot_surf, pot_rect)

    # Street indicator
    street_font = pygame.font.SysFont("arial", 14)
    street_surf = street_font.render(STREET_NAMES.get(street, ""), True, TEXT_LIGHT)
    street_rect = street_surf.get_rect(centerx=table_cx, top=pot_pos[1] + 20)
    surface.blit(street_surf, street_rect)
