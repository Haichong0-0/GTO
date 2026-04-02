"""Player seat rendering: name, chips, cards, status."""

from __future__ import annotations

import pygame
from simulator.game.player import Player, PlayerStatus
from simulator.gui.colors import (
    PLAYER_BG, PLAYER_ACTIVE, PLAYER_FOLDED, PLAYER_HUMAN,
    TEXT_WHITE, TEXT_LIGHT, TEXT_MUTED, TEXT_GOLD,
)
from simulator.gui.card_view import draw_card


def draw_player(
    surface: pygame.Surface,
    player: Player,
    pos: tuple[int, int],
    card_positions: list[tuple[int, int]],
    is_current_actor: bool,
    is_human: bool,
    show_cards: bool = False,
    card_w: int = 48,
    card_h: int = 68,
) -> None:
    """Draw a player's seat with name, chips, cards, and status."""
    x, y = pos

    # Background box
    box_w, box_h = 110, 50
    box_rect = pygame.Rect(x - box_w // 2, y, box_w, box_h)

    if player.status == PlayerStatus.FOLDED:
        bg_color = PLAYER_FOLDED
    elif is_current_actor:
        bg_color = PLAYER_ACTIVE
    elif is_human:
        bg_color = PLAYER_HUMAN
    else:
        bg_color = PLAYER_BG

    pygame.draw.rect(surface, bg_color, box_rect, border_radius=8)

    if is_current_actor:
        pygame.draw.rect(surface, TEXT_GOLD, box_rect, 2, border_radius=8)

    # Name
    font_name = pygame.font.SysFont("arial", 13, bold=True)
    name_color = TEXT_WHITE if player.status != PlayerStatus.FOLDED else TEXT_MUTED
    name_surf = font_name.render(player.name, True, name_color)
    name_rect = name_surf.get_rect(centerx=x, top=y + 5)
    surface.blit(name_surf, name_rect)

    # Chips
    font_chips = pygame.font.SysFont("arial", 12)
    chip_text = f"${player.chips:,}"
    chip_surf = font_chips.render(chip_text, True, TEXT_GOLD)
    chip_rect = chip_surf.get_rect(centerx=x, top=y + 22)
    surface.blit(chip_surf, chip_rect)

    # Status badge
    if player.status == PlayerStatus.FOLDED:
        badge_font = pygame.font.SysFont("arial", 10)
        badge = badge_font.render("FOLD", True, TEXT_MUTED)
        badge_rect = badge.get_rect(centerx=x, top=y + 36)
        surface.blit(badge, badge_rect)
    elif player.status == PlayerStatus.ALL_IN:
        badge_font = pygame.font.SysFont("arial", 10, bold=True)
        badge = badge_font.render("ALL IN", True, (255, 80, 80))
        badge_rect = badge.get_rect(centerx=x, top=y + 36)
        surface.blit(badge, badge_rect)

    # Bet this street
    if player.bet_this_street > 0:
        bet_font = pygame.font.SysFont("arial", 12, bold=True)
        bet_surf = bet_font.render(f"${player.bet_this_street}", True, TEXT_LIGHT)
        bet_rect = bet_surf.get_rect(centerx=x, top=y + box_h + 3)
        surface.blit(bet_surf, bet_rect)

    # Cards
    if player.hole_cards and player.status != PlayerStatus.FOLDED:
        face_up = show_cards or is_human
        for i, card in enumerate(player.hole_cards):
            if i < len(card_positions):
                draw_card(
                    surface, card,
                    card_positions[i][0], card_positions[i][1],
                    card_w, card_h, face_up=face_up,
                )
