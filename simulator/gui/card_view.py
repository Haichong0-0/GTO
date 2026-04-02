"""Programmatic card rendering - no image assets needed."""

from __future__ import annotations

import pygame
from gto.core.card import int_to_str, card_rank, card_suit
from gto.core.constants import RANKS
from simulator.gui.colors import (
    CARD_WHITE, CARD_BORDER, CARD_BACK, CARD_BACK_PATTERN,
    SUIT_RED, SUIT_BLACK,
)

# Unicode suit symbols
SUIT_SYMBOLS = {0: "\u2663", 1: "\u2666", 2: "\u2665", 3: "\u2660"}
SUIT_NAMES = {0: "clubs", 1: "diamonds", 2: "hearts", 3: "spades"}


def draw_card(
    surface: pygame.Surface,
    card: int,
    x: int, y: int,
    width: int = 48, height: int = 68,
    face_up: bool = True,
) -> None:
    """Draw a single card at (x, y)."""
    rect = pygame.Rect(x, y, width, height)

    if not face_up:
        # Card back
        pygame.draw.rect(surface, CARD_BACK, rect, border_radius=5)
        pygame.draw.rect(surface, CARD_BACK_PATTERN, rect.inflate(-8, -8), border_radius=3)
        pygame.draw.rect(surface, CARD_BORDER, rect, 1, border_radius=5)
        return

    # Card face
    pygame.draw.rect(surface, CARD_WHITE, rect, border_radius=5)
    pygame.draw.rect(surface, CARD_BORDER, rect, 1, border_radius=5)

    rank = card_rank(card)
    suit = card_suit(card)
    rank_char = RANKS[rank]
    suit_sym = SUIT_SYMBOLS[suit]
    color = SUIT_RED if suit in (1, 2) else SUIT_BLACK  # diamonds, hearts = red

    # Rank text (top-left)
    font_rank = pygame.font.SysFont("segoeuisymbol", 16, bold=True)
    rank_surf = font_rank.render(rank_char, True, color)
    surface.blit(rank_surf, (x + 4, y + 2))

    # Suit symbol (center)
    font_suit = pygame.font.SysFont("segoeuisymbol", 22)
    suit_surf = font_suit.render(suit_sym, True, color)
    suit_rect = suit_surf.get_rect(center=(x + width // 2, y + height // 2 + 5))
    surface.blit(suit_surf, suit_rect)

    # Small rank+suit bottom-right
    small_font = pygame.font.SysFont("segoeuisymbol", 11)
    small_surf = small_font.render(f"{rank_char}{suit_sym}", True, color)
    small_rect = small_surf.get_rect(bottomright=(x + width - 3, y + height - 2))
    surface.blit(small_surf, small_rect)


def draw_card_row(
    surface: pygame.Surface,
    cards: list[int],
    positions: list[tuple[int, int]],
    width: int = 48, height: int = 68,
    face_up: bool = True,
) -> None:
    """Draw multiple cards at the given positions."""
    for i, card in enumerate(cards):
        if i < len(positions):
            draw_card(surface, card, positions[i][0], positions[i][1], width, height, face_up)
